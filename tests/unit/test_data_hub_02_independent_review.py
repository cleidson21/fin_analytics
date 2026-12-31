"""Independent adversarial checks for the disposable governed market cache.

All five reproduced Data Hub 02.1 gaps were fixed in Data Hub 02.1.1 without
weakening assertions. No real provider I/O.
"""

import concurrent.futures
import hashlib
import sqlite3
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.dependencies.auth import get_current_user
from backend.api.routers import market as market_router
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.market_cache_store import (
    AdjustmentMode,
    CacheReadState,
    GovernedMarketCacheStore,
    MarketCacheKey,
    MarketSemanticCategory,
    ProviderFetchError,
    ProviderFetchErrorKind,
    ProviderObservation,
)
from backend.database.session import get_db


class Clock:
    def __init__(self):
        self.value = 1_750_000_000

    def __call__(self):
        return self.value


def key():
    return MarketCacheKey("BCB_SGS", "v1", "SGS_432", "rate", "30d", AdjustmentMode.NA, MarketSemanticCategory.MACRO_INDICATOR)


def observation(_key, _headers):
    return ProviderObservation("14.75001234", "PCT", "2026-06-01")


def test_retention_limit_removes_expired_persisted_observation(tmp_path: Path):
    clock = Clock()
    store = GovernedMarketCacheStore(tmp_path / "retention.sqlite", now=clock)
    store.read_or_fetch(key(), observation)
    clock.value += 31 * 86400
    assert store.get_source_diagnostics("BCB_SGS")["persisted_entries"] == 0
    store.close()


def test_retention_is_purged_without_market_requests(tmp_path: Path):
    clock = Clock()
    store = GovernedMarketCacheStore(tmp_path / "idle-retention.sqlite", now=clock)
    store.read_or_fetch(key(), observation)
    store.start_retention_maintenance(interval_seconds=0.02)
    clock.value += 31 * 86400
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        with sqlite3.connect(store.db_path) as db:
            if db.execute("SELECT count(*) FROM market_cache_entries").fetchone()[0] == 0:
                break
        time.sleep(0.02)
    else:
        pytest.fail("idle retention maintenance did not purge expired observation")
    store.close()


def test_corrupt_persistent_payload_fails_closed(tmp_path: Path):
    db_path = tmp_path / "corrupt.sqlite"
    store = GovernedMarketCacheStore(db_path)
    store.read_or_fetch(key(), observation)
    store.close()
    with sqlite3.connect(db_path) as db:
        db.execute("UPDATE market_cache_entries SET payload_json='{' WHERE source='BCB_SGS'")
    reopened = GovernedMarketCacheStore(db_path)
    result = reopened.read_or_fetch(key(), lambda *_: pytest.fail("must not use provider on corrupt fresh cache"))
    assert result.state is CacheReadState.UNAVAILABLE
    reopened.close()


def test_304_without_validator_does_not_extend_freshness(tmp_path: Path):
    clock = Clock()
    store = GovernedMarketCacheStore(tmp_path / "304.sqlite", now=clock)
    store.read_or_fetch(key(), observation)
    clock.value += 6 * 3600 + 1

    def ungrounded_304(_key, headers):
        assert headers["etag"] is None and headers["last_modified"] is None
        raise ProviderFetchError(ProviderFetchErrorKind.NOT_MODIFIED, http_status=304)

    result = store.read_or_fetch(key(), ungrounded_304)
    assert result.state is CacheReadState.UNAVAILABLE
    store.close()


def test_304_requires_proof_that_conditional_request_was_sent(tmp_path: Path):
    clock = Clock()
    store = GovernedMarketCacheStore(tmp_path / "304-not-sent.sqlite", now=clock)
    store.read_or_fetch(key(), lambda *_: ProviderObservation(
        "14.75", "PCT", "2026-06-01", etag='"e1"'
    ))
    clock.value += 6 * 3600 + 1

    def ungrounded_304(_key, headers):
        assert headers["etag"] == '"e1"'
        # A cached validator offered to the adapter is not proof that its HTTP
        # transport actually transmitted the conditional header.
        raise ProviderFetchError(ProviderFetchErrorKind.NOT_MODIFIED, http_status=304)

    result = store.read_or_fetch(key(), ungrounded_304)
    assert result.state is CacheReadState.UNAVAILABLE
    assert result.reason == "UNGROUNDED_304_NOT_MODIFIED"
    store.close()


def test_revocation_during_provider_call_prevents_late_persistence(tmp_path: Path):
    db_path = tmp_path / "revoked-during-fetch.sqlite"
    leader = GovernedMarketCacheStore(db_path)
    revoker = GovernedMarketCacheStore(db_path)

    def fetch(_key, _headers):
        revoker.revoke_source("BCB_SGS")
        return ProviderObservation("14.75", "PCT", "2026-06-01")

    result = leader.read_or_fetch(key(), fetch)
    assert result.state is CacheReadState.BLOCKED
    assert result.reason == "SOURCE_RIGHTS_REVOKED"
    assert leader.get_source_diagnostics("BCB_SGS")["persisted_entries"] == 0
    leader.close()
    revoker.close()


