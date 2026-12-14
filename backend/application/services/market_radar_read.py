"""R3-G factual asset read model; acquisition and admission remain separate."""
from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from backend.domains.market.technical import DailyPrice, read_technical_indicators


def read_market_radar(*, market: str, symbol: str,
                      observations: Sequence[DailyPrice] = (),
                      source_admitted: bool = False) -> dict:
    identity = {"market": market, "symbol": symbol}
    if not source_admitted:
        return {"identity": identity, "state": "SOURCE_NOT_ADMITTED",
                "reason": "R3_G_SOURCE_RIGHTS_AND_FIELD_CONTRACT_PENDING",
                "freshness": "UNKNOWN", "freshness_reason": "SOURCE_NOT_ADMITTED",
                "last_observed": None, "history": [], "price_change": None,
                "technical": read_technical_indicators([]),
                "portfolio_valuation_authority": False}
    if any(item.market != market or item.symbol != symbol for item in observations):
        raise ValueError("Observation identity mismatch")
    technical = read_technical_indicators(observations)
    if not observations:
        return {"identity": identity, "state": "NO_ADMITTED_OBSERVATIONS",
                "reason": "NO_OBSERVATIONS", "last_observed": None, "history": [],
                "freshness": "UNKNOWN", "freshness_reason": "NO_OBSERVATIONS",
                "price_change": None, "technical": technical,
                "portfolio_valuation_authority": False}
    ordered = sorted(observations, key=lambda item: item.effective_date)
    last = ordered[-1]
    change = None
    if len(ordered) > 1 and not last.known_session_gap_before:
        previous = ordered[-2]
        change = str((last.price - previous.price) / previous.price * Decimal(100))
    return {"identity": identity, "state": technical["state"], "reason": None,
            "freshness": "UNKNOWN", "freshness_reason": "TRADING_CALENDAR_NOT_CERTIFIED",
            "last_observed": {"date": last.effective_date.isoformat(),
                              "value": str(last.price), "currency": last.currency,
                              "price_basis": last.price_basis,
                              "acquired_at": last.acquired_at.isoformat(), "source": last.source},
            "history": [{"date": item.effective_date.isoformat(), "value": str(item.price)}
                        for item in ordered],
            "price_change": change, "technical": technical,
            "portfolio_valuation_authority": False}
