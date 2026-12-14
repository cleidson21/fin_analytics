"""MyProfit source observations, separate from certified portfolio valuation."""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel


def _number(value):
    try:
        number = Decimal(str(value))
        return number if number.is_finite() and number >= 0 else None
    except (TypeError, ValueError, InvalidOperation):
        return None


def read_observed_composition(db: Session, owner_id: UUID, as_of: date, top_n: int = 5) -> dict:
    """Read one confirmed source file; weights refer only to its covered rows."""
    SingleTenantUserScopeGuard().resolve(db, owner_id)
    owner = UUID(str(owner_id))
    runs = db.execute(select(SyncLogModel).where(
        func.lower(SyncLogModel.user_id).in_((str(owner), owner.hex)),
        SyncLogModel.provider == ProviderType.MYPROFIT_ATIVOS,
        SyncLogModel.status == SyncStatus.SUCCESS,
    )).scalars().all()
    candidates = []
    for run in runs:
        meta = run.provider_metadata if isinstance(run.provider_metadata, dict) else {}
        ref = meta.get("confirmed_reference_date") or (meta.get("confirmation") or {}).get("reference_date")
        account = meta.get("confirmed_account_id") or (meta.get("confirmation") or {}).get("account_id")
        try:
            parsed = date.fromisoformat(ref)
        except (TypeError, ValueError):
            continue
        if parsed <= as_of and account:
            candidates.append((parsed, run.start_time, run.id, account, run, meta))
    if not candidates:
        return {"state": "UNAVAILABLE", "reason": "NO_CONFIRMED_SOURCE_SNAPSHOT",
                "authority": "SOURCE_OBSERVED", "certified_10_5_b": False}
    if len({item[3] for item in candidates}) != 1:
        return {"state": "BLOCKED", "reason": "MULTIPLE_PORTFOLIO_SCOPES",
                "authority": "SOURCE_OBSERVED", "certified_10_5_b": False}
    reference, _, _, account, run, meta = max(candidates, key=lambda item: item[:3])
    owned_run_ids = {item[4].id for item in candidates}
    source_hash = meta.get("source_sha256")
    rows = meta.get("staging_rows")
    if (not isinstance(source_hash, str) or re.fullmatch(r"[0-9a-f]{64}", source_hash) is None
            or not isinstance(rows, list) or not rows):
        return {"state": "BLOCKED", "reason": "SOURCE_EVIDENCE_INCOMPLETE",
                "authority": "SOURCE_OBSERVED", "certified_10_5_b": False}
    positions = db.execute(select(PositionSnapshotModel, AssetModel).join(
        AssetModel, PositionSnapshotModel.asset_id == AssetModel.id).where(
        PositionSnapshotModel.account_id == account,
        PositionSnapshotModel.reference_date == reference.isoformat(),
    )).all()
    by_label = defaultdict(list)
    for position, asset in positions:
        by_label[asset.ticker].append((position, asset))
    included = []
    excluded = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            return {"state": "BLOCKED", "reason": "STAGING_INVALID",
                    "authority": "SOURCE_OBSERVED", "certified_10_5_b": False}
        label = row.get("ticker")
        value = _number(row.get("total_atual"))
        currency = row.get("moeda_apresentacao_fonte")
        matches = by_label.get(label, [])
        if not label or label in seen or len(matches) != 1:
            return {"state": "BLOCKED", "reason": "POSITION_IDENTITY_AMBIGUOUS",
                    "authority": "SOURCE_OBSERVED", "certified_10_5_b": False}
        seen.add(label)
        position, asset = matches[0]
        if position.run_id not in owned_run_ids or position.source_type != ProviderType.MYPROFIT_ATIVOS.value:
            return {"state": "BLOCKED", "reason": "POSITION_PROVENANCE_INVALID",
                    "authority": "SOURCE_OBSERVED", "certified_10_5_b": False}
        quantity = _number(row.get("quantity"))
        # RDB may use an approved synthetic unit in the stored position.
        if quantity is not None and position.quantity != quantity and str(row.get("sector", "")).upper() != "RDB":
            excluded.append({"source_line_no": row.get("source_line_no"), "reason": "QUANTITY_MISMATCH"})
        elif value is None or currency is None:
            excluded.append({"source_line_no": row.get("source_line_no"), "reason": "VALUE_OR_CURRENCY_UNPROVEN"})
        else:
            included.append({"asset_id": asset.id, "source_label": label,
                             "asset_class": asset.asset_class, "value": value,
                             "currency": currency, "source_line_no": row.get("source_line_no")})
    currencies = {item["currency"] for item in included}
    if not included:
        return {"state": "UNAVAILABLE", "reason": "NO_ELIGIBLE_SOURCE_VALUES",
                "authority": "SOURCE_OBSERVED", "certified_10_5_b": False,
                "coverage": {"included": 0, "source_rows": len(rows), "excluded": len(excluded)},
                "excluded": excluded}
    if len(currencies) != 1:
        return {"state": "BLOCKED", "reason": "NO_HOMOGENEOUS_PRESENTATION_CURRENCY",
                "authority": "SOURCE_OBSERVED", "certified_10_5_b": False,
                "coverage": {"included": len(included), "source_rows": len(rows), "excluded": len(excluded)}}
    currency = next(iter(currencies))
    subtotal = sum((item["value"] for item in included), Decimal(0))
    by_class = defaultdict(Decimal)
    for item in included:
        by_class[item["asset_class"]] += item["value"]
    def share(value):
        return format(value * Decimal(100) / subtotal, "f") if subtotal > 0 else None
    ordered = sorted(included, key=lambda item: (-item["value"], item["asset_id"]))
    # This is a concentration of the covered source observations only. Fewer
    # than five eligible positions means the entire observed subtotal is Top 5.
    top5_value = sum((item["value"] for item in ordered[:5]), Decimal(0))
    return {"state": "AVAILABLE" if len(included) == len(rows) else "PARTIAL",
            "authority": "SOURCE_OBSERVED", "derived_authority": "INTERNAL_DERIVED",
            "certified_10_5_b": False, "account_id": account, "run_id": run.id,
            "source_sha256": source_hash, "reference_date": reference.isoformat(),
            "reference_kind": "DECLARED_OR_SOURCE_NOT_CERTIFIED",
            "export_scope": (meta.get("declarations") or {}).get("export_scope"),
            "currency": currency, "denominator": "COVERED_SOURCE_ROWS_ONLY",
            "coverage": {"included": len(included), "source_rows": len(rows), "excluded": len(excluded)},
            "observed_subtotal": format(subtotal, "f"), "excluded": excluded,
            "top5_concentration_percent": share(top5_value),
            "by_class": [{"asset_class": key, "value": format(value, "f"), "share_percent": share(value)}
                         for key, value in sorted(by_class.items())],
            "top_positions": [{"asset_id": item["asset_id"], "source_label": item["source_label"],
                               "asset_class": item["asset_class"], "value": format(item["value"], "f"),
                               "share_percent": share(item["value"])} for item in ordered[:top_n]]}
