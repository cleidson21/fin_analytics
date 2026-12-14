"""Authenticated, guarded Income V1 historical read."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.wealth import require_wealth_scope
from backend.application.services.wealth_scope import CertifiedWealthScope
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.exceptions.planning_portfolio_source_error import PlanningPortfolioSourceError
from backend.application.services.income_read import read_income
from backend.application.services.local_ledger_scope import CertifiedLedgerScope

router = APIRouter(prefix="/income", tags=["Income V1"])


@router.get("/payments")
def income_payments(current_user: UserResponseDTO = Depends(get_current_user),
                    scope: CertifiedLedgerScope | CertifiedWealthScope = Depends(require_wealth_scope)):
    try:
        return read_income(scope.db, current_user.id, date.today())
    except (PlanningPortfolioSourceError, ValueError):
        raise HTTPException(503, detail={"code": "INCOME_SCOPE_OR_SEMANTICS_UNAVAILABLE"}) from None
