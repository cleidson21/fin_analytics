"""Minimal authenticated local diagnostics without disclosing private paths."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import LedgerScopeDenied, resolve_scope
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.application.services.market_data_service import market_data_service
from backend.database.session import SessionLocal


router = APIRouter(prefix="/operations", tags=["Local Operations"])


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
        integrity = db.execute(text("PRAGMA quick_check(1)")).scalar_one_or_none()
        return {"session": "AUTHENTICATED_REQUEST", "certificate": certificate,
                "database": {"schema_version": version, "quick_check": integrity,
                             "check_kind": "READ_ONLY_QUICK_CHECK_NOT_FULL_AUDIT"},
                "services": {"backend": "RESPONDING", "frontend": "NOT_PROBED_BY_BACKEND"},
                "providers": {"brapi": market_data_service.brapi_provider.credential_state,
                              "BCB_SGS": "ADMITTED_NOT_PROBED", "CVM": "ADMITTED_NOT_PROBED",
                              "yfinance": "LEGACY_NOT_PROBED"},
                "backups": {"state": "NO_CENTRAL_INVENTORY", "paths_disclosed": False},
                "evaluated_at": datetime.now(timezone.utc).isoformat()}
