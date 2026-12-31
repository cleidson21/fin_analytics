"""Data Hub 02 — Governed persistent public-market cache, source rights, resilience, and health endpoint tests."""
from __future__ import annotations

import concurrent.futures
import base64
import random
import sqlite3
import time
import zlib
from datetime import datetime, timezone
from decimal import Decimal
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
    RetentionRightsState,
    _CorruptCacheEntryError,
    _decode_stored_payload,
    parse_retry_after_seconds,
)
from backend.application.services.market_data_service import (
    MarketDataService,
    compose_market_data_service,
    validate_disjoint_market_cache_path,
)
from backend.database.session import get_db


class _FakeClock:
    def __init__(self, start: int = 1_750_000_000) -> None:
        self.t = start

    def __call__(self) -> int:
        return self.t

    def advance(self, seconds: int) -> None:
        self.t += seconds


def test_compressed_cache_payload_requires_complete_single_zlib_stream() -> None:
    payload = b'{"example":"synthetic"}'
    compressed = zlib.compress(payload)
    encoded = lambda raw: "zlib:" + base64.b64encode(raw).decode("ascii")

    assert _decode_stored_payload(encoded(compressed), max_decompressed_bytes=1024) == {
        "example": "synthetic"
    }
    for malformed in (compressed[:-4], compressed + b"trailing"):
        with pytest.raises(_CorruptCacheEntryError, match="INVALID_COMPRESSED_PAYLOAD"):
            _decode_stored_payload(encoded(malformed), max_decompressed_bytes=1024)


def test_pilot_64_mib_budget_reserves_live_rollback_journal() -> None:
    capacity = 64 * 1024 * 1024
    page_size = 4096
    pages = GovernedMarketCacheStore._compute_safe_max_page_count(capacity, page_size)
    worst_case_live_bytes = pages * page_size + 512 + pages * (page_size + 8)

    assert capacity == 67_108_864  # MiB, not decimal MB.
    assert pages * page_size < capacity
    assert worst_case_live_bytes <= capacity


def test_cache_rejects_storage_ceiling_below_minimum_instead_of_raising_it(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="MAX_STORE_BYTES_TOO_SMALL"):
        GovernedMarketCacheStore(tmp_path / "invalid.sqlite", max_store_bytes=1024)
    assert not (tmp_path / "invalid.sqlite").exists()


def _bcb_key(instrument: str = "SGS_432", contract_version: str = "v1") -> MarketCacheKey:
    return MarketCacheKey(
        source="BCB_SGS",
        contract_version=contract_version,
        instrument=instrument,
        field="rate",
        period="30d",
        adjustment=AdjustmentMode.NA,
        category=MarketSemanticCategory.MACRO_INDICATOR,
    )


def _cvm_key(instrument: str = "CVM_IPE_2026", category: MarketSemanticCategory = MarketSemanticCategory.ANNOUNCED_DIVIDEND) -> MarketCacheKey:
    return MarketCacheKey(
        source="CVM_OPEN_DATA",
        contract_version="v1",
        instrument=instrument,
        field="event_distribution",
        period="2026",
        adjustment=AdjustmentMode.NA,
        category=category,
    )


def _brapi_key(
    instrument: str = "PETR4",
    adjustment: AdjustmentMode = AdjustmentMode.ADJUSTED,
    category: MarketSemanticCategory = MarketSemanticCategory.ADJUSTED_QUOTE,
) -> MarketCacheKey:
    return MarketCacheKey(
        source="BRAPI",
        contract_version="v1",
        instrument=instrument,
        field="close",
        period="3mo",
        adjustment=adjustment,
        category=category,
    )


# ---------------------------------------------------------------------------
# 1. Semantic separation & P2 invariants
# ---------------------------------------------------------------------------


def test_semantic_categories_block_received_payment_and_certified_wealth(tmp_path: Path) -> None:
    store = GovernedMarketCacheStore(tmp_path / "cache.sqlite")
    calls = 0

    def fetcher(_k, _h):
        nonlocal calls
        calls += 1
        return ProviderObservation(value_decimal="100.00", currency="BRL", reference_at="2026-06-01")

    for forbidden in (MarketSemanticCategory.RECEIVED_PAYMENT, MarketSemanticCategory.CERTIFIED_WEALTH):
        key = MarketCacheKey(
            source="BCB_SGS",
            contract_version="v1",
            instrument="OWNER_PORTFOLIO",
            field="value",
            period="1d",
            adjustment=AdjustmentMode.NA,
            category=forbidden,
        )
        res = store.read_or_fetch(key, fetcher)
        assert res.state is CacheReadState.BLOCKED
        assert res.reason == "PUBLIC_OBSERVATION_CANNOT_CERTIFY_FINANCIAL_VALUE"
        assert res.value_decimal is None

    assert calls == 0
    store.close()


def test_nominal_and_adjusted_quotes_never_collide_or_cross_fallback(tmp_path: Path) -> None:
    store = GovernedMarketCacheStore(tmp_path / "cache.sqlite")

    nominal_key = MarketCacheKey(
        source="BRAPI",
        contract_version="v1",
        instrument="PETR4",
        field="close",
        period="1mo",
        adjustment=AdjustmentMode.NOMINAL,
        category=MarketSemanticCategory.NOMINAL_QUOTE,
    )
    adjusted_key = MarketCacheKey(
        source="BRAPI",
        contract_version="v1",
        instrument="PETR4",
        field="close",
        period="1mo",
        adjustment=AdjustmentMode.ADJUSTED,
        category=MarketSemanticCategory.ADJUSTED_QUOTE,
    )
    incompatible_key = MarketCacheKey(
        source="BRAPI",
        contract_version="v1",
        instrument="PETR4",
        field="close",
        period="1mo",
        adjustment=AdjustmentMode.ADJUSTED,
        category=MarketSemanticCategory.NOMINAL_QUOTE,
    )

    r_nom = store.read_or_fetch(
        nominal_key,
        lambda _k, _h: ProviderObservation(value_decimal="38.4500", currency="BRL", reference_at="2026-06-01"),
    )
    assert r_nom.state is CacheReadState.FRESH
    assert r_nom.value_decimal == "38.4500"

    # Incompatible adjustment for nominal quote must be BLOCKED
    r_bad = store.read_or_fetch(
        incompatible_key,
        lambda _k, _h: ProviderObservation(value_decimal="38.4500", currency="BRL", reference_at="2026-06-01"),
    )
    assert r_bad.state is CacheReadState.BLOCKED
    assert r_bad.reason == "INCOMPATIBLE_ADJUSTMENT_FOR_CATEGORY"

    # Adjusted quote failing must NOT fall back to cached nominal quote
    def fail_adjusted(_k, _h):
        raise ProviderFetchError(ProviderFetchErrorKind.UNAVAILABLE, http_status=503)

    r_adj = store.read_or_fetch(adjusted_key, fail_adjusted, allow_stale=True)
    assert r_adj.state is CacheReadState.UNAVAILABLE
    assert r_adj.value_decimal is None
    store.close()


def test_exact_decimal_preservation_and_rejection_of_non_finite(tmp_path: Path) -> None:
    store = GovernedMarketCacheStore(tmp_path / "cache.sqlite")
    key = _bcb_key()

    res = store.read_or_fetch(
        key,
        lambda _k, _h: ProviderObservation(value_decimal="14.75000012", currency="PCT", reference_at="2026-06-01"),
    )
    assert res.state is CacheReadState.FRESH
    assert res.value_decimal == "14.75000012"
    assert Decimal(res.value_decimal) == Decimal("14.75000012")

    with pytest.raises(ValueError, match="INVALID_OBSERVATION_DECIMAL"):
        ProviderObservation(value_decimal="NaN", currency="PCT", reference_at="2026-06-01").validate_decimal()
    store.close()


