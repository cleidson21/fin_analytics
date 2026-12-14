"""Bounded public-source adapter and deterministic Explore/Monitor invariants."""
import json
from datetime import date, datetime, timezone
from decimal import Decimal
import time

import httpx
import pytest

from backend.application.services.market_explore_read import compare_assets
from backend.application.services.market_data_service import MarketDataService
from backend.domains.market.monitor import MonitorFact, evaluate_rule, validate_rule
from backend.domains.market.technical import DailyPrice
from backend.integrations.brapi.provider import BrapiHistory, BrapiProvider


def _client(*, currency="BRL", status=200, adjusted=True, changed=False):
    requests = []

    def handler(request):
        requests.append(request)
        if status != 200:
            return httpx.Response(status, json={"error": "unavailable"})
        identity = {"symbol": "PETR4", "requestedSymbol": "PETR4", "changed": changed}
        if request.url.path.endswith("/quote"):
            return httpx.Response(200, json={"results": [{**identity, "data": {"currency": currency}}]})
        point = {"date": 1780099200, "adjustedClose": 12.345678901 if adjusted else None}
        return httpx.Response(200, json={"results": [{**identity, "data": {
            "usedRange": "3mo", "usedInterval": "1d", "historicalDataPrice": [point],
        }}]})

    return httpx.Client(transport=httpx.MockTransport(handler)), requests


def test_brapi_parses_decimal_and_binds_identity_currency_and_period():
    client, requests = _client()
    result = BrapiProvider(client).get_adjusted_history("B3", "PETR4")
    assert result.state == "AVAILABLE"
    assert result.observations[0].price == Decimal("12.345678901")
    assert result.observations[0].currency == "BRL"
    assert result.observations[0].price_basis == "ADJUSTED"
    assert len(requests) == 2
    assert all(request.url.host == "brapi.dev" and "PETR4" in str(request.url) for request in requests)


