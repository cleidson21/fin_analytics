"""R3-G public instrument facts, independent of private portfolio positions."""
from __future__ import annotations

from backend.application.services.market_radar_read import read_market_radar
from backend.integrations.brapi.provider import ADMITTED_SYMBOLS, BrapiHistory


def read_public_asset(market: str, symbol: str, result: BrapiHistory) -> dict:
    """Compose admitted adjusted closes without inventing current quotes or issuer links."""
    if market != "B3" or symbol not in ADMITTED_SYMBOLS:
        raise ValueError("PUBLIC_INSTRUMENT_NOT_ADMITTED")
    observations = result.observations if result.state == "AVAILABLE" else ()
    radar = read_market_radar(market=market, symbol=symbol, observations=observations,
                              source_admitted=True)
    last = radar["last_observed"]
    return {
        "contract": "PUBLIC_ASSET_R3_G.v1",
        "identity": {"market": market, "symbol": symbol, "state": "ADMITTED_FOR_BRAPI_ADJUSTED_CLOSE"},
        "quote": {"state": "NOT_ADMITTED", "value": None,
                  "reason": "CURRENT_QUOTE_FIELD_NOT_ADMITTED"},
        "history": {"state": "OBSERVED" if last else "UNAVAILABLE",
                    "provider_state": result.state, "reason": result.reason,
                    "period": result.requested_range, "price_basis": "ADJUSTED",
                    "currency": last["currency"] if last else None,
                    "last_observed": last, "points": radar["history"],
                    "observed_sessions": len(observations),
                    "known_gaps": sum(bool(row.known_session_gap_before) for row in observations),
                    "coverage": "OBSERVED_SESSIONS_ONLY" if observations else "NONE",
                    "freshness": "UNKNOWN",
                    "freshness_reason": "TRADING_CALENDAR_NOT_CERTIFIED" if last else "NO_ELIGIBLE_OBSERVATION",
                    "acquisition_health": "UNKNOWN"},  # Cache may have served the observation.
        "technical": radar["technical"],
        "fundamentals": {"state": "NOT_LINKED", "reason": "POINT_IN_TIME_ISSUER_LINK_NOT_CERTIFIED"},
        "private_position": {"state": "NOT_INCLUDED", "reason": "PUBLIC_READ_INDEPENDENT_OF_PORTFOLIO"},
        "provenance": {"provider": "BRAPI_FREE", "attribution": "brapi.dev",
                       "observation_source": last["source"] if last else None,
                       "acquired_at": last["acquired_at"] if last else None},
        "portfolio_valuation_authority": False,
    }
