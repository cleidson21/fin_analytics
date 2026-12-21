"""Minimal authenticated local diagnostics without disclosing private paths."""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import CertifiedLedgerScope, LedgerScopeDenied, resolve_scope
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.application.services.wealth_scope import WealthScopeDenied, resolve_wealth_scope
from backend.application.services.market_data_service import market_data_service
from backend.application.services.backup_inventory import list_ops_backups
from backend.application.services.ollama_local_probe import (
    PRIORITY_MODEL_ID,
    PRIORITY_MODEL_LABEL,
    probe_local_ollama,
)
from backend.integrations.ai.operational_audit import (
    inspect_operational_audit_readiness,
)
from backend.core.config import settings
from backend.database.session import SessionLocal


router = APIRouter(prefix="/operations", tags=["Local Operations"])


def ai_runtime_status() -> dict:
    """Report policy and non-probed states; never contact a model or provider."""
    audit_readiness = inspect_operational_audit_readiness(
        audit_dir=settings.AI_OPERATIONAL_AUDIT_DIR,
        config_file=settings.AI_OPERATIONAL_AUDIT_CONFIG_FILE,
        database_url=settings.DATABASE_URL,
    )
    authorized = (
        bool(settings.AI_R4_GATE_OPEN)
        and bool(settings.OLLAMA_EXECUTION_ENABLED)
        and audit_readiness.ready
    )
    return {
        "execution_policy": "LOCAL_ONLY" if authorized else "LIVE_GATED",
        "deterministic_state": "IMPLEMENTED_NOT_PROBED",
        "ollama_state": "AUTHORIZED_NOT_PROBED" if authorized else "SUSPENDED_NOT_PROBED",
        "remote_consent_state": "NOT_EVALUATED",
    }


HOMOLOGATED_LOCAL_MODELS: list[dict] = [
    {
        "id": "qwen3.5:4b-q4_K_M",
        "label": "Qwen 3.5 4B (Q4_K_M)",
        "recommended": True,
        "homologation_status": "APPROVED",
        "vram_profile": "100% GPU · 3,2 GiB VRAM · contexto 8K",
        "summary": "Modelo padrão homologado (6/6 tarefas aprovadas, 5,5–12,2s, sem offload em GPU de 8 GB).",
    },
    {
        "id": "qwen3.5:9b-q4_K_M",
        "label": "Qwen 3.5 9B (Q4_K_M)",
        "recommended": False,
        "homologation_status": "EXPERIMENTAL_VRAM_CONSTRAINED",
        "vram_profile": "88% GPU / 12% CPU · ~6,1 GiB · offload parcial",
        "summary": "Opcional/experimental: satura GPUs de 8 GB em 8K de contexto e pode exceder prazo em Planejamento.",
    },
]


def ai_governance_summary() -> dict:
    """Consolidated read-only AI governance states; never equates probe to inference permission."""
    audit_readiness = inspect_operational_audit_readiness(
        audit_dir=settings.AI_OPERATIONAL_AUDIT_DIR,
        config_file=settings.AI_OPERATIONAL_AUDIT_CONFIG_FILE,
        database_url=settings.DATABASE_URL,
    )
    r4_gate_open = bool(settings.AI_R4_GATE_OPEN)
    runtime_enabled = bool(settings.OLLAMA_EXECUTION_ENABLED)
    inference_authorized = r4_gate_open and runtime_enabled and audit_readiness.ready
    return {
        "execution_policy": "LOCAL_ONLY" if runtime_enabled else "LIVE_GATED",
        "runtime_availability": "NOT_PROBED",
        "priority_model": {"id": PRIORITY_MODEL_ID, "label": PRIORITY_MODEL_LABEL},
        "recommended_model_id": "qwen3.5:4b-q4_K_M",
        "homologated_models": HOMOLOGATED_LOCAL_MODELS,
        "inference_authorized": inference_authorized,
        "audit_state": audit_readiness.state,
        "audit_storage_tier": audit_readiness.storage_tier,
        "r4_gate_open": r4_gate_open,
        "controlled_activation_ready": audit_readiness.ready,
        "controlled_activation_steps": [
            "Executar diagnóstico loopback sob demanda para verificar serviço local Ollama.",
            "Confirmar presença local do modelo prioritário Qwen 3.5 4B (qwen3.5:4b-q4_K_M).",
            "Provisionar trilha durável de auditoria de IA em SQLite dedicado.",
            "Ativar autorização operacional no servidor (controles da interface nunca contornam gates).",
        ],
        "limitations": [
            "Sonda Ollama positiva não equivale a autorização de inferência.",
            "Modelos nunca recalculam resultados financeiros oficiais nem gravam dados.",
            "Provedores remotos (Gemini) exigem consentimento versionado e redação prévia.",
        ],
    }


