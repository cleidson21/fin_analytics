"""Owner-scoped read model over admitted Data Hub observed facts (read-only, Decimal-exact).

These facts are evidence with provenance. They are intentionally NOT inputs of the budget, balance or
dashboard engines (those consume the certified Pierre ledger); reports here are separate and
labelled by their source so no figure can be double counted.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domains.data_hub.confirmation_service import ensure_data_hub_schema
from backend.domains.data_hub.contracts import DataHubError, DataHubErrorCode
from backend.domains.data_hub.ledger_identity import decimal_or_none, make_account_key, owner_key
from backend.domains.data_hub.models import DataHubObservedEntryModel

_MAX_PAGE = 500


def _serialize(row: DataHubObservedEntryModel) -> dict[str, Any]:
    return {
        "entry_id": row.id,
        "account_link_id": row.account_link_id,
        "canonical_account_id": make_account_key(row.canonical_provider, row.canonical_external_id),
        "source_namespace": row.source_namespace,
        "institution_code": row.institution_code,
        "external_account_id": row.external_account_id,
        "fitid": row.fitid,
        "entry_type": row.entry_type,
        "amount": row.amount_decimal_text,
        "currency": row.currency,
        "effective_date": row.effective_date,
        "competence_month": row.competence_month,
        "description": row.description,
        "matched_reference": row.matched_reference,
        "provenance": {
            "run_id": row.run_id,
            "document_sha256": row.document_sha256,
            "parser_id": row.parser_id,
            "parser_version": row.parser_version,
            "preview_digest": row.preview_digest,
            "decision_id": row.decision_id,
            "admitted_at": row.admitted_at,
        },
        "authority": "OBSERVED_FROM_GOVERNED_DOCUMENT",
        "in_certified_ledger": False,
    }


def list_observed_entries(
    db: Session,
    *,
    owner_id: UUID,
    link_id: str | None = None,
    competence_month: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    ensure_data_hub_schema(db)
    if not 1 <= limit <= _MAX_PAGE or offset < 0:
        raise DataHubError(DataHubErrorCode.DECISION_INVALID, status_code=422)
    stmt = select(DataHubObservedEntryModel).where(
        DataHubObservedEntryModel.owner_id == owner_key(owner_id)
    )
    if link_id:
        stmt = stmt.where(DataHubObservedEntryModel.account_link_id == link_id)
    if competence_month:
        stmt = stmt.where(DataHubObservedEntryModel.competence_month == competence_month)
    rows = db.execute(
        stmt.order_by(
            DataHubObservedEntryModel.effective_date.desc(), DataHubObservedEntryModel.id.asc()
        )
    ).scalars().all()
    page = rows[offset : offset + limit]
    return {
        "contract": "DATA_HUB_OBSERVED_ENTRIES.v1",
        "items": [_serialize(r) for r in page],
        "total": len(rows),
        "limit": limit,
        "offset": offset,
    }


def observed_summary(db: Session, *, owner_id: UUID) -> dict[str, Any]:
    """Exact per account/month/currency totals; inflow + outflow always equals net."""
    ensure_data_hub_schema(db)
    rows = db.execute(
        select(DataHubObservedEntryModel).where(DataHubObservedEntryModel.owner_id == owner_key(owner_id))
    ).scalars().all()
    buckets: dict[tuple[str, str, str], dict[str, Decimal | int]] = defaultdict(
        lambda: {"inflow": Decimal("0"), "outflow": Decimal("0"), "count": 0}
    )
    for row in rows:
        amount = decimal_or_none(row.amount_decimal_text)
        if amount is None:
            continue
        key = (
            make_account_key(row.canonical_provider, row.canonical_external_id),
            row.competence_month,
            row.currency,
        )
        bucket = buckets[key]
        bucket["inflow" if amount >= 0 else "outflow"] += amount
        bucket["count"] += 1
    items = []
    for (account, month, currency), b in sorted(buckets.items()):
        net = b["inflow"] + b["outflow"]
        items.append({
            "canonical_account_id": account,
            "competence_month": month,
            "currency": currency,
            "inflow": format(b["inflow"], "f"),
            "outflow": format(b["outflow"], "f"),
            "net": format(net, "f"),
            "entry_count": b["count"],
        })
    return {
        "contract": "DATA_HUB_OBSERVED_SUMMARY.v1",
        "authority": "OBSERVED_FROM_GOVERNED_DOCUMENT",
        "in_certified_ledger": False,
        "used_by_budget_or_balance_engines": False,
        "items": items,
        "entry_total": len(rows),
    }
