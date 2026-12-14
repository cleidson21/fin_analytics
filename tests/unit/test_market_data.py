import pytest
from unittest.mock import patch, MagicMock
from decimal import Decimal
from datetime import datetime, timedelta
import asyncio
from threading import Event

from backend.integrations.market_data.models import MarketQuote
from backend.integrations.yfinance.yfinance_provider import YFinanceProvider
from backend.application.services.market_data_service import MarketDataService

class TestYFinanceProvider:
    def test_normalize_ticker(self):
        provider = YFinanceProvider()
        
        # Brasil
        assert provider._normalize_ticker("PETR4", "STOCK") == "PETR4.SA"
        assert provider._normalize_ticker(" itub4.sa ", "STOCK") == "ITUB4.SA"
        assert provider._normalize_ticker("KNCR11", "FII") == "KNCR11.SA"
        
        # Crypto
        assert provider._normalize_ticker("BTC", "CRYPTO") == "BTC-USD"
        
        # ETF Global
        assert provider._normalize_ticker("IVV", "ETF_GLOBAL") == "IVV"
        
        # BDR
        assert provider._normalize_ticker("BABA34", "BDR") == "BABA34.SA"
        assert provider._normalize_ticker("BABA", "BDR") == "BABA"
        
        # Renda Fixa & Outros
        assert provider._normalize_ticker("RDB", "FIXED_INCOME") is None
        assert provider._normalize_ticker("FIDC", "OTHER") is None

    @patch("backend.integrations.yfinance.yfinance_provider.yf.Ticker")
    def test_get_quote_valid(self, mock_ticker):
        # Mock yf response
        import pandas as pd
        
        mock_hist = pd.DataFrame({"Close": [10.5]})
        # Add timezone to match yfinance output
        mock_hist.index = [pd.Timestamp(datetime.utcnow(), tz='UTC')]
        
        mock_instance = MagicMock()
        mock_instance.history.return_value = mock_hist
        mock_ticker.return_value = mock_instance
        
        provider = YFinanceProvider()
        quote = provider.get_quote("PETR4", "STOCK")
        
        assert quote is not None
        assert quote.provider == "YFINANCE"
        assert quote.source_ticker == "PETR4.SA"
        assert quote.price == Decimal("10.5")
        
    @patch("backend.integrations.yfinance.yfinance_provider.yf.Ticker")
    def test_get_quote_empty(self, mock_ticker):
        import pandas as pd
        mock_hist = pd.DataFrame()
        
        mock_instance = MagicMock()
        mock_instance.history.return_value = mock_hist
        mock_ticker.return_value = mock_instance
        
        provider = YFinanceProvider()
        quote = provider.get_quote("INVALID", "STOCK")
        assert quote is None

    @patch("backend.integrations.yfinance.yfinance_provider.yf.Ticker")
    def test_small_unit_price_is_not_quantized_to_zero(self, mock_ticker):
        import pandas as pd
        frame = pd.DataFrame({"Close": [0.00012345]})
        frame.index = [pd.Timestamp("2026-12-01", tz="UTC")]
        mock_ticker.return_value.history.return_value = frame
        quote = YFinanceProvider().get_quote("SYNTH3", "STOCK")
        assert quote is not None
        assert quote.price > 0
        assert quote.price < Decimal("0.01")

class TestMarketDataService:
    def test_cache_has_a_finite_bound(self):
        service = MarketDataService(MagicMock())
        service.MAX_CACHE_ENTRIES = 2
        for index in range(5):
            service._submit(("synthetic", str(index)), lambda index=index: index + 1,
                            None, timedelta(minutes=1), timedelta(seconds=1)).result()
        service._executor.shutdown(wait=True)
        assert len(service._cache) == 2

    def test_cache_hits_and_misses(self):
        mock_provider = MagicMock()
        mock_provider.get_quote.return_value = MarketQuote(
            provider="MOCK",
            source_ticker="PETR4.SA",
            price=Decimal("20.0"),
            price_date=None,
            timestamp=datetime.utcnow()
        )
        
        now = datetime(2026, 11, 26)
        service = MarketDataService(provider=mock_provider, ttl_minutes=15, clock=lambda: now)
        
        # 1. Primeira chamada vai pro provider
        quote1 = service.get_quote("PETR4", "STOCK")
        assert quote1 is not None
        assert mock_provider.get_quote.call_count == 1
        
        # 2. Segunda chamada usa cache
        quote2 = service.get_quote("PETR4", "STOCK")
        assert quote2 is not None
        assert mock_provider.get_quote.call_count == 1
        
        # 3. Força expiração do cache
        now += timedelta(minutes=16)
        
        # 4. Terceira chamada vai pro provider
        quote3 = service.get_quote("PETR4", "STOCK")
        assert quote3 is not None
        assert mock_provider.get_quote.call_count == 2