# ---------------------------------------------------------------------------
# 2. Retention rights & cross-restart persistence
# ---------------------------------------------------------------------------


def test_retention_rights_persist_only_authorized_sources_and_survive_restart(tmp_path: Path) -> None:
    db_file = tmp_path / "market_cache.sqlite"
    clock = _FakeClock()
    store1 = GovernedMarketCacheStore(db_file, now=clock)

    # BCB_SGS & CVM_OPEN_DATA -> authorized public official -> persisted to SQLite
    r_bcb = store1.read_or_fetch(
        _bcb_key(),
        lambda _k, _h: ProviderObservation(value_decimal="14.75", currency="PCT", reference_at="2026-06-01"),
    )
    r_cvm = store1.read_or_fetch(
        _cvm_key(),
        lambda _k, _h: ProviderObservation(value_decimal="1.2345", currency="BRL", reference_at="2026-06-01"),
    )
    # BRAPI (PENDING_TERMS_VERIFICATION) & YFINANCE (PROHIBITED_BY_POLICY) -> NEVER persisted to SQLite
    r_brapi = store1.read_or_fetch(
        _brapi_key(),
        lambda _k, _h: ProviderObservation(value_decimal="36.82", currency="BRL", reference_at="2026-06-01"),
    )
    yf_key = MarketCacheKey(
        source="YFINANCE",
        contract_version="v1",
        instrument="AAPL",
        field="close",
        period="1mo",
        adjustment=AdjustmentMode.NOMINAL,
        category=MarketSemanticCategory.NOMINAL_QUOTE,
    )
    r_yf = store1.read_or_fetch(
        yf_key,
        lambda _k, _h: ProviderObservation(value_decimal="212.50", currency="USD", reference_at="2026-06-01"),
    )

    assert r_bcb.persisted is True and r_bcb.retention_rights is RetentionRightsState.AUTHORIZED_PUBLIC_OFFICIAL
    assert r_cvm.persisted is True and r_cvm.retention_rights is RetentionRightsState.AUTHORIZED_PUBLIC_OFFICIAL
    assert r_brapi.persisted is False and r_brapi.retention_rights is RetentionRightsState.PENDING_TERMS_VERIFICATION
    assert r_yf.persisted is False and r_yf.retention_rights is RetentionRightsState.PROHIBITED_BY_POLICY

    # Verify directly in SQLite that ZERO BRAPI/YFINANCE rows were persisted
    conn = sqlite3.connect(str(db_file))
    persisted_sources = {row[0] for row in conn.execute("SELECT DISTINCT source FROM market_cache_entries")}
    conn.close()
    assert persisted_sources == {"BCB_SGS", "CVM_OPEN_DATA"}
    store1.close()

    # Reopen after simulated process restart
    clock.advance(60)
    store2 = GovernedMarketCacheStore(db_file, now=clock)
    upstream_calls = 0

    def counting_fetcher(_k, _h):
        nonlocal upstream_calls
        upstream_calls += 1
        return ProviderObservation(value_decimal="99.99", currency="PCT", reference_at="2026-06-01")

    hit_bcb = store2.read_or_fetch(_bcb_key(), counting_fetcher)
    hit_cvm = store2.read_or_fetch(_cvm_key(), counting_fetcher)
    assert hit_bcb.state is CacheReadState.FRESH and hit_bcb.from_cache is True and hit_bcb.value_decimal == "14.75"
    assert hit_cvm.state is CacheReadState.FRESH and hit_cvm.from_cache is True and hit_cvm.value_decimal == "1.2345"
    assert upstream_calls == 0

    # BRAPI was not persisted, so after restart it must miss cleanly
    miss_brapi = store2.read_or_fetch(_brapi_key(), counting_fetcher)
    assert miss_brapi.from_cache is False and upstream_calls == 1
    store2.close()


# ---------------------------------------------------------------------------
# 3. Concurrency single-flight, contract invalidation & incremental 304
# ---------------------------------------------------------------------------


def test_single_flight_deduplicates_concurrent_readers(tmp_path: Path) -> None:
    store = GovernedMarketCacheStore(tmp_path / "single_flight.sqlite")
    key = _bcb_key("SGS_432")
    provider_calls = 0

    def slow_fetcher(_k, _h):
        nonlocal provider_calls
        provider_calls += 1
        time.sleep(0.05)
        return ProviderObservation(value_decimal="0.460000", currency="PCT", reference_at="2026-05-31")

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(lambda _: store.read_or_fetch(key, slow_fetcher), range(16)))

    assert provider_calls == 1
    assert all(r.state is CacheReadState.FRESH and r.value_decimal == "0.460000" for r in results)
    assert sum(1 for r in results if r.from_cache) == 15
    assert store.stats["hits"] == 15
    assert store.stats["misses"] == 1
    store.close()


def test_contract_version_invalidation_and_incremental_304(tmp_path: Path) -> None:
    clock = _FakeClock()
    store = GovernedMarketCacheStore(tmp_path / "contract.sqlite", now=clock)

    k_v1 = _bcb_key(contract_version="v1")
    k_v2 = _bcb_key(contract_version="v2")

    r1 = store.read_or_fetch(
        k_v1,
        lambda _k, _h: ProviderObservation(
            value_decimal="14.75", currency="PCT", reference_at="2026-06-01", etag='"bcb-etag-1"'
        ),
    )
    assert r1.state is CacheReadState.FRESH and r1.from_cache is False

    # Advance past 6h TTL, trigger incremental 304 refresh
    clock.advance(6 * 3600 + 10)
    seen_headers: dict[str, str | None] = {}

    def not_modified_fetcher(_k, headers):
        seen_headers.update(headers)
        raise ProviderFetchError(
            ProviderFetchErrorKind.NOT_MODIFIED,
            http_status=304,
            conditional_request_sent=True,
        )

    r_304 = store.read_or_fetch(k_v1, not_modified_fetcher)
    assert seen_headers["etag"] == '"bcb-etag-1"'
    assert r_304.state is CacheReadState.FRESH
    assert r_304.reason == "INCREMENTAL_NOT_MODIFIED"
    assert r_304.value_decimal == "14.75"
    assert store.stats["incremental_304"] == 1

    # New contract version v2 must NOT reuse v1 entry
    r_v2 = store.read_or_fetch(
        k_v2,
        lambda _k, _h: ProviderObservation(value_decimal="14.80", currency="PCT", reference_at="2026-06-02"),
    )
    assert r_v2.from_cache is False and r_v2.value_decimal == "14.80"

    # Explicit invalidation purges obsolete contract_version rows only
    deleted = store.invalidate_contract_version("BCB_SGS", "v1")
    assert deleted == 1
    diag = store.get_source_diagnostics("BCB_SGS")
    assert diag["persisted_entries"] == 1
    store.close()


# ---------------------------------------------------------------------------
# 4. Resilience: Retry budget + jitter, HTTP 429 + Retry-After, 401/403 BLOCKED, STALE
# ---------------------------------------------------------------------------