def test_brapi_gap_follows_chronological_source_order():
    def handler(request):
        identity = {"symbol": "PETR4", "requestedSymbol": "PETR4"}
        if request.url.path.endswith("/quote"):
            return httpx.Response(200, json={"results": [{**identity, "data": {"currency": "BRL"}}]})
        # Reverse order on the wire; the missing middle session precedes the latest.
        points = [{"date": 1780272000, "adjustedClose": 3},
                  {"date": 1780185600, "adjustedClose": None},
                  {"date": 1780099200, "adjustedClose": 1}]
        return httpx.Response(200, json={"results": [{**identity, "data": {
            "usedRange": "3mo", "usedInterval": "1d", "historicalDataPrice": points}}]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = BrapiProvider(client).get_adjusted_history("B3", "PETR4")
    assert result.state == "AVAILABLE"
    assert [point.known_session_gap_before for point in result.observations] == [False, True]


@pytest.mark.parametrize("currency,status,adjusted,changed,expected", [
    ("USD", 200, True, False, "INELIGIBLE"),
    ("BRL", 429, True, False, "QUOTA_LIMITED"),
    ("BRL", 401, True, False, "AUTH_REQUIRED"),
    ("BRL", 200, False, False, "INELIGIBLE"),
    ("BRL", 200, True, True, "INELIGIBLE"),
])
def test_brapi_fails_closed(currency, status, adjusted, changed, expected):
    client, _ = _client(currency=currency, status=status, adjusted=adjusted, changed=changed)
    assert BrapiProvider(client).get_adjusted_history("B3", "PETR4").state == expected


def test_brapi_rejects_unknown_symbol_without_network():
    client, requests = _client()
    assert BrapiProvider(client).get_adjusted_history("B3", "OWNER_POSITION").state == "NOT_ADMITTED"
    assert requests == []


def test_brapi_personal_token_stays_in_header_and_never_expands_admission():
    client, requests = _client()
    token = "synthetic-private-token"
    provider = BrapiProvider(client, token=token)
    assert provider.credential_state == "CONFIGURED_UNVERIFIED"
    assert provider.probe_credential() == "VALID"
    assert provider.get_adjusted_history("B3", "PETR4").state == "AVAILABLE"
    assert provider.get_adjusted_history("B3", "OWNER_POSITION").state == "NOT_ADMITTED"
    assert len(requests) == 3
    assert all(request.headers["Authorization"] == f"Bearer {token}" for request in requests)
    assert all(token not in str(request.url) for request in requests)
    provider.configure_token(None)
    assert provider.credential_state == "ABSENT"


@pytest.mark.parametrize("status,expected", [(401, "INVALID"), (403, "PLAN_RESTRICTED"),
                                             (429, "QUOTA_OR_CONCURRENCY_LIMITED")])
def test_brapi_credential_probe_statuses_are_secret_free(status, expected):
    client, requests = _client(status=status)
    assert BrapiProvider(client, token="synthetic-private-token").probe_credential() == expected
    assert len(requests) == 1


def test_brapi_uses_existing_cache_coordinator_and_process_ceiling():
    calls = []
    class FakeBrapi:
        def get_adjusted_history(self, market, symbol, period):
            calls.append((market, symbol, period))
            return BrapiHistory("AVAILABLE", (object(),))
    service = MarketDataService(object(), brapi_provider=FakeBrapi(), wait_seconds=1)
    try:
        for _ in range(12):
            assert service.get_brapi_adjusted_history("B3", "PETR4", force=True).state == "AVAILABLE"
            # Let the bounded coordinator finish remembering the completed future.
            for _ in range(50):
                if not service._pending:
                    break
                time.sleep(0.001)
        assert len(calls) == 12
        assert service.get_brapi_adjusted_history("B3", "PETR4", force=True).state == "QUOTA_LIMITED"
        assert len(calls) == 12
    finally:
        service._executor.shutdown(wait=True)


def _prices(symbol, values, days=(1, 2, 3), currency="BRL", basis="ADJUSTED"):
    return [DailyPrice("B3", symbol, currency, basis, date(2026, 12, day), Decimal(str(value)),
                       datetime(2026, 12, 3, tzinfo=timezone.utc), "BRAPI_FREE")
            for day, value in zip(days, values)]


def test_explore_common_base_and_exact_decimal():
    result = compare_assets({("B3", "PETR4"): _prices("PETR4", [100, 105, 110]),
                             ("B3", "VALE3"): _prices("VALE3", [50, 48, 55])}, period="3mo")
    assert result["base_date"] == "2026-12-01"
    assert [[item["index"] for item in row["points"]] for row in result["assets"]] == [
        ["100", "105.00", "110.0"], ["100", "96.00", "110.0"]]
    assert [row["change_percent"] for row in result["assets"]] == ["10.0", "10.0"]


def test_explore_refuses_nonoverlapping_or_mixed_basis():
    a = _prices("PETR4", [100, 110], days=(1, 2))
    b = _prices("VALE3", [50, 55], days=(3, 4))
    assert compare_assets({("B3", "PETR4"): a, ("B3", "VALE3"): b}, period="3mo")["reason"] == "NO_COMPARABLE_PERIOD"
    b = _prices("VALE3", [50, 55], days=(1, 2), basis="UNADJUSTED")
    assert compare_assets({("B3", "PETR4"): a, ("B3", "VALE3"): b}, period="3mo")["reason"] == "INCOMPATIBLE_PRICE_BASE_OR_SOURCE"


def test_explore_native_currency_is_explicit():
    result = compare_assets({("B3", "PETR4"): _prices("PETR4", [100, 110], days=(1, 2)),
                             ("B3", "VALE3"): _prices("VALE3", [50, 55], days=(1, 2), currency="USD")},
                            period="3mo")
    assert result["mixed_currencies"] is True
    assert result["portfolio_valuation_authority"] is False


def test_monitor_distinguishes_satisfied_unavailable_and_ineligible():
    valid = MonitorFact("12.50", "PERCENT", None, "2026-12-01", "BCB", "AVAILABLE", "evidence:1")
    args = dict(kind="MACRO", operator="GT", threshold="12", unit="PERCENT", currency=None, enabled=True)
    assert evaluate_rule(**args, fact=valid)["state"] == "SATISFIED"
    assert evaluate_rule(**{**args, "threshold": "13"}, fact=valid)["state"] == "NOT_SATISFIED"
    assert evaluate_rule(**args, fact=MonitorFact(None, None, None, None, None, "UNAVAILABLE", None))["state"] == "UNAVAILABLE"
    assert evaluate_rule(**args, fact=MonitorFact("12.50", "PERCENT", None, "2026-12-01", "BCB", "STALE", "evidence:1"))["state"] == "INELIGIBLE"
    assert evaluate_rule(**{**args, "enabled": False}, fact=valid)["state"] == "DISABLED"


def test_monitor_zero_denominator_and_invalid_limits_never_satisfy():
    fact = MonitorFact(None, "PERCENT", None, "2026-12", "BUDGET", "UNAVAILABLE", None)
    assert evaluate_rule(kind="BUDGET_PERCENT", operator="GT", threshold="80", unit="PERCENT",
                         currency=None, enabled=True, fact=fact)["state"] == "UNAVAILABLE"
    for limit in ("NaN", "Infinity", "-1"):
        with pytest.raises(ValueError):
            validate_rule("RSI14", "GT", limit, "RSI", None)
    with pytest.raises(ValueError):
        validate_rule("RSI14", "GT", "101", "RSI", None)