def test_foreign_market_value_uses_only_same_date_fx(monkeypatch):
    import pandas as pd

    dates = pd.to_datetime(["2026-11-23", "2026-11-24", "2026-11-25"], utc=True)
    usd = pd.DataFrame({
        "Close": [10.0, 12.0, 15.0], "Open": [10.0, 12.0, 15.0],
        "High": [11.0, 13.0, 16.0], "Low": [9.0, 11.0, 14.0], "Volume": [0, 10, 15],
    }, index=dates)
    fx = pd.DataFrame({"Close": [4.1, 5.5]}, index=dates[[0, 1]])
    ticker = MagicMock()
    ticker.side_effect = lambda symbol: MagicMock(**{"history.return_value": fx if symbol == "BRL=X" else usd})
    monkeypatch.setattr("backend.integrations.yfinance.yfinance_provider.yf.Ticker", ticker)

    provider = YFinanceProvider()
    assert provider.get_quote("IVV", "ETF_GLOBAL") is None
    history = provider.get_history("IVV", "ETF_GLOBAL", "1y")
    assert [point["close"] for point in history] == [41, 66, None]
    assert history[0]["volume"] == 0 and history[2]["open"] is None

    fx = pd.DataFrame({"Close": [5.6]}, index=dates[[2]])
    # Cached missing dates are respected until a new observation can be fetched.
    assert provider.get_quote("IVV", "ETF_GLOBAL") is None
    quote = YFinanceProvider().get_quote("IVV", "ETF_GLOBAL")
    assert quote is not None and quote.price == Decimal("84.00")
    assert quote.price_date.date().isoformat() == "2026-11-25"
    assert quote.fx_source_ticker == "BRL=X"


@pytest.mark.asyncio
async def test_quote_timeout_does_not_block_waiters_and_deduplicates_in_flight():
    release = Event()
    entered = Event()
    provider = MagicMock()
    quote = MarketQuote("MOCK", "TSTE3.SA", Decimal("10"), None, datetime(2026, 11, 26))

    def slow_quote(*args):
        entered.set()
        assert release.wait(timeout=3)
        return quote

    provider.get_quote.side_effect = slow_quote
    service = MarketDataService(provider, wait_seconds=0.10)
    key = ("TSTE3", "STOCK")
    try:
        results = await asyncio.wait_for(
            asyncio.gather(*(service.get_quotes([key, key]) for _ in range(4))),
            timeout=1,
        )
        assert entered.is_set()
        assert results == [{}, {}, {}, {}]
        assert provider.get_quote.call_count == 1
    finally:
        release.set()
    assert await service.get_quotes([key]) == {key: quote}
    assert provider.get_quote.call_count == 1


@pytest.mark.asyncio
async def test_failed_quote_is_negatively_cached_with_independent_governed_data():
    provider = MagicMock()
    provider.get_quote.side_effect = TimeoutError
    provider.get_history.return_value = [{"date": "2026-11-25", "close": 10.5}]
    now = datetime(2026, 11, 26)
    service = MarketDataService(provider, clock=lambda: now)
    asset = ("TSTE3", "STOCK")
    result = await service.get_asset_market(*asset, needs_quote=True, needs_indicators=False)
    assert result == {"quote": None, "history": [{"date": "2026-11-25", "close": 10.5}]}
    assert await service.get_quotes([asset]) == {}
    assert provider.get_quote.call_count == 1
    now += timedelta(minutes=3)
    assert await service.get_quotes([asset]) == {}
    assert provider.get_quote.call_count == 2
