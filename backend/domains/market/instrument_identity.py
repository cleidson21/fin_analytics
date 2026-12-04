"""IDT temporal instrument-to-issuer resolution from explicit documentary evidence.

This core does not search by name, infer ticker history, or persist unapproved
links. Production evidence must arrive through a governed, audited import.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal


@dataclass(frozen=True)
class InstrumentLinkEvidence:
    market: str
    symbol: str
    issuer_cnpj: str
    issuer_cvm_code: str | None
    isin: str | None
    valid_from: date
    valid_through: date | None
    source: str
    source_reference: str
    acquired_at: datetime
    version: str
    confirmation: Literal["CONFIRMED", "UNREVIEWED"]


def resolve_instrument(market: str, symbol: str, as_of: date,
                       evidence: tuple[InstrumentLinkEvidence, ...]) -> dict:
    """Resolve only exact instrument and valid interval; conflicting issuers stay ambiguous."""
    applicable = tuple(row for row in evidence
                       if row.market == market and row.symbol == symbol
                       and row.valid_from <= as_of
                       and (row.valid_through is None or as_of <= row.valid_through))
    confirmed = tuple(row for row in applicable if row.confirmation == "CONFIRMED"
                      and row.source and row.source_reference and row.version)
    issuers = {(row.issuer_cnpj, row.issuer_cvm_code) for row in confirmed}
    state = "INDETERMINATE" if not confirmed else "AMBIGUOUS" if len(issuers) != 1 else "CONFIRMED"
    return {"state": state, "market": market, "symbol": symbol,
            "as_of": as_of.isoformat(),
            "issuer_cnpj": next(iter(issuers))[0] if state == "CONFIRMED" else None,
            "issuer_cvm_code": next(iter(issuers))[1] if state == "CONFIRMED" else None,
            "evidence_count": len(confirmed), "unreviewed_count": len(applicable) - len(confirmed),
            "methodology": "IDT_EXACT_TEMPORAL_DOCUMENTARY_V1"}
