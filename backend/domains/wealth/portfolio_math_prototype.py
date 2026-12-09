"""Synthetic-only portfolio mathematics; no position reader or operational API.

Inputs must already share an eligible scope, currency, dates and economic basis.
These conventions are prototypes, not certified 10.5-B performance methodology.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation, localcontext


def _decimal(value: str) -> Decimal:
    if not isinstance(value, str):
        raise ValueError("DECIMAL_STRING_REQUIRED")
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError("INVALID_DECIMAL") from None
    if not number.is_finite():
        raise ValueError("INVALID_DECIMAL")
    return number


def composition(positions: list[tuple[str, str]], *, complete: bool, top_n: int) -> dict:
    """Nonnegative position amounts; Top N is unavailable for a partial universe."""
    if not complete:
        return {"state": "UNAVAILABLE", "reason": "UNIVERSE_INCOMPLETE"}
    if type(top_n) is not int or top_n < 1 or not positions:
        raise ValueError("INVALID_UNIVERSE")
    if len({key for key, _ in positions}) != len(positions):
        raise ValueError("DUPLICATE_POSITION")
    rows = [(key, _decimal(amount)) for key, amount in positions]
    if any(amount < 0 for _, amount in rows):
        raise ValueError("NEGATIVE_POSITION")
    total = sum((amount for _, amount in rows), Decimal(0))
    if total <= 0:
        return {"state": "UNAVAILABLE", "reason": "NONPOSITIVE_DENOMINATOR"}
    ranked = sorted(rows, key=lambda item: (-item[1], item[0]))
    return {"state": "AVAILABLE", "total": str(total),
            "weights": [{"identity": key, "weight": str(amount / total)} for key, amount in ranked],
            "top_n_weight": str(sum((value for _, value in ranked[:top_n]), Decimal(0)) / total)}


def simple_return(start: str, end: str, *, no_external_flows_proven: bool) -> Decimal:
    """(end/start)-1 only when external flows are proven absent."""
    if not no_external_flows_proven:
        raise ValueError("EXTERNAL_FLOWS_UNRESOLVED")
    opening, closing = _decimal(start), _decimal(end)
    if opening <= 0 or closing < 0:
        raise ValueError("INVALID_VALUATION")
    return closing / opening - 1


def cagr(start: str, end: str, first: date, last: date, *, no_external_flows_proven: bool) -> Decimal:
    """Isolated ACT/365 convention on comparable values without external flows."""
    if not no_external_flows_proven:
        raise ValueError("EXTERNAL_FLOWS_UNRESOLVED")
    opening, closing = _decimal(start), _decimal(end)
    days = (last - first).days
    if opening <= 0 or closing <= 0 or days <= 0:
        raise ValueError("INVALID_CAGR_PERIOD_OR_VALUE")
    with localcontext() as ctx:
        ctx.prec = 40
        return +(closing / opening) ** (Decimal(365) / Decimal(days)) - 1


def twr(periods: list[tuple[str, str]]) -> Decimal:
    """Chain independently valued subperiods split at every external flow."""
    if not periods:
        raise ValueError("FLOW_BOUNDARY_VALUATIONS_REQUIRED")
    factor = Decimal(1)
    for start, end_before_flow in periods:
        opening, closing = _decimal(start), _decimal(end_before_flow)
        if opening <= 0 or closing < 0:
            raise ValueError("INVALID_FLOW_BOUNDARY")
        factor *= closing / opening
    return factor - 1


def xirr(cashflows: list[tuple[date, str]]) -> dict:
    """Conservative ACT/365 XIRR: multiple sign transitions stay ambiguous."""
    if len(cashflows) < 2 or cashflows != sorted(cashflows, key=lambda row: row[0]):
        raise ValueError("INVALID_CASHFLOW_DATES")
    amounts = [_decimal(value) for _, value in cashflows]
    dates = [when for when, _ in cashflows]
    if dates[0] == dates[-1] or not any(v < 0 for v in amounts) or not any(v > 0 for v in amounts):
        return {"state": "UNAVAILABLE", "reason": "NO_SIGN_CHANGE_OR_PERIOD"}
    signs = [1 if value > 0 else -1 for value in amounts if value != 0]
    if sum(left != right for left, right in zip(signs, signs[1:])) > 1:
        return {"state": "UNAVAILABLE", "reason": "MULTIPLE_ROOTS_POSSIBLE"}
    years = [Decimal((when - dates[0]).days) / Decimal(365) for when in dates]

    def npv(rate: Decimal) -> Decimal:
        with localcontext() as ctx:
            ctx.prec = 40
            return sum((value / (Decimal(1) + rate) ** year for value, year in zip(amounts, years)), Decimal(0))

    low, high = Decimal("-0.999999"), Decimal(1)
    with localcontext() as ctx:
        ctx.prec = 40
        left = npv(low)
        right = npv(high)
        while left * right > 0 and high < Decimal(1000000):
            high = high * 2 + 1
            right = npv(high)
        if left * right > 0:
            return {"state": "UNAVAILABLE", "reason": "NO_ROOT_IN_BOUNDED_DOMAIN"}
        for _ in range(180):
            mid = (low + high) / 2
            middle = npv(mid)
            if abs(middle) < Decimal("1e-24") or high - low < Decimal("1e-25"):
                return {"state": "AVAILABLE", "rate": str(+mid), "day_count": "ACT/365"}
            if left * middle <= 0:
                high, right = mid, middle
            else:
                low, left = mid, middle
        return {"state": "UNAVAILABLE", "reason": "NUMERICAL_CONVERGENCE"}


def periodic_volatility(returns: list[str]) -> Decimal:
    """Sample standard deviation of comparable period returns, not annualized."""
    values = [_decimal(value) for value in returns]
    if len(values) < 2:
        raise ValueError("AT_LEAST_TWO_PERIOD_RETURNS_REQUIRED")
    mean = sum(values, Decimal(0)) / len(values)
    variance = sum(((value - mean) ** 2 for value in values), Decimal(0)) / (len(values) - 1)
    return variance.sqrt()


def max_drawdown(index: list[str]) -> Decimal:
    """Peak-to-trough loss on a comparable positive total-return index."""
    values = [_decimal(value) for value in index]
    if not values or any(value <= 0 for value in values):
        raise ValueError("POSITIVE_INDEX_REQUIRED")
    peak = values[0]
    worst = Decimal(0)
    for value in values:
        peak = max(peak, value)
        worst = max(worst, (peak - value) / peak)
    return worst


def benchmark_difference(portfolio: list[tuple[date, str]], benchmark: list[tuple[date, str]],
                         *, same_currency_and_return_basis: bool) -> Decimal:
    """Difference in simple period returns; common endpoints are mandatory."""
    if not same_currency_and_return_basis or len(portfolio) < 2 or len(benchmark) < 2:
        raise ValueError("INCOMPARABLE_BENCHMARK")
    if [when for when, _ in portfolio] != [when for when, _ in benchmark]:
        raise ValueError("INCOMPARABLE_PERIOD")
    if any(rows != sorted(rows, key=lambda row: row[0]) for rows in (portfolio, benchmark)):
        raise ValueError("UNSORTED_SERIES")
    return simple_return(portfolio[0][1], portfolio[-1][1], no_external_flows_proven=True) - \
        simple_return(benchmark[0][1], benchmark[-1][1], no_external_flows_proven=True)