@router.post("/ai/probe-local")
async def probe_local_ai_runtime(
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Explicit, on-demand loopback probe for local Ollama without starting models or running inference."""
    with SessionLocal() as db:
        try:
            SingleTenantUserScopeGuard().resolve(db, current_user.id)
        except Exception:
            raise HTTPException(403, detail={"code": "OPERATIONS_OWNER_REQUIRED"}) from None
    audit_readiness = inspect_operational_audit_readiness(
        audit_dir=settings.AI_OPERATIONAL_AUDIT_DIR,
        config_file=settings.AI_OPERATIONAL_AUDIT_CONFIG_FILE,
        database_url=settings.DATABASE_URL,
    )
    return await probe_local_ollama(
        endpoint=settings.OLLAMA_LOCAL_ENDPOINT,
        local_flag_enabled=bool(settings.OLLAMA_EXECUTION_ENABLED),
        r4_gate_open=bool(settings.AI_R4_GATE_OPEN),
        durable_audit_ready=audit_readiness.ready,
    )


def wealth_authorization_status(db, owner_id: UUID) -> dict:
    """Report read-only Wealth authorization state without disclosing private paths or identifiers."""
    if not settings.WEALTH_SCOPE_ENABLED:
        return {
            "enabled": False,
            "state": "DISABLED_LEGACY_FALLBACK",
            "expires_at": None,
            "days_remaining": None,
            "expiry_attention": False,
            "capabilities": [],
        }
    try:
        cert = resolve_wealth_scope(db, owner_id, "wealth.read")
        remaining = cert.expires_at - datetime.now(timezone.utc)
        return {
            "enabled": True,
            "state": "VALID",
            "expires_at": cert.expires_at.isoformat(),
            "days_remaining": max(0, remaining.days),
            "expiry_attention": remaining.total_seconds() <= 7 * 86400,
            "capabilities": sorted(cert.capabilities),
        }
    except WealthScopeDenied:
        return {
            "enabled": True,
            "state": "UNAVAILABLE",
            "expires_at": None,
            "days_remaining": None,
            "expiry_attention": False,
            "capabilities": [],
        }


def database_diagnostic(db, owner_id: str, *, deep: bool = False) -> dict:
    """Bounded read-only SQLite diagnostics; never return private paths or rows."""
    version = db.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
    quick_check = db.execute(text("PRAGMA quick_check(1)")).scalar_one_or_none() if deep else None
    foreign_key_issues = len(db.execute(text("PRAGMA foreign_key_check")).all()) if deep else None
    journal_mode = db.execute(text("PRAGMA journal_mode")).scalar_one()
    database_path = next((Path(row[2]) for row in db.execute(text("PRAGMA database_list"))
                          if row[1] == "main" and row[2]), None)
    file_size = database_path.stat().st_size if database_path and database_path.is_file() else None
    wal_path = Path(f"{database_path}-wal") if database_path else None
    wal_bytes = wal_path.stat().st_size if wal_path and wal_path.is_file() else None
    owner = UUID(str(owner_id))
    owned_runs = db.execute(text("SELECT count(*) FROM sync_logs WHERE lower(user_id) IN (:uuid, :hex)"),
                            {"uuid": str(owner), "hex": owner.hex}).scalar_one()
    versions = Path(__file__).resolve().parents[2] / "database" / "migrations" / "versions"
    available = sorted(path.name.split("_", 1)[0] for path in versions.glob("*.py")
                       if path.name[:1].isalnum() and "_" in path.name)
    return {"schema_version": version, "available_revisions": available,
            "database_file_bytes": file_size, "wal_file_bytes": wal_bytes,
            "journal_mode": journal_mode, "quick_check": quick_check,
            "check_kind": "READ_ONLY_QUICK_CHECK_AND_FOREIGN_KEYS" if deep else "NOT_RUN_LIGHT_DIAGNOSTIC",
            "foreign_key_issues": foreign_key_issues,
            "owned_import_runs": owned_runs,
            "backups": {"state": "MANUAL_INVENTORY_AVAILABLE_ON_REQUEST", "paths_disclosed": False},
            "evaluated_at": datetime.now(timezone.utc).isoformat()}


@router.get("/database")
def local_database_diagnostic(
    deep: bool = False,
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    return database_diagnostic(scope.db, str(current_user.id), deep=deep)


@router.get("/backups")
def local_backup_inventory(
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    # The certified dependency authorizes this private metadata read. Only the
    # OPS-owned directory is inspected; callers cannot supply filesystem paths.
    if not os.environ.get("LOCALAPPDATA"):
        return {"state": "NO_RECOGNIZED_BACKUPS", "items": [], "paths_disclosed": False}
    root = Path(os.environ["LOCALAPPDATA"]) / "FinAnalytics" / "migration_backups"
    return list_ops_backups(root)


@router.get("/status")
def local_operations_status(current_user: UserResponseDTO = Depends(get_current_user)):
    with SessionLocal() as db:
        try:
            SingleTenantUserScopeGuard().resolve(db, current_user.id)
        except Exception:
            raise HTTPException(403, detail={"code": "OPERATIONS_OWNER_REQUIRED"}) from None
        certificate = {"state": "UNAVAILABLE", "expires_at": None, "days_remaining": None}
        try:
            cert = resolve_scope(db, current_user.id, "read")
            remaining = cert.expires_at - datetime.now(timezone.utc)
            certificate = {"state": "VALID", "expires_at": cert.expires_at.isoformat(),
                           "days_remaining": max(0, remaining.days),
                           "expiry_attention": remaining.total_seconds() <= 7 * 86400}
        except LedgerScopeDenied:
            pass
        version = db.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
        return {"session": "AUTHENTICATED_REQUEST", "certificate": certificate,
                "wealth_authorization": wealth_authorization_status(db, current_user.id),
                "database": {"schema_version": version, "quick_check": None,
                             "check_kind": "NOT_RUN_LIGHT_STATUS"},
                "services": {"backend": "RESPONDING", "frontend": "NOT_PROBED_BY_BACKEND"},
                "providers": {"brapi": market_data_service.brapi_provider.credential_state,
                              "BCB_SGS": "ADMITTED_NOT_PROBED", "CVM": "ADMITTED_NOT_PROBED",
                              "yfinance": "LEGACY_NOT_PROBED"},
                "ai_runtime": ai_runtime_status(),
                "ai_governance": ai_governance_summary(),
                "backups": {"state": "MANUAL_INVENTORY_AVAILABLE_ON_REQUEST", "paths_disclosed": False},
                "evaluated_at": datetime.now(timezone.utc).isoformat()}
