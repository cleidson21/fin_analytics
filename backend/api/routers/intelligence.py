"""Owner-scoped, read-only deterministic intelligence surface."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.api.routers.monthly_budget import monthly_budget
from backend.api.routers.monitor import list_monitor_occurrences
from backend.api.routers.recurring_expenses import list_recurring_expenses
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.deterministic_intelligence import (
    build_insights, render_briefing, answer_intent, BRIEFING_TYPES, INTENTS)
from backend.application.services.income_read import read_income
from backend.application.exceptions.planning_portfolio_source_error import (
    PlanningPortfolioSourceError, PortfolioSourceFailure,
)
from backend.application.services.local_ledger_scope import CertifiedLedgerScope
from backend.application.services.market_read import market_registry, read_market_series
from backend.application.services.monthly_completeness import read_monthly_completeness
from backend.application.services.wealth_home_read_service import WealthHomeReadService
from backend.api.wealth_home_mapping import map_wealth_home
from backend.domain.enums.provider_type import ProviderType
from backend.domains.external_context import RegistryKey
from backend.domains.pierre.monetary import LedgerMoneyResolver
from backend.domains.pierre.repository import GovernedFinancialQuery
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus


router = APIRouter(prefix="/intelligence", tags=["Deterministic Intelligence"])


def _pending_myprofit_imports(db, user_id):
    owner = str(user_id).lower()
    return db.execute(select(SyncLogModel).where(
        func.lower(SyncLogModel.user_id).in_((owner, owner.replace("-", ""))),
        SyncLogModel.provider.in_((ProviderType.MYPROFIT_ATIVOS,
                                   ProviderType.MYPROFIT_EVOLUCAO,
                                   ProviderType.MYPROFIT_PROVENTOS)),
        SyncLogModel.status == SyncStatus.RUNNING
    ).order_by(SyncLogModel.start_time.desc()).limit(10)).scalars().all()


def _optional_portfolio_fact(read):
    try:
        return read()
    except PlanningPortfolioSourceError as error:
        if error.reason in {PortfolioSourceFailure.NO_DATA, PortfolioSourceFailure.NO_ELIGIBLE_AS_OF}:
            return None
        if error.reason == PortfolioSourceFailure.FORBIDDEN:
            raise HTTPException(403, detail={"code": "PORTFOLIO_SCOPE_UNAUTHORIZED"}) from None
        raise HTTPException(503, detail={"code": "PORTFOLIO_EVIDENCE_INCONSISTENT"}) from None


def _snapshot(month: str, user: UserResponseDTO, scope: CertifiedLedgerScope) -> dict:
    if len(month) != 7 or month[4] != "-" or not month[:4].isdigit() or not month[5:].isdigit() or not 1 <= int(month[5:]) <= 12 or month > date.today().strftime("%Y-%m"):
        raise HTTPException(422, detail={"code": "INTELLIGENCE_MONTH_INVALID"})
    try:
        budget = monthly_budget(month, user, scope)
    except (HTTPException, ValueError):
        budget = None
    cashflow = GovernedFinancialQuery(LedgerMoneyResolver(scope.certificate.accounts))\
        .get_monthly_observed_cashflow(scope.db, month)
    try:
        occurrences = list_monitor_occurrences(user, scope)
    except (HTTPException, ValueError):
        occurrences = None
    try:
        recurrences = list_recurring_expenses(date.today(), user, scope)
    except (HTTPException, ValueError):
        recurrences = None
    try:
        completeness = read_monthly_completeness(scope.db, scope.certificate, [month],
            current_month=date.today().strftime("%Y-%m"))[month]
    except (ValueError, KeyError):
        completeness = None
    try:
        income = _optional_portfolio_fact(lambda: read_income(scope.db, user.id, date.today()))
    except (ValueError, TypeError):
        income = None
    market = []
    for item in market_registry():
        try:
            market.append(read_market_series(scope.db, RegistryKey(item["key"]), days=90))
        except ValueError:
            market = None
            break
    pending = _pending_myprofit_imports(scope.db, user.id)
    try:
        wealth_home = _optional_portfolio_fact(lambda: map_wealth_home(WealthHomeReadService().read(
            scope.db, user.id, reference_month=month)).model_dump(mode="json"))
    except (ValueError, RuntimeError, TypeError):
        wealth_home = None
    return build_insights(month=month, budget=budget, cashflow=cashflow,
        occurrences=occurrences, recurrences=recurrences,
        completeness=completeness, income=income, market=market,
        pending_imports=[{"id": row.id, "provider": row.provider.value,
                          "start_time": row.start_time.isoformat()} for row in pending],
        wealth_home=wealth_home)


@router.get("/insights")
def intelligence_insights(month: str | None = Query(default=None),
                          current_user: UserResponseDTO = Depends(get_current_user),
                          scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    return _snapshot(month or date.today().strftime("%Y-%m"), current_user, scope)


@router.get("/briefings/{kind}")
def intelligence_briefing(kind: str, month: str | None = Query(default=None),
                         current_user: UserResponseDTO = Depends(get_current_user),
                         scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    if kind not in BRIEFING_TYPES:
        raise HTTPException(404, detail={"code": "BRIEFING_TYPE_UNKNOWN"})
    return render_briefing(_snapshot(month or date.today().strftime("%Y-%m"), current_user, scope), kind)


@router.get("/ask")
def ask_deterministic_intelligence(intent: str, month: str | None = Query(default=None),
                                   current_user: UserResponseDTO = Depends(get_current_user),
                                   scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    if intent not in INTENTS:
        raise HTTPException(422, detail={"code": "INTELLIGENCE_INTENT_UNKNOWN"})
    return answer_intent(_snapshot(month or date.today().strftime("%Y-%m"), current_user, scope), intent)