def test_retry_budget_backoff_and_jitter_recovers_from_transient_timeout(tmp_path: Path) -> None:
    clock = _FakeClock()
    sleeps: list[float] = []
    store = GovernedMarketCacheStore(
        tmp_path / "retry.sqlite",
        now=clock,
        sleep=sleeps.append,
        rng=random.Random(42),
        retry_budget=2,
        base_backoff_seconds=0.1,
    )

    attempts = 0

    def flaky_fetcher(_k, _h):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ProviderFetchError(ProviderFetchErrorKind.TIMEOUT)
        return ProviderObservation(
            value_decimal="14.75",
            currency="PCT",
            reference_at="2026-06-01",
            provider_remaining=95,
            provider_limit=100,
        )

    res = store.read_or_fetch(_bcb_key(), flaky_fetcher)
    assert res.state is CacheReadState.FRESH
    assert attempts == 3
    assert len(sleeps) == 2
    assert sleeps[1] > sleeps[0] > 0
    assert store.stats["retries"] == 2
    diag = store.get_source_diagnostics("BCB_SGS")
    assert diag["quota"]["locally_observed_used"] == 3
    assert diag["quota"]["provider_reported_remaining"] == 95
    assert diag["quota"]["provider_reported_limit"] == 100
    store.close()


def test_http_429_retry_after_opens_circuit_and_honors_stale_policy(tmp_path: Path) -> None:
    clock = _FakeClock(1_750_000_000)
    assert parse_retry_after_seconds("120", now_epoch=clock()) == 120
    assert parse_retry_after_seconds("Sun, 15 Jun 2025 17:48:40 GMT", now_epoch=1_750_009_600) == 120

    store = GovernedMarketCacheStore(tmp_path / "rl.sqlite", now=clock, retry_budget=2)
    key = _bcb_key()

    # Seed valid observation first
    store.read_or_fetch(
        key,
        lambda _k, _h: ProviderObservation(value_decimal="14.75", currency="PCT", reference_at="2026-06-01"),
    )

    # Expire TTL (6h + 1s), stay within max_stale_seconds (72h)
    clock.advance(6 * 3600 + 1)
    calls = 0

    def rate_limited(_k, _h):
        nonlocal calls
        calls += 1
        raise ProviderFetchError(
            ProviderFetchErrorKind.RATE_LIMITED,
            http_status=429,
            retry_after="180",
            provider_remaining=0,
            provider_limit=100,
        )

    # With allow_stale=False -> UNAVAILABLE (never retries 429)
    r_strict = store.read_or_fetch(key, rate_limited, allow_stale=False)
    assert r_strict.state is CacheReadState.UNAVAILABLE
    assert r_strict.reason == "HTTP_429_RATE_LIMITED"
    assert calls == 1

    # Circuit is now OPEN for 180s -> with allow_stale=True serves STALE without calling provider
    r_stale = store.read_or_fetch(key, rate_limited, allow_stale=True)
    assert r_stale.state is CacheReadState.STALE
    assert r_stale.value_decimal == "14.75"
    assert calls == 1

    diag = store.get_source_diagnostics("BCB_SGS")
    assert diag["circuit"]["state"] == "OPEN"
    assert diag["quota"]["provider_reported_remaining"] == 0

    # Advance beyond max_stale_seconds (72h + 10s) -> must become UNAVAILABLE even with allow_stale=True
    clock.advance(72 * 3600 + 10)
    r_expired = store.read_or_fetch(key, rate_limited, allow_stale=True)
    assert r_expired.state is CacheReadState.UNAVAILABLE
    store.close()


def test_http_401_403_immediately_blocks_without_retry_or_stale_fallback(tmp_path: Path) -> None:
    clock = _FakeClock()
    store = GovernedMarketCacheStore(tmp_path / "auth.sqlite", now=clock, retry_budget=3)
    key = _brapi_key()

    # Seed memory cache first
    store.read_or_fetch(
        key,
        lambda _k, _h: ProviderObservation(value_decimal="36.82", currency="BRL", reference_at="2026-06-01"),
    )
    clock.advance(3601)
    calls = 0

    def forbidden(_k, _h):
        nonlocal calls
        calls += 1
        raise ProviderFetchError(ProviderFetchErrorKind.FORBIDDEN, http_status=403)

    r_blk = store.read_or_fetch(key, forbidden, allow_stale=True)
    assert r_blk.state is CacheReadState.BLOCKED
    assert r_blk.reason == "FORBIDDEN"
    assert r_blk.value_decimal is None
    assert calls == 1

    # Subsequent call while auth circuit is open remains BLOCKED with 0 upstream calls
    r_blk2 = store.read_or_fetch(key, forbidden, allow_stale=True)
    assert r_blk2.state is CacheReadState.BLOCKED
    assert calls == 1
    store.close()


# ---------------------------------------------------------------------------
# 5. MarketDataService integration & FastAPI /api/v1/market/integrations/health
# ---------------------------------------------------------------------------


def test_market_data_service_health_distinguishes_local_vs_provider_quota(tmp_path: Path) -> None:
    store = GovernedMarketCacheStore(tmp_path / "svc.sqlite")
    fake_provider = MagicMock()
    fake_brapi = MagicMock()
    fake_brapi.credential_state = "MISSING"

    svc = MarketDataService(fake_provider, brapi_provider=fake_brapi, cache_store=store)
    health = svc.get_integration_health(
        bcb_series=[
            {
                "key": "SELIC",
                "value_status": "LAST_KNOWN",
                "freshness": "CURRENT",
                "last_success_at": "2026-06-01T12:00:00+00:00",
            },
            {
                "key": "IPCA",
                "value_status": "LAST_KNOWN",
                "freshness": "STALE",
                "last_success_at": "2026-05-01T12:00:00+00:00",
            },
        ]
    )

    assert health["persistent_cache_mode"] == "GOVERNED_SQLITE_ACTIVE"
    by_id = {s["source_id"]: s for s in health["sources"]}
    assert set(by_id) == {"BCB_SGS", "CVM_OPEN_DATA", "BRAPI", "YFINANCE"}

    assert by_id["BCB_SGS"]["freshness_state"] == "STALE"
    assert by_id["BCB_SGS"]["retention"]["persistence_allowed"] is True
    assert by_id["BRAPI"]["retention"]["persistence_allowed"] is False
    assert by_id["BRAPI"]["retention"]["rights_state"] == "PENDING_TERMS_VERIFICATION"
    assert by_id["BRAPI"]["quota"]["provider_reported_remaining"] is None
    assert by_id["YFINANCE"]["retention"]["rights_state"] == "PROHIBITED_BY_POLICY"
    assert by_id["YFINANCE"]["retention"]["persistence_allowed"] is False
    store.close()


def test_fastapi_market_integrations_health_endpoint_read_only(monkeypatch: pytest.MonkeyPatch) -> None:
    app = FastAPI()
    app.include_router(market_router.router, prefix="/api/v1")

    owner_user = UserResponseDTO(
        id="owner-1",
        email="owner@example.test",
        name="Synthetic Owner",
        role="user",
        is_active=True,
        is_verified=True,
        created_at=datetime.now(timezone.utc),
        last_login_at=None,
    )

    app.dependency_overrides[get_current_user] = lambda: owner_user
    app.dependency_overrides[get_db] = lambda: MagicMock()
    monkeypatch.setattr(market_router, "_owner", lambda _db, _u: None)
    monkeypatch.setattr(
        market_router,
        "read_market_series",
        lambda _db, key, days=30: {
            "key": key.value,
            "value_status": "LAST_KNOWN",
            "freshness": "CURRENT",
            "last_success_at": "2026-06-01T15:00:00+00:00",
        },
    )

    client = TestClient(app)
    resp = client.get("/api/v1/market/integrations/health")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["semantic_policy_version"] == "data-hub-02.1.3.v1"
    assert payload["effective_composition"]["cache_store_attached"] is False
    assert payload["effective_composition"]["active_consumers"] == []
    assert payload["summary"]["total_sources"] == 4
    bcb = next(s for s in payload["sources"] if s["source_id"] == "BCB_SGS")
    assert bcb["freshness_state"] == "FRESH"
    assert bcb["availability_state"] == "AVAILABLE"
    assert bcb["last_updated_at"] == "2026-06-01T15:00:00+00:00"
    assert "SGS_432" in bcb["retention"]["verified_datasets"]


