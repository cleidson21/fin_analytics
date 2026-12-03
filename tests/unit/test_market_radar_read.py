from decimal import Decimal
from datetime import date, datetime, timedelta, timezone

import pytest

from backend.application.services.market_radar_read import read_market_radar
from backend.domains.market.technical import DailyPrice


def prices(values):
    return [DailyPrice("B3", "ABCD3", "BRL", "UNADJUSTED",
                       date(2026, 1, 1) + timedelta(days=index), Decimal(value),
                       datetime(2026, 12, 1, tzinfo=timezone.utc), "SYNTHETIC_FIXTURE")
            for index, value in enumerate(values)]


def test_unadmitted_source_never_exposes_observations():
    model = read_market_radar(market="B3", symbol="ABCD3", observations=prices([10, 11]))
    assert model["state"] == "SOURCE_NOT_ADMITTED"
    assert model["history"] == []
    assert model["price_change"] is None
    assert model["portfolio_valuation_authority"] is False


def test_admitted_synthetic_observations_are_factual_and_comparable():
    model = read_market_radar(market="B3", symbol="ABCD3", observations=prices([10, 11]),
                              source_admitted=True)
    assert model["last_observed"]["value"] == "11"
    assert Decimal(model["price_change"]) == Decimal(10)
    assert len(model["history"]) == 2
    assert model["technical"]["indicators"][0]["value"] is None
    assert model["portfolio_valuation_authority"] is False


def test_cross_asset_input_is_rejected():
    with pytest.raises(ValueError, match="identity"):
        read_market_radar(market="NASDAQ", symbol="ABCD3", observations=prices([10]),
                          source_admitted=True)
