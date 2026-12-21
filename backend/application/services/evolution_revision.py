"""D1 review of whole, comparable MyProfit Evolution monthly observations."""
from __future__ import annotations

from datetime import date
from hashlib import sha256
import json
import re
from uuid import UUID

from sqlalchemy import select, text

from backend.application.services.myprofit_import_assessment import EVOLUTION_FIELDS, _decimal, _stored_match
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.infrastructure.persistence.models.wealth.evolution_regularization import MyProfitEvolutionEvidenceBindingModel
from backend.integrations.myprofit.parser import explicit_currency


def digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str,
                             separators=(",", ":")).encode()).hexdigest()


def snapshot_values(snapshot: PortfolioSnapshotModel) -> dict:
    return {**{field: str(getattr(snapshot, field)) if getattr(snapshot, field) is not None else None
               for field in EVOLUTION_FIELDS},
            "account_id": snapshot.account_id, "reference_month": snapshot.reference_month,
            "run_id": snapshot.run_id, "source_type": snapshot.source_type,
            "updated_at": snapshot.updated_at.isoformat() if snapshot.updated_at else None}


def source_values(row: dict, account_id: str, run_id: str) -> dict:
    return {**{field: str(_decimal(row.get(field))) if _decimal(row.get(field)) is not None else None
               for field in EVOLUTION_FIELDS},
            "account_id": account_id, "reference_month": row["reference_month"],
            "run_id": run_id, "source_type": ProviderType.MYPROFIT_EVOLUCAO.value}


def presentation_currency(row: dict) -> str | None:
    value = row.get("moeda_apresentacao_fonte")
    if value is None:
        value = explicit_currency((row.get("monetary_source_text") or {}).get("patrimonio") or "")
    return value if value in {"BRL", "USD", "EUR"} else None