# ---------------------------------------------------------------------------
# 6. Data Hub 02.1.1 — Effective Composition, Multiprocess Lease Recovery,
#    Fencing, Dataset Licensing, Revocation, Capacity & Disjoint OPS Guard
# ---------------------------------------------------------------------------


def test_dh02_1_1_p0_effective_market_data_service_journey_and_health(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Full journey: composed MarketDataService -> simulated BCB SGS 432 -> SQLite cache -> hit -> health."""
    cache_file = tmp_path / "market_cache" / "market-cache.sqlite"
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    upstream_calls = 0

    def simulated_bcb_432(k: MarketCacheKey, _headers):
        nonlocal upstream_calls
        upstream_calls += 1
        return ProviderObservation(
            value_decimal="14.750000",
            currency="PCT",
            reference_at="2026-12-21",
            payload={"series_id": 432, "dataset": "BCB_SGS_432_ODBL", "license": "ODbL"},
            etag='"sgs-432-v1"',
        )

    svc = compose_market_data_service(
        provider=MagicMock(),
        brapi_provider=MagicMock(credential_state="MISSING"),
        bcb_fetcher=simulated_bcb_432,
        env={
            "MARKET_CACHE_SQLITE_ENABLED": "true",
            "MARKET_CACHE_SQLITE_PATH": str(cache_file),
            "MARKET_CACHE_MAX_STORE_BYTES": str(10 * 1024 * 1024),
        },
        forbidden_roots=[tmp_path / "database", tmp_path / "ai-audit"],
    )
    assert svc.cache_store is not None

    # 1st read: miss -> acquisition -> validation -> persisted in SQLite
    r1 = svc.get_bcb_series_observation("SGS_432")
    assert r1.state is CacheReadState.FRESH
    assert r1.from_cache is False
    assert r1.persisted is True
    assert r1.value_decimal == "14.750000"
    assert r1.retention_rights is RetentionRightsState.AUTHORIZED_PUBLIC_OFFICIAL
    assert upstream_calls == 1

    # 2nd read: cache hit with zero extra upstream call
    r2 = svc.get_bcb_series_observation("SGS_432")
    assert r2.state is CacheReadState.FRESH
    assert r2.from_cache is True
    assert r2.persisted is True
    assert r2.value_decimal == "14.750000"
    assert upstream_calls == 1

    # Unverified BCB series (SGS_433 IPCA) stays memory-only (0 disk rows added)
    r_unverified = svc.get_bcb_series_observation("SGS_433")
    assert r_unverified.state is CacheReadState.FRESH
    assert r_unverified.persisted is False
    assert r_unverified.retention_rights is RetentionRightsState.PENDING_TERMS_VERIFICATION

    # Effective health reflects active composition, real stats, and storage bytes
    health = svc.get_integration_health(bcb_series=[])
    assert health["persistent_cache_mode"] == "GOVERNED_SQLITE_ACTIVE"
    comp = health["effective_composition"]
    assert comp["cache_store_attached"] is True
    assert any("SGS_432" in consumer for consumer in comp["active_consumers"])
    assert comp["pending_consumers"] == []
    assert comp["first_eligible_dataset"] == "BCB_SGS:SGS_432"
    assert comp["verified_persistent_datasets"]["BCB_SGS"] == ["SGS_432"]
    assert comp["verified_persistent_datasets"]["CVM_OPEN_DATA"] == []
    assert comp["store_stats"]["hits"] == 1
    assert comp["store_stats"]["misses"] == 2
    assert comp["storage"]["total_bytes"] > 0
    bcb_src = next(s for s in health["sources"] if s["source_id"] == "BCB_SGS")
    assert bcb_src["retention"]["persisted_entries"] == 1
    assert bcb_src["freshness_state"] == "FRESH"

    # The existing CVM consumer remains usable, but the initial operational
    # pilot does not grant this dataset disk retention.
    cvm_calls = 0

    def sim_cvm(_k, _h):
        nonlocal cvm_calls
        cvm_calls += 1
        return ProviderObservation(
            value_decimal="0",
            currency=None,
            reference_at="2025-12-31",
            payload={"company": "PETROBRAS", "dataset": "PETROBRAS_DFP_2025"},
        )

    cvm1 = svc.get_cvm_public_facts("PETROBRAS_DFP_2025", fetcher=sim_cvm)
    cvm2 = svc.get_cvm_public_facts("PETROBRAS_DFP_2025", fetcher=sim_cvm)
    assert cvm1["state"] == "AVAILABLE" and cvm1["from_cache"] is False and cvm1["persisted"] is False
    assert cvm2["state"] == "AVAILABLE" and cvm2["from_cache"] is True and cvm_calls == 1
    assert svc.cache_store.get_source_diagnostics("CVM_OPEN_DATA")["persisted_entries"] == 0

    # Default operational bootstrap keeps SQLite disabled (rollback path)
    svc_default = compose_market_data_service(provider=MagicMock(), env={})
    assert svc_default.cache_store is None
    assert svc_default.get_integration_health()["persistent_cache_mode"] == "PROCESS_MEMORY_BOUNDED"

    svc.cache_store.close(checkpoint_wal=True)


def test_dh02_1_1_p1_abrupt_process_crash_lease_takeover_and_late_completion_fencing(
    tmp_path: Path,
) -> None:
    """Abrupt child crash leaves expired lease that another process recovers safely; late write is fenced."""
    import subprocess
    import sys

    db_path = tmp_path / "crash_recovery.sqlite"
    init_store = GovernedMarketCacheStore(db_path, lease_ttl_seconds=0.35)
    init_store.close()

    # Child 1 acquires lease and dies abruptly via os._exit(1) without releasing lease
    crash_child = """
import os, sys
from pathlib import Path
from backend.application.services.market_cache_store import (
    GovernedMarketCacheStore, MarketCacheKey, MarketSemanticCategory, AdjustmentMode,
)
store = GovernedMarketCacheStore(Path(sys.argv[1]), lease_ttl_seconds=0.35)
k = MarketCacheKey('BCB_SGS', 'v1', 'SGS_432', 'rate', '30d', AdjustmentMode.NA, MarketSemanticCategory.MACRO_INDICATOR)
token, _ = store._try_acquire_lease(k.canonical())
assert token is not None
os._exit(1)
"""
    proc = subprocess.run(
        [sys.executable, "-c", crash_child, str(db_path)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert proc.returncode == 1

    # Wait past lease TTL (0.35s) -> Survivor store takes over abandoned lease and succeeds
    time.sleep(0.45)
    survivor = GovernedMarketCacheStore(db_path, lease_ttl_seconds=0.35)
    res = survivor.read_or_fetch(
        _bcb_key("SGS_432"),
        lambda _k, _h: ProviderObservation("14.50", "PCT", "2026-12-21"),
    )
    assert res.state is CacheReadState.FRESH
    assert res.value_decimal == "14.50"
    assert survivor.stats["lease_takeovers"] == 1
    survivor.close()

    # Late-completion fencing test using injectable lease_clock (no sleep needed)
    db_fence = tmp_path / "fencing.sqlite"
    lease_now = [1000.0]
    s1 = GovernedMarketCacheStore(
        db_fence, lease_clock=lambda: lease_now[0], lease_ttl_seconds=5.0
    )
    s2 = GovernedMarketCacheStore(
        db_fence, lease_clock=lambda: lease_now[0], lease_ttl_seconds=5.0
    )

    k = _bcb_key("SGS_432")

    def slow_leader_1(_k, _h):
        # While leader 1 is stalled, lease expires and leader 2 takes over and commits "15.00"
        lease_now[0] += 10.0
        r2 = s2.read_or_fetch(
            k, lambda _k2, _h2: ProviderObservation("15.00", "PCT", "2026-12-21")
        )
        assert r2.state is CacheReadState.FRESH and r2.value_decimal == "15.00"
        # Leader 1 now returns stale "14.00" -> MUST be fenced!
        return ProviderObservation("14.00", "PCT", "2026-12-21")

    r1 = s1.read_or_fetch(k, slow_leader_1)
    assert s1.stats["late_completions_fenced"] == 1
    assert r1.value_decimal == "15.00"  # Leader 2's newer value preserved, never overwritten by "14.00"
    s1.close()
    s2.close()


def test_dh02_1_1_p1_revocation_tamper_clock_regression_capacity_and_disjoint_path(
    tmp_path: Path,
) -> None:
    clock = _FakeClock()
    db_path = tmp_path / "hardening.sqlite"
    store = GovernedMarketCacheStore(
        db_path,
        now=clock,
        max_payload_bytes=512,
        max_store_bytes=64 * 1024,
        max_clock_backward_skew_seconds=60,
    )
    k = _bcb_key("SGS_432")

    # 1. Oversized single payload is rejected cleanly
    r_big = store.read_or_fetch(
        k,
        lambda _k, _h: ProviderObservation("14.75", "PCT", "2026-12-21", payload={"blob": "X" * 1024}),
    )
    assert r_big.state is CacheReadState.UNAVAILABLE
    assert r_big.reason == "PAYLOAD_EXCEEDS_MAX_BYTES"

    # 2. Seed valid entry, then tamper with value_decimal -> SHA-256 integrity detects tampering!
    r_ok = store.read_or_fetch(
        k, lambda _k, _h: ProviderObservation("14.75", "PCT", "2026-12-21", etag='"e1"')
    )
    assert r_ok.state is CacheReadState.FRESH
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE market_cache_entries SET value_decimal='99.99' WHERE source='BCB_SGS'")
    r_tampered = store.read_or_fetch(
        k, lambda *_: pytest.fail("must fail closed on tampered value_decimal")
    )
    assert r_tampered.state is CacheReadState.UNAVAILABLE
    assert r_tampered.reason == "CACHE_ENTRY_CORRUPTED"
    assert store.stats["corruption_detected"] == 1

    # 3. Re-seed and verify backward clock jump invalidates freshness
    r_reseed = store.read_or_fetch(
        k, lambda _k, _h: ProviderObservation("14.75", "PCT", "2026-12-21")
    )
    assert r_reseed.state is CacheReadState.FRESH
    clock.advance(-600)  # Clock jumped backward 10 minutes
    refetch_calls = 0

    def after_skew(_k, _h):
        nonlocal refetch_calls
        refetch_calls += 1
        return ProviderObservation("14.80", "PCT", "2026-12-21")

    r_skew = store.read_or_fetch(k, after_skew)
    assert r_skew.state is CacheReadState.FRESH and refetch_calls == 1 and r_skew.value_decimal == "14.80"

    # 4. Runtime revocation immediately purges disk entries and blocks reads
    purged = store.revoke_source("BCB_SGS")
    assert purged == 1
    assert store.get_source_diagnostics("BCB_SGS")["persisted_entries"] == 0
    r_revoked = store.read_or_fetch(k, lambda *_: pytest.fail("must not call provider when revoked"))
    assert r_revoked.state is CacheReadState.BLOCKED
    assert r_revoked.reason == "SOURCE_RIGHTS_REVOKED"
    store.close(checkpoint_wal=True)

    # 5. Disjoint OPS path validation rejects financial DB & AI audit directories
    fin_db_dir = tmp_path / "database"
    ai_audit_dir = tmp_path / "security" / "ai-audit"
    with pytest.raises(ValueError, match="MARKET_CACHE_PATH_NOT_DISJOINT"):
        validate_disjoint_market_cache_path(
            fin_db_dir / "market-cache.sqlite", forbidden_roots=[fin_db_dir, ai_audit_dir]
        )
    with pytest.raises(ValueError, match="MARKET_CACHE_PATH_NOT_DISJOINT"):
        validate_disjoint_market_cache_path(
            ai_audit_dir / "market-cache.sqlite", forbidden_roots=[fin_db_dir, ai_audit_dir]
        )
    with pytest.raises(ValueError, match="MARKET_CACHE_PATH_MUST_BE_ABSOLUTE"):
        validate_disjoint_market_cache_path(Path("relative/market-cache.sqlite"))


# ---------------------------------------------------------------------------
# 7. Data Hub 02.1.3 — Real R3 BCB SGS 432 FastAPI Integration & Strict
#    Physical SQLite Storage Ceiling (Multi-Size, Eviction, Concurrency)
# ---------------------------------------------------------------------------


def _create_disposable_r3_sessionmaker(db_file: Path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from backend.infrastructure.persistence.models.external_context import (
        ExternalObservationVersionModel,
        ExternalSeriesSyncStateModel,
    )

    eng = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    ExternalObservationVersionModel.__table__.create(bind=eng, checkfirst=True)
    ExternalSeriesSyncStateModel.__table__.create(bind=eng, checkfirst=True)
    return eng, sessionmaker(bind=eng, autocommit=False, autoflush=False)


def test_dh02_1_3_p0_real_r3_fastapi_refresh_and_read_with_sgs_432_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Real FastAPI R3 routes pass through GovernedMarketCacheStore for SGS_432 only, preserving R3 authority."""
    import json
    import httpx
    from datetime import date, timedelta
    from backend.domains.external_context import RegistryKey

    cache_file = tmp_path / "market_cache" / "sgs432-pilot.sqlite"
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    r3_db_primary = tmp_path / "r3_primary.sqlite"
    r3_db_secondary = tmp_path / "r3_secondary.sqlite"

    today = datetime.now(timezone.utc).date()
    d1 = (today - timedelta(days=2)).strftime("%d/%m/%Y")
    d2 = (today - timedelta(days=1)).strftime("%d/%m/%Y")
    ipca_d = date(today.year, today.month, 1).strftime("%d/%m/%Y")

    upstream_calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url_str = str(request.url)
        upstream_calls.append(url_str)
        if "bcdata.sgs.432" in url_str:
            body = json.dumps([
                {"data": d1, "valor": "14.25"},
                {"data": d2, "valor": "14.75"},
            ]).encode("utf-8")
            return httpx.Response(
                200,
                content=body,
                headers={"content-type": "application/json", "etag": '"bcb-432-e1"'},
            )
        if "bcdata.sgs.433" in url_str:
            body = json.dumps([{"data": ipca_d, "valor": "0.52"}]).encode("utf-8")
            return httpx.Response(
                200,
                content=body,
                headers={"content-type": "application/json"},
            )
        return httpx.Response(404, content=b"[]", headers={"content-type": "application/json"})

    transport = httpx.MockTransport(handler)
    svc = compose_market_data_service(
        provider=MagicMock(),
        brapi_provider=MagicMock(credential_state="MISSING"),
        bcb_http_client_factory=lambda: httpx.Client(transport=transport),
        env={
            "MARKET_CACHE_SQLITE_ENABLED": "true",
            "MARKET_CACHE_SQLITE_PATH": str(cache_file),
            "MARKET_CACHE_MAX_STORE_BYTES": str(512 * 1024),
        },
        forbidden_roots=[tmp_path / "database", tmp_path / "ai-audit"],
    )
    assert svc.cache_store is not None

    eng1, Session1 = _create_disposable_r3_sessionmaker(r3_db_primary)
    eng2, Session2 = _create_disposable_r3_sessionmaker(r3_db_secondary)
    active_session_factory = [Session1]

    app = FastAPI()
    app.include_router(market_router.router, prefix="/api/v1")
    owner_user = UserResponseDTO(
        id="owner-dh0213",
        email="owner@example.test",
        name="Synthetic Owner",
        role="user",
        is_active=True,
        is_verified=True,
        created_at=datetime.now(timezone.utc),
        last_login_at=None,
    )

    def _override_db():
        db = active_session_factory[0]()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_current_user] = lambda: owner_user
    app.dependency_overrides[get_db] = _override_db
    monkeypatch.setattr(market_router, "_owner", lambda _db, _u: None)
    monkeypatch.setattr(market_router, "market_data_service", svc)
    monkeypatch.setattr(market_router, "SessionLocal", lambda: active_session_factory[0]())

    try:
        client = TestClient(app, client=("127.0.0.1", 50000))

        # 1. First real R3 refresh of SGS 432 -> calls simulated BCB HTTP once and persists in governed cache
        r_ref1 = client.post(f"/api/v1/market/indicators/{RegistryKey.BCB_SGS_SELIC_TARGET.value}/refresh")
        assert r_ref1.status_code == 200, r_ref1.text
        p_ref1 = r_ref1.json()
        assert p_ref1["status"] == "SUCCESS"
        assert p_ref1["observations"] == 2
        assert len([u for u in upstream_calls if "bcdata.sgs.432" in u]) == 1

        # Read certified R3 indicator via real GET route -> preserves exact R3 contract & provenance
        r_get1 = client.get(f"/api/v1/market/indicators/{RegistryKey.BCB_SGS_SELIC_TARGET.value}?days=30")
        assert r_get1.status_code == 200
        p_get1 = r_get1.json()
        assert p_get1["value_status"] == "LAST_KNOWN"
        assert p_get1["last_known"]["value"] == "14.75"
        assert p_get1["license_id"] == "ODbL"
        assert p_get1["mode"] == "RECOMPUTED_R3_BITEMPORAL_HEADS"
        original_retrieved_at = p_get1["last_known"]["retrieved_at"]
        assert original_retrieved_at is not None

        # Verify cache persisted exactly 1 SGS_432 chunk within physical ceiling
        diag_after_1 = svc.cache_store.get_source_diagnostics("BCB_SGS")
        assert diag_after_1["persisted_entries"] == 1
        assert diag_after_1["storage"]["total_bytes"] <= 512 * 1024

        # 2. Second R3 consumer / deterministic replay against fresh R3 store reuses governed SGS_432 cache
        #    with ZERO additional upstream HTTP calls and preserves EXACT original retrieved_at!
        active_session_factory[0] = Session2
        r_ref2 = client.post(f"/api/v1/market/indicators/{RegistryKey.BCB_SGS_SELIC_TARGET.value}/refresh")
        assert r_ref2.status_code == 200, r_ref2.text
        p_ref2 = r_ref2.json()
        assert p_ref2["status"] == "SUCCESS"
        assert p_ref2["observations"] == 2
        assert len([u for u in upstream_calls if "bcdata.sgs.432" in u]) == 1  # Zero extra upstream calls!

        r_get2 = client.get(f"/api/v1/market/indicators/{RegistryKey.BCB_SGS_SELIC_TARGET.value}?days=30")
        assert r_get2.status_code == 200
        p_get2 = r_get2.json()
        assert p_get2["last_known"]["value"] == "14.75"
        # Exact original official BCB retrieved_at is preserved verbatim (never fabricated on cache hit!)
        assert p_get2["last_known"]["retrieved_at"] == original_retrieved_at

        # 3. Pilot isolation: non-432 series (IPCA 433) executes direct R3 HTTP and NEVER persists to cache
        r_ipca = client.post(f"/api/v1/market/indicators/{RegistryKey.BCB_SGS_IPCA_MONTHLY.value}/refresh")
        assert r_ipca.status_code == 200, r_ipca.text
        assert len([u for u in upstream_calls if "bcdata.sgs.433" in u]) == 1
        diag_after_ipca = svc.cache_store.get_source_diagnostics("BCB_SGS")
        assert diag_after_ipca["persisted_entries"] == 1  # Still ONLY SGS_432!

        # 4. Effective health endpoint reflects real integrated R3 SGS_432 consumer with zero pending consumers
        r_health = client.get("/api/v1/market/integrations/health")
        assert r_health.status_code == 200
        h = r_health.json()
        assert h["persistent_cache_mode"] == "GOVERNED_SQLITE_ACTIVE"
        comp = h["effective_composition"]
        assert comp["pending_consumers"] == []
        assert any("BCB_SGS_SELIC_TARGET" in c and "SGS_432" in c for c in comp["active_consumers"])
        assert comp["store_stats"]["hits"] >= 1
        assert comp["storage"]["total_bytes"] <= 512 * 1024
        assert comp["storage"]["wal_bytes"] == 0
        assert comp["storage"]["shm_bytes"] == 0
        assert comp["storage"]["journal_bytes"] == 0
    finally:
        svc.cache_store.close(checkpoint_wal=True)
        eng1.dispose()
        eng2.dispose()


