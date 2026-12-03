"""Comparable, owner-requested asset observations; no portfolio authority."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from backend.domains.market.technical import DailyPrice, read_technical_indicators


def compare_assets(series: Mapping[tuple[str, str], Sequence[DailyPrice]], *, period: str) -> dict:
    if not 2 <= len(series) <= 5:
        raise ValueError("Select two to five distinct assets")
    normalized: dict[tuple[str, str], dict[date, DailyPrice]] = {}
    currencies = set()
    bases = set()
    providers = set()
    for identity, items in series.items():
        if not items:
            return {"state": "UNAVAILABLE", "reason": "MISSING_HISTORY", "period": period, "assets": []}
        by_date = {}
        first = items[0]
        descriptor = (first.currency, first.price_basis, first.source)
        for item in items:
            if (item.market, item.symbol) != identity or (item.currency, item.price_basis, item.source) != descriptor:
                raise ValueError("Incompatible asset history")
            if not item.price.is_finite() or item.price <= 0 or item.effective_date in by_date:
                raise ValueError("Invalid or duplicate observed price")
            by_date[item.effective_date] = item
        normalized[identity] = by_date
        currencies.add(first.currency)
        bases.add(first.price_basis)
        providers.add(first.source)
    if len(bases) != 1 or len(providers) != 1:
        return {"state": "UNAVAILABLE", "reason": "INCOMPATIBLE_PRICE_BASE_OR_SOURCE", "period": period, "assets": []}
    common = sorted(set.intersection(*(set(rows) for rows in normalized.values())))
    if len(common) < 2:
        return {"state": "UNAVAILABLE", "reason": "NO_COMPARABLE_PERIOD", "period": period, "assets": []}
    rows = []
    for identity, observations in normalized.items():
        base = observations[common[0]].price
        points = [{"date": day.isoformat(), "index": str(observations[day].price / base * Decimal(100))}
                  for day in common]
        rows.append({
            "market": identity[0], "symbol": identity[1], "currency": observations[common[0]].currency,
            "price_basis": observations[common[0]].price_basis, "source": observations[common[0]].source,
            "base_price": str(base), "last_price": str(observations[common[-1]].price),
            "observed_sessions": len(observations),
            "observed_start": min(observations).isoformat(),
            "observed_end": max(observations).isoformat(),
            "change_percent": str((observations[common[-1]].price / base - 1) * Decimal(100)),
            "points": points, "technical": read_technical_indicators(list(observations.values())),
            "acquired_at": max(item.acquired_at for item in observations.values()).isoformat(),
        })
    return {
        "state": "PARTIAL_COVERAGE", "reason": "TRADING_CALENDAR_NOT_CERTIFIED", "period": period,
        "effective_start": common[0].isoformat(), "effective_end": common[-1].isoformat(),
        "base_date": common[0].isoformat(), "common_observations": len(common),
        "mixed_currencies": len(currencies) > 1,
        "currency_note": "Base 100 em moeda nativa; não representa retorno convertido nem retorno total.",
        "assets": rows, "portfolio_valuation_authority": False,
    }
