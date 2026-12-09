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


def test_declared_amounts_derive_total_and_respect_excluded_classes():
    result = scenario(portfolio_total=None, current=[], current_amounts=[
        {"asset_class": "STOCK", "amount": "600.01"},
        {"asset_class": "FIXED_INCOME", "amount": "399.99"}],
        excluded_classes=["STOCK"])
    assert result["declared_input_mode"] == "AMOUNTS"
    assert result["portfolio_total"] == "1000.00"
    assert result["excluded_classes"] == ["STOCK"]
    by_class = {row["asset_class"]: row for row in result["classes"]}
    assert by_class["STOCK"]["declared_current_amount"] == "600.01"
    assert by_class["FIXED_INCOME"]["hypothetical_after_amount"] == "499.99"


@pytest.mark.parametrize("changes", [
    {"portfolio_total": None, "current": [], "current_amounts": []},
    {"portfolio_total": "999.99", "current": [], "current_amounts": [{"asset_class": "STOCK", "amount": "1000"}]},
    {"current_amounts": [{"asset_class": "STOCK", "amount": "1000"}]},
    {"portfolio_total": None, "current": [], "current_amounts": [
        {"asset_class": "STOCK", "amount": "500"}, {"asset_class": "STOCK", "amount": "500"}]},
    {"excluded_classes": ["FIXED_INCOME"]},
    {"excluded_classes": ["UNKNOWN"]},
])
def test_declared_amounts_reject_conflicts_and_violated_restrictions(changes):
    with pytest.raises(ValueError):
        scenario(**changes)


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
