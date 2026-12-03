"""Deterministic technical read model over explicitly admitted daily prices.

This module performs no acquisition. Callers must certify source rights, price
basis, currency, and expected-session coverage before publishing its results.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Sequence


VERSION = "TECHNICAL_DAILY.v1"
PARAMETERS = (("SMA", 20), ("SMA", 50), ("SMA", 200),
              ("EMA", 12), ("EMA", 26), ("RSI", 14))


@dataclass(frozen=True)
class DailyPrice:
    market: str
    symbol: str
    currency: str
    price_basis: str
    effective_date: date
    price: Decimal
    acquired_at: datetime
    source: str
    known_session_gap_before: bool = False


def _sma(values: Sequence[Decimal], window: int) -> Decimal:
    return sum(values[-window:], Decimal(0)) / Decimal(window)


def _ema(values: Sequence[Decimal], window: int) -> Decimal:
    value = sum(values[:window], Decimal(0)) / Decimal(window)
    alpha = Decimal(2) / Decimal(window + 1)
    for price in values[window:]:
        value = price * alpha + value * (Decimal(1) - alpha)
    return value


def _rsi(values: Sequence[Decimal], window: int) -> Decimal:
    differences = [current - previous for previous, current in zip(values, values[1:])]
    gains = [max(delta, Decimal(0)) for delta in differences]
    losses = [max(-delta, Decimal(0)) for delta in differences]
    average_gain = sum(gains[:window], Decimal(0)) / Decimal(window)
    average_loss = sum(losses[:window], Decimal(0)) / Decimal(window)
    for gain, loss in zip(gains[window:], losses[window:]):
        average_gain = (average_gain * (window - 1) + gain) / Decimal(window)
        average_loss = (average_loss * (window - 1) + loss) / Decimal(window)
    if average_gain == 0 and average_loss == 0:
        return Decimal(50)
    if average_loss == 0:
        return Decimal(100)
    if average_gain == 0:
        return Decimal(0)
    ratio = average_gain / average_loss
    return Decimal(100) - Decimal(100) / (Decimal(1) + ratio)


def read_technical_indicators(observations: Sequence[DailyPrice]) -> dict:
    """Return traceable facts; never infer trading sessions from calendar days."""
    if not observations:
        return {"version": VERSION, "state": "UNAVAILABLE", "reason": "NO_OBSERVATIONS",
                "indicators": []}
    ordered = sorted(observations, key=lambda item: item.effective_date)
    first = ordered[0]
    identity = (first.market, first.symbol, first.currency, first.price_basis, first.source)
    if not all(identity) or first.price_basis not in {"ADJUSTED", "UNADJUSTED"}:
        raise ValueError("Price identity or basis unavailable")
    dates: set[date] = set()
    for item in ordered:
        if (item.market, item.symbol, item.currency, item.price_basis, item.source) != identity:
            raise ValueError("Mixed instruments, currencies, sources, or price bases")
        if not isinstance(item.price, Decimal) or not item.price.is_finite() or item.price <= 0:
            raise ValueError("Price must be a positive finite Decimal")
        if item.effective_date in dates:
            raise ValueError("Duplicate observed session")
        dates.add(item.effective_date)
    values = [item.price for item in ordered]
    partial = any(item.known_session_gap_before for item in ordered)
    indicators = []
    for name, window in PARAMETERS:
        needed = window + 1 if name == "RSI" else window
        if len(values) < needed:
            value = None
            reason = "INSUFFICIENT_HISTORY"
            start = None
        else:
            value = _sma(values, window) if name == "SMA" else (
                _ema(values, window) if name == "EMA" else _rsi(values, window))
            reason = None
            # EMA and RSI depend on the full initialization history.
            start = ordered[-window].effective_date if name == "SMA" else ordered[0].effective_date
        indicators.append({
            "indicator": name, "parameter": window, "version": VERSION,
            "value": str(value) if value is not None else None,
            "state": "PARTIAL_COVERAGE" if value is not None and partial else (
                "AVAILABLE" if value is not None else "UNAVAILABLE"),
            "reason": reason if reason else ("KNOWN_SESSION_GAP" if partial else None),
            "effective_date": ordered[-1].effective_date.isoformat(),
            "price_basis": first.price_basis, "observations": len(values),
            "calculation_start": start.isoformat() if start else None,
            "calculation_end": ordered[-1].effective_date.isoformat(),
            "initialization": f"SMA_{window}" if name == "EMA" else (
                "FIRST_14_DIFFERENCES" if name == "RSI" else None),
            "source": first.source,
        })
    return {"version": VERSION, "state": "PARTIAL_COVERAGE" if partial else "AVAILABLE",
            "identity": {"market": first.market, "symbol": first.symbol,
                         "currency": first.currency, "price_basis": first.price_basis},
            "acquired_at": max(item.acquired_at for item in ordered).isoformat(),
            "effective_start": ordered[0].effective_date.isoformat(),
            "effective_end": ordered[-1].effective_date.isoformat(),
            "observed_sessions": len(ordered), "known_session_gap": partial,
            "calendar_coverage_certified": False, "source": first.source,
            "indicators": indicators}