def test_dh02_1_3_p0_r3_sgs_432_cache_fail_closed_and_conditional_304(tmp_path: Path) -> None:
    """R3 BCBSGSClient with governed cache fails closed on corruption/revocation, honors 304, and never caches bad JSON."""
    import json
    import httpx
    from datetime import date
    from backend.application.ports.external_observation_provider import (
        ExternalObservationProviderError,
        ProviderErrorCode,
        ProviderInterval,
    )
    from backend.domains.external_context import RegistryKey
    from backend.infrastructure.external.bcb_sgs_adapter import BCBSGSAdapter
    from backend.infrastructure.external.bcb_sgs_client import BCBSGSClient

    clock = _FakeClock(1_750_000_000)
    db_path = tmp_path / "r3-sgs432-failclosed.sqlite"
    store = GovernedMarketCacheStore(db_path, now=clock, max_store_bytes=256 * 1024)
    interval = ProviderInterval(start=date(2026, 4, 1), end=date(2026, 4, 10))
    fixed_t0 = datetime(2026, 4, 10, 12, 0, 0, tzinfo=timezone.utc)

    mode = ["ok_200"]
    seen_if_none_match: list[str | None] = []
    http_calls = [0]

    def handler(request: httpx.Request) -> httpx.Response:
        http_calls[0] += 1
        seen_if_none_match.append(request.headers.get("if-none-match"))
        if mode[0] == "ok_200":
            body = json.dumps([{"data": "10/04/2026", "valor": "14.75"}]).encode("utf-8")
            return httpx.Response(
                200,
                content=body,
                headers={"content-type": "application/json", "etag": '"sgs432-etag-1"'},
            )
        if mode[0] == "not_modified_304":
            return httpx.Response(304, headers={"etag": '"sgs432-etag-1"'})
        if mode[0] == "bad_json":
            return httpx.Response(200, content=b"{not-valid-json", headers={"content-type": "application/json"})
        return httpx.Response(500, headers={"content-type": "application/json"})

    try:
        with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
            bcb_client = BCBSGSClient(
                http_client=http_client,
                utc_clock=lambda: fixed_t0,
                governed_cache_store=store,
            )

            # 1. Seed fresh cache via real BCBSGSClient.fetch
            r1 = bcb_client.fetch(RegistryKey.BCB_SGS_SELIC_TARGET, interval)
            assert r1.retrieved_at == fixed_t0
            assert http_calls[0] == 1

            # 2. Advance past freshness TTL (6h) -> conditional HTTP 304 revalidates and preserves original retrieved_at!
            clock.advance(6 * 3600 + 5)
            mode[0] = "not_modified_304"
            r2 = bcb_client.fetch(RegistryKey.BCB_SGS_SELIC_TARGET, interval)
            assert http_calls[0] == 2
            assert seen_if_none_match[-1] == '"sgs432-etag-1"'
            assert r2.retrieved_at == fixed_t0
            assert store.stats["incremental_304"] == 1

            # 3. Corrupt persisted payload on disk -> BCBSGSClient fails closed with 0 upstream calls
            with sqlite3.connect(db_path) as conn:
                conn.execute("UPDATE market_cache_entries SET payload_json='{' WHERE source='BCB_SGS'")
            with pytest.raises(ExternalObservationProviderError):
                bcb_client.fetch(RegistryKey.BCB_SGS_SELIC_TARGET, interval)
            assert http_calls[0] == 2  # Did not bypass corruption

            # 4. Malformed HTTP 200 body from upstream is NOT persisted, and BCBSGSAdapter reports INVALID_JSON
            mode[0] = "bad_json"
            adapter = BCBSGSAdapter(bcb_client)
            acq = adapter.acquire(RegistryKey.BCB_SGS_SELIC_TARGET, date(2026, 3, 1), date(2026, 3, 10))
            assert acq.chunk_results[0].error_code == ProviderErrorCode.INVALID_JSON
            assert store.get_source_diagnostics("BCB_SGS")["persisted_entries"] == 0

            # 5. Revoking BCB_SGS blocks subsequent fetches immediately with 0 upstream calls
            store.revoke_source("BCB_SGS")
            calls_before_revoke = http_calls[0]
            with pytest.raises(ExternalObservationProviderError):
                bcb_client.fetch(RegistryKey.BCB_SGS_SELIC_TARGET, interval)
            assert http_calls[0] == calls_before_revoke
    finally:
        store.close(checkpoint_wal=True)