def _valid_hash(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


async def assess_evolution_revisions(session, log: SyncLogModel, account_id: str,
                                     assessment: dict, owner_id: UUID) -> dict:
    """Add review identity only where both entire monthly versions are comparable."""
    result = dict(assessment)
    items = [dict(item) for item in assessment["items"]]
    source_meta = log.provider_metadata if isinstance(log.provider_metadata, dict) else {}
    source_hash = source_meta.get("source_sha256")
    source_scope = (source_meta.get("declarations") or {}).get("export_scope")
    source_baseline = source_meta.get("observed_baseline") or {}
    if not source_scope and source_baseline.get("account_id") == account_id:
        source_scope = source_baseline.get("export_scope_declaration")
    binding_ready = (await session.execute(text(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='myprofit_evolution_evidence_bindings'"
    ))).first() is not None
    bindings: dict[str, MyProfitEvolutionEvidenceBindingModel | None] = {}

    async def bound(run: SyncLogModel | None):
        if not binding_ready or run is None:
            return None
        if run.id not in bindings:
            bindings[run.id] = (await session.execute(select(MyProfitEvolutionEvidenceBindingModel).where(
                MyProfitEvolutionEvidenceBindingModel.run_id == run.id))).scalar_one_or_none()
        value = bindings[run.id]
        metadata = run.provider_metadata if isinstance(run.provider_metadata, dict) else {}
        if (value is None or value.owner_id != UUID(str(owner_id)) or value.account_id != account_id
                or value.staging_digest != digest(metadata.get("staging_rows"))
                or (metadata.get("source_sha256") is not None
                    and value.file_sha256 != metadata.get("source_sha256"))):
            return None
        return value

    source_binding = await bound(log)
    if source_binding is not None:
        source_hash = source_binding.file_sha256
        source_scope = source_binding.export_scope_declaration
    if binding_ready and (not source_scope or any(
            not (presentation_currency(row) or (source_binding.presentation_currency_observed
                                                if source_binding else None))
            for row in source_meta.get("staging_rows", []) if isinstance(row, dict))):
        result["state"] = "BLOCKED"
        result["source_evidence_state"] = "D7_EVIDENCE_BINDING_REQUIRED"
    rows = {row.get("source_line_no"): row for row in source_meta.get("staging_rows", [])
            if isinstance(row, dict)}
    destination = []
    for item in items:
        if item["status"] != "CONFLICT" or item.get("reason") != "MONTHLY_VALUES_DIFFER":
            continue
        month = item["label"]
        record = (await session.execute(select(PortfolioSnapshotModel).where(
            PortfolioSnapshotModel.account_id == account_id,
            PortfolioSnapshotModel.reference_month == month))).scalar_one_or_none()
        row = rows.get(item["source_line_no"])
        prior = (await session.execute(select(SyncLogModel).where(
            SyncLogModel.id == record.run_id))).scalar_one_or_none() if record and record.run_id else None
        prior_meta = prior.provider_metadata if prior and isinstance(prior.provider_metadata, dict) else {}
        prior_binding = await bound(prior)
        prior_rows = [value for value in prior_meta.get("staging_rows", [])
                      if isinstance(value, dict) and value.get("reference_month") == month]
        prior_scope = (prior_meta.get("declarations") or {}).get("export_scope")
        prior_hash = prior_meta.get("source_sha256")
        prior_baseline = prior_meta.get("observed_baseline") or {}
        if prior_baseline.get("account_id") == account_id:
            prior_scope = prior_scope or prior_baseline.get("export_scope_declaration")
            prior_hash = prior_hash or prior_baseline.get("source_sha256")
        source_currency = presentation_currency(row or {})
        prior_currency = presentation_currency(prior_rows[0]) if len(prior_rows) == 1 else None
        if prior_baseline.get("account_id") == account_id:
            prior_currency = prior_currency or prior_baseline.get("presentation_currency_observed")
        if source_binding is not None:
            source_currency = source_binding.presentation_currency_observed
        if prior_binding is not None:
            prior_scope = prior_binding.export_scope_declaration
            prior_hash = prior_binding.file_sha256
            prior_currency = prior_binding.presentation_currency_observed
        try:
            prior_owner = UUID(str(prior.user_id)) if prior else None
        except (TypeError, ValueError):
            prior_owner = None
        prior_matches_active = bool(record and len(prior_rows) == 1 and all(
            _stored_match(getattr(record, field), prior_rows[0].get(field),
                          2 if field in {"patrimonio", "compras", "vendas", "op_finalizadas", "proventos"} else 4)
            in {"EXACT", "STORAGE_PRECISION"} for field in EVOLUTION_FIELDS))
        if (not record or not row or not prior or prior_owner != UUID(str(owner_id))
                or prior.provider != ProviderType.MYPROFIT_EVOLUCAO or prior.status != SyncStatus.SUCCESS
                or not prior_matches_active or not _valid_hash(source_hash) or not _valid_hash(prior_hash)
                or not source_scope or not prior_scope or source_scope != prior_scope
                or not source_currency or source_currency != prior_currency
                or month > date.today().strftime("%Y-%m")):
            item["reason"] = "EVOLUTION_VERSIONS_NOT_COMPARABLE"
            item["review_eligible"] = False
            continue
        before = snapshot_values(record)
        after = source_values(row, account_id, log.id)
        destination.append((month, before, after, prior_hash, source_hash,
                            source_scope, source_currency, record.updated_at))
        item["review_eligible"] = True
        item["previous_run_id"] = prior.id
        item["presentation_currency"] = source_currency
        item["export_scope"] = source_scope
        item["period_state"] = ("OPEN_MONTH" if month == date.today().strftime("%Y-%m")
                                else "CLOSED_MONTH")
    result["items"] = items
    result["revision"] = digest({"contract": "MYPROFIT_EVOLUTION_REVIEW.v1",
                                 "source_run_id": log.id, "source_sha256": source_hash,
                                 "account_id": account_id, "staging_rows": source_meta.get("staging_rows"),
                                 "destination": destination})
    for item in items:
        if item.get("review_eligible"):
            item["decision_fingerprint"] = digest({"revision": result["revision"],
                "source_line_no": item["source_line_no"], "reference_month": item["label"],
                "previous_run_id": item["previous_run_id"], "comparison": item["comparison"]})
    return result


def resolve_evolution_decisions(assessment: dict, decisions: list[dict], *,
                                expected_revision: str | None, acknowledge: bool) -> dict:
    if not acknowledge or not expected_revision or expected_revision != assessment.get("revision"):
        raise ValueError("EVOLUTION_REVIEW_STALE_OR_UNACKNOWLEDGED")
    conflicts = {item["source_line_no"]: item for item in assessment["items"]
                 if item["status"] == "CONFLICT"}
    if len(decisions) != len(conflicts):
        raise ValueError("EVOLUTION_REVIEW_INCOMPLETE")
    seen = set()
    approved = []
    for decision in decisions:
        line = decision["source_line_no"]
        item = conflicts.get(line)
        reason = decision["reason"].strip()
        if (line in seen or item is None or not item.get("review_eligible")
                or decision["decision_fingerprint"] != item.get("decision_fingerprint")
                or decision["action"] not in {"KEEP_EXISTING", "ADMIT_SOURCE"}
                or not reason or len(reason) > 500):
            raise ValueError("EVOLUTION_REVIEW_INELIGIBLE_OR_STALE")
        seen.add(line)
        approved.append({"source_line_no": line, "reference_month": item["label"],
                         "decision_fingerprint": item["decision_fingerprint"],
                         "action": decision["action"], "reason": reason})
    result = dict(assessment)
    result["state"] = "READY"
    result["review_decisions"] = sorted(approved, key=lambda item: item["source_line_no"])
    result["decision_digest"] = digest({"revision": expected_revision,
                                        "decisions": result["review_decisions"]})
    return result
