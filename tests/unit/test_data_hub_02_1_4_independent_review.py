"""Independent physical-capacity regression for the governed market cache."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from backend.application.services.market_data_service import compose_market_data_service

from backend.application.services.market_cache_store import (
    AdjustmentMode,
    CacheReadState,
    GovernedMarketCacheStore,
    MarketCacheKey,
    MarketSemanticCategory,
    ProviderObservation,
)


def _key(period: str) -> MarketCacheKey:
    return MarketCacheKey(
        "BCB_SGS", "r3.bcb_sgs.v1", "SGS_432", "sgs_json_chunk", period,
        AdjustmentMode.NA, MarketSemanticCategory.MACRO_INDICATOR,
    )


def test_physical_ceiling_includes_live_rollback_journal(tmp_path: Path) -> None:
    ceiling = 128 * 1024
    store = GovernedMarketCacheStore(tmp_path / "live-journal.sqlite", max_store_bytes=ceiling)
    peaks: list[dict] = []
    original = store._run_write_tx

    def observe_transaction(fn):
        def observed():
            result = fn()
            peaks.append(store.measure_storage_bytes())
            return result
        return original(observed)

    store._run_write_tx = observe_transaction
    try:
        first = store.read_or_fetch(
            _key("first"),
            lambda *_: ProviderObservation("14.75", "PCT", "2026-12-01", payload={"blob": "A" * 60_000}),
        )
        second = store.read_or_fetch(
            _key("second"),
            lambda *_: ProviderObservation("14.75", "PCT", "2026-12-02", payload={"blob": "B" * 60_000}),
        )
        assert first.state is CacheReadState.FRESH
        assert second.state is CacheReadState.FRESH
        assert peaks
        assert max(p["total_bytes"] for p in peaks) <= ceiling, max(
            peaks, key=lambda p: p["total_bytes"]
        )
    finally:
        store.close()


def test_pilot_composition_and_explicit_rollback_are_disposable(tmp_path: Path) -> None:
    path = tmp_path / "market" / "market-cache.sqlite"
    path.parent.mkdir()
    enabled = compose_market_data_service(
        provider=MagicMock(),
        brapi_provider=MagicMock(),
        env={
            "MARKET_CACHE_SQLITE_ENABLED": "true",
            "MARKET_CACHE_SQLITE_PATH": str(path),
            "MARKET_CACHE_MAX_STORE_BYTES": str(64 * 1024 * 1024),
            "MARKET_CACHE_MAX_ENTRIES": "512",
        },
        forbidden_roots=(tmp_path / "financial", tmp_path / "ai-audit"),
    )
    try:
        store = enabled.cache_store
        assert store is not None
        assert store.measure_storage_bytes()["max_store_bytes"] == 64 * 1024 * 1024
        assert store._max_entries == 512
        assert store._effective_persistence(store._policies["BCB_SGS"], "SGS_432")[0]
        assert not store._effective_persistence(store._policies["BCB_SGS"], "SGS_433")[0]
        assert not store._effective_persistence(store._policies["CVM_OPEN_DATA"], "CVM_DFP")[0]
        assert not store._effective_persistence(store._policies["BRAPI"], "PETR4")[0]
        assert not store._effective_persistence(store._policies["YFINANCE"], "PETR4")[0]
    finally:
        enabled.cache_store.close()

    disabled = compose_market_data_service(
        provider=MagicMock(), brapi_provider=MagicMock(),
        env={"MARKET_CACHE_SQLITE_ENABLED": "false"},
    )
    assert disabled.cache_store is None
