"""No-sale synthetic contribution scenarios, with cent conservation."""
from decimal import Decimal

from backend.domains.wealth.contribution_distribution_prototype import distribute_declared_contribution


CURRENT = [{"asset_class": "STOCK", "amount": "600.00"},
           {"asset_class": "FIXED_INCOME", "amount": "400.00"}]
DESIRED = [{"asset_class": "STOCK", "percent": "50"},
           {"asset_class": "FIXED_INCOME", "percent": "50"}]


def test_no_sale_and_exact_target_when_possible():
    result = distribute_declared_contribution(current_amounts=CURRENT, desired=DESIRED,
                                              contribution_total="200.00")
    assert result["allocated_contribution"] == "200"
    assert result["unallocated_contribution"] == "0.00"
    assert result["target_reached_exactly"] is True
    rows = {row["asset_class"]: row for row in result["scenario"]["classes"]}
    assert rows["STOCK"]["declared_contribution_amount"] == "0"
    assert rows["FIXED_INCOME"]["declared_contribution_amount"] == "200"


def test_restriction_preserves_unallocated_cash_and_conservation():
    result = distribute_declared_contribution(current_amounts=CURRENT, desired=DESIRED,
                                              contribution_total="100.01", excluded_classes=["FIXED_INCOME"])
    assert Decimal(result["allocated_contribution"]) + Decimal(result["unallocated_contribution"]) == Decimal("100.01")
    assert result["unallocated_contribution"] == "100.01"
    assert result["target_reached_exactly"] is False


def test_rounding_is_deterministic_and_conserves_cents():
    result = distribute_declared_contribution(
        current_amounts=[{"asset_class": "STOCK", "amount": "100"}],
        desired=[{"asset_class": "STOCK", "percent": "20"},
                 {"asset_class": "FII", "percent": "40"},
                 {"asset_class": "ETF_GLOBAL", "percent": "40"}], contribution_total="0.01")
    assert Decimal(result["allocated_contribution"]) + Decimal(result["unallocated_contribution"]) == Decimal("0.01")
    assert result["scenario"]["state"] == "AVAILABLE"
