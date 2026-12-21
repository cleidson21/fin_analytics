"""Authenticated, certified Wealth scope independent of the Pierre ledger."""
from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.wealth_scope import (
    CertifiedWealthScope, DENIED, WealthScopeDenied, resolve_wealth_scope,
)
from backend.database.session import SessionLocal
from backend.core.config import settings
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope


def wealth_capability(request: Request) -> str:
    if request.method == "GET":
        return "wealth.read"
    if request.scope["route"].name in {"upload_import", "preview_import_destination",
                                        "confirm_import", "resume_import", "rollback_import",
                                        "preview_evolution_evidence", "confirm_evolution_evidence",
                                        "preview_evolution_baseline", "confirm_evolution_baseline"}:
        return "wealth.import"
    return "wealth.write"


def require_certified_wealth_scope(
    request: Request,
    current_user: UserResponseDTO = Depends(get_current_user),
):
    with SessionLocal() as db:
        try:
            db.execute(text("BEGIN"))
            cert = resolve_wealth_scope(db, current_user.id, wealth_capability(request))
            yield CertifiedWealthScope(db, cert)
        except WealthScopeDenied:
            db.rollback()
            raise HTTPException(403, detail={"code": "WEALTH_SCOPE_UNAVAILABLE"}) from None
        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(503, detail={"code": "WEALTH_SCOPE_TEMPORARILY_UNAVAILABLE"}) from None


def require_wealth_scope(
    request: Request,
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Explicit rollout switch; no failed-certificate fallback between domains."""
    if settings.WEALTH_SCOPE_ENABLED:
        yield from require_certified_wealth_scope(request, current_user)
    else:
        yield from require_certified_legacy_financial_scope(request, current_user)


def require_wealth_when_enabled(
    request: Request,
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Keep existing owned-run checks until the explicit D3 rollout is configured."""
    if settings.WEALTH_SCOPE_ENABLED:
        yield from require_certified_wealth_scope(request, current_user)
    else:
        yield None
