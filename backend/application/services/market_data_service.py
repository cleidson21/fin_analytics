"""Single bounded cache and request coordinator for the existing market provider."""
import asyncio
import logging
import os
from contextlib import contextmanager
from dataclasses import replace
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock, RLock
from typing import Any, Callable, Iterable, Iterator, Mapping, TypeVar

import httpx

from backend.integrations.market_data.models import MarketQuote
from backend.integrations.market_data.provider_protocol import MarketDataProvider
from backend.integrations.yfinance.yfinance_provider import YFinanceProvider
from backend.integrations.brapi.provider import ALLOWED_RANGES, ADMITTED_SYMBOLS, BrapiHistory, BrapiProvider
from backend.infrastructure.external.bcb_sgs_client import BCBSGSClient
from backend.infrastructure.external.cvm_public_adapter import (
    SOURCES, read_cvm_demo, read_cvm_fca_instrument_evidence, read_cvm_official_events,
)
from backend.domains.market.fundamentals import compare_annual_company_facts
from backend.application.services.market_cache_store import (
    AdjustmentMode,
    CachedMarketResult,
    CacheReadState,
    DEFAULT_SOURCE_RETENTION_POLICIES,
    GovernedMarketCacheStore,
    MarketCacheKey,
    MarketSemanticCategory,
    ProviderFetchError,
    ProviderFetchErrorKind,
    ProviderObservation,
    RetentionRightsState,
    VERIFIED_BCB_PERSISTENT_DATASETS,
    VERIFIED_CVM_PERSISTENT_DATASETS,
)

logger = logging.getLogger(__name__)
Value = TypeVar("Value")
AssetKey = tuple[str, str]


