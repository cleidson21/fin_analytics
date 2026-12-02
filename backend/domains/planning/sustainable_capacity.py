"""CAP-01–CAP-35: conservative calculation over certified closed monthly facts.

The caller, not this calculator, must supply evidence that each month is complete.
An observed transaction or a closed calendar month is never such evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_EVEN
from statistics import median


CENT = Decimal("0.01")


@dataclass(frozen=True)
class CapacityMonth:
    month: str
    income: Decimal | None
    expense: Decimal | None
    complete: bool
    provisional: bool = False
    currency: str = "BRL"


def _previous(month: str) -> str:
    year, number = map(int, month.split("-"))
    return f"{year - 1:04d}-12" if number == 1 else f"{year:04d}-{number - 1:02d}"


def _money(value: Decimal) -> str:
    return str(value.quantize(CENT, rounding=ROUND_HALF_EVEN))


def calculate_capacity(
    months: list[CapacityMonth], *, current_month: str,
    margin: Decimal = Decimal("0.20"), reserve_destination: Decimal | None = None,
) -> dict:
    if not isinstance(margin, Decimal) or not margin.is_finite() or not Decimal(0) <= margin <= Decimal(1):
        raise ValueError("margin must be a finite proportion between 0 and 1")
    if reserve_destination is not None and (
        not isinstance(reserve_destination, Decimal) or not reserve_destination.is_finite()
        or reserve_destination < 0 or reserve_destination.adjusted() > 18
        or reserve_destination.as_tuple().exponent < -2
    ):
        raise ValueError("reserve destination must be a nonnegative BRL cent amount")
    if len({row.month for row in months}) != len(months):
        raise ValueError("duplicate reference months")
    for row in months:
        for amount in (row.income, row.expense):
            if amount is not None and (not isinstance(amount, Decimal) or not amount.is_finite()):
                raise ValueError("monthly amounts must be finite Decimal facts")
    by_month = {row.month: row for row in months}
    observed = []
    cursor = _previous(current_month)
    for _ in range(12):
        row = by_month.get(cursor)
        if row is not None:
            flow = row.income - row.expense if row.income is not None and row.expense is not None else None
            observed.append({"month": cursor, "income": _money(row.income) if row.income is not None else None,
                             "expense": _money(row.expense) if row.expense is not None else None,
                             "net_cashflow": _money(flow) if flow is not None else None,
                             "complete": row.complete, "provisional": row.provisional,
                             "currency": row.currency})
        cursor = _previous(cursor)
    sequence = []
    expected = _previous(current_month)
    stop_reason = "INSUFFICIENT_COMPLETE_MONTHS"
    for _ in range(12):
        row = by_month.get(expected)
        if row is None:
            stop_reason = "MISSING_MONTH"
            break
        flow = row.income - row.expense if row.income is not None and row.expense is not None else None
        if not row.complete:
            stop_reason = "COMPLETENESS_NOT_CERTIFIED"
            break
        if row.provisional or row.currency != "BRL" or flow is None:
            stop_reason = "MONETARY_COVERAGE_INSUFFICIENT"
            break
        sequence.append((expected, flow))
        expected = _previous(expected)
    result = {
        "status": "UNAVAILABLE", "reason": stop_reason,
        "method": "P25_NEAREST_RANK", "margin": str(margin),
        "months": list(reversed(observed)), "eligible_months": len(sequence),
        "coverage_months": len(sequence), "coverage_window": 12,
        "period_start": sequence[-1][0] if sequence else None,
        "period_end": sequence[0][0] if sequence else None,
        "mean": None, "median": None, "p25": None,
        "minimum": None, "maximum": None, "amplitude": None,
        "deficit_months": None, "deficit_frequency": None,
        "capacity_estimated": None, "reserve_destination": _money(reserve_destination) if reserve_destination is not None else None,
        "capacity_residual": None, "reserve_shortfall": None,
        "provenance": "CERTIFIED_CLOSED_MONTHLY_CASHFLOW_REQUIRED",
        "budget_reference": "SEPARATE_NOT_INCLUDED",
        "recurrence_reference": "SEPARATE_NOT_INCLUDED",
    }
    if len(sequence) < 6:
        return result
    values = sorted(flow for _, flow in sequence)
    count = len(values)
    p25 = values[(Decimal("0.25") * count).to_integral_value(rounding=ROUND_CEILING).__int__() - 1]
    base = max(Decimal(0), p25)
    capacity = base * (Decimal(1) - margin)
    deficit_count = sum(value < 0 for value in values)
    result.update({
        "status": "AVAILABLE" if count == 12 else "REDUCED_COVERAGE",
        "reason": None, "mean": _money(sum(values) / count),
        "median": _money(Decimal(median(values))), "p25": _money(p25),
        "minimum": _money(values[0]), "maximum": _money(values[-1]),
        "amplitude": _money(values[-1] - values[0]),
        "deficit_months": deficit_count,
        "deficit_frequency": str(Decimal(deficit_count) / count),
        "capacity_estimated": _money(capacity),
        "provenance": "CERTIFIED_CLOSED_MONTHLY_CASHFLOW",
    })
    if reserve_destination is not None:
        result["capacity_residual"] = _money(max(Decimal(0), capacity - reserve_destination))
        result["reserve_shortfall"] = _money(max(Decimal(0), reserve_destination - capacity))
    return result
