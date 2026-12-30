from typing import Dict, Any, Optional, List, Literal
from fastapi import APIRouter, Depends, Query, File, UploadFile, Form, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, text
import re
from pathlib import PureWindowsPath
from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime, date, timezone
from uuid import UUID

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.api.dependencies.wealth import require_wealth_scope, require_wealth_when_enabled
from backend.application.services.wealth_scope import CertifiedWealthScope
from backend.application.services.wealth_scope import resolve_wealth_scope, WealthScopeDenied
from backend.core.config import settings
from backend.api.dependencies.ledger_import_history import (
    require_history_for_owned_pierre_runs, require_owned_run, require_pierre_history,
)
from backend.domain.enums.provider_type import ProviderType
from backend.api.dependencies.database import get_db_session
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import CertifiedLedgerScope
from backend.application.use_cases.governance import (
    GetGovernanceDashboardUseCase,
    GetGovernanceImportsUseCase,
    UploadImportUseCase
)
from backend.application.use_cases.confirm_myprofit_ativos import ConfirmMyProfitAtivosSyncUseCase
from backend.application.services.myprofit_import_assessment import assess_myprofit_run, resolve_proventos_exclusions
from backend.application.services.evolution_revision import assess_evolution_revisions, resolve_evolution_decisions
from backend.application.services.evolution_regularization import (
    MAX_EVIDENCE_BYTES, EvolutionRegularizationError, preview_evidence_binding,
    bind_evidence, preview_observed_baseline, admit_observed_baseline,
)
from backend.application.services.governance_pending_read import read_governance_pending
from backend.application.services.myprofit_run_recovery import inspect_myprofit_recovery, RECOVERABLE_TYPES
from backend.application.services.myprofit_correction_read import read_myprofit_correction_impact
from backend.application.services.planning_portfolio_source_resolver import PlanningPortfolioSourceResolver
from backend.application.services.myprofit_owner_scope import owned_myprofit_scope, MyProfitOwnerScopeDenied
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel

router = APIRouter(prefix="/governance", tags=["Governance"])
MAX_MYPROFIT_UPLOAD_BYTES = 5 * 1024 * 1024


async def _d7_file(file: UploadFile) -> bytes:
    data = await file.read(MAX_EVIDENCE_BYTES + 1)
    if not data or len(data) > MAX_EVIDENCE_BYTES:
        raise HTTPException(413, detail={"code": "D7_FILE_SIZE_INVALID"})
    return data


async def _d7_run(session: AsyncSession, run_id: str, owner_id: UUID,
                  account_id: str) -> SyncLogModel:
    log = (await session.execute(select(SyncLogModel).where(SyncLogModel.id == run_id))).scalar_one_or_none()
    require_owned_run(log, owner_id)
    if log.provider != ProviderType.MYPROFIT_EVOLUCAO:
        raise HTTPException(409, detail={"code": "D7_EVOLUTION_ONLY"})
    await _require_canonical_myprofit_account(session, owner_id, account_id, log.provider)
    return log


def _d7_http(error: EvolutionRegularizationError) -> HTTPException:
    return HTTPException(error.status_code, detail={"code": error.code})


