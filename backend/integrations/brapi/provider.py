"""brapi free-plan daily adjusted-close reader; no legacy-provider fallback."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import httpx

from backend.domains.market.technical import DailyPrice


DEMO_SYMBOLS = frozenset({"PETR4", "VALE3", "ITUB4", "MGLU3"})
ADMITTED_AUTHENTICATED_SYMBOLS = frozenset({"WEGE3"})
ADMITTED_SYMBOLS = DEMO_SYMBOLS | ADMITTED_AUTHENTICATED_SYMBOLS
ALLOWED_RANGES = frozenset({"1mo", "3mo"})


@dataclass(frozen=True)
class BrapiHistory:
    state: str
    observations: tuple[DailyPrice, ...] = ()
    reason: str | None = None
    requested_range: str = "3mo"

    def __bool__(self) -> bool:
        return self.state == "AVAILABLE"


class BrapiProvider:
    """Explicitly admitted public B3 symbols; authenticated symbols require a token."""

    def __init__(self, client: httpx.Client | None = None, *, token: str | None = None):
        self._client = client
        self._token = token

    def configure_token(self, token: str | None) -> None:
        """Only the backend config may call this; never serialize the credential."""
        self._token = token.strip() if token and token.strip() else None

    @property
    def credential_state(self) -> str:
        return "CONFIGURED_UNVERIFIED" if self._token else "ABSENT"

    def probe_credential(self) -> str:
        """Explicit one-request test against a public demo symbol."""
        if not self._token:
            return "ABSENT"
        owned_client = self._client is None
        client = self._client or httpx.Client(timeout=5.0, follow_redirects=False)
        try:
            response = client.get(
                "https://brapi.dev/api/v2/stocks/quote",
                params={"symbols": "PETR4"},
                headers=self._headers(),
            )
            if response.status_code == 401:
                return "INVALID"
            if response.status_code == 403:
                return "PLAN_RESTRICTED"
            if response.status_code == 429:
                return "QUOTA_OR_CONCURRENCY_LIMITED"
            if response.status_code != 200:
                return "UNAVAILABLE"
            payload = json.loads(response.text)
            rows = payload.get("results") if isinstance(payload, dict) else None
            return "VALID" if isinstance(rows, list) and len(rows) == 1 and rows[0].get("symbol") == "PETR4" else "UNAVAILABLE"
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            return "UNAVAILABLE"
        finally:
            if owned_client:
                client.close()

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token}"} if self._token else {}

    def get_adjusted_history(self, market: str, symbol: str, period: str = "3mo") -> BrapiHistory:
        if market != "B3" or symbol not in ADMITTED_SYMBOLS or period not in ALLOWED_RANGES:
            return BrapiHistory("NOT_ADMITTED", reason="B3_SYMBOL_NOT_ADMITTED", requested_range=period)
        if symbol in ADMITTED_AUTHENTICATED_SYMBOLS and not self._token:
            return BrapiHistory("AUTH_REQUIRED", reason="TOKEN_REQUIRED", requested_range=period)
        owned_client = self._client is None
        client = self._client or httpx.Client(timeout=5.0, follow_redirects=False)
        try:
            quote_response = client.get("https://brapi.dev/api/v2/stocks/quote", params={"symbols": symbol},
                                        headers=self._headers())
            if quote_response.status_code in (401, 403):
                return BrapiHistory("AUTH_REQUIRED", reason="HTTP_AUTH", requested_range=period)
            if quote_response.status_code == 429:
                return BrapiHistory("QUOTA_LIMITED", reason="HTTP_429", requested_range=period)
            quote_response.raise_for_status()
            quote_payload = json.loads(quote_response.text, parse_float=Decimal)
            response = client.get(
                "https://brapi.dev/api/v2/stocks/historical",
                params={"symbols": symbol, "range": period, "interval": "1d", "sortOrder": "asc"},
                headers=self._headers(),
            )
            if response.status_code in (401, 403):
                return BrapiHistory("AUTH_REQUIRED", reason="HTTP_AUTH", requested_range=period)
            if response.status_code == 429:
                return BrapiHistory("QUOTA_LIMITED", reason="HTTP_429", requested_range=period)
            response.raise_for_status()
            payload = json.loads(response.text, parse_float=Decimal)
        except (httpx.HTTPError, ValueError, TypeError):
            return BrapiHistory("PROVIDER_UNAVAILABLE", reason="RESPONSE_OR_NETWORK", requested_range=period)
        finally:
            if owned_client:
                client.close()
        results = payload.get("results") if isinstance(payload, dict) else None
        quote_results = quote_payload.get("results") if isinstance(quote_payload, dict) else None
        if not isinstance(quote_results, list) or len(quote_results) != 1:
            return BrapiHistory("INELIGIBLE", reason="QUOTE_IDENTITY_UNAVAILABLE", requested_range=period)
        quote = quote_results[0]
        if (not isinstance(quote, dict) or quote.get("symbol") != symbol
                or quote.get("requestedSymbol", symbol) != symbol or quote.get("changed", False)
                or not isinstance(quote.get("data"), dict) or quote["data"].get("currency") != "BRL"):
            return BrapiHistory("INELIGIBLE", reason="QUOTE_IDENTITY_OR_CURRENCY", requested_range=period)
        if not isinstance(results, list) or len(results) != 1:
            return BrapiHistory("PROVIDER_UNAVAILABLE", reason="EMPTY_OR_MULTIPLE_RESULTS", requested_range=period)
        row = results[0]
        if (not isinstance(row, dict) or row.get("symbol") != symbol
                or row.get("requestedSymbol", symbol) != symbol or row.get("changed", False)):
            return BrapiHistory("INELIGIBLE", reason="IDENTITY", requested_range=period)
        data = row.get("data")
        if not isinstance(data, dict) or data.get("usedInterval") != "1d" or data.get("usedRange") != period:
            return BrapiHistory("INELIGIBLE", reason="HISTORY_PERIOD", requested_range=period)
        history = data.get("historicalDataPrice")
        if not isinstance(history, list):
            return BrapiHistory("PROVIDER_UNAVAILABLE", reason="NO_HISTORY", requested_range=period)
        acquired_at = datetime.now(timezone.utc)
        observations = []
        seen_dates = set()
        known_gap = False
        # The provider may return newest-first. Gap flags belong to the next
        # observed session in chronological order, not the wire order.
        try:
            ordered_history = sorted(history, key=lambda point: int(point["date"]))
        except (KeyError, TypeError, ValueError, OverflowError):
            return BrapiHistory("INELIGIBLE", reason="INVALID_POINT", requested_range=period)
        for point in ordered_history:
            if not isinstance(point, dict) or point.get("adjustedClose") is None:
                known_gap = True
                continue
            try:
                value = Decimal(str(point["adjustedClose"]))
                effective = datetime.fromtimestamp(int(point["date"]), tz=timezone.utc)\
                    .astimezone(ZoneInfo("America/Sao_Paulo")).date()
            except (ValueError, TypeError, OverflowError):
                return BrapiHistory("INELIGIBLE", reason="INVALID_POINT", requested_range=period)
            if not value.is_finite() or value <= 0 or effective in seen_dates:
                return BrapiHistory("INELIGIBLE", reason="INVALID_OR_DUPLICATE_POINT", requested_range=period)
            seen_dates.add(effective)
            observations.append(DailyPrice(
                market=market, symbol=symbol, currency="BRL", price_basis="ADJUSTED",
                effective_date=effective, price=value, acquired_at=acquired_at, source="BRAPI_FREE",
                known_session_gap_before=known_gap,
            ))
            known_gap = False
        if not observations:
            return BrapiHistory("INELIGIBLE", reason="NO_ADJUSTED_CLOSE", requested_range=period)
        return BrapiHistory("AVAILABLE", tuple(observations), requested_range=period)
