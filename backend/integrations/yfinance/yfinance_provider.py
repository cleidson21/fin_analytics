"""Yahoo Finance adapter for optional market observations."""
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from threading import Lock

import requests
import yfinance as yf

from backend.integrations.market_data.models import MarketQuote
from backend.integrations.market_data.provider_protocol import MarketDataProvider

logger = logging.getLogger(__name__)
NETWORK_TIMEOUT = 3


class _YahooSession(requests.Session):
    def request(self, method, url, **kwargs):
        # yfinance's fundamentals interface does not expose a timeout argument.
        kwargs["timeout"] = NETWORK_TIMEOUT
        return super().request(method, url, **kwargs)


def _positive_price(value, *, allow_zero: bool = False) -> Decimal | None:
    try:
        price = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return price if price.is_finite() and (price > 0 or (allow_zero and price == 0)) else None


class YFinanceProvider(MarketDataProvider):
    def __init__(self):
        self._fx_cache = {}
        self._fx_lock = Lock()

    def _fx_by_day(self, period: str) -> dict:
        with self._fx_lock:
            now = datetime.now(timezone.utc)
            cached = self._fx_cache.get(period)
            if cached and now < cached[0]:
                return cached[1]

            rates = {}
            try:
                history = yf.Ticker("BRL=X").history(period=period, timeout=NETWORK_TIMEOUT)
                if not history.empty:
                    rates = {
                        timestamp.date(): rate
                        for timestamp, value in history["Close"].items()
                        if (rate := _positive_price(value)) is not None
                    }
            except Exception as error:
                logger.warning("USD/BRL quote unavailable: %s", type(error).__name__)

            ttl = timedelta(hours=1) if rates else timedelta(minutes=5)
            self._fx_cache[period] = (datetime.now(timezone.utc) + ttl, rates)
            return rates

    @staticmethod
    def _is_usd(ticker: str, asset_class: str) -> bool:
        return asset_class in {"CRYPTO", "ETF_GLOBAL"} or (
            asset_class == "BDR" and not any(char.isdigit() for char in ticker)
        )

    def _normalize_ticker(self, ticker: str, asset_class: str) -> str | None:
        ticker = ticker.strip().upper()
        if not ticker:
            return None
        if asset_class == "CRYPTO":
            return f"{ticker}-USD"
        if asset_class in {"STOCK", "FII", "BDR", "ETF_GLOBAL"}:
            return ticker if self._is_usd(ticker, asset_class) or ticker.endswith(".SA") else f"{ticker}.SA"
        return None

    def get_quote(self, ticker: str, asset_class: str) -> MarketQuote | None:
        symbol = self._normalize_ticker(ticker, asset_class)
        if not symbol:
            return None

        try:
            history = yf.Ticker(symbol).history(period="5d", timeout=NETWORK_TIMEOUT)
            if history.empty:
                return None
            price_date = history.index[-1].to_pydatetime()
            price = _positive_price(history.iloc[-1]["Close"])
            rate = self._fx_by_day("5d").get(price_date.date()) if self._is_usd(ticker, asset_class) else Decimal(1)
            if price is None or rate is None:
                return None

            return MarketQuote(
                provider="YFINANCE",
                source_ticker=symbol,
                price=(price * rate).quantize(Decimal("0.01")),
                price_date=price_date,
                timestamp=datetime.now(timezone.utc),
                fx_source_ticker="BRL=X" if self._is_usd(ticker, asset_class) else None,
            )
        except Exception as error:
            logger.warning("Market quote unavailable: %s", type(error).__name__)
            return None

    def get_history(self, ticker: str, asset_class: str, period: str = "1mo") -> list[dict]:
        symbol = self._normalize_ticker(ticker, asset_class)
        if not symbol:
            return []

        try:
            history = yf.Ticker(symbol).history(period=period, timeout=NETWORK_TIMEOUT)
            if history.empty:
                return []
            rates = self._fx_by_day(period) if self._is_usd(ticker, asset_class) else None
            points = []
            for timestamp, row in history.iterrows():
                rate = rates.get(timestamp.date()) if rates is not None else Decimal(1)
                prices = {}
                for field in ("close", "open", "high", "low"):
                    price = _positive_price(row[field.title()])
                    prices[field] = float(price * rate) if price is not None and rate is not None else None
                volume = _positive_price(row["Volume"], allow_zero=True)
                points.append({
                    "date": timestamp.strftime("%Y-%m-%d"),
                    **prices,
                    "volume": int(volume) if volume is not None else None,
                })
            return points if any(point["close"] is not None for point in points) else []
        except Exception as error:
            logger.warning("Market history unavailable: %s", type(error).__name__)
            return []

    def get_indicators(self, ticker: str, asset_class: str) -> dict[str, str]:
        symbol = self._normalize_ticker(ticker, asset_class)
        if not symbol:
            return {}

        try:
            with _YahooSession() as session:
                info = yf.Ticker(symbol, session=session).info
            indicators = {}
            for key, label, suffix in (
                ("trailingPE", "P/L", ""),
                ("priceToBook", "P/VP", ""),
                ("dividendYield", "Div. Yield", "%"),
                ("beta", "Beta", ""),
            ):
                value = info.get(key)
                if value is not None:
                    indicators[label] = f"{value:.2f}{suffix}"
            cap = info.get("marketCap")
            if cap is not None:
                currency = "US$" if self._is_usd(ticker, asset_class) else "R$"
                if cap >= 1e9:
                    indicators["Valor de Mercado"] = f"{currency} {cap / 1e9:.2f}B"
                elif cap >= 1e6:
                    indicators["Valor de Mercado"] = f"{currency} {cap / 1e6:.2f}M"
                else:
                    indicators["Valor de Mercado"] = f"{currency} {cap}"
            return indicators
        except Exception as error:
            logger.warning("Market fundamentals unavailable: %s", type(error).__name__)
            return {}
