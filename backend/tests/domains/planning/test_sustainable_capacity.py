from decimal import Decimal

import pytest

from backend.domains.planning.sustainable_capacity import CapacityMonth, calculate_capacity


VALUES = [1400, 1800, 900, 2200, -300, 1700, 1100, 1500, 800, 1600, 2400, 1000]


def months(values=VALUES, *, complete=True):
    return [CapacityMonth(f"2026-{number:02d}", Decimal(value) + Decimal(2000),
                          Decimal(2000), complete) for number, value in enumerate(values, 1)]


def test_approved_twelve_month_oracle_and_reserve():
    result = calculate_capacity(months(), current_month="2027-01", reserve_destination=Decimal(300))
    assert (result["status"], result["mean"], result["median"], result["p25"]) == (
        "AVAILABLE", "1341.67", "1450.00", "900.00")
    assert (result["capacity_estimated"], result["capacity_residual"], result["reserve_shortfall"]) == (
        "720.00", "420.00", "0.00")
    assert result["deficit_months"] == 1
    assert result["coverage_months"] == 12


def test_consecutive_window_and_missing_or_unproven_months():
    six = months()[6:]
    assert calculate_capacity(six, current_month="2027-01")["status"] == "REDUCED_COVERAGE"
    assert calculate_capacity(six[1:], current_month="2027-01")["status"] == "UNAVAILABLE"
    gap = six[:2] + six[3:]
    result = calculate_capacity(gap, current_month="2027-01")
    assert result["reason"] == "MISSING_MONTH" and result["eligible_months"] == 3
    unproven = months(complete=False)
    result = calculate_capacity(unproven, current_month="2027-01")
    assert result["capacity_estimated"] is None and result["reason"] == "COMPLETENESS_NOT_CERTIFIED"
    assert all(not item["complete"] for item in result["months"])


def test_current_month_excluded_and_nearest_rank_preserves_deficits():
    sample = months()[:6] + [CapacityMonth("2027-01", Decimal("1000000"), Decimal(0), True)]
    result = calculate_capacity(sample, current_month="2027-01")
    assert result["status"] == "UNAVAILABLE"  # most recent closed month is absent
    assert all(item["month"] != "2027-01" for item in result["months"])
    six = [CapacityMonth(f"2026-{i:02d}", Decimal(v), Decimal(0), True)
           for i, v in enumerate([-8, -4, 0, 1, 2, 3], 7)]
    result = calculate_capacity(six, current_month="2027-01")
    assert result["p25"] == "-4.00" and result["capacity_estimated"] == "0.00"
    assert result["deficit_months"] == 2


def test_margins_reserve_zero_and_invalid_premises():
    sample = months()
    assert calculate_capacity(sample, current_month="2027-01", margin=Decimal(0))["capacity_estimated"] == "900.00"
    assert calculate_capacity(sample, current_month="2027-01", margin=Decimal(1))["capacity_estimated"] == "0.00"
    assert calculate_capacity(sample, current_month="2027-01")["reserve_destination"] is None
    zero = calculate_capacity(sample, current_month="2027-01", reserve_destination=Decimal(0))
    assert zero["reserve_destination"] == "0.00" and zero["capacity_residual"] == "720.00"
    excess = calculate_capacity(sample, current_month="2027-01", reserve_destination=Decimal(800))
    assert excess["capacity_residual"] == "0.00" and excess["reserve_shortfall"] == "80.00"
    for margin in [Decimal("-0.1"), Decimal("1.1"), Decimal("NaN")]:
        with pytest.raises(ValueError):
            calculate_capacity(sample, current_month="2027-01", margin=margin)
    with pytest.raises(ValueError):
        calculate_capacity(sample, current_month="2027-01", reserve_destination=Decimal("-1"))
    with pytest.raises(ValueError):
        calculate_capacity(sample, current_month="2027-01", reserve_destination=Decimal("0.001"))


def test_money_coverage_and_provisional_fail_closed():
    sample = months()
    sample[-1] = CapacityMonth("2026-12", Decimal(1), None, True)
    assert calculate_capacity(sample, current_month="2027-01")["reason"] == "MONETARY_COVERAGE_INSUFFICIENT"
    sample[-1] = CapacityMonth("2026-12", Decimal(1), Decimal(0), True, True)
    assert calculate_capacity(sample, current_month="2027-01")["status"] == "UNAVAILABLE"
    sample[-1] = CapacityMonth("2026-12", Decimal("NaN"), Decimal(0), True)
    with pytest.raises(ValueError):
        calculate_capacity(sample, current_month="2027-01")
