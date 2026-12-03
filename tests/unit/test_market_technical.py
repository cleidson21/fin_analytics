from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from backend.domains.market.technical import DailyPrice, read_technical_indicators


def prices(values, *, gap=False, basis="UNADJUSTED", currency="BRL"):
    start = date(2026, 1, 1)
    acquired = datetime(2026, 12, 1, tzinfo=timezone.utc)
    return [DailyPrice("B3", "ABCD3", currency, basis, start + timedelta(days=index),
                       Decimal(str(value)), acquired, "SYNTHETIC_FIXTURE",
                       gap and index == 7)
            for index, value in enumerate(values)]


def result(model, name, window):
    return next(item for item in model["indicators"]
                if item["indicator"] == name and item["parameter"] == window)


def test_sma_uses_observed_sessions_and_requires_full_window():
    model = read_technical_indicators(list(reversed(prices(range(1, 201)))))
    assert Decimal(result(model, "SMA", 20)["value"]) == Decimal("190.5")
    assert Decimal(result(model, "SMA", 50)["value"]) == Decimal("175.5")
    assert Decimal(result(model, "SMA", 200)["value"]) == Decimal("100.5")
    assert result(read_technical_indicators(prices(range(1, 20))), "SMA", 20)["reason"] == "INSUFFICIENT_HISTORY"


def test_ema_initializes_from_sma_and_uses_all_subsequent_prices():
    model = read_technical_indicators(prices([10] * 12 + [23]))
    assert Decimal(result(model, "EMA", 12)["value"]) == Decimal(12)
    assert result(model, "EMA", 12)["initialization"] == "SMA_12"
    assert result(model, "EMA", 26)["value"] is None


@pytest.mark.parametrize("values,expected", [
    ([10] * 15, 50), (list(range(1, 16)), 100),
    (list(range(15, 0, -1)), 0),
])
def test_wilder_rsi_conventions(values, expected):
    model = read_technical_indicators(prices(values))
    assert Decimal(result(model, "RSI", 14)["value"]) == expected


def test_rsi_mixed_values_and_minimum_history():
    model = read_technical_indicators(prices([10, 11] * 8))
    value = Decimal(result(model, "RSI", 14)["value"])
    assert Decimal(0) < value < Decimal(100)
    assert result(read_technical_indicators(prices([10] * 14)), "RSI", 14)["value"] is None


def test_known_gap_is_explicit_and_not_filled():
    model = read_technical_indicators(prices([10] * 20, gap=True))
    assert model["known_session_gap"] is True
    assert model["calendar_coverage_certified"] is False
    assert result(model, "SMA", 20)["state"] == "PARTIAL_COVERAGE"


def test_mixed_basis_currency_duplicates_and_float_fail_closed():
    baseline = prices([10, 11])
    for observations in (
        baseline + baseline[:1], baseline + prices([12], basis="ADJUSTED"),
        baseline + prices([12], currency="USD"),
        [replace(baseline[0], price=10.0)],
    ):
        with pytest.raises(ValueError):
            read_technical_indicators(observations)


def test_empty_series_is_unavailable():
    assert read_technical_indicators([])["reason"] == "NO_OBSERVATIONS"
