"""FinAnalytics V4-02B P3 — Complementary Wealth Contracts (Pluggy + MyProfit, V4-04 Foundation).

Governance invariants:
- MyProfit remains the complementary authority for:
  * Brazilian equities and FIIs absent from Pluggy (e.g. Nubank Open Finance / MeuPluggy gaps),
  * Binance / crypto custody,
  * International assets (e.g. Avenue while unverified),
  * Average price / acquisition cost (`average_price`),
  * Historical evolution and dividends/proventos.
- NEVER replaces a previously known position with zero just because one source stopped returning it
  (missing positions are preserved with explicit `MISSING_IN_LATEST_SOURCE_NOT_ZEROED` status).
- NEVER automatically sums potentially duplicated positions across Pluggy and MyProfit
  (overlapping assets on the same custodian + currency are flagged `POTENTIAL_DUPLICATE_REQUIRES_SELECTION`
  and kept distinct without double-counting).
- Incomplete investment coverage NEVER blocks banking/card synchronization.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import re
from typing import Any, Sequence

MYPROFIT_COMPLEMENTARY_DOMAINS: tuple[str, ...] = (
    "EQUITIES_AND_FIIS_MISSING_IN_PLUGGY",
    "BINANCE_CRYPTO",
    "INTERNATIONAL_CUSTODY",
    "COST_BASIS_AND_AVERAGE_PRICE",
    "HISTORICAL_EVOLUTION",
    "DIVIDENDS_AND_PROVENTOS",
)

VALID_POSITION_STATES = frozenset({"ACTIVE", "HISTORICAL", "UNAVAILABLE", "COVERAGE_UNKNOWN"})


def _norm_key(raw: str | None) -> str:
    return re.sub(r"[^A-Z0-9]+", "", (raw or "").strip().upper())


@dataclass(frozen=True)
class ComplementaryPositionContract:
    """Provider-neutral asset identification & provenance contract preparing V4-04."""

    source_namespace: str  # PLUGGY | MYPROFIT
    custodian_institution: str
    asset_identifier: str  # Ticker / ISIN / external code / stable name fallback
    asset_name: str
    asset_class: str  # EQUITY | FII | ETF | BDR | FIXED_INCOME | CRYPTO | INTERNATIONAL | MUTUAL_FUND | OTHER
    currency_code: str
    as_of_date: date
    quantity: Decimal | None = None
    observed_balance: Decimal | None = None
    average_price: Decimal | None = None
    cost_basis_status: str = "UNAVAILABLE_IN_SOURCE"  # AVAILABLE | UNAVAILABLE_IN_SOURCE
    position_state: str = "ACTIVE"  # ACTIVE | HISTORICAL | UNAVAILABLE | COVERAGE_UNKNOWN
    external_record_id: str | None = None
    provenance_authority: str = "EXTERNAL_OBSERVATION"

    def identity_key(self) -> tuple[str, str, str]:
        return (
            _norm_key(self.custodian_institution),
            _norm_key(self.asset_identifier),
            self.currency_code.strip().upper(),
        )


def reconcile_complementary_positions(
    *,
    pluggy_positions: Sequence[ComplementaryPositionContract],
    myprofit_positions: Sequence[ComplementaryPositionContract],
    prior_known_positions: Sequence[ComplementaryPositionContract] = (),
) -> dict[str, Any]:
    """Build a non-double-counting, non-zeroing complementary wealth reconciliation view.

    - Matching `(custodian, asset_identifier, currency)` present in BOTH Pluggy and MyProfit
      are NEVER summed together; they are emitted as a `POTENTIAL_DUPLICATE_REQUIRES_SELECTION`
      conflict preserving both observations and MyProfit's cost basis separately.
    - Previously known positions absent from the latest Pluggy snapshot are NEVER zeroed out;
      they are preserved explicitly as `MISSING_IN_LATEST_SOURCE_NOT_ZEROED`.
    """
    pluggy_by_key: dict[tuple[str, str, str], list[ComplementaryPositionContract]] = {}
    for pos in pluggy_positions:
        pluggy_by_key.setdefault(pos.identity_key(), []).append(pos)

    myprofit_by_key: dict[tuple[str, str, str], list[ComplementaryPositionContract]] = {}
    for pos in myprofit_positions:
        myprofit_by_key.setdefault(pos.identity_key(), []).append(pos)

    all_keys = sorted(set(pluggy_by_key.keys()) | set(myprofit_by_key.keys()))
    entries: list[dict[str, Any]] = []
    potential_duplicates_count = 0
    preserved_missing_count = 0

    for key in all_keys:
        p_rows = pluggy_by_key.get(key, [])
        m_rows = myprofit_by_key.get(key, [])

        if p_rows and m_rows:
            potential_duplicates_count += 1
            entries.append(
                {
                    "identity_key": list(key),
                    "reconciliation_status": "POTENTIAL_DUPLICATE_REQUIRES_SELECTION",
                    "auto_summed": False,
                    "custodian_institution": m_rows[0].custodian_institution,
                    "asset_identifier": m_rows[0].asset_identifier,
                    "currency_code": m_rows[0].currency_code,
                    "pluggy_records": [_serialize_position(r) for r in p_rows],
                    "myprofit_records": [_serialize_position(r) for r in m_rows],
                    "note": (
                        "Ativo presente em Pluggy e MyProfit na mesma custódia/moeda; "
                        "nunca somado automaticamente para evitar dupla contagem."
                    ),
                }
            )
        elif p_rows:
            entries.append(
                {
                    "identity_key": list(key),
                    "reconciliation_status": "OBSERVED_IN_PLUGGY_ONLY",
                    "auto_summed": False,
                    "custodian_institution": p_rows[0].custodian_institution,
                    "asset_identifier": p_rows[0].asset_identifier,
                    "currency_code": p_rows[0].currency_code,
                    "pluggy_records": [_serialize_position(r) for r in p_rows],
                    "myprofit_records": [],
                    "note": (
                        "Posição observada somente via Pluggy; preço médio mantido ausente quando não informado."
                    ),
                }
            )
        else:
            entries.append(
                {
                    "identity_key": list(key),
                    "reconciliation_status": "COMPLEMENTED_BY_MYPROFIT",
                    "auto_summed": False,
                    "custodian_institution": m_rows[0].custodian_institution,
                    "asset_identifier": m_rows[0].asset_identifier,
                    "currency_code": m_rows[0].currency_code,
                    "pluggy_records": [],
                    "myprofit_records": [_serialize_position(r) for r in m_rows],
                    "note": "Posição preservada via MyProfit (fonte complementar).",
                }
            )

    # Preserve previously known positions missing from latest snapshots WITHOUT coercing to zero!
    seen_keys = set(all_keys)
    for prior in prior_known_positions:
        pkey = prior.identity_key()
        if pkey in seen_keys:
            continue
        seen_keys.add(pkey)
        preserved_missing_count += 1
        entries.append(
            {
                "identity_key": list(pkey),
                "reconciliation_status": "MISSING_IN_LATEST_SOURCE_NOT_ZEROED",
                "auto_summed": False,
                "custodian_institution": prior.custodian_institution,
                "asset_identifier": prior.asset_identifier,
                "currency_code": prior.currency_code,
                "last_known_record": _serialize_position(prior),
                "coerced_to_zero": False,
                "note": (
                    "Posição conhecida anteriormente ausente na coleta mais recente; "
                    "mantida preservada sem substituição por zero."
                ),
            }
        )

    return {
        "contract": "FINANALYTICS_V4_COMPLEMENTARY_WEALTH_RECONCILIATION.v1",
        "full_wealth_engine_phase": "V4-04",
        "blocks_banking_sync": False,
        "myprofit_complementary_domains": list(MYPROFIT_COMPLEMENTARY_DOMAINS),
        "summary": {
            "total_unique_assets": len(entries),
            "potential_duplicates_count": potential_duplicates_count,
            "preserved_missing_without_zeroing_count": preserved_missing_count,
            "auto_summed_duplicates": 0,
        },
        "entries": entries,
    }


def _serialize_position(pos: ComplementaryPositionContract) -> dict[str, Any]:
    return {
        "source_namespace": pos.source_namespace,
        "custodian_institution": pos.custodian_institution,
        "asset_identifier": pos.asset_identifier,
        "asset_name": pos.asset_name,
        "asset_class": pos.asset_class,
        "currency_code": pos.currency_code,
        "as_of_date": pos.as_of_date.isoformat(),
        "quantity": format(pos.quantity, "f") if pos.quantity is not None else None,
        "observed_balance": format(pos.observed_balance, "f") if pos.observed_balance is not None else None,
        "average_price": format(pos.average_price, "f") if pos.average_price is not None else None,
        "cost_basis_status": pos.cost_basis_status,
        "position_state": pos.position_state,
        "external_record_id": pos.external_record_id,
        "provenance_authority": pos.provenance_authority,
    }