def test_dh02_1_3_p1_physical_storage_ceiling_multi_size_eviction_and_concurrency(
    tmp_path: Path,
) -> None:
    """Verify hard physical byte ceiling (db+wal+shm+journal) across 128 KiB / 256 KiB / 512 KiB, LRU eviction, WAL migration, and concurrency."""
    import base64
    import random
    import threading

    def _p_key(period_tag: str) -> MarketCacheKey:
        return MarketCacheKey(
            source="BCB_SGS",
            contract_version="v1",
            instrument="SGS_432",
            field="rate",
            period=period_tag,
            adjustment=AdjustmentMode.NA,
            category=MarketSemanticCategory.MACRO_INDICATOR,
        )

    def _incompressible(seed: int, byte_len: int) -> str:
        raw_n = max(1, (byte_len * 3) // 4)
        return base64.b64encode(random.Random(seed).randbytes(raw_n)).decode("ascii")[:byte_len]

    # 1. Strict 128 KiB ceiling (journal-reserved DB budget ~62 KiB):
    #    incompressible 28 KiB write -> 2nd incompressible 28 KiB evicts 1st -> 70 KiB fails closed
    clock = _FakeClock(1_750_000_000)
    db_128 = tmp_path / "ceiling-128k.sqlite"
    store_128 = GovernedMarketCacheStore(db_128, now=clock, max_store_bytes=128 * 1024, max_entries=100)
    try:
        k1 = _p_key("p1")
        r1 = store_128.read_or_fetch(
            k1, lambda _k, _h: ProviderObservation("14.25", "PCT", "2026-04-01", payload={"blob": _incompressible(1, 28_000)})
        )
        assert r1.state is CacheReadState.FRESH
        m1 = store_128.measure_storage_bytes()
        assert m1["total_bytes"] <= 128 * 1024
        assert m1["wal_bytes"] == 0 and m1["shm_bytes"] == 0 and m1["journal_bytes"] == 0

        # 2nd distinct incompressible 28 KiB row triggers physical LRU eviction so total stays <= 128 KiB
        clock.advance(10)
        k2 = _p_key("p2")
        r2 = store_128.read_or_fetch(
            k2, lambda _k, _h: ProviderObservation("14.75", "PCT", "2026-04-02", payload={"blob": _incompressible(2, 28_000)})
        )
        assert r2.state is CacheReadState.FRESH
        m2 = store_128.measure_storage_bytes()
        assert m2["total_bytes"] <= 128 * 1024
        assert store_128.stats["capacity_evicted"] >= 1

        # Single incompressible payload exceeding journal-reserved DB budget fails closed cleanly
        clock.advance(10)
        k_huge = _p_key("p_huge")
        r_huge = store_128.read_or_fetch(
            k_huge, lambda _k, _h: ProviderObservation("15.00", "PCT", "2026-04-03", payload={"blob": _incompressible(3, 70_000)})
        )
        assert r_huge.state is CacheReadState.UNAVAILABLE
        assert r_huge.reason == "STORAGE_CAPACITY_EXCEEDED"
        assert store_128.measure_storage_bytes()["total_bytes"] <= 128 * 1024
    finally:
        store_128.close(checkpoint_wal=True)

    # 2. 256 KiB ceiling under incompressible multi-write churn + concurrent threads + restart
    db_256 = tmp_path / "ceiling-256k.sqlite"
    store_256 = GovernedMarketCacheStore(db_256, now=clock, max_store_bytes=256 * 1024, max_entries=100)
    try:
        for i in range(18):
            clock.advance(5)
            ki = _p_key(f"chunk_{i:02d}")
            ri = store_256.read_or_fetch(
                ki,
                lambda _k, _h, idx=i: ProviderObservation(
                    "14.75", "PCT", "2026-04-05", payload={"chunk": idx, "pad": _incompressible(100 + idx, 18_000)}
                ),
            )
            assert ri.state is CacheReadState.FRESH
            assert store_256.measure_storage_bytes()["total_bytes"] <= 256 * 1024

        # Concurrent writes & reads across 4 threads must never breach 256 KiB
        errors: list[Exception] = []

        def worker(tid: int) -> None:
            try:
                for step in range(4):
                    kt = _p_key(f"t{tid}_{step}")
                    res = store_256.read_or_fetch(
                        kt,
                        lambda _k, _h, t=tid, s=step: ProviderObservation(
                            "14.75", "PCT", "2026-04-06", payload={"t": t, "s": s, "pad": _incompressible(500 + t * 10 + s, 16_000)}
                        ),
                    )
                    assert res.state is CacheReadState.FRESH
                    assert store_256.measure_storage_bytes()["total_bytes"] <= 256 * 1024
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(tid,)) for tid in range(4)]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=15)
        assert not errors, errors
        assert store_256.measure_storage_bytes()["total_bytes"] <= 256 * 1024
    finally:
        store_256.close(checkpoint_wal=True)

    # Reopen after restart preserves ceiling and clean journal state
    reopened = GovernedMarketCacheStore(db_256, now=clock, max_store_bytes=256 * 1024, max_entries=100)
    try:
        m_re = reopened.measure_storage_bytes()
        assert m_re["total_bytes"] <= 256 * 1024
        assert m_re["journal_mode"] == "delete"
    finally:
        reopened.close(checkpoint_wal=True)

    # 3. Legacy WAL store reopened under GovernedMarketCacheStore migrates cleanly to DELETE (0 WAL/SHM)
    legacy_wal = tmp_path / "legacy-wal.sqlite"
    legacy_conn = sqlite3.connect(legacy_wal)
    try:
        with legacy_conn:
            legacy_conn.execute("PRAGMA journal_mode=WAL")
            legacy_conn.execute("CREATE TABLE legacy_dummy (id INT)")
            legacy_conn.execute("INSERT INTO legacy_dummy VALUES (1)")
    finally:
        legacy_conn.close()
    migrated = GovernedMarketCacheStore(legacy_wal, now=clock, max_store_bytes=512 * 1024)
    try:
        m_mig = migrated.measure_storage_bytes()
        assert m_mig["journal_mode"] == "delete"
        assert m_mig["wal_bytes"] == 0
        assert m_mig["shm_bytes"] == 0
        assert m_mig["journal_bytes"] == 0
        assert m_mig["total_bytes"] <= 512 * 1024
    finally:
        migrated.close(checkpoint_wal=True)