def test_disposable_cache_reconstruction_preserves_financial_fixture(tmp_path: Path):
    financial_fixture = tmp_path / "financial.sqlite"
    with sqlite3.connect(financial_fixture) as db:
        db.execute("CREATE TABLE financial_fact (amount TEXT NOT NULL)")
        db.execute("INSERT INTO financial_fact VALUES ('10.00')")
    before_sha = hashlib.sha256(financial_fixture.read_bytes()).hexdigest()

    cache_path = tmp_path / "market" / "market-cache.sqlite"
    cache_path.parent.mkdir()
    store = GovernedMarketCacheStore(cache_path)
    assert store.read_or_fetch(key(), observation).persisted is True
    store.close(checkpoint_wal=True)
    cache_path.unlink()
    rebuilt = GovernedMarketCacheStore(cache_path)
    assert rebuilt.get_source_diagnostics("BCB_SGS")["persisted_entries"] == 0
    rebuilt.close()
    assert hashlib.sha256(financial_fixture.read_bytes()).hexdigest() == before_sha


def test_physical_storage_never_exceeds_configured_ceiling(tmp_path: Path):
    store = GovernedMarketCacheStore(tmp_path / "physical-limit.sqlite", max_store_bytes=131072)
    result = store.read_or_fetch(
        key(),
        lambda *_: ProviderObservation(
            "14.75", "PCT", "2026-06-01", payload={"public_fixture": "A" * 60000}
        ),
    )
    physical_bytes = store.measure_storage_bytes()["total_bytes"]
    store.close()
    assert result.state is CacheReadState.FRESH
    assert physical_bytes <= 131072


def test_two_instances_share_single_flight(tmp_path: Path):
    db_path = tmp_path / "two-instances.sqlite"
    stores = [GovernedMarketCacheStore(db_path), GovernedMarketCacheStore(db_path)]
    start = threading.Barrier(2)
    calls = []
    lock = threading.Lock()

    def run(store):
        start.wait()

        def fetch(_key, _headers):
            with lock:
                calls.append(1)
            time.sleep(0.15)
            return observation(_key, _headers)

        return store.read_or_fetch(key(), fetch)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, stores))
    assert all(result.state is CacheReadState.FRESH for result in results)
    assert len(calls) == 1
    for store in stores:
        store.close()


def test_two_processes_share_single_flight(tmp_path: Path):
    db_path = tmp_path / "two-processes.sqlite"
    preflight = GovernedMarketCacheStore(db_path)
    preflight.close()
    start = tmp_path / "start.marker"
    calls = tmp_path / "calls.txt"
    ready = [tmp_path / f"ready-{i}.marker" for i in range(2)]
    child_code = """
import sys, time
from pathlib import Path
from backend.application.services.market_cache_store import (
    GovernedMarketCacheStore, MarketCacheKey, MarketSemanticCategory,
    AdjustmentMode, ProviderObservation,
)
db_path, ready, start, calls = map(Path, sys.argv[1:])
store = GovernedMarketCacheStore(db_path)
ready.write_text('ready')
deadline = time.monotonic() + 10
while not start.exists() and time.monotonic() < deadline:
    time.sleep(0.01)
def fetch(_key, _headers):
    with calls.open('a') as handle:
        handle.write('call\\n')
    time.sleep(0.3)
    return ProviderObservation('14.75001234', 'PCT', '2026-06-01')
key = MarketCacheKey('BCB_SGS', 'v1', 'SGS_432', 'rate', '30d', AdjustmentMode.NA, MarketSemanticCategory.MACRO_INDICATOR)
print(store.read_or_fetch(key, fetch).state.value)
store.close()
"""
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", child_code, str(db_path), str(marker), str(start), str(calls)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        ) for marker in ready
    ]
    try:
        deadline = time.monotonic() + 10
        while not all(marker.exists() for marker in ready) and time.monotonic() < deadline:
            time.sleep(0.02)
        assert all(marker.exists() for marker in ready)
        start.write_text("go")
        for process in processes:
            output, error = process.communicate(timeout=10)
            assert process.returncode == 0, error
            assert output.strip() == "FRESH"
        assert len(calls.read_text().splitlines()) == 1
    finally:
        start.write_text("go")
        for process in processes:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=3)


def test_no_sqlite_write_transaction_during_provider_call(tmp_path: Path):
    db_path = tmp_path / "network-window.sqlite"
    store = GovernedMarketCacheStore(db_path)

    def fetch(_key, _headers):
        other = sqlite3.connect(db_path, timeout=0.1, isolation_level=None)
        try:
            other.execute("BEGIN IMMEDIATE")
            other.execute("ROLLBACK")
        finally:
            other.close()
        return observation(_key, _headers)

    assert store.read_or_fetch(key(), fetch).state is CacheReadState.FRESH
    store.close()


def test_effective_fastapi_health_does_not_connect_to_network(monkeypatch):
    app = FastAPI()
    app.include_router(market_router.router, prefix="/api/v1")
    user = UserResponseDTO(
        id="synthetic-owner", email="owner@example.test", name="Synthetic Owner",
        role="user", is_active=True, is_verified=True,
        created_at=datetime.now(timezone.utc), last_login_at=None,
    )
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: MagicMock()
    monkeypatch.setattr(market_router, "_owner", lambda *_: None)
    monkeypatch.setattr(market_router, "read_market_series", lambda *_a, **_kw: {
        "value_status": "UNAVAILABLE", "freshness": "UNAVAILABLE", "last_success_at": None,
    })
    original_connect = socket.socket.connect

    def local_only_connect(sock, address):
        if isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1"}:
            return original_connect(sock, address)
        pytest.fail("external connection")

    monkeypatch.setattr(socket.socket, "connect", local_only_connect)
    response = TestClient(app).get("/api/v1/market/integrations/health")
    assert response.status_code == 200
    assert response.json()["persistent_cache_mode"] == "PROCESS_MEMORY_BOUNDED"
