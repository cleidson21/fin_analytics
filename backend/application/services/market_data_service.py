"""Single bounded cache and request coordinator for the existing market provider."""
import asyncio
import logging
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError
from datetime import datetime, timedelta, timezone
from threading import Lock, RLock
from typing import Callable, Iterable, TypeVar

from backend.integrations.market_data.models import MarketQuote
from backend.integrations.market_data.provider_protocol import MarketDataProvider
from backend.integrations.yfinance.yfinance_provider import YFinanceProvider
from backend.integrations.brapi.provider import ALLOWED_RANGES, ADMITTED_SYMBOLS, BrapiHistory, BrapiProvider
from backend.infrastructure.external.cvm_public_adapter import (
    SOURCES, read_cvm_demo, read_cvm_fca_instrument_evidence, read_cvm_official_events,
)
from backend.domains.market.fundamentals import compare_annual_company_facts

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
    ):
        self.provider = provider
        self.brapi_provider = brapi_provider or BrapiProvider()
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
                with self._lock:
                    self._cache[key] = {"value": value, "expires_at": self._clock() + (ttl if value else retry)}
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

    def get_cvm_public_facts(self, dataset: str, *, force: bool = False) -> dict:
        """Explicit public dataset, existing bounded cache and request coordinator."""
        if dataset not in SOURCES:
            return {"state": "NOT_ADMITTED"}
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


market_data_service = MarketDataService(YFinanceProvider())

