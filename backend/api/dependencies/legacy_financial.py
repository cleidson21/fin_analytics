"""Authenticate first, then resolve the explicitly certified personal ledger."""

from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import (
    CertifiedLedgerScope, DENIED, LedgerScopeDenied, resolve_scope,
)
from backend.database.session import SessionLocal
from backend.core.config import settings
from backend.domains.pierre.owned_categories import owned_labels


def requested_capability(request: Request) -> str:
    # Authorization follows the server-resolved operation, never an encoded URL
    # spelling or a caller-supplied selector. Both import routes have this name.
    operation = request.scope["route"].name
    if operation == "import_pierre_data":
        return "import"
    if operation in {"classify_transaction", "rollback_to_event", "customize_transaction", "set_monthly_budget_limit",
                     "set_recurring_expense_decision", "create_owned_category", "rename_owned_category",
                     "archive_owned_category", "create_monitor_rule", "update_monitor_rule",
                     "evaluate_monitor_rule", "acknowledge_monitor_occurrence", "set_desired_allocation"}:
        return "governance.write"
    if operation in {"get_history", "get_global_audit_log", "owned_category_history",
                     "recurring_expense_history"}:
        return "history"
    if request.method == "GET":
        return "read"
    raise LedgerScopeDenied(DENIED)


def require_certified_legacy_financial_scope(
    request: Request,
    current_user: UserResponseDTO = Depends(get_current_user),
):
    if not settings.LOCAL_LEDGER_ENABLED or settings.ENVIRONMENT != "development":
        raise HTTPException(status_code=403, detail=DENIED)
    with SessionLocal() as db:
        try:
            # Explicit SQLite read transaction, shared with the guarded handler.
            db.execute(text("BEGIN"))
            cert = resolve_scope(db, current_user.id, requested_capability(request))
            db.info["owned_category_labels"] = owned_labels(db, current_user.id)
            db.info["certified_account_names"] = tuple(
                (account.provider, account.external_id, account.name) for account in cert.accounts)
            yield CertifiedLedgerScope(db, cert)
        except (LedgerScopeDenied, OSError):
            db.rollback()
            raise HTTPException(status_code=403, detail=DENIED) from None
        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(status_code=503, detail="Certificação financeira temporariamente indisponível") from None
