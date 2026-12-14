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
from backend.application.services.market_data_service import market_data_service
from backend.application.services.backup_inventory import list_ops_backups
from backend.database.session import SessionLocal


router = APIRouter(prefix="/operations", tags=["Local Operations"])


def ai_runtime_status() -> dict:
    """Report policy and non-probed states; never contact a model or provider."""
    return {"execution_policy": "LIVE_GATED",
            "deterministic_state": "IMPLEMENTED_NOT_PROBED",
            "ollama_state": "SUSPENDED_NOT_PROBED",
            "remote_consent_state": "NOT_EVALUATED"}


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
                "database": {"schema_version": version, "quick_check": None,
                             "check_kind": "NOT_RUN_LIGHT_STATUS"},
                "services": {"backend": "RESPONDING", "frontend": "NOT_PROBED_BY_BACKEND"},
                "providers": {"brapi": market_data_service.brapi_provider.credential_state,
                              "BCB_SGS": "ADMITTED_NOT_PROBED", "CVM": "ADMITTED_NOT_PROBED",
                              "yfinance": "LEGACY_NOT_PROBED"},
                "ai_runtime": ai_runtime_status(),
                "backups": {"state": "MANUAL_INVENTORY_AVAILABLE_ON_REQUEST", "paths_disclosed": False},
                "evaluated_at": datetime.now(timezone.utc).isoformat()}
