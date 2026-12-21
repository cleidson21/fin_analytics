"""D7: verified legacy evidence and explicit, non-equivalent observed baselines.

No original file bytes are persisted. All previews are recomputed under the
confirmation write lock; the old monthly observations remain in append-only rows.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from hashlib import sha256
import json
import re
from uuid import UUID, uuid4

from sqlalchemy import select, text

from backend.application.services.evolution_revision import (
    digest, presentation_currency, snapshot_values, source_values,
)
from backend.application.services.myprofit_import_assessment import EVOLUTION_FIELDS, _decimal, _stored_match
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.evolution_regularization import (
    MyProfitEvolutionEvidenceBindingModel, PortfolioEvolutionBaselineRowModel,
)
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.integrations.myprofit.parser import MyProfitParser

MAX_EVIDENCE_BYTES = 5 * 1024 * 1024
MONEY_FIELDS = frozenset({"patrimonio", "compras", "vendas", "op_finalizadas", "proventos"})


class EvolutionRegularizationError(ValueError):
    def __init__(self, code: str, status_code: int = 422):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


async def require_d7_schema(session) -> None:
    tables = {name for (name,) in (await session.execute(text(
        "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
        "('myprofit_evolution_evidence_bindings','portfolio_evolution_baseline_rows')"
    ))).all()}
    if len(tables) != 2:
        raise EvolutionRegularizationError("D7_SCHEMA_PENDING", 409)


def _owner(log: SyncLogModel, owner_id: UUID) -> None:
    try:
        if UUID(str(log.user_id)) != UUID(str(owner_id)):
            raise EvolutionRegularizationError("D7_OWNER_MISMATCH", 403)
    except (TypeError, ValueError) as error:
        if isinstance(error, EvolutionRegularizationError):
            raise
        raise EvolutionRegularizationError("D7_OWNER_MISMATCH", 403) from error


def _validated_file(log: SyncLogModel, file_bytes: bytes, export_scope: str,
                    currency: str) -> dict:
    if not file_bytes or len(file_bytes) > MAX_EVIDENCE_BYTES:
        raise EvolutionRegularizationError("D7_FILE_SIZE_INVALID", 413)
    if not isinstance(export_scope, str) or not export_scope.strip() or len(export_scope.strip()) > 160:
        raise EvolutionRegularizationError("D7_EXPORT_SCOPE_REQUIRED")
    if currency not in {"BRL", "USD", "EUR"}:
        raise EvolutionRegularizationError("D7_PRESENTATION_CURRENCY_INVALID")
    if log.provider != ProviderType.MYPROFIT_EVOLUCAO:
        raise EvolutionRegularizationError("D7_EVOLUTION_ONLY", 409)
    metadata = log.provider_metadata if isinstance(log.provider_metadata, dict) else {}
    recorded_hash = metadata.get("source_sha256")
    file_hash = sha256(file_bytes).hexdigest()
    if recorded_hash is not None and (not isinstance(recorded_hash, str)
                                      or not re.fullmatch(r"[0-9a-f]{64}", recorded_hash)
                                      or recorded_hash != file_hash):
        raise EvolutionRegularizationError("D7_FILE_HASH_MISMATCH", 409)
    prior_scope = (metadata.get("declarations") or {}).get("export_scope")
    if prior_scope and prior_scope != export_scope.strip():
        raise EvolutionRegularizationError("D7_DECLARED_SCOPE_MISMATCH", 409)
    staging = metadata.get("staging_rows") or []
    if not isinstance(staging, list) or not staging:
        raise EvolutionRegularizationError("D7_STAGING_INCOMPLETE", 409)
    try:
        parsed, report = MyProfitParser(file_bytes).parse_evolucao()
    except (UnicodeError, ValueError) as error:
        raise EvolutionRegularizationError("D7_DOCUMENT_PARSE_INVALID") from error
    if (report.get("errors") or report.get("warnings") or
            report.get("total_rows") != len(parsed) or len(parsed) != len(staging)):
        raise EvolutionRegularizationError("D7_DOCUMENT_COVERAGE_INCOMPLETE", 409)
    by_month = {}
    for row in parsed:
        month = row.get("reference_month")
        if (not isinstance(month, str) or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month)
                or month in by_month or month > date.today().strftime("%Y-%m")
                or presentation_currency(row) != currency):
            raise EvolutionRegularizationError("D7_DOCUMENT_IDENTITY_OR_CURRENCY_INVALID", 409)
        by_month[month] = row
    staged_by_month = {row.get("reference_month"): row for row in staging if isinstance(row, dict)}
    if len(staged_by_month) != len(staging) or set(by_month) != set(staged_by_month):
        raise EvolutionRegularizationError("D7_STAGING_IDENTITY_MISMATCH", 409)
    for month, row in by_month.items():
        staged = staged_by_month[month]
        if row.get("source_line_no") != staged.get("source_line_no"):
            raise EvolutionRegularizationError("D7_STAGING_LINE_MISMATCH", 409)
        if any(_stored_match(row.get(field), staged.get(field),
                             2 if field in MONEY_FIELDS else 4) not in {"EXACT", "STORAGE_PRECISION"}
               for field in EVOLUTION_FIELDS):
            raise EvolutionRegularizationError("D7_STAGING_VALUES_MISMATCH", 409)
    return {"file_sha256": file_hash, "recorded_sha256": recorded_hash,
            "export_scope": export_scope.strip(), "presentation_currency": currency,
            "staging_digest": digest(staging), "rows": by_month}


async def preview_evidence_binding(session, log: SyncLogModel, owner_id: UUID,
                                   account_id: str, file_bytes: bytes,
                                   export_scope: str, currency: str) -> dict:
    await require_d7_schema(session)
    _owner(log, owner_id)
    evidence = _validated_file(log, file_bytes, export_scope, currency)
    if log.status not in {SyncStatus.RUNNING, SyncStatus.SUCCESS}:
        raise EvolutionRegularizationError("D7_RUN_NOT_REVIEWABLE", 409)
    active = (await session.execute(select(PortfolioSnapshotModel).where(
        PortfolioSnapshotModel.account_id == account_id))).scalars().all()
    if log.status == SyncStatus.SUCCESS:
        owned = {row.reference_month: row for row in active if row.run_id == log.id}
        if not owned:
            raise EvolutionRegularizationError("D7_ACTIVE_ORIGIN_NOT_FOUND", 409)
        for month, snapshot in owned.items():
            row = evidence["rows"].get(month)
            if row is None or any(_stored_match(getattr(snapshot, field), row.get(field),
                                                2 if field in MONEY_FIELDS else 4)
                                  not in {"EXACT", "STORAGE_PRECISION"} for field in EVOLUTION_FIELDS):
                raise EvolutionRegularizationError("D7_ACTIVE_ORIGIN_MISMATCH", 409)
    elif any(row.run_id == log.id for row in active):
        raise EvolutionRegularizationError("D7_UNCONFIRMED_RUN_HAS_FINANCIAL_ROWS", 409)
    existing = (await session.execute(select(MyProfitEvolutionEvidenceBindingModel).where(
        MyProfitEvolutionEvidenceBindingModel.run_id == log.id))).scalar_one_or_none()
    identity = {"run_id": log.id, "owner_id": str(owner_id), "account_id": account_id,
                "file_sha256": evidence["file_sha256"], "recorded_sha256": evidence["recorded_sha256"],
                "export_scope_declaration": evidence["export_scope"],
                "presentation_currency_observed": currency,
                "staging_digest": evidence["staging_digest"]}
    if existing and any(str(getattr(existing, key)) != str(value) for key, value in identity.items()):
        raise EvolutionRegularizationError("D7_BINDING_ALREADY_DIFFERENT", 409)
    return {"contract": "MYPROFIT_EVOLUTION_EVIDENCE_BINDING.v1", "state": "READY",
            "run_id": log.id, "account_id": account_id, "source_rows": len(evidence["rows"]),
            "recorded_sha256": evidence["recorded_sha256"],
            "independently_recalculated_sha256": evidence["file_sha256"],
            "export_scope": {"value": evidence["export_scope"], "authority": "DECLARED"},
            "presentation_currency": {"value": currency, "authority": "DOCUMENT_OBSERVED"},
            "previously_bound": existing is not None, "digest": digest(identity)}


async def bind_evidence(session, log: SyncLogModel, owner_id: UUID, account_id: str,
                        file_bytes: bytes, export_scope: str, currency: str,
                        expected_digest: str) -> dict:
    result = await preview_evidence_binding(session, log, owner_id, account_id,
                                            file_bytes, export_scope, currency)
    if expected_digest != result["digest"]:
        raise EvolutionRegularizationError("D7_EVIDENCE_PREVIEW_STALE", 409)
    if result["previously_bound"]:
        return {**result, "already_bound": True}
    metadata = log.provider_metadata or {}
    session.add(MyProfitEvolutionEvidenceBindingModel(
        id=str(uuid4()), run_id=log.id, owner_id=owner_id, actor_id=owner_id,
        account_id=account_id, file_sha256=result["independently_recalculated_sha256"],
        recorded_sha256=result["recorded_sha256"],
        export_scope_declaration=export_scope.strip(), presentation_currency_observed=currency,
        staging_digest=digest(metadata["staging_rows"]),
        bound_at=datetime.now(timezone.utc).isoformat(),
    ))
    return {**result, "already_bound": False}


async def preview_observed_baseline(session, log: SyncLogModel, owner_id: UUID,
                                    account_id: str, file_bytes: bytes, export_scope: str,
                                    currency: str, reason: str) -> dict:
    await require_d7_schema(session)
    _owner(log, owner_id)
    if log.status != SyncStatus.RUNNING:
        raise EvolutionRegularizationError("D7_RUN_NOT_AWAITING_REVIEW", 409)
    if not reason.strip() or len(reason.strip()) > 500:
        raise EvolutionRegularizationError("D7_REASON_REQUIRED")
    evidence = _validated_file(log, file_bytes, export_scope, currency)
    prior = (await session.execute(select(PortfolioSnapshotModel).where(
        PortfolioSnapshotModel.account_id == account_id).order_by(
            PortfolioSnapshotModel.reference_month))).scalars().all()
    prior_by_month = {row.reference_month: row for row in prior}
    if (not prior or len(prior_by_month) != len(prior)
            or set(prior_by_month) != set(evidence["rows"])):
        raise EvolutionRegularizationError("D7_COMPLETE_UNIVERSE_REQUIRED", 409)
    if any(not row.run_id or row.source_type != ProviderType.MYPROFIT_EVOLUCAO.value
           for row in prior):
        raise EvolutionRegularizationError("D7_ACTIVE_ORIGIN_AMBIGUOUS", 409)
    previous_runs = {row.id: row for row in (await session.execute(select(SyncLogModel).where(
        SyncLogModel.id.in_({row.run_id for row in prior})))).scalars().all()}
    try:
        origin_valid = all(
            row.run_id in previous_runs
            and previous_runs[row.run_id].status == SyncStatus.SUCCESS
            and previous_runs[row.run_id].provider == ProviderType.MYPROFIT_EVOLUCAO
            and UUID(str(previous_runs[row.run_id].user_id)) == UUID(str(owner_id))
            for row in prior
        )
    except (TypeError, ValueError):
        origin_valid = False
    if not origin_valid:
        raise EvolutionRegularizationError("D7_ACTIVE_ORIGIN_AMBIGUOUS", 409)
    if any(row.run_id == log.id for row in prior):
        raise EvolutionRegularizationError("D7_UNCONFIRMED_RUN_HAS_FINANCIAL_ROWS", 409)
    effects = []
    for month, before in prior_by_month.items():
        source = evidence["rows"][month]
        changed = [field for field in EVOLUTION_FIELDS
                   if _stored_match(getattr(before, field), source.get(field),
                                    2 if field in MONEY_FIELDS else 4) == "DIFFERENT"]
        effects.append({"reference_month": month, "changed_fields": changed,
                        "before": snapshot_values(before),
                        "after": source_values(source, account_id, log.id)})
    identity = {"contract": "MYPROFIT_OBSERVED_BASELINE.v1", "run_id": log.id,
                "owner_id": str(owner_id), "account_id": account_id,
                "source_sha256": evidence["file_sha256"],
                "staging_digest": evidence["staging_digest"],
                "export_scope_declaration": evidence["export_scope"],
                "presentation_currency_observed": currency, "reason": reason.strip(),
                "effects": effects}
    return {"contract": identity["contract"], "state": "READY", "run_id": log.id,
            "account_id": account_id, "authority": "SOURCE_OBSERVED",
            "reconciled_10_5_b": False, "prior_equivalence_certified": False,
            "recorded_sha256": evidence["recorded_sha256"],
            "independently_recalculated_sha256": evidence["file_sha256"],
            "export_scope": {"value": evidence["export_scope"], "authority": "DECLARED"},
            "presentation_currency": {"value": currency, "authority": "DOCUMENT_OBSERVED"},
            "source_rows": len(effects), "changed_months": sum(bool(item["changed_fields"]) for item in effects),
            "effects": effects, "digest": digest(identity)}


async def admit_observed_baseline(session, log: SyncLogModel, owner_id: UUID,
                                  account_id: str, file_bytes: bytes, export_scope: str,
                                  currency: str, reason: str, expected_digest: str) -> dict:
    if log.status == SyncStatus.SUCCESS:
        _owner(log, owner_id)
        evidence = _validated_file(log, file_bytes, export_scope, currency)
        saved = (log.provider_metadata or {}).get("observed_baseline") or {}
        if (saved.get("digest") == expected_digest and saved.get("account_id") == account_id
                and saved.get("source_sha256") == evidence["file_sha256"]
                and saved.get("export_scope_declaration") == evidence["export_scope"]
                and saved.get("presentation_currency_observed") == currency
                and saved.get("reason") == reason.strip()
                and saved.get("actor_id") == str(owner_id)):
            return {"state": "CONFIRMED", "already_confirmed": True,
                    "transition_id": saved["transition_id"]}
        raise EvolutionRegularizationError("D7_ALREADY_CONFIRMED_DIFFERENTLY", 409)
    preview = await preview_observed_baseline(session, log, owner_id, account_id,
                                              file_bytes, export_scope, currency, reason)
    if expected_digest != preview["digest"]:
        raise EvolutionRegularizationError("D7_BASELINE_PREVIEW_STALE", 409)
    transition_id = str(uuid4())
    now = datetime.now(timezone.utc)
    active_rows = (await session.execute(select(PortfolioSnapshotModel).where(
        PortfolioSnapshotModel.account_id == account_id))).scalars().all()
    active_by_month = {row.reference_month: row for row in active_rows}
    if len(active_by_month) != len(preview["effects"]):
        raise EvolutionRegularizationError("D7_BASELINE_PREVIEW_STALE", 409)
    for item in preview["effects"]:
        month = item["reference_month"]
        before = item["before"]
        after = item["after"]
        session.add(PortfolioEvolutionBaselineRowModel(
            id=str(uuid4()), transition_id=transition_id, owner_id=owner_id, actor_id=owner_id,
            account_id=account_id, reference_month=month, previous_run_id=before["run_id"],
            source_run_id=log.id, source_sha256=preview["independently_recalculated_sha256"],
            export_scope_declaration=export_scope.strip(), presentation_currency_observed=currency,
            before_json=json.dumps(before, sort_keys=True), after_json=json.dumps(after, sort_keys=True),
            effects_digest=expected_digest, reason=reason.strip(), known_at=now.isoformat(),
        ))
        snapshot = active_by_month.get(month)
        if snapshot is None:
            raise EvolutionRegularizationError("D7_BASELINE_PREVIEW_STALE", 409)
        for field in EVOLUTION_FIELDS:
            value = _decimal(after[field])
            setattr(snapshot, field, value)
        snapshot.run_id = log.id
        snapshot.updated_at = now.replace(tzinfo=None)
    metadata = dict(log.provider_metadata or {})
    metadata["confirmed_account_id"] = account_id
    metadata["observed_baseline"] = {"contract": preview["contract"], "digest": expected_digest,
                                     "transition_id": transition_id, "account_id": account_id,
                                     "source_sha256": preview["independently_recalculated_sha256"],
                                     "export_scope_declaration": export_scope.strip(),
                                     "presentation_currency_observed": currency,
                                     "authority": "SOURCE_OBSERVED", "known_at": now.isoformat(),
                                     "actor_id": str(owner_id), "reason": reason.strip()}
    log.provider_metadata = metadata
    log.status = SyncStatus.SUCCESS
    log.end_time = now.replace(tzinfo=None)
    log.updated = preview["changed_months"]
    log.ignored = preview["source_rows"] - preview["changed_months"]
    return {"state": "CONFIRMED", "already_confirmed": False,
            "transition_id": transition_id, "source_rows": preview["source_rows"],
            "changed_months": preview["changed_months"], "authority": "SOURCE_OBSERVED"}