class MarketDataService:
    MAX_CACHE_ENTRIES = 128

    def __init__(
        self,
        provider: MarketDataProvider,
        ttl_minutes: int = 15,
        *,
        wait_seconds: float = 5.0,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        brapi_provider: BrapiProvider | None = None,
        cache_store: GovernedMarketCacheStore | None = None,
        bcb_fetcher: Callable[[MarketCacheKey, Mapping[str, str | None]], ProviderObservation] | None = None,
        bcb_http_client_factory: Callable[[], httpx.Client] | None = None,
    ):
        self.provider = provider
        self.brapi_provider = brapi_provider or BrapiProvider()
        self.cache_store = cache_store
        self._bcb_fetcher = bcb_fetcher
        self._bcb_http_client_factory = bcb_http_client_factory
        self.ttl = timedelta(minutes=ttl_minutes)
        self.wait_seconds = wait_seconds
        self._clock = clock
        self._cache = {}
        self._pending = {}
        self._brapi_acquisitions: list[datetime] = []
        self._brapi_probe_attempts: list[datetime] = []
        self._brapi_io_lock = Lock()  # Free account permits one in-flight request.
        self._lock = RLock()
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="market")

    def _submit(
        self,
        key: tuple[str, ...],
        load: Callable[[], Value],
        unavailable: Value,
        ttl: timedelta,
        retry: timedelta,
    ) -> Future[Value]:
        with self._lock:
            cached = self._cache.get(key)
            if cached and self._clock() < cached["expires_at"]:
                future = Future()
                future.set_result(cached["value"])
                return future

            self._cache.pop(key, None)
            if key in self._pending:
                return self._pending[key]

            # Bound queued work as well as active network calls.
            if len(self._pending) >= 32:
                future = Future()
                future.set_result(unavailable)
                return future

            def refresh():
                try:
                    return load()
                except Exception as error:
                    logger.warning("Market data request failed: %s", type(error).__name__)
                    return unavailable

            def remember(future):
                value = future.result()
                now = self._clock()
                with self._lock:
                    self._cache[key] = {
                        "value": value,
                        "fetched_at": now,
                        "expires_at": now + (ttl if value else retry),
                    }
                    if len(self._cache) > self.MAX_CACHE_ENTRIES:
                        oldest = min(self._cache, key=lambda candidate: self._cache[candidate]["expires_at"])
                        self._cache.pop(oldest, None)
                    del self._pending[key]

            future = self._executor.submit(refresh)
            self._pending[key] = future
            future.add_done_callback(remember)
            return future

    def _quote(self, ticker: str, asset_class: str) -> Future[MarketQuote | None]:
        return self._submit(
            ("quote", ticker, asset_class),
            lambda: self.provider.get_quote(ticker, asset_class),
            None, self.ttl, timedelta(minutes=2),
        )

    def _history(self, ticker: str, asset_class: str, period: str):
        return self._submit(
            ("history", ticker, asset_class, period),
            lambda: self.provider.get_history(ticker, asset_class, period),
            [], timedelta(minutes=60), timedelta(minutes=5),
        )

    def _indicators(self, ticker: str, asset_class: str):
        return self._submit(
            ("indicators", ticker, asset_class),
            lambda: self.provider.get_indicators(ticker, asset_class),
            {}, timedelta(hours=24), timedelta(minutes=5),
        )

    def _result(self, future: Future[Value], unavailable: Value) -> Value:
        try:
            return future.result(timeout=self.wait_seconds)
        except TimeoutError:
            return unavailable

    def get_quote(self, ticker: str, asset_class: str) -> MarketQuote | None:
        if not ticker or not asset_class:
            return None
        return self._result(self._quote(ticker, asset_class), None)

    def get_history(self, ticker: str, asset_class: str, period: str = "1mo"):
        return self._result(self._history(ticker, asset_class, period), [])

    def get_brapi_adjusted_history(self, market: str, symbol: str, period: str = "3mo", *,
                                   force: bool = False) -> BrapiHistory:
        if market != "B3" or symbol not in ADMITTED_SYMBOLS or period not in ALLOWED_RANGES:
            return BrapiHistory("NOT_ADMITTED", reason="B3_SYMBOL_NOT_ADMITTED", requested_range=period)
        unavailable = BrapiHistory("PROVIDER_UNAVAILABLE", reason="WAIT_TIMEOUT", requested_range=period)
        key = ("brapi", "adjusted_close", market, symbol, period)
        with self._lock:
            now = self._clock()
            self._brapi_acquisitions = [at for at in self._brapi_acquisitions if now - at < timedelta(days=30)]
            if force and key not in self._pending:
                self._cache.pop(key, None)
            cached = self._cache.get(key)
            if not (cached and now < cached["expires_at"]) and key not in self._pending:
                # Two public requests per acquisition (quote currency + history).
                # Conservative process ceiling; not a persistent billing counter.
                recent = sum(now - at < timedelta(days=1) for at in self._brapi_acquisitions)
                if recent >= 12 or len(self._brapi_acquisitions) >= 100:
                    return BrapiHistory("QUOTA_LIMITED", reason="LOCAL_PROCESS_CEILING", requested_range=period)
                self._brapi_acquisitions.append(now)
        future = self._submit(
            key,
            lambda: self._bounded_brapi_history(market, symbol, period),
            unavailable, timedelta(minutes=60), timedelta(minutes=5),
        )
        # A brapi acquisition performs two serial requests under one lock.
        try:
            return future.result(timeout=max(self.wait_seconds, 12.0))
        except TimeoutError:
            return unavailable

    def _bounded_brapi_history(self, market: str, symbol: str, period: str) -> BrapiHistory:
        with self._brapi_io_lock:
            return self.brapi_provider.get_adjusted_history(market, symbol, period)

    def probe_brapi_credential(self) -> str:
        """Manual demo probe; bounded in this process, never an official quota balance."""
        now = self._clock()
        with self._lock:
            self._brapi_probe_attempts = [at for at in self._brapi_probe_attempts
                                          if now - at < timedelta(days=30)]
            if (sum(now - at < timedelta(days=1) for at in self._brapi_probe_attempts) >= 3
                    or len(self._brapi_probe_attempts) >= 10):
                return "LOCAL_PROBE_LIMITED"
            self._brapi_probe_attempts.append(now)
        with self._brapi_io_lock:
            return self.brapi_provider.probe_credential()

    @contextmanager
    def open_bcb_sgs_client(
        self,
        *,
        utc_clock: Callable[[], datetime] | None = None,
    ) -> Iterator[BCBSGSClient]:
        """Open the canonical R3 BCB/SGS HTTP client wired to the governed cache store (SGS_432 pilot only)."""
        factory_http_client = (
            self._bcb_http_client_factory()
            if self._bcb_http_client_factory is not None
            else None
        )
        kwargs: dict[str, Any] = {
            "http_client": factory_http_client,
            "governed_cache_store": self.cache_store,
        }
        if utc_clock is not None:
            kwargs["utc_clock"] = utc_clock
        client = BCBSGSClient(**kwargs)
        try:
            yield client
        finally:
            client.close()
            if factory_http_client is not None:
                factory_http_client.close()

    def get_cvm_public_facts(
        self,
        dataset: str,
        *,
        force: bool = False,
        fetcher: Callable[[MarketCacheKey, Mapping[str, str | None]], ProviderObservation] | None = None,
    ) -> dict:
        """Explicit public dataset, routed through governed cache store when attached for verified ODbL sets."""
        if dataset not in SOURCES:
            return {"state": "NOT_ADMITTED"}

        if self.cache_store is not None and dataset.strip().upper() in VERIFIED_CVM_PERSISTENT_DATASETS:
            cache_key = MarketCacheKey(
                source="CVM_OPEN_DATA",
                contract_version="v1",
                instrument=dataset.strip().upper(),
                field="public_facts",
                period="annual",
                adjustment=AdjustmentMode.NA,
                category=MarketSemanticCategory.CORPORATE_EVENT,
            )

            def _default_cvm_fetch(_k: MarketCacheKey, _h: Mapping[str, str | None]) -> ProviderObservation:
                raw = read_cvm_demo(dataset)
                if not raw:
                    raise ProviderFetchError(ProviderFetchErrorKind.UNAVAILABLE)
                return ProviderObservation(
                    value_decimal="0",
                    currency=None,
                    reference_at=str(raw.get("reference_date") or self._clock().date().isoformat()),
                    payload=raw,
                )

            cached = self.cache_store.read_or_fetch(
                cache_key,
                fetcher or _default_cvm_fetch,
                allow_stale=False,
                force_refresh=force,
            )
            if cached.state is CacheReadState.FRESH:
                return {
                    "state": "AVAILABLE",
                    "from_cache": cached.from_cache,
                    "persisted": cached.persisted,
                    **dict(cached.payload),
                }
            return {"state": "UNAVAILABLE", "reason": cached.reason}

        key = ("cvm", dataset)
        if force:
            with self._lock:
                if key not in self._pending:
                    self._cache.pop(key, None)
        future = self._submit(key, lambda: read_cvm_demo(dataset), None,
                              timedelta(hours=6), timedelta(minutes=5))
        try:
            result = future.result(timeout=45)
        except TimeoutError:
            result = None
        return {"state": "AVAILABLE", **result} if result else {"state": "UNAVAILABLE"}

    def get_bcb_series_observation(
        self,
        series_code: str = "SGS_432",
        *,
        period: str = "30d",
        allow_stale: bool = False,
        force_refresh: bool = False,
        fetcher: Callable[[MarketCacheKey, Mapping[str, str | None]], ProviderObservation] | None = None,
    ) -> CachedMarketResult:
        """Acquire a BCB/SGS macro indicator through the governed cache store when composed.

        - First eligible verified persistent dataset: `SGS_432` (Meta Selic JSON, ODbL verified).
        - Unverified BCB series automatically stay memory-only inside GovernedMarketCacheStore.
        - When `cache_store` is None (default until OPS provisioning), uses bounded process memory.
        """
        norm_series = series_code.strip().upper()
        cache_key = MarketCacheKey(
            source="BCB_SGS",
            contract_version="v1",
            instrument=norm_series,
            field="rate",
            period=period,
            adjustment=AdjustmentMode.NA,
            category=MarketSemanticCategory.MACRO_INDICATOR,
        )
        active_fetcher = fetcher or self._bcb_fetcher
        if active_fetcher is None:
            return CachedMarketResult(
                state=CacheReadState.UNAVAILABLE,
                source="BCB_SGS",
                category=MarketSemanticCategory.MACRO_INDICATOR,
                adjustment=AdjustmentMode.NA,
                contract_version="v1",
                reason="BCB_FETCHER_NOT_CONFIGURED",
                retention_rights=DEFAULT_SOURCE_RETENTION_POLICIES["BCB_SGS"].rights_state,
            )

        if self.cache_store is not None:
            return self.cache_store.read_or_fetch(
                cache_key,
                active_fetcher,
                allow_stale=allow_stale,
                force_refresh=force_refresh,
            )

        # Fallback when operational persistent cache is intentionally disabled (PROCESS_MEMORY_BOUNDED)
        mem_key = ("bcb", norm_series, period)
        if force_refresh:
            with self._lock:
                if mem_key not in self._pending:
                    self._cache.pop(mem_key, None)
        with self._lock:
            now = self._clock()
            existing = self._cache.get(mem_key)
            if existing and now < existing["expires_at"] and existing.get("value") is not None:
                obs: ProviderObservation = existing["value"]
                return CachedMarketResult(
                    state=CacheReadState.FRESH,
                    source="BCB_SGS",
                    category=MarketSemanticCategory.MACRO_INDICATOR,
                    adjustment=AdjustmentMode.NA,
                    contract_version="v1",
                    value_decimal=obs.validate_decimal(),
                    currency=obs.currency,
                    reference_at=obs.reference_at,
                    fetched_at=int(existing["fetched_at"].timestamp()),
                    expires_at=int(existing["expires_at"].timestamp()),
                    persisted=False,
                    from_cache=True,
                    payload=obs.payload,
                    retention_rights=DEFAULT_SOURCE_RETENTION_POLICIES["BCB_SGS"].rights_state,
                )

        def _load() -> ProviderObservation | None:
            obs_loaded = active_fetcher(cache_key, {"etag": None, "last_modified": None, "since_reference": None})
            obs_loaded.validate_decimal()
            return obs_loaded

        future = self._submit(mem_key, _load, None, timedelta(hours=6), timedelta(minutes=5))
        obs_result = self._result(future, None)
        if obs_result is None:
            return CachedMarketResult(
                state=CacheReadState.UNAVAILABLE,
                source="BCB_SGS",
                category=MarketSemanticCategory.MACRO_INDICATOR,
                adjustment=AdjustmentMode.NA,
                contract_version="v1",
                reason="PROVIDER_UNAVAILABLE",
                retention_rights=DEFAULT_SOURCE_RETENTION_POLICIES["BCB_SGS"].rights_state,
            )
        now_ts = int(self._clock().timestamp())
        return CachedMarketResult(
            state=CacheReadState.FRESH,
            source="BCB_SGS",
            category=MarketSemanticCategory.MACRO_INDICATOR,
            adjustment=AdjustmentMode.NA,
            contract_version="v1",
            value_decimal=obs_result.validate_decimal(),
            currency=obs_result.currency,
            reference_at=obs_result.reference_at,
            fetched_at=now_ts,
            expires_at=now_ts + 6 * 3600,
            persisted=False,
            from_cache=False,
            payload=obs_result.payload,
            retention_rights=DEFAULT_SOURCE_RETENTION_POLICIES["BCB_SGS"].rights_state,
        )

    def get_cvm_official_events(self) -> dict:
        future = self._submit(("cvm", "ipe", "2026", "petrobras"),
                              read_cvm_official_events, None,
                              timedelta(hours=6), timedelta(minutes=5))
        try:
            result = future.result(timeout=45)
        except TimeoutError:
            result = None
        return {"state": "AVAILABLE", **result} if result else {"state": "UNAVAILABLE"}

    def get_cvm_fca_instrument_evidence(self, year: int = 2026) -> dict:
        if year not in (2024, 2025, 2026):
            raise ValueError("CVM_FCA_YEAR_NOT_ADMITTED")
        future = self._submit(("cvm", "fca", str(year), "petrobras"),
                              lambda: read_cvm_fca_instrument_evidence(year=year), None,
                              timedelta(hours=6), timedelta(minutes=5))
        try:
            result = future.result(timeout=45)
        except TimeoutError:
            result = None
        return {"state": "AVAILABLE", **result} if result else {"state": "UNAVAILABLE"}

    def get_cvm_annual_comparison(self) -> dict:
        previous = self.get_cvm_public_facts("PETROBRAS_DFP_2024")
        current = self.get_cvm_public_facts("PETROBRAS_DFP_2025")
        if previous["state"] != "AVAILABLE" or current["state"] != "AVAILABLE":
            return {"state": "UNAVAILABLE", "reason": "CVM_DATASET_UNAVAILABLE", "metrics": {}}
        return compare_annual_company_facts(previous, current)

    def get_indicators(self, ticker: str, asset_class: str):
        return self._result(self._indicators(ticker, asset_class), {})

    async def _within_budget(self, requests: dict):
        if not requests:
            return {}
        awaiting = {key: asyncio.wrap_future(future) for key, future in requests.items()}
        done, _ = await asyncio.wait(awaiting.values(), timeout=self.wait_seconds)
        # A slow provider cannot block the response or cancel another caller's work.
        return {key: future.result() for key, future in awaiting.items() if future in done}

    async def get_quotes(self, assets: Iterable[AssetKey]) -> dict[AssetKey, MarketQuote]:
        requests = {key: self._quote(*key) for key in dict.fromkeys(assets) if all(key)}
        results = await self._within_budget(requests)
        return {key: value for key, value in results.items() if value is not None}

    async def get_asset_market(self, ticker: str, asset_class: str, *, needs_quote: bool, needs_indicators: bool):
        requests = {"history": self._history(ticker, asset_class, "1y")}
        if needs_quote:
            requests["quote"] = self._quote(ticker, asset_class)
        if needs_indicators:
            requests["indicators"] = self._indicators(ticker, asset_class)
        return await self._within_budget(requests)

    def fetch_governed_public_observation(
        self,
        key: MarketCacheKey,
        fetcher: Callable[[MarketCacheKey, Mapping[str, str | None]], ProviderObservation],
        *,
        allow_stale: bool = False,
        force_refresh: bool = False,
    ) -> CachedMarketResult:
        """Execute a governed public-market read/fetch through the attached cache store."""
        if self.cache_store is None:
            return CachedMarketResult(
                state=CacheReadState.UNAVAILABLE,
                source=key.source.strip().upper(),
                category=key.category,
                adjustment=key.adjustment,
                contract_version=key.contract_version,
                reason="GOVERNED_PERSISTENT_CACHE_NOT_PROVISIONED",
            )
        return self.cache_store.read_or_fetch(
            key,
            fetcher,
            allow_stale=allow_stale,
            force_refresh=force_refresh,
        )

    def get_integration_health(self, *, bcb_series: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Return honest read-only health diagnostics for public market integrations (zero network I/O)."""
        now = self._clock()
        with self._lock:
            cache_snapshot = list(self._cache.items())
            brapi_recent_24h = sum(now - at < timedelta(days=1) for at in self._brapi_acquisitions)
            brapi_recent_30d = sum(now - at < timedelta(days=30) for at in self._brapi_acquisitions)

        def _latest_mem_fetched(prefix_fn: Callable[[tuple[str, ...]], bool]) -> tuple[datetime | None, int, int]:
            latest: datetime | None = None
            fresh = 0
            total = 0
            for k, entry in cache_snapshot:
                if not prefix_fn(k):
                    continue
                total += 1
                fetched = entry.get("fetched_at")
                if isinstance(fetched, datetime) and (latest is None or fetched > latest):
                    latest = fetched
                expires = entry.get("expires_at")
                if isinstance(expires, datetime) and now < expires and entry.get("value"):
                    fresh += 1
            return latest, fresh, total

        def _store_diag(source_id: str) -> dict[str, Any] | None:
            if self.cache_store is None:
                return None
            return self.cache_store.get_source_diagnostics(source_id)

        def _fmt_epoch(epoch: int | None) -> str | None:
            if epoch is None:
                return None
            return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()

        sources: list[dict[str, Any]] = []

        # 1. BCB_SGS (Banco Central — REST/JSON oficial)
        bcb_policy = DEFAULT_SOURCE_RETENTION_POLICIES["BCB_SGS"]
        bcb_diag = _store_diag("BCB_SGS")
        bcb_list = bcb_series or []
        bcb_total = len(bcb_list)
        bcb_available = sum(1 for s in bcb_list if s.get("value_status") == "LAST_KNOWN")
        bcb_fresh_count = sum(1 for s in bcb_list if s.get("freshness") == "CURRENT")
        bcb_stale_count = sum(
            1 for s in bcb_list if s.get("value_status") == "LAST_KNOWN" and s.get("freshness") != "CURRENT"
        )
        bcb_success_dates = [s["last_success_at"] for s in bcb_list if s.get("last_success_at")]
        bcb_last_updated = max(bcb_success_dates) if bcb_success_dates else (
            _fmt_epoch(bcb_diag["last_success_at"]) if bcb_diag else None
        )
        bcb_impediments: list[str] = []
        if bcb_total == 0:
            if bcb_diag and bcb_diag["persisted_entries"] > 0:
                bcb_freshness = "FRESH"
                bcb_availability = "AVAILABLE"
                bcb_coverage = (
                    f"{bcb_diag['persisted_entries']} série(s) verificada(s) em cache SQLite governado"
                )
            else:
                bcb_freshness = "UNAVAILABLE"
                bcb_availability = "UNAVAILABLE"
                bcb_coverage = "Nenhuma série BCB consultada"
                bcb_impediments.append("Registro de séries BCB não carregado nesta consulta.")
        elif bcb_available == 0:
            bcb_freshness = "UNAVAILABLE"
            bcb_availability = "UNAVAILABLE"
            bcb_coverage = f"0/{bcb_total} séries com observação registrada"
            bcb_impediments.append("Nenhuma série BCB adquirida ainda; execute atualização manual em Mercado.")
        elif bcb_fresh_count == bcb_total:
            bcb_freshness = "FRESH"
            bcb_availability = "AVAILABLE"
            bcb_coverage = f"{bcb_available}/{bcb_total} séries oficiais atualizadas"
        elif bcb_available > 0:
            bcb_freshness = "STALE"
            bcb_availability = "PARTIAL"
            bcb_coverage = f"{bcb_available}/{bcb_total} séries registradas ({bcb_fresh_count} atuais, {bcb_stale_count} defasadas)"
            bcb_impediments.append("Parte das séries macroeconômicas está defasada ou pendente de atualização.")
        else:
            bcb_freshness = "UNAVAILABLE"
            bcb_availability = "UNAVAILABLE"
            bcb_coverage = f"{bcb_available}/{bcb_total} séries disponíveis"

        if bcb_diag and bcb_diag["circuit"]["state"] == "OPEN":
            bcb_freshness = "STALE" if bcb_available > 0 else "UNAVAILABLE"
            bcb_impediments.append(f"Circuit breaker ativo ({bcb_diag['circuit']['reason'] or 'contenção'}).")

        sources.append({
            "source_id": "BCB_SGS",
            "label": "Banco Central (SGS)",
            "semantic_categories": [MarketSemanticCategory.MACRO_INDICATOR.value],
            "last_updated_at": bcb_last_updated,
            "freshness_state": bcb_freshness,
            "availability_state": bcb_availability,
            "coverage_summary": bcb_coverage,
            "quota": {
                "locally_observed_used": bcb_diag["quota"]["locally_observed_used"] if bcb_diag else 0,
                "locally_observed_limit": bcb_policy.local_quota_limit,
                "locally_observed_window_seconds": bcb_policy.local_quota_window_seconds,
                "provider_reported_remaining": bcb_diag["quota"]["provider_reported_remaining"] if bcb_diag else None,
                "provider_reported_limit": bcb_diag["quota"]["provider_reported_limit"] if bcb_diag else None,
                "provider_reported_reset_at": bcb_diag["quota"]["provider_reported_reset_at"] if bcb_diag else None,
                "provider_reported_note": "API pública REST/JSON do Banco Central sem cabeçalho de franquia; limite exibido é teto local preventivo.",
            },
            "retention": {
                "rights_state": bcb_diag["retention_rights"] if bcb_diag else bcb_policy.rights_state.value,
                "persistence_allowed": bcb_diag["persistence_allowed"] if bcb_diag else bcb_policy.persist_allowed,
                "verified_datasets": sorted(bcb_policy.verified_datasets),
                "persisted_entries": bcb_diag["persisted_entries"] if bcb_diag else bcb_available,
                "notes": bcb_policy.notes,
            },
            "circuit_state": bcb_diag["circuit"]["state"] if bcb_diag else "CLOSED",
            "impediments": bcb_impediments,
            "allowed_manual_action": {
                "action": "REFRESH_BCB_SERIES",
                "label": "Atualizar séries BCB",
                "target_route": "/wealth/market",
                "enabled": True,
            },
        })

        # 2. CVM_OPEN_DATA (CVM Dados Abertos)
        cvm_policy = DEFAULT_SOURCE_RETENTION_POLICIES["CVM_OPEN_DATA"]
        cvm_diag = _store_diag("CVM_OPEN_DATA")
        cvm_mem_latest, cvm_mem_fresh, cvm_mem_total = _latest_mem_fetched(lambda k: bool(k) and k[0] == "cvm")
        cvm_persisted = cvm_diag["persisted_entries"] if cvm_diag else 0
        cvm_last_updated = (
            cvm_mem_latest.isoformat()
            if cvm_mem_latest
            else (_fmt_epoch(cvm_diag["last_success_at"]) if cvm_diag else None)
        )
        cvm_impediments: list[str] = []
        if cvm_diag and cvm_diag["circuit"]["state"] == "OPEN":
            cvm_freshness = "STALE" if (cvm_mem_total > 0 or cvm_persisted > 0) else "UNAVAILABLE"
            cvm_availability = "DEGRADED"
            cvm_impediments.append(f"Circuit breaker ativo ({cvm_diag['circuit']['reason'] or 'contenção'}).")
        elif cvm_mem_fresh > 0 or cvm_persisted > 0:
            cvm_freshness = "FRESH"
            cvm_availability = "AVAILABLE"
        elif cvm_mem_total > 0:
            cvm_freshness = "STALE"
            cvm_availability = "PARTIAL"
            cvm_impediments.append("Conjuntos CVM em cache expiraram; nova leitura sob demanda necessária.")
        else:
            cvm_freshness = "NOT_PROBED"
            cvm_availability = "ON_DEMAND"

        cvm_coverage = (
            f"{cvm_mem_fresh} conjuntos frescos em memória / {cvm_persisted} persistidos (DFP/IPE/FCA)"
            if (cvm_mem_total > 0 or cvm_persisted > 0)
            else "Leitura pública sob demanda (DFP, IPE e FCA)"
        )
        sources.append({
            "source_id": "CVM_OPEN_DATA",
            "label": "CVM Dados Abertos",
            "semantic_categories": [
                MarketSemanticCategory.CORPORATE_EVENT.value,
                MarketSemanticCategory.ANNOUNCED_DIVIDEND.value,
            ],
            "last_updated_at": cvm_last_updated,
            "freshness_state": cvm_freshness,
            "availability_state": cvm_availability,
            "coverage_summary": cvm_coverage,
            "quota": {
                "locally_observed_used": cvm_diag["quota"]["locally_observed_used"] if cvm_diag else cvm_mem_total,
                "locally_observed_limit": cvm_policy.local_quota_limit,
                "locally_observed_window_seconds": cvm_policy.local_quota_window_seconds,
                "provider_reported_remaining": cvm_diag["quota"]["provider_reported_remaining"] if cvm_diag else None,
                "provider_reported_limit": cvm_diag["quota"]["provider_reported_limit"] if cvm_diag else None,
                "provider_reported_reset_at": cvm_diag["quota"]["provider_reported_reset_at"] if cvm_diag else None,
                "provider_reported_note": "Portal de Dados Abertos da CVM sem cabeçalho de franquia; contador reflete apenas aquisições locais.",
            },
            "retention": {
                "rights_state": cvm_diag["retention_rights"] if cvm_diag else cvm_policy.rights_state.value,
                "persistence_allowed": cvm_diag["persistence_allowed"] if cvm_diag else cvm_policy.persist_allowed,
                "verified_datasets": sorted(cvm_policy.verified_datasets),
                "persisted_entries": cvm_persisted,
                "notes": cvm_policy.notes,
            },
            "circuit_state": cvm_diag["circuit"]["state"] if cvm_diag else "CLOSED",
            "impediments": cvm_impediments,
            "allowed_manual_action": {
                "action": "OPEN_MARKET_CVM",
                "label": "Consultar eventos CVM",
                "target_route": "/wealth/market",
                "enabled": True,
            },
        })

        # 3. BRAPI (Mercado B3 — cotações ajustadas admitidas)
        brapi_policy = DEFAULT_SOURCE_RETENTION_POLICIES["BRAPI"]
        brapi_diag = _store_diag("BRAPI")
        brapi_cred_state = getattr(self.brapi_provider, "credential_state", "UNKNOWN")
        brapi_mem_latest, brapi_mem_fresh, brapi_mem_total = _latest_mem_fetched(lambda k: bool(k) and k[0] == "brapi")
        brapi_last_updated = (
            brapi_mem_latest.isoformat()
            if brapi_mem_latest
            else (_fmt_epoch(brapi_diag["last_success_at"]) if brapi_diag else None)
        )
        brapi_impediments: list[str] = []
        if brapi_cred_state not in ("CONFIGURED", "PRESENT", "AVAILABLE"):
            brapi_impediments.append("Credencial brapi ausente; apenas símbolos públicos de demonstração estão admitidos.")
        if brapi_recent_24h >= 12 or brapi_recent_30d >= 100:
            brapi_impediments.append("Teto local preventivo de chamadas atingido neste processo.")
        if brapi_diag and brapi_diag["circuit"]["state"] == "OPEN":
            brapi_impediments.append(f"Circuit breaker ativo ({brapi_diag['circuit']['reason'] or 'contenção'}).")
        brapi_impediments.append("Retenção persistente desativada até confirmação formal dos termos da brapi.dev.")

        if brapi_diag and brapi_diag["circuit"]["state"] == "OPEN":
            is_auth = brapi_diag["circuit"]["reason"] in ("UNAUTHORIZED", "FORBIDDEN")
            brapi_freshness = "BLOCKED" if is_auth else ("STALE" if brapi_mem_total > 0 else "UNAVAILABLE")
            brapi_availability = "BLOCKED" if is_auth else "DEGRADED"
        elif brapi_recent_24h >= 12 or brapi_recent_30d >= 100:
            brapi_freshness = "STALE" if brapi_mem_total > 0 else "UNAVAILABLE"
            brapi_availability = "QUOTA_LIMITED"
        elif brapi_mem_fresh > 0:
            brapi_freshness = "FRESH"
            brapi_availability = "AVAILABLE"
        elif brapi_mem_total > 0:
            brapi_freshness = "STALE"
            brapi_availability = "PARTIAL"
        else:
            brapi_freshness = "NOT_PROBED"
            brapi_availability = "ON_DEMAND"

        brapi_used = (
            brapi_diag["quota"]["locally_observed_used"]
            if (brapi_diag and brapi_diag["quota"]["locally_observed_used"] > brapi_recent_24h)
            else brapi_recent_24h
        )
        sources.append({
            "source_id": "BRAPI",
            "label": "brapi.dev (B3)",
            "semantic_categories": [
                MarketSemanticCategory.ADJUSTED_QUOTE.value,
                MarketSemanticCategory.MARKET_OBSERVATION.value,
            ],
            "last_updated_at": brapi_last_updated,
            "freshness_state": brapi_freshness,
            "availability_state": brapi_availability,
            "coverage_summary": f"{len(ADMITTED_SYMBOLS)} símbolos B3 admitidos ({brapi_mem_fresh} em memória fresca; credencial: {brapi_cred_state})",
            "quota": {
                "locally_observed_used": brapi_used,
                "locally_observed_limit": brapi_policy.local_quota_limit,
                "locally_observed_window_seconds": brapi_policy.local_quota_window_seconds,
                "provider_reported_remaining": brapi_diag["quota"]["provider_reported_remaining"] if brapi_diag else None,
                "provider_reported_limit": brapi_diag["quota"]["provider_reported_limit"] if brapi_diag else None,
                "provider_reported_reset_at": brapi_diag["quota"]["provider_reported_reset_at"] if brapi_diag else None,
                "provider_reported_note": "Franquia real do fornecedor só é conhecida quando retornada em cabeçalhos oficiais; contador exibido é observado localmente.",
            },
            "retention": {
                "rights_state": brapi_policy.rights_state.value,
                "persistence_allowed": brapi_policy.persist_allowed,
                "verified_datasets": [],
                "persisted_entries": 0,
                "notes": brapi_policy.notes,
            },
            "circuit_state": brapi_diag["circuit"]["state"] if brapi_diag else "CLOSED",
            "impediments": brapi_impediments,
            "allowed_manual_action": {
                "action": "PROBE_BRAPI_CREDENTIAL",
                "label": "Testar credencial brapi",
                "target_route": "/settings",
                "enabled": True,
            },
        })

        # 4. YFINANCE (Auxiliar / legado — retenção proibida)
        yf_policy = DEFAULT_SOURCE_RETENTION_POLICIES["YFINANCE"]
        yf_diag = _store_diag("YFINANCE")
        yf_mem_latest, yf_mem_fresh, yf_mem_total = _latest_mem_fetched(
            lambda k: bool(k) and k[0] in ("quote", "history", "indicators")
        )
        yf_impediments = [
            "Fonte auxiliar de mercado; nunca utilizada como autoridade patrimonial nem como fallback automático entre categorias semânticas.",
            "Persistência em disco proibida por política de direitos de uso.",
        ]
        if yf_mem_fresh > 0:
            yf_freshness = "FRESH"
            yf_availability = "AUXILIARY_ONLY"
        elif yf_mem_total > 0:
            yf_freshness = "STALE"
            yf_availability = "AUXILIARY_ONLY"
        else:
            yf_freshness = "NOT_PROBED"
            yf_availability = "AUXILIARY_ONLY"

        sources.append({
            "source_id": "YFINANCE",
            "label": "Yahoo Finance (Auxiliar)",
            "semantic_categories": [
                MarketSemanticCategory.NOMINAL_QUOTE.value,
                MarketSemanticCategory.MARKET_OBSERVATION.value,
            ],
            "last_updated_at": yf_mem_latest.isoformat() if yf_mem_latest else None,
            "freshness_state": yf_freshness,
            "availability_state": yf_availability,
            "coverage_summary": f"{yf_mem_fresh} observações em memória temporária (sem persistência em disco)",
            "quota": {
                "locally_observed_used": yf_diag["quota"]["locally_observed_used"] if yf_diag else yf_mem_total,
                "locally_observed_limit": yf_policy.local_quota_limit,
                "locally_observed_window_seconds": yf_policy.local_quota_window_seconds,
                "provider_reported_remaining": None,
                "provider_reported_limit": None,
                "provider_reported_reset_at": None,
                "provider_reported_note": "Fonte não oficial sem contrato de quota; uso restrito a observação auxiliar em memória.",
            },
            "retention": {
                "rights_state": yf_policy.rights_state.value,
                "persistence_allowed": False,
                "verified_datasets": [],
                "persisted_entries": 0,
                "notes": yf_policy.notes,
            },
            "circuit_state": yf_diag["circuit"]["state"] if yf_diag else "CLOSED",
            "impediments": yf_impediments,
            "allowed_manual_action": None,
        })

        store_attached = self.cache_store is not None
        return {
            "as_of": now.isoformat(),
            "persistent_cache_mode": (
                "GOVERNED_SQLITE_ACTIVE" if store_attached else "PROCESS_MEMORY_BOUNDED"
            ),
            "semantic_policy_version": "data-hub-02.1.3.v1",
            "effective_composition": {
                "cache_store_attached": store_attached,
                "active_consumers": (
                    [
                        "POST /api/v1/market/indicators/BCB_SGS_SELIC_TARGET/refresh -> open_bcb_sgs_client -> GovernedMarketCacheStore (SGS_432)",
                        "GET /api/v1/market/fundamentals/cvm/{dataset} -> get_cvm_public_facts (MEMORY_ONLY_IN_PILOT)",
                    ]
                    if store_attached
                    else []
                ),
                "pending_consumers": [],
                "first_eligible_dataset": "BCB_SGS:SGS_432",
                "verified_persistent_datasets": {
                    "BCB_SGS": (
                        bcb_diag["verified_datasets"] if bcb_diag and bcb_diag["persistence_allowed"] else []
                    ),
                    "CVM_OPEN_DATA": (
                        cvm_diag["verified_datasets"] if cvm_diag and cvm_diag["persistence_allowed"] else []
                    ),
                    "BRAPI": [],
                    "YFINANCE": [],
                },
                "storage": self.cache_store.measure_storage_bytes() if store_attached else None,
                "store_stats": dict(self.cache_store.stats) if store_attached else None,
            },
            "summary": {
                "total_sources": len(sources),
                "fresh_count": sum(1 for s in sources if s["freshness_state"] == "FRESH"),
                "stale_count": sum(1 for s in sources if s["freshness_state"] == "STALE"),
                "unavailable_count": sum(1 for s in sources if s["freshness_state"] == "UNAVAILABLE"),
                "blocked_count": sum(1 for s in sources if s["freshness_state"] == "BLOCKED"),
                "on_demand_count": sum(1 for s in sources if s["freshness_state"] == "NOT_PROBED"),
            },
            "sources": sources,
        }


def validate_disjoint_market_cache_path(
    cache_path: Path,
    *,
    forbidden_roots: Iterable[Path] = (),
) -> Path:
    """Validate that a dedicated market-cache SQLite path is absolute, non-symlink, and disjoint."""
    raw = Path(cache_path)
    if not raw.is_absolute():
        raise ValueError("MARKET_CACHE_PATH_MUST_BE_ABSOLUTE")
    if raw.is_symlink() or (hasattr(raw, "is_junction") and raw.is_junction()):
        raise ValueError("MARKET_CACHE_SYMLINK_FORBIDDEN")
    for parent in raw.parents:
        if parent.exists() and (
            parent.is_symlink() or (hasattr(parent, "is_junction") and parent.is_junction())
        ):
            raise ValueError("MARKET_CACHE_SYMLINK_FORBIDDEN")

    resolved = raw.resolve(strict=False)
    for root in forbidden_roots:
        resolved_root = Path(root).resolve(strict=False)
        if resolved == resolved_root or resolved_root in resolved.parents or resolved in resolved_root.parents:
            raise ValueError("MARKET_CACHE_PATH_NOT_DISJOINT")
    return resolved


def compose_market_data_service(
    *,
    provider: MarketDataProvider | None = None,
    brapi_provider: BrapiProvider | None = None,
    bcb_fetcher: Callable[[MarketCacheKey, Mapping[str, str | None]], ProviderObservation] | None = None,
    bcb_http_client_factory: Callable[[], httpx.Client] | None = None,
    env: Mapping[str, str | None] | None = None,
    forbidden_roots: Iterable[Path] = (),
) -> MarketDataService:
    """Compose MarketDataService with governed SQLite cache disabled by default until OPS authorization."""
    cfg = os.environ if env is None else env
    enabled = str(cfg.get("MARKET_CACHE_SQLITE_ENABLED", "false")).strip().lower() == "true"
    cache_store: GovernedMarketCacheStore | None = None

    if enabled:
        raw_path = str(cfg.get("MARKET_CACHE_SQLITE_PATH", "")).strip()
        if not raw_path:
            raise ValueError("MARKET_CACHE_PATH_REQUIRED")
        default_forbidden = list(forbidden_roots)
        default_forbidden.append(Path(__file__).resolve().parents[3])
        # Inspect the already configured SQLAlchemy engine URL without opening
        # the financial database. The financial file may live outside the repo.
        from backend.database.engine import engine as financial_engine
        financial_db = financial_engine.url.database
        if financial_db and financial_db != ":memory:":
            default_forbidden.append(Path(financial_db))
        ai_audit_dir = str(cfg.get("AI_OPERATIONAL_AUDIT_DIR", "")).strip()
        if ai_audit_dir:
            default_forbidden.append(Path(ai_audit_dir))
        local_app_data = str(cfg.get("LOCALAPPDATA", "")).strip()
        if local_app_data:
            default_forbidden.append(Path(local_app_data) / "FinAnalytics" / "security" / "ai-audit")

        validated_path = validate_disjoint_market_cache_path(
            Path(raw_path), forbidden_roots=default_forbidden
        )
        max_bytes = int(
            cfg.get("MARKET_CACHE_MAX_STORE_BYTES", str(GovernedMarketCacheStore.DEFAULT_MAX_STORE_BYTES))
        )
        max_entries = int(cfg.get("MARKET_CACHE_MAX_ENTRIES", "512"))
        # First operational pilot is explicitly limited to the individually
        # licensed SGS 432 resource. Other public datasets retain their existing
        # process-memory behavior until a separate authorization.
        pilot_policies = dict(DEFAULT_SOURCE_RETENTION_POLICIES)
        pilot_policies["BCB_SGS"] = replace(
            pilot_policies["BCB_SGS"], verified_datasets=frozenset({"SGS_432"})
        )
        pilot_policies["CVM_OPEN_DATA"] = replace(
            pilot_policies["CVM_OPEN_DATA"], persist_allowed=False,
            verified_datasets=frozenset(),
        )
        cache_store = GovernedMarketCacheStore(
            validated_path,
            policies=pilot_policies,
            max_store_bytes=max_bytes,
            max_entries=max_entries,
        )
        cache_store.start_retention_maintenance()

    return MarketDataService(
        provider or YFinanceProvider(),
        brapi_provider=brapi_provider,
        cache_store=cache_store,
        bcb_fetcher=bcb_fetcher,
        bcb_http_client_factory=bcb_http_client_factory,
    )


market_data_service = compose_market_data_service()

