from decimal import Decimal

import pytest

from backend.domains.wealth.manual_allocation_simulation import simulate_declared_allocation


def scenario(**changes):
    values = {
        "portfolio_total": "1000.00", "contribution_total": "100.00",
        "current": [{"asset_class": "STOCK", "percent": "60"},
                    {"asset_class": "FIXED_INCOME", "percent": "40"}],
        "desired": [{"asset_class": "STOCK", "percent": "50"},
                    {"asset_class": "FIXED_INCOME", "percent": "50"}],
        "contributions": [{"asset_class": "FIXED_INCOME", "amount": "100.00"}],
    }
    values.update(changes)
    return simulate_declared_allocation(**values)


def test_manual_scenario_uses_only_explicit_values_and_decimal():
    result = scenario()
    assert result["scenario_only"] is True
    assert result["hypothetical_total_after"] == "1100.00"
    by_class = {row["asset_class"]: row for row in result["classes"]}
    assert Decimal(by_class["STOCK"]["hypothetical_after_amount"]) == Decimal("600")
    assert Decimal(by_class["FIXED_INCOME"]["hypothetical_after_amount"]) == Decimal("500")
    assert by_class["FIXED_INCOME"]["hypothetical_after_percent"] == "45.4545"
    assert by_class["FIXED_INCOME"]["hypothetical_deviation_pp"] == "-4.5455"


@pytest.mark.parametrize("changes", [
    {"portfolio_total": "0"},
    {"portfolio_total": "100,00"},
    {"contribution_total": "-1"},
    {"contribution_total": "0"},
    {"desired": [{"asset_class": "STOCK", "percent": "99"}]},
    {"contributions": [{"asset_class": "STOCK", "amount": "100"},
                       {"asset_class": "STOCK", "amount": "0"}]},
    {"contributions": [{"asset_class": "FIXED_INCOME", "amount": "99.99"}]},
])
def test_manual_scenario_rejects_invalid_or_implicit_assumptions(changes):
    with pytest.raises(ValueError):
        scenario(**changes)