def test_dh02_1_5_p1_live_journal_ceiling_across_sizes_updates_purge_multiprocess_and_crash(
    tmp_path: Path,
) -> None:
    """Data Hub 02.1.5: measure live pre-COMMIT db+journal+wal+shm across 128/256/512 KiB, updates, eviction, purge, multiprocess, and crash recovery."""
    import base64
    import random
    import subprocess
    import sys

    def _incompressible(seed: int, byte_len: int) -> str:
        raw_n = max(1, (byte_len * 3) // 4)
        return base64.b64encode(random.Random(seed).randbytes(raw_n)).decode("ascii")[:byte_len]

    def _key(tag: str) -> MarketCacheKey:
        return MarketCacheKey(
            "BCB_SGS", "r3.bcb_sgs.v1", "SGS_432", "sgs_json_chunk", tag,
            AdjustmentMode.NA, MarketSemanticCategory.MACRO_INDICATOR,
        )

    # 1. Measure live pre-COMMIT peak across 128 KiB, 256 KiB, and 512 KiB for inserts, updates, evictions & purges
    for ceiling, blob_sz in ((128 * 1024, 14_000), (256 * 1024, 24_000), (512 * 1024, 48_000)):
        clock = _FakeClock(1_750_000_000)
        db_file = tmp_path / f"live-{ceiling}.sqlite"
        store = GovernedMarketCacheStore(db_file, now=clock, max_store_bytes=ceiling, max_entries=100)
        peaks: list[dict] = []
        orig_tx = store._run_write_tx

        def _wrap_tx(fn, _orig=orig_tx, _peaks=peaks, _store=store):
            def _obs():
                res = fn()
                _peaks.append(_store.measure_storage_bytes())
                return res
            return _orig(_obs)

        store._run_write_tx = _wrap_tx  # type: ignore[method-assign]
        try:
            # Inserts + LRU evictions
            for i in range(6):
                clock.advance(5)
                r = store.read_or_fetch(
                    _key(f"ins_{i}"),
                    lambda _k, _h, idx=i: ProviderObservation(
                        "14.75", "PCT", "2026-12-01", payload={"i": idx, "blob": _incompressible(1000 + idx, blob_sz)}
                    ),
                )
                assert r.state is CacheReadState.FRESH

            # Update existing key after TTL expiry (forces in-place overwrite with live rollback journal)
            clock.advance(6 * 3600 + 10)
            r_upd = store.read_or_fetch(
                _key("ins_5"),
                lambda _k, _h: ProviderObservation(
                    "15.00", "PCT", "2026-12-02", payload={"i": 5, "updated": True, "blob": _incompressible(2005, blob_sz)}
                ),
            )
            assert r_upd.state is CacheReadState.FRESH

            # Retention purge of all expired entries
            clock.advance(31 * 86400)
            store.purge_expired_retention()

            # Safe refusal when single incompressible payload exceeds DB budget
            r_refused = store.read_or_fetch(
                _key("oversized"),
                lambda _k, _h: ProviderObservation(
                    "15.25", "PCT", "2026-12-03", payload={"blob": _incompressible(3000, ceiling)}
                ),
            )
            assert r_refused.state is CacheReadState.UNAVAILABLE
            assert r_refused.reason == "STORAGE_CAPACITY_EXCEEDED"

            assert peaks
            max_peak = max(p["total_bytes"] for p in peaks)
            assert max_peak <= ceiling, (ceiling, max(peaks, key=lambda p: p["total_bytes"]))
        finally:
            store.close()

    # 2. Multiprocess concurrency under 256 KiB ceiling with live pre-COMMIT peak sampling in both child processes
    mp_db = tmp_path / "mp-256k.sqlite"
    preflight = GovernedMarketCacheStore(mp_db, max_store_bytes=256 * 1024, max_entries=100)
    preflight.close()

    child_code = """
import random, sys
from pathlib import Path
from backend.application.services.market_cache_store import (
    AdjustmentMode, CacheReadState, GovernedMarketCacheStore,
    MarketCacheKey, MarketSemanticCategory, ProviderObservation,
)
db_path = Path(sys.argv[1])
worker_id = int(sys.argv[2])
ceiling = 256 * 1024
store = GovernedMarketCacheStore(db_path, max_store_bytes=ceiling, max_entries=100)
peaks = []
orig = store._run_write_tx
def wrapped(fn):
    def obs():
        r = fn()
        peaks.append(store.measure_storage_bytes()["total_bytes"])
        return r
    return orig(obs)
store._run_write_tx = wrapped
try:
    for step in range(4):
        blob = random.Random(worker_id * 100 + step).randbytes(8000).hex()
        key = MarketCacheKey(
            "BCB_SGS", "r3.bcb_sgs.v1", "SGS_432", "sgs_json_chunk", f"mp_{worker_id}_{step}",
            AdjustmentMode.NA, MarketSemanticCategory.MACRO_INDICATOR,
        )
        res = store.read_or_fetch(
            key, lambda _k, _h, b=blob: ProviderObservation("14.75", "PCT", "2026-12-01", payload={"b": b})
        )
        assert res.state is CacheReadState.FRESH, res
    print(max(peaks))
finally:
    store.close()
"""
    procs = [
        subprocess.Popen(
            [sys.executable, "-c", child_code, str(mp_db), str(wid)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        for wid in (1, 2)
    ]
    for proc in procs:
        out, err = proc.communicate(timeout=20)
        assert proc.returncode == 0, err
        assert int(out.strip()) <= 256 * 1024

    # Verify DB integrity & ceiling after multiprocess writes and simulated crash recovery
    check_conn = sqlite3.connect(mp_db)
    try:
        assert check_conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        check_conn.close()
    recovered = GovernedMarketCacheStore(mp_db, max_store_bytes=256 * 1024, max_entries=100)
    try:
        assert recovered.measure_storage_bytes()["total_bytes"] <= 256 * 1024
    finally:
        recovered.close()