@router.post("/imports/{run_id}/evolution-evidence/preview", dependencies=[Depends(require_wealth_when_enabled)])
async def preview_evolution_evidence(
    run_id: str, account_id: str = Form(...), export_scope: str = Form(...),
    presentation_currency: str = Form(...), file: UploadFile = File(...),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    """Reparse recovered original without modifying the historical run."""
    data = await _d7_file(file)
    log = await _d7_run(session, run_id, current_user.id, account_id)
    try:
        return await preview_evidence_binding(session, log, current_user.id, account_id,
                                              data, export_scope, presentation_currency)
    except EvolutionRegularizationError as error:
        raise _d7_http(error) from None


@router.post("/imports/{run_id}/evolution-evidence/confirm", dependencies=[Depends(require_wealth_when_enabled)])
async def confirm_evolution_evidence(
    run_id: str, account_id: str = Form(...), export_scope: str = Form(...),
    presentation_currency: str = Form(...), expected_digest: str = Form(...),
    file: UploadFile = File(...),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    data = await _d7_file(file)
    await session.execute(text("BEGIN IMMEDIATE"))
    try:
        log = await _d7_run(session, run_id, current_user.id, account_id)
        result = await bind_evidence(session, log, current_user.id, account_id,
                                     data, export_scope, presentation_currency, expected_digest)
        await session.commit()
        return result
    except EvolutionRegularizationError as error:
        await session.rollback()
        raise _d7_http(error) from None
    except Exception:
        await session.rollback()
        raise


@router.post("/imports/{run_id}/observed-baseline/preview", dependencies=[Depends(require_wealth_when_enabled)])
async def preview_evolution_baseline(
    run_id: str, account_id: str = Form(...), export_scope: str = Form(...),
    presentation_currency: str = Form(...), reason: str = Form(...),
    file: UploadFile = File(...),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    """Whole-series effects only; no financial mutation or equivalence claim."""
    data = await _d7_file(file)
    log = await _d7_run(session, run_id, current_user.id, account_id)
    try:
        return await preview_observed_baseline(session, log, current_user.id, account_id,
                                               data, export_scope, presentation_currency, reason)
    except EvolutionRegularizationError as error:
        raise _d7_http(error) from None


@router.post("/imports/{run_id}/observed-baseline/confirm", dependencies=[Depends(require_wealth_when_enabled)])
async def confirm_evolution_baseline(
    run_id: str, account_id: str = Form(...), export_scope: str = Form(...),
    presentation_currency: str = Form(...), reason: str = Form(...),
    expected_digest: str = Form(...), acknowledge_no_equivalence: bool = Form(False),
    file: UploadFile = File(...),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    if not acknowledge_no_equivalence:
        raise HTTPException(422, detail={"code": "D7_EXPLICIT_ACK_REQUIRED"})
    data = await _d7_file(file)
    await session.execute(text("BEGIN IMMEDIATE"))
    try:
        log = await _d7_run(session, run_id, current_user.id, account_id)
        result = await admit_observed_baseline(session, log, current_user.id, account_id,
                                               data, export_scope, presentation_currency,
                                               reason, expected_digest)
        await session.commit()
        return result
    except EvolutionRegularizationError as error:
        await session.rollback()
        raise _d7_http(error) from None
    except Exception:
        await session.rollback()
        raise


@router.get("/pending-actions", response_model=Dict[str, Any])
def governance_pending_actions(
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope | CertifiedWealthScope = Depends(require_wealth_scope),
):
    """Owner-scoped review queue; details remain behind their existing APIs."""
    owner = UUID(str(current_user.id))
    logs = scope.db.execute(select(SyncLogModel).where(
        func.lower(SyncLogModel.user_id).in_((str(owner), owner.hex)),
        SyncLogModel.provider.in_((ProviderType.MYPROFIT_ATIVOS,
                                   ProviderType.MYPROFIT_EVOLUCAO,
                                   ProviderType.MYPROFIT_PROVENTOS)),
    )).scalars().all()
    return read_governance_pending(logs, page=page, page_size=page_size)


@router.get("/reconciliation/diagnostics", response_model=Dict[str, Any])
def reconciliation_diagnostics(
    limit: int = Query(20, ge=1, le=50),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """Owned import evidence and documented divergences, without guessed matches."""
    owner = UUID(str(current_user.id))
    logs = scope.db.execute(select(SyncLogModel).where(
        func.lower(SyncLogModel.user_id).in_((str(owner), owner.hex))
    ).order_by(SyncLogModel.start_time.desc()).limit(limit)).scalars().all()
    if any(log.provider == ProviderType.PIERRE for log in logs):
        require_pierre_history(current_user.id)
    items = []
    for log in logs:
        metadata = log.provider_metadata or {}
        decisions = (metadata.get("conflict_resolution") or {}).get("decisions")
        parse_report = metadata.get("parse_report") or {}
        items.append({"run_id": log.id, "source": log.provider.value,
                      "status": log.status.value, "started_at": log.start_time.isoformat(),
                      "rows_reported": parse_report.get("total_rows"),
                      "parse_warning_count": len(parse_report.get("warnings") or []),
                      "documentary_divergence_count": len(decisions) if decisions is not None else None,
                      "divergence_state": "EXCLUDED_FROM_CONFIRMATION" if decisions else
                          ("REVIEW_IN_IMPORT" if log.status == SyncStatus.RUNNING else
                           "NO_DOCUMENTARY_CONFLICT_RECORDED" if log.status in {SyncStatus.SUCCESS, SyncStatus.PARTIAL}
                           and log.provider != ProviderType.PIERRE and metadata.get("confirmation_report") else "NOT_ASSESSED"),
                      "has_source_hash": isinstance(metadata.get("source_sha256"), str)
                          and re.fullmatch(r"[0-9a-f]{64}", metadata["source_sha256"]) is not None})
    return {"contract": "GOVERNANCE_RECONCILIATION_DIAGNOSTIC.v1",
            "items": items, "limit": limit, "scope": "CERTIFIED_OWNER_IMPORT_RUNS",
            "cross_source_matching": "NOT_CONTRACTED",
            "limitations": ["No automatic Pierre-MyProfit matching or financial correction",
                            "Unassessed divergences are unknown, not zero"],
            "evaluated_at": datetime.now(timezone.utc).isoformat()}


class ConflictExclusion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_line_no: int = Field(ge=1)
    decision_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    reason: str = Field(min_length=1, max_length=500)


class EvolutionReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_line_no: int = Field(ge=1)
    decision_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    action: str = Field(pattern=r"^(KEEP_EXISTING|ADMIT_SOURCE)$")
    reason: str = Field(min_length=1, max_length=500)


class ConfirmImportRequest(BaseModel):
    account_id: str
    reference_date: Optional[str] = None  # YYYY-MM-DD
    expected_revision: Optional[str] = Field(None, pattern=r"^[0-9a-f]{64}$")
    conflict_exclusions: List[ConflictExclusion] = Field(default_factory=list)
    acknowledge_partial: bool = False
    expected_decision_digest: Optional[str] = Field(None, pattern=r"^[0-9a-f]{64}$")
    evolution_decisions: List[EvolutionReviewDecision] = Field(default_factory=list)
    acknowledge_evolution_review: bool = False


class ResumeImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    acknowledge_resume: bool


async def _run_financial_row_count(session: AsyncSession, log: SyncLogModel) -> int:
    model = {
        ProviderType.MYPROFIT_ATIVOS: PositionSnapshotModel,
        ProviderType.MYPROFIT_EVOLUCAO: PortfolioSnapshotModel,
        ProviderType.MYPROFIT_PROVENTOS: IncomeEventModel,
    }.get(log.provider)
    if model is None:
        return 0
    return (await session.execute(select(func.count()).select_from(model).where(model.run_id == log.id))).scalar_one()


async def _canonical_myprofit_account(session: AsyncSession, user_id) -> str | None:
    try:
        facts = await session.run_sync(lambda db: PlanningPortfolioSourceResolver().history(
            db, UUID(str(user_id)), date.today()))
        scopes = {fact.provenance.account_id for fact in facts}
    except Exception:
        return None
    return next(iter(scopes)) if len(scopes) == 1 else None


async def _require_canonical_myprofit_account(session: AsyncSession, user_id, account_id: str,
                                              bootstrap_provider: ProviderType | None = None) -> None:
    if settings.WEALTH_SCOPE_ENABLED:
        try:
            cert = await session.run_sync(lambda db: resolve_wealth_scope(
                db, UUID(str(user_id)), "wealth.import"))
        except WealthScopeDenied:
            raise HTTPException(status_code=403, detail={"code": "WEALTH_SCOPE_UNAVAILABLE"}) from None
        if cert.account_id != account_id:
            raise HTTPException(status_code=403, detail="Conta fora do escopo patrimonial certificado")
        return
    canonical = await _canonical_myprofit_account(session, user_id)
    if canonical is None:
        # First Evolution run only: the caller explicitly chooses the portfolio
        # identity. A blank snapshot table alone is insufficient: verify the
        # exact local owner, every wealth fact table and all prior MyProfit runs.
        if bootstrap_provider == ProviderType.MYPROFIT_EVOLUCAO and account_id and len(account_id) <= 160:
            try:
                await session.run_sync(lambda db: SingleTenantUserScopeGuard().resolve(db, UUID(str(user_id))))
                counts = [
                    (await session.execute(select(func.count()).select_from(model))).scalar_one()
                    for model in (PortfolioSnapshotModel, PositionSnapshotModel, IncomeEventModel)
                ]
                prior = (await session.execute(select(SyncLogModel.user_id).where(
                    SyncLogModel.provider.in_((ProviderType.MYPROFIT_ATIVOS,
                                               ProviderType.MYPROFIT_EVOLUCAO,
                                               ProviderType.MYPROFIT_PROVENTOS)),
                    SyncLogModel.status.in_((SyncStatus.SUCCESS, SyncStatus.PARTIAL)),
                ))).scalars().all()
                if not any(counts) and not prior:
                    return
            except Exception:
                pass
        raise HTTPException(status_code=409, detail="Escopo patrimonial canônico indisponível")
    if canonical != account_id:
        raise HTTPException(status_code=403, detail="Conta fora do escopo patrimonial canônico")


async def _owned_myprofit_scope(session: AsyncSession, user_id, account_id: str | None,
                                provider: ProviderType) -> tuple[str, tuple[str, ...]]:
    """Only the canonical account and successful runs owned by this user authorize legacy reads."""
    try:
        return await owned_myprofit_scope(session, user_id, account_id, provider)
    except MyProfitOwnerScopeDenied:
        raise HTTPException(status_code=403, detail="Escopo patrimonial não certificado")


@router.post("/imports/{run_id}/preview", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def preview_import_destination(
    run_id: str,
    body: ConfirmImportRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    log = (await session.execute(select(SyncLogModel).where(SyncLogModel.id == run_id))).scalar_one_or_none()
    require_owned_run(log, current_user.id)
    if log.status != SyncStatus.RUNNING:
        raise HTTPException(status_code=409, detail="Run não está pendente de confirmação")
    await _require_canonical_myprofit_account(session, current_user.id, body.account_id, log.provider)
    try:
        assessment = await assess_myprofit_run(session, log, body.account_id, body.reference_date)
        if log.provider == ProviderType.MYPROFIT_EVOLUCAO:
            assessment = await assess_evolution_revisions(session, log, body.account_id,
                                                          assessment, current_user.id)
            if body.evolution_decisions:
                assessment = resolve_evolution_decisions(
                    assessment, [item.model_dump() for item in body.evolution_decisions],
                    expected_revision=body.expected_revision,
                    acknowledge=body.acknowledge_evolution_review)
        if body.conflict_exclusions:
            if log.provider != ProviderType.MYPROFIT_PROVENTOS:
                raise ValueError("Exclusão individual só está disponível para Proventos MyProfit")
            assessment = resolve_proventos_exclusions(assessment,
                [item.model_dump() for item in body.conflict_exclusions],
                expected_revision=body.expected_revision,
                acknowledge_partial=body.acknowledge_partial)
    except ValueError as error:
        raise HTTPException(status_code=409 if "STALE" in str(error) else 422, detail=str(error)) from None
    return {"run_id": run_id, "source_sha256": (log.provider_metadata or {}).get("source_sha256"),
            "declarations": (log.provider_metadata or {}).get("declarations", {}),
            "source_type": (log.provider_metadata or {}).get("source_type"),
            "source_headers": (log.provider_metadata or {}).get("parse_report", {}).get("source_headers", []),
            **assessment}


@router.get("/imports/{run_id}/divergences", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def get_import_divergences(
    run_id: str,
    account_id: Optional[str] = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    log = (await session.execute(select(SyncLogModel).where(SyncLogModel.id == run_id))).scalar_one_or_none()
    require_owned_run(log, current_user.id)
    if log.provider != ProviderType.MYPROFIT_PROVENTOS:
        raise HTTPException(status_code=422, detail="Consulta de divergências disponível para Proventos MyProfit")
    metadata = log.provider_metadata or {}
    scope = metadata.get("confirmed_account_id") or account_id
    if not scope:
        raise HTTPException(status_code=422, detail="Conta é necessária para consultar divergências pendentes")
    await _require_canonical_myprofit_account(session, current_user.id, scope)
    saved = metadata.get("conflict_resolution")
    if saved:
        return {"run_id": run_id, "source_sha256": metadata.get("source_sha256"),
                "account_id": scope, "run_status": log.status.value,
                "divergences": [{**decision, "state": "EXCLUDED_FROM_CONFIRMATION",
                    "actor_id": saved["actor_id"], "decided_at": saved["decided_at"],
                    "revision": saved["revision"]} for decision in saved.get("decisions", [])],
                "financial_correction": "NOT_PERFORMED"}
    if log.status != SyncStatus.RUNNING:
        return {"run_id": run_id, "account_id": scope, "run_status": log.status.value,
                "divergences": [], "financial_correction": "NOT_PERFORMED"}
    assessment = await assess_myprofit_run(session, log, scope)
    return {"run_id": run_id, "source_sha256": metadata.get("source_sha256"),
            "account_id": scope, "run_status": log.status.value,
            "divergences": [{**item, "state": "PENDING"} for item in assessment["items"]
                            if item["status"] == "CONFLICT"],
            "financial_correction": "NOT_PERFORMED"}


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@router.get("/dashboard", response_model=Dict[str, Any])
async def get_governance_dashboard(
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    await require_history_for_owned_pierre_runs(session, current_user.id)
    use_case = GetGovernanceDashboardUseCase(session)
    return await use_case.execute(user_id=current_user.id)


# ---------------------------------------------------------------------------
# Imports — lista e detalhe
# ---------------------------------------------------------------------------

@router.get("/imports", response_model=Dict[str, Any])
async def get_governance_imports(
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: SyncStatus | None = Query(None),
    q: str | None = Query(None, max_length=120),
    source_domain: Literal["ALL", "MYPROFIT", "PIERRE"] = Query("ALL"),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    if source_domain in {"ALL", "MYPROFIT"} and settings.WEALTH_SCOPE_ENABLED:
        try:
            await session.run_sync(lambda db: resolve_wealth_scope(
                db, UUID(str(current_user.id)), "wealth.read"))
        except WealthScopeDenied:
            raise HTTPException(403, detail={"code": "WEALTH_SCOPE_UNAVAILABLE"}) from None
    if source_domain in {"ALL", "PIERRE"}:
        await require_history_for_owned_pierre_runs(session, current_user.id)
    use_case = GetGovernanceImportsUseCase(session)
    return await use_case.execute(user_id=current_user.id, limit=limit, offset=offset,
                                  status=status, q=q, source_domain=source_domain)


async def _require_import_read_scope(session: AsyncSession, log: SyncLogModel,
                                     owner_id: UUID) -> None:
    if log.provider == ProviderType.PIERRE:
        require_pierre_history(owner_id)
    elif log.provider in {ProviderType.MYPROFIT, ProviderType.MYPROFIT_ATIVOS, ProviderType.MYPROFIT_EVOLUCAO,
                          ProviderType.MYPROFIT_PROVENTOS}:
        if settings.WEALTH_SCOPE_ENABLED:
            try:
                await session.run_sync(lambda db: resolve_wealth_scope(db, UUID(str(owner_id)),
                                                                     "wealth.read"))
            except WealthScopeDenied:
                raise HTTPException(403, detail={"code": "WEALTH_SCOPE_UNAVAILABLE"}) from None
    else:
        raise HTTPException(403, detail={"code": "IMPORT_SOURCE_SCOPE_UNAVAILABLE"})


@router.get("/imports/{run_id}", response_model=Dict[str, Any])
async def get_import_detail(
    run_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """Retorna detalhes de uma importação específica."""
    result = await session.execute(
        select(SyncLogModel).where(SyncLogModel.id == run_id)
    )
    log = result.scalar_one_or_none()
    require_owned_run(log, current_user.id)
    await _require_import_read_scope(session, log, current_user.id)

    if log is None:
        raise HTTPException(status_code=404, detail="Run não encontrado")

    metadata = log.provider_metadata or {}
    parse_report = metadata.get("parse_report", {})
    staging_rows = metadata.get("staging_rows", [])
    source_type = metadata.get("source_type", log.provider.value if log.provider else "")
    is_position_import = source_type == "MYPROFIT_ATIVOS"
    canonical_account_id = (await _canonical_myprofit_account(session, current_user.id)
                            if source_type.startswith("MYPROFIT_") else None)
    confirmation = (metadata.get("confirmation") or {}) if is_position_import else {}
    report = metadata.get("confirmation_report") or (metadata.get("report") if is_position_import else None)
    recovery = (inspect_myprofit_recovery(log, financial_rows=await _run_financial_row_count(session, log))
                if log.provider in RECOVERABLE_TYPES else
                {"state": "NOT_APPLICABLE", "reason": "SOURCE_TYPE_NOT_RECOVERABLE"})
    correction_impact = await read_myprofit_correction_impact(session, log)

    return {
        "id": log.id,
        "source_type": source_type,
        "file_name": PureWindowsPath(str(metadata.get("filename") or "").replace("/", "\\")).name,
        "checksum": metadata.get("source_sha256", ""),
        "started_at": log.start_time.isoformat() if log.start_time else "",
        "finished_at": log.end_time.isoformat() if log.end_time else None,
        "status": log.status.value if log.status else "UNKNOWN",
        "rows_read": parse_report.get("total_rows", len(staging_rows)),
        "rows_inserted": log.inserted if log.status in {SyncStatus.SUCCESS, SyncStatus.PARTIAL} else None,
        "rows_updated": log.updated if log.status in {SyncStatus.SUCCESS, SyncStatus.PARTIAL} else None,
        "rows_failed": parse_report.get("invalid_rows", (report or {}).get("rows_invalid")),
        "created_by": log.user_id or "",
        "error_log": _build_error_log(parse_report),
        "preview_summary": None,
        # Campos extras para a UI de confirmação
        "account_id": confirmation.get("account_id") or metadata.get("confirmed_account_id"),
        "canonical_account_id": canonical_account_id,
        "reference_date": confirmation.get("reference_date") or metadata.get("confirmed_reference_date"),
        "report": report,
        "recovery": recovery,
        "correction_impact": correction_impact,
    }


def _build_error_log(parse_report: dict) -> Optional[str]:
    """Monta o JSON de log de erros/warnings para a UI."""
    if not parse_report:
        return None
    errors = parse_report.get("errors", [])
    warnings = parse_report.get("warnings", [])
    if not errors and not warnings:
        return None
    import json
    return json.dumps({
        "errors": errors,
        "warnings": warnings,
        "required_columns": parse_report.get("required_columns", []),
        "optional_columns": parse_report.get("optional_columns", []),
        "missing_columns": parse_report.get("missing_columns", []),
        "ignored_columns": parse_report.get("ignored_columns", []),
    })


@router.get("/imports/{run_id}/staging-items", response_model=Dict[str, Any])
async def get_staging_items(
    run_id: str,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """Retorna os itens de staging de uma importação (preview das linhas)."""
    result = await session.execute(
        select(SyncLogModel).where(SyncLogModel.id == run_id)
    )
    log = result.scalar_one_or_none()
    require_owned_run(log, current_user.id)
    await _require_import_read_scope(session, log, current_user.id)

    if log is None:
        raise HTTPException(status_code=404, detail="Run não encontrado")

    metadata = log.provider_metadata or {}
    staging_rows = metadata.get("staging_rows", [])
    source_type = metadata.get("source_type", "")

    items = []
    for i, row in enumerate(staging_rows[offset:offset + limit], start=offset):
        if source_type == "MYPROFIT_ATIVOS":
            ticker = row.get("ticker", "")
            qty = row.get("quantity")
            sector = str(row.get("sector") or "").upper()
            is_rdb = sector == "RDB"
            is_valid = bool(ticker and (qty is not None or is_rdb))
            
            items.append({
                "source_line_no": row.get("source_line_no", i + 2),
                "ticker": ticker,
                "quantity": qty,
                "avg_price": row.get("avg_price"),
                "total_atual": row.get("total_atual"),
                "presentation_currency": row.get("presentation_currency_source"),
                "sector": row.get("sector"),
                "validation_status": "VALID" if is_valid else "ERROR",
                "validation_message": None if is_valid else "Ticker ou quantidade inválidos",
            })
        elif source_type == "MYPROFIT_EVOLUCAO":
            ref = row.get("reference_month")
            patr = row.get("patrimonio")
            is_valid = bool(ref and patr is not None)
            
            items.append({
                "source_line_no": row.get("source_line_no", i + 2),
                "ticker": ref,
                "quantity": None,
                "avg_price": patr,
                "reference_month": ref,
                "patrimonio": patr,
                "sector": None,
                "validation_status": "VALID" if is_valid else "ERROR",
                "validation_message": None if is_valid else "Mês de referência ou patrimônio ausente",
            })
        elif source_type == "MYPROFIT_PROVENTOS":
            ativo = row.get("ativo")
            recebido = row.get("recebido")
            data_pgto = row.get("data_pgto")
            is_valid = bool(ativo and recebido is not None and data_pgto)
            
            items.append({
                "source_line_no": row.get("source_line_no", i + 2),
                "ticker": f"{ativo} ({row.get('tipo', '')})",
                "quantity": row.get("cotas"),
                "avg_price": recebido,
                "received": recebido,
                "payment_date": data_pgto,
                "ex_date": row.get("data_com"),
                "presentation_currency": row.get("presentation_currency_source"),
                "sector": None,
                "validation_status": "VALID" if is_valid else "ERROR",
                "validation_message": None if is_valid else "Campos obrigatórios ausentes",
            })
        else:
            items.append({
                "source_line_no": i + 2,
                "ticker": "Desconhecido",
                "validation_status": "ERROR",
                "validation_message": f"Tipo {source_type} não formatado para UI"
            })

    return {
        "run_id": run_id,
        "file_type": source_type,
        "items": items,
        "total": len(staging_rows),
        "limit": limit,
        "offset": offset,
    }


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------

@router.post("/imports/upload", dependencies=[Depends(require_wealth_when_enabled)])
async def upload_import(
    source_type: str = Form(...),
    file: Optional[UploadFile] = File(None),
    raw_text: Optional[str] = Form(None),
    declared_effective_date: Optional[str] = Form(None),
    declared_export_date: Optional[str] = Form(None),
    declared_export_scope: Optional[str] = Form(None),
    declared_native_currency: Optional[str] = Form(None),
    declared_custody: Optional[str] = Form(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    if source_type.upper() == "PIERRE":
        require_pierre_history(current_user.id)
        raise HTTPException(status_code=422, detail="Use a importação Pierre certificada, não o upload genérico")
    if not file and not raw_text:
        raise HTTPException(status_code=400, detail="É necessário enviar um arquivo ou texto.")

    from datetime import date
    declarations = {}
    if source_type.startswith("MYPROFIT_"):
        if declared_effective_date:
            if source_type != "MYPROFIT_ATIVOS":
                raise HTTPException(status_code=422, detail="Data efetiva global só se aplica a Ativos; Proventos e Evolução usam as datas de cada linha")
            try:
                declarations["effective_date"] = date.fromisoformat(declared_effective_date).isoformat()
            except ValueError:
                raise HTTPException(status_code=422, detail="Data efetiva declarada inválida") from None
        if declared_export_date:
            try:
                declarations["export_date"] = date.fromisoformat(declared_export_date).isoformat()
            except ValueError:
                raise HTTPException(status_code=422, detail="Data da exportação declarada inválida") from None
        if declared_native_currency:
            raise HTTPException(status_code=422, detail="Moeda nativa global não certifica instrumentos de uma exportação multimoeda")
        for key, value in (("export_scope", declared_export_scope), ("custody", declared_custody)):
            if value:
                if len(value.strip()) > 160:
                    raise HTTPException(status_code=422, detail=f"{key} excede 160 caracteres")
                declarations[key] = value.strip()

    content = await file.read(MAX_MYPROFIT_UPLOAD_BYTES + 1) if file else raw_text.encode("utf-8")
    if len(content) > MAX_MYPROFIT_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail={"code": "IMPORT_FILE_TOO_LARGE"})
    try:
        filename = file.filename if file else "Pasted_Text"

        use_case = UploadImportUseCase(session)
        result = await use_case.execute(
            user_id=current_user.id,
            source_type=source_type,
            file_content=content,
            filename=filename,
            declarations=declarations,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=500, detail="Falha ao processar o upload") from None


# ---------------------------------------------------------------------------
# Confirm
# ---------------------------------------------------------------------------

@router.post("/imports/{run_id}/confirm", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def confirm_import(
    run_id: str,
    body: ConfirmImportRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Confirma e persiste uma importação MYPROFIT_ATIVOS.
    Requer account_id e reference_date (YYYY-MM-DD).
    """
    try:
        # Serialize assessment and ledger writes so a stale preview cannot
        # convert an existing row into an unintended overwrite.
        await session.execute(text("BEGIN IMMEDIATE"))
        # Descobre o tipo primeiro
        result = await session.execute(select(SyncLogModel).where(SyncLogModel.id == run_id))
        log = result.scalar_one_or_none()
        require_owned_run(log, current_user.id)
        if not log:
            raise ValueError(f"Importação {run_id} não encontrada")
        await _require_canonical_myprofit_account(session, current_user.id, body.account_id, log.provider)
        metadata = log.provider_metadata or {}
        if log.status == SyncStatus.SUCCESS and log.provider == ProviderType.MYPROFIT_EVOLUCAO:
            saved = metadata.get("evolution_review") or {}
            if (saved.get("account_id") == body.account_id
                    and saved.get("source_sha256") == metadata.get("source_sha256")
                    and saved.get("revision") == body.expected_revision
                    and saved.get("decision_digest") == body.expected_decision_digest
                    and saved.get("decisions") == sorted(
                        [item.model_dump() for item in body.evolution_decisions],
                        key=lambda item: item["source_line_no"])):
                await session.rollback()
                return {"success": True, "already_confirmed": True,
                        "report": metadata.get("confirmation_report")}
            raise HTTPException(status_code=409, detail="Run já confirmado com revisão diferente")
        if log.status == SyncStatus.SUCCESS and metadata.get("conflict_resolution"):
            saved = metadata["conflict_resolution"]
            if (log.provider == ProviderType.MYPROFIT_PROVENTOS
                    and body.acknowledge_partial
                    and saved.get("source_sha256") == metadata.get("source_sha256")
                    and saved.get("account_id") == body.account_id
                    and body.expected_decision_digest == saved.get("decision_digest")
                    and body.expected_revision == saved.get("revision")
                    and sorted((item.source_line_no, item.decision_fingerprint, item.reason.strip())
                               for item in body.conflict_exclusions) ==
                    sorted((item["source_line_no"], item["decision_fingerprint"], item["reason"])
                           for item in saved.get("decisions", []))):
                await session.rollback()
                return {"success": True, "already_confirmed": True,
                        "report": metadata.get("confirmation_report")}
            raise HTTPException(status_code=409, detail="Run já confirmado com decisão diferente")
        if log.status != SyncStatus.RUNNING:
            raise HTTPException(status_code=409, detail="Run não está pendente de confirmação")
            
        source_type = log.provider.value
        assessment = await assess_myprofit_run(session, log, body.account_id, body.reference_date)
        if log.provider == ProviderType.MYPROFIT_EVOLUCAO:
            assessment = await assess_evolution_revisions(session, log, body.account_id,
                                                          assessment, current_user.id)
            if body.evolution_decisions:
                try:
                    assessment = resolve_evolution_decisions(
                        assessment, [item.model_dump() for item in body.evolution_decisions],
                        expected_revision=body.expected_revision,
                        acknowledge=body.acknowledge_evolution_review)
                except ValueError as error:
                    raise HTTPException(status_code=409, detail=str(error)) from None
                if body.expected_decision_digest != assessment.get("decision_digest"):
                    raise HTTPException(status_code=409, detail="Prévia da revisão ausente ou desatualizada")
                schema_ready = (await session.execute(text(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='portfolio_evolution_revisions'"
                ))).first() is not None
                if not schema_ready:
                    raise HTTPException(status_code=409, detail={"code": "EVOLUTION_REVISION_SCHEMA_PENDING"})
            elif body.acknowledge_evolution_review:
                raise HTTPException(status_code=422, detail="Decisão de revisão ausente")
        elif body.evolution_decisions or body.acknowledge_evolution_review:
            raise HTTPException(status_code=422, detail="Revisão de competências só se aplica à Evolução")
        if body.conflict_exclusions:
            if source_type != "MYPROFIT_PROVENTOS":
                raise HTTPException(status_code=422, detail="Exclusão individual só está disponível para Proventos MyProfit")
            try:
                assessment = resolve_proventos_exclusions(assessment,
                    [item.model_dump() for item in body.conflict_exclusions],
                    expected_revision=body.expected_revision,
                    acknowledge_partial=body.acknowledge_partial)
            except ValueError as error:
                raise HTTPException(status_code=409, detail=str(error)) from None
            if body.expected_decision_digest != assessment.get("decision_digest"):
                raise HTTPException(status_code=409, detail="Prévia da decisão ausente ou desatualizada")
        if assessment["state"] != "READY":
            await session.rollback()
            raise HTTPException(status_code=409, detail={"code": "MYPROFIT_DESTINATION_CONFLICT",
                                                         "conflicts": assessment["conflicts"]})

        if source_type == "MYPROFIT_ATIVOS":
            if not body.reference_date:
                raise ValueError("Data de referência é obrigatória para MYPROFIT_ATIVOS.")
            use_case = ConfirmMyProfitAtivosSyncUseCase(session)
            report = await use_case.execute(
                run_id=run_id,
                account_id=body.account_id,
                reference_date=body.reference_date,
                commit=False,
            )
        elif source_type == "MYPROFIT_EVOLUCAO":
            from backend.application.use_cases.confirm_myprofit_evolucao import ConfirmMyProfitEvolucaoSyncUseCase
            use_case = ConfirmMyProfitEvolucaoSyncUseCase(session)
            report = await use_case.execute(
                run_id=run_id,
                account_id=body.account_id,
                owner_id=current_user.id,
                review_decisions=assessment.get("review_decisions", []),
                commit=False,
            )
        elif source_type == "MYPROFIT_PROVENTOS":
            from backend.application.use_cases.confirm_myprofit_proventos import ConfirmMyProfitProventosSyncUseCase
            use_case = ConfirmMyProfitProventosSyncUseCase(session)
            report = await use_case.execute(
                run_id=run_id,
                account_id=body.account_id,
                commit=False,
                excluded_source_lines=frozenset(item.source_line_no for item in body.conflict_exclusions),
            )
        else:
            raise ValueError(f"Não há fluxo de confirmação para o tipo {source_type}")

        # Persiste account_id e reference_date no metadata para exibição futura
        if log.provider_metadata:
            meta = dict(log.provider_metadata)
            meta["confirmed_account_id"] = body.account_id
            if source_type == "MYPROFIT_ATIVOS":
                meta["confirmed_reference_date"] = body.reference_date
            meta["confirmation_report"] = report
            if source_type == "MYPROFIT_EVOLUCAO":
                meta["evolution_review"] = {
                    "contract": "MYPROFIT_EVOLUTION_REVIEW.v1", "account_id": body.account_id,
                    "source_sha256": meta.get("source_sha256"),
                    "revision": body.expected_revision,
                    "decision_digest": body.expected_decision_digest,
                    "decisions": sorted([item.model_dump() for item in body.evolution_decisions],
                                        key=lambda item: item["source_line_no"]),
                }
            if body.conflict_exclusions:
                meta["conflict_resolution"] = {
                    "contract": "CONF-01", "state": "EXCLUDED_FROM_CONFIRMATION",
                    "actor_id": str(current_user.id), "decided_at": datetime.utcnow().isoformat() + "Z",
                    "account_id": body.account_id, "source_sha256": meta.get("source_sha256"),
                    "revision": assessment["revision"],
                    "decision_digest": assessment["decision_digest"],
                    "decisions": assessment["decision_preview"],
                    "financial_correction": "NOT_PERFORMED",
                }
            meta["evidence_links"] = [
                {"source_line_no": item["source_line_no"], "record_id": item["record_id"],
                 "previous_run_id": item["previous_run_id"], "kind": source_type,
                 "status": item["status"], "limitation": item["reason"]}
                for item in assessment["items"]
                if item["status"] in {"EXISTING_NEW_EVIDENCE", "EXISTING_LIMITED_EVIDENCE"}
            ]
            log.provider_metadata = meta
            await session.commit()

        return {"success": True, "report": report}
    except HTTPException:
        await session.rollback()
        raise
    except ValueError as e:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        await session.rollback()
        raise HTTPException(status_code=500, detail="Falha interna ao confirmar importação") from None


# ---------------------------------------------------------------------------
# Explicit staging recovery and cancellation
# ---------------------------------------------------------------------------

@router.post("/imports/{run_id}/resume", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def resume_import(
    run_id: str,
    body: ResumeImportRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    """Return an intact failed MyProfit staging run to review; never confirm it."""
    await session.execute(text("BEGIN IMMEDIATE"))
    try:
        log = (await session.execute(select(SyncLogModel).where(SyncLogModel.id == run_id))).scalar_one_or_none()
        require_owned_run(log, current_user.id)
        metadata = log.provider_metadata if isinstance(log.provider_metadata, dict) else {}
        if not body.acknowledge_resume:
            raise HTTPException(422, detail={"code": "EXPLICIT_RESUME_ACK_REQUIRED"})
        if metadata.get("source_sha256") != body.expected_source_sha256:
            raise HTTPException(409, detail={"code": "SOURCE_HASH_CHANGED"})
        recovery = metadata.get("recovery")
        if log.status == SyncStatus.RUNNING and isinstance(recovery, dict):
            if (recovery.get("source_sha256") == body.expected_source_sha256
                    and await _run_financial_row_count(session, log) == 0):
                await session.rollback()
                return {"run_id": run_id, "state": "AWAITING_REVIEW", "already_resumed": True}
        eligibility = inspect_myprofit_recovery(
            log, financial_rows=await _run_financial_row_count(session, log))
        if eligibility["state"] != "AVAILABLE_FOR_EXPLICIT_RESUME":
            raise HTTPException(409, detail={"code": "RUN_RECOVERY_BLOCKED",
                                             "reason": eligibility["reason"]})
        metadata = dict(metadata)
        metadata["recovery"] = {
            "contract": "MYPROFIT_STAGING_RESUME.v1",
            "actor_id": str(current_user.id),
            "resumed_at": datetime.now(timezone.utc).isoformat(),
            "prior_status": log.status.value,
            "prior_end_time": log.end_time.isoformat() if log.end_time else None,
            "source_sha256": body.expected_source_sha256,
            "reason": eligibility["reason"],
        }
        log.provider_metadata = metadata
        log.status = SyncStatus.RUNNING
        log.end_time = None
        await session.commit()
        return {"run_id": run_id, "state": "AWAITING_REVIEW", "already_resumed": False,
                "source_sha256": body.expected_source_sha256}
    except Exception:
        await session.rollback()
        raise


@router.post("/imports/{run_id}/rollback", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def rollback_import(
    run_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """Cancel only an unconfirmed staging run and retain an audit marker."""
    await session.execute(text("BEGIN IMMEDIATE"))
    try:
        log = (await session.execute(select(SyncLogModel).where(SyncLogModel.id == run_id))).scalar_one_or_none()
        require_owned_run(log, current_user.id)
        if log.provider == ProviderType.PIERRE:
            raise HTTPException(409, detail="Reversão financeira Pierre não está disponível; o histórico foi preservado")
        if log.status != SyncStatus.RUNNING or await _run_financial_row_count(session, log):
            raise HTTPException(409, detail={"code": "ONLY_UNCONFIRMED_STAGING_CAN_BE_DISCARDED"})
        metadata = dict(log.provider_metadata or {})
        metadata["cancellation"] = {
            "contract": "IMPORT_STAGING_CANCEL.v1", "actor_id": str(current_user.id),
            "cancelled_at": datetime.now(timezone.utc).isoformat(),
            "source_sha256": metadata.get("source_sha256"),
        }
        log.provider_metadata = metadata
        log.status = SyncStatus.FAILED
        log.end_time = datetime.now(timezone.utc)
        await session.commit()
        return {"success": True, "message": "Importação descartada; staging preservado."}
    except Exception:
        await session.rollback()
        raise


# ---------------------------------------------------------------------------
# Positions — leitura dos position_snapshots
# ---------------------------------------------------------------------------

@router.get("/positions", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def get_positions(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    ticker: Optional[str] = Query(None),
    classe_ativo: Optional[str] = Query(None),
    snapshot_date: Optional[str] = Query(None),
    account_id: Optional[str] = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Lista posições (position_snapshots) com join em assets.
    Suporta filtros: ticker, classe_ativo, snapshot_date, account_id.
    """
    from sqlalchemy import func

    canonical, run_ids = await _owned_myprofit_scope(
        session, current_user.id, account_id, ProviderType.MYPROFIT_ATIVOS)
    # Query com join em AssetModel
    stmt = (
        select(PositionSnapshotModel, AssetModel)
        .join(AssetModel, PositionSnapshotModel.asset_id == AssetModel.id)
        .where(PositionSnapshotModel.account_id == canonical,
               PositionSnapshotModel.run_id.in_(run_ids))
    )

    if ticker:
        stmt = stmt.where(AssetModel.ticker.ilike(f"%{ticker}%"))
    if classe_ativo:
        stmt = stmt.where(AssetModel.asset_class.ilike(f"%{classe_ativo}%"))
    if snapshot_date:
        stmt = stmt.where(PositionSnapshotModel.reference_date == snapshot_date)
    if account_id:
        stmt = stmt.where(PositionSnapshotModel.account_id == account_id)

    # Count total
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_result = await session.execute(count_stmt)
    total = total_result.scalar_one()

    # Paginação
    stmt = stmt.order_by(
        PositionSnapshotModel.reference_date.desc(),
        AssetModel.ticker,
        PositionSnapshotModel.account_id,
        PositionSnapshotModel.id,
    ).limit(limit).offset(offset)

    result = await session.execute(stmt)
    rows = result.all()

    data = []
    for snap, asset in rows:
        data.append({
            "id": snap.id,
            "ticker": asset.ticker,
            "nome": asset.name or asset.ticker,
            "classe_ativo": asset.asset_class,
            "setor": asset.sector,
            "quantidade": float(snap.quantity) if snap.quantity is not None else None,
            "preco_medio": float(snap.avg_price) if snap.avg_price is not None else None,
            "valor_investido": float(snap.quantity * snap.avg_price) if snap.quantity is not None and snap.avg_price is not None else None,
            "valor_atual": float(snap.current_value) if snap.current_value is not None else None,
            "snapshot_date": snap.reference_date,
            "data_snapshot": snap.reference_date,
            "account_id": snap.account_id,
            "is_manual": bool(snap.is_manual),
            "run_id": snap.run_id,
            "source_type": snap.source_type,
            "observacao": None,
        })

    return {
        "data": data,
        "total": total,
        "limit": limit,
        "offset": offset
    }


# ---------------------------------------------------------------------------
# Evolution — leitura dos portfolio_snapshots
# ---------------------------------------------------------------------------

@router.get("/data/evolution", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def get_evolution_data(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    account_id: Optional[str] = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Lista evolução patrimonial (portfolio_snapshots).
    """
    from sqlalchemy import func
    from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel

    canonical, run_ids = await _owned_myprofit_scope(
        session, current_user.id, account_id, ProviderType.MYPROFIT_EVOLUCAO)
    stmt = select(PortfolioSnapshotModel).where(
        PortfolioSnapshotModel.account_id == canonical,
        PortfolioSnapshotModel.run_id.in_(run_ids),
    )

    if account_id:
        stmt = stmt.where(PortfolioSnapshotModel.account_id == account_id)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_result = await session.execute(count_stmt)
    total = total_result.scalar_one()

    stmt = stmt.order_by(
        PortfolioSnapshotModel.reference_month.desc(),
        PortfolioSnapshotModel.account_id,
    ).limit(limit).offset(offset)

    result = await session.execute(stmt)
    rows = result.scalars().all()

    data = []
    for snap in rows:
        data.append({
            "account_id": snap.account_id,
            "reference_month": snap.reference_month,
            "patrimonio": float(snap.patrimonio) if snap.patrimonio is not None else None,
            "pct_mensal": float(snap.pct_mensal) if snap.pct_mensal is not None else None,
            "pct_acumulada": float(snap.pct_acumulada) if snap.pct_acumulada is not None else None,
            "compras": float(snap.compras) if snap.compras is not None else None,
            "vendas": float(snap.vendas) if snap.vendas is not None else None,
            "op_finalizadas": float(snap.op_finalizadas) if snap.op_finalizadas is not None else None,
            "proventos": float(snap.proventos) if snap.proventos is not None else None,
            "ibov_mensal": float(snap.ibov_mensal) if snap.ibov_mensal is not None else None,
            "ibov_acumulado": float(snap.ibov_acumulado) if snap.ibov_acumulado is not None else None,
            "cdi_mensal": float(snap.cdi_mensal) if snap.cdi_mensal is not None else None,
            "cdi_acumulado": float(snap.cdi_acumulado) if snap.cdi_acumulado is not None else None,
            "ipca_mensal": float(snap.ipca_mensal) if snap.ipca_mensal is not None else None,
            "ipca_acumulado": float(snap.ipca_acumulado) if snap.ipca_acumulado is not None else None,
            "ifix_mensal": float(snap.ifix_mensal) if snap.ifix_mensal is not None else None,
            "ifix_acumulado": float(snap.ifix_acumulado) if snap.ifix_acumulado is not None else None,
            "sp_mensal": float(snap.sp_mensal) if snap.sp_mensal is not None else None,
            "sp_acumulado": float(snap.sp_acumulado) if snap.sp_acumulado is not None else None,
            "idiv_mensal": float(snap.idiv_mensal) if snap.idiv_mensal is not None else None,
            "idiv_acumulado": float(snap.idiv_acumulado) if snap.idiv_acumulado is not None else None,
        })

    return {
        "data": data,
        "total": total,
        "limit": limit,
        "offset": offset
    }


@router.get("/dividends", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def get_governance_proventos(
    account_id: Optional[str] = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    ticker: Optional[str] = None,
    tipo_evento: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel
    from backend.infrastructure.persistence.models.wealth.asset import AssetModel
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, detail="Intervalo de datas inválido")
    
    canonical, run_ids = await _owned_myprofit_scope(
        session, current_user.id, account_id, ProviderType.MYPROFIT_PROVENTOS)
    stmt = select(IncomeEventModel, AssetModel.ticker).join(
        AssetModel, IncomeEventModel.asset_id == AssetModel.id
    ).where(IncomeEventModel.account_id == canonical,
            IncomeEventModel.run_id.in_(run_ids))

    if account_id:
        stmt = stmt.where(IncomeEventModel.account_id == account_id)
    if ticker:
        stmt = stmt.where(AssetModel.ticker.ilike(f"%{ticker}%"))
    if tipo_evento:
        stmt = stmt.where(IncomeEventModel.event_type.ilike(f"%{tipo_evento}%"))
    if start_date:
        stmt = stmt.where(IncomeEventModel.payment_date >= start_date)
    if end_date:
        stmt = stmt.where(IncomeEventModel.payment_date <= end_date)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_result = await session.execute(count_stmt)
    total = total_result.scalar_one()

    stmt = stmt.order_by(
        IncomeEventModel.payment_date.desc(), IncomeEventModel.id.desc()
    ).limit(limit).offset(offset)

    result = await session.execute(stmt)
    rows = result.all()

    data = []
    for snap, ticker_val in rows:
        data.append({
            "id": snap.id,
            "account_id": snap.account_id,
            "asset_id": snap.asset_id,
            "ticker": ticker_val,
            "tipo_evento": snap.event_type,
            "data_pagamento": snap.payment_date.isoformat() if snap.payment_date else None,
            "ex_date": snap.ex_date.isoformat() if snap.ex_date else None,
            "quantity": str(snap.quantity) if snap.quantity is not None else None,
            "value_per_unit": str(snap.value_per_unit) if snap.value_per_unit is not None else None,
            "valor": str(snap.gross_amount) if snap.gross_amount is not None else None,
            "yoc": str(snap.yoc) if snap.yoc is not None else None,
            "dy": str(snap.dy) if snap.dy is not None else None,
        })

    return {
        "data": data,
        "total": total,
        "limit": limit,
        "offset": offset
    }


@router.put("/positions/{ticker}/{snapshot_date}", response_model=Dict[str, Any])
async def update_position(
    ticker: str,
    snapshot_date: str,
    body: Dict[str, Any],
    account_id: Optional[str] = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """Legacy mutation has no owned, revisioned financial write contract."""
    raise HTTPException(status_code=403, detail={"code": "POSITION_WRITE_NOT_GOVERNED"})
