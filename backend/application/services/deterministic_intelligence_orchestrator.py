"""Orchestrates read-only governed snapshots for Deterministic Intelligence.

Respects domain-exact authorization:
- Banking readers (budget, cashflow, recurrences, completeness, Health, budget monitor)
  execute ONLY when DOMAIN_BANKING is authorized with a live ledger scope.
- Wealth readers (income, observed composition, MyProfit pending runs, goals,
  Wealth Home investments, macro monitor) execute ONLY when DOMAIN_WEALTH is authorized.
"""
from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select

from backend.api.routers.monthly_budget import monthly_budget
from backend.api.routers.monitor import list_monitor_occurrences
from backend.api.routers.recurring_expenses import list_recurring_expenses
from backend.api.wealth_home_mapping import map_wealth_home
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.exceptions.planning_portfolio_source_error import (
    PlanningPortfolioSourceError,
    PortfolioSourceFailure,
)
from backend.application.services.deterministic_intelligence import build_insights
from backend.application.services.income_read import read_income
from backend.application.services.intelligence_authorization import (
    ALL_DOMAINS,
    DOMAIN_BANKING,
    DOMAIN_WEALTH,
    AuthorizedIntelligenceScope,
)
from backend.application.services.local_ledger_scope import CertifiedLedgerScope
from backend.application.services.market_read import market_registry, read_market_series
from backend.application.services.monthly_completeness import read_monthly_completeness
from backend.application.services.observed_composition_read import read_observed_composition
from backend.application.services.wealth_home_read_service import WealthHomeReadService
from backend.domain.enums.provider_type import ProviderType
from backend.domains.external_context import RegistryKey
from backend.domains.pierre.monetary import LedgerMoneyResolver
from backend.domains.pierre.repository import GovernedFinancialQuery
from backend.domains.planning.goal_monitoring import build_goal_monitoring_overview
from backend.domains.planning.readers import PlanningGoalReadQuery
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus


def validate_intelligence_month(month: str, *, today: date | None = None) -> str:
    """Validate YYYY-MM format and ensure month is not in the future."""
    current = today or date.today()
    if (
        len(month) != 7
        or month[4] != "-"
        or not month[:4].isdigit()
        or not month[5:].isdigit()
        or not 1 <= int(month[5:]) <= 12
        or month > current.strftime("%Y-%m")
    ):
        raise HTTPException(422, detail={"code": "INTELLIGENCE_MONTH_INVALID"})
    return month


def pending_myprofit_imports(db, user_id: UUID | str):
    """Return up to 10 pending MyProfit runs scoped to the owner (both UUID spellings)."""
    owner = str(user_id).lower()
    return (
        db.execute(
            select(SyncLogModel)
            .where(
                func.lower(SyncLogModel.user_id).in_((owner, owner.replace("-", ""))),
                SyncLogModel.provider.in_(
                    (
                        ProviderType.MYPROFIT_ATIVOS,
                        ProviderType.MYPROFIT_EVOLUCAO,
                        ProviderType.MYPROFIT_PROVENTOS,
                    )
                ),
                SyncLogModel.status == SyncStatus.RUNNING,
            )
            .order_by(SyncLogModel.start_time.desc())
            .limit(10)
        )
        .scalars()
        .all()
    )


def _optional_portfolio_fact(read):
    try:
        return read()
    except PlanningPortfolioSourceError as error:
        if error.reason in {PortfolioSourceFailure.NO_DATA, PortfolioSourceFailure.NO_ELIGIBLE_AS_OF}:
            return None
        if error.reason == PortfolioSourceFailure.FORBIDDEN:
            raise HTTPException(403, detail={"code": "PORTFOLIO_SCOPE_UNAUTHORIZED"}) from None
        raise HTTPException(503, detail={"code": "PORTFOLIO_EVIDENCE_INCONSISTENT"}) from None


def _read_goal_monitoring_summary(db, user_id: UUID) -> dict | None:
    try:
        goal_facts = PlanningGoalReadQuery().list_goals(db, user_id)
        if any(goal.user_id != user_id for goal in goal_facts):
            return None
        overview = build_goal_monitoring_overview(goal_facts)
        return {
            "total_goals": overview.summary.total_goals,
            "not_started": overview.summary.not_started,
            "in_progress": overview.summary.in_progress,
            "achieved": overview.summary.achieved,
            "exceeded": overview.summary.exceeded,
            "negative_current": overview.summary.negative_current,
            "unavailable": overview.summary.unavailable,
            "missing_current_count": sum(
                1 for item in overview.goals if any(f.value == "CURRENT_MISSING" for f in item.data_flags)
            ),
            "missing_contribution_count": sum(
                1
                for item in overview.goals
                if any(f.value == "MONTHLY_CONTRIBUTION_MISSING" for f in item.data_flags)
            ),
        }
    except Exception:
        return None


def _read_optional_observed_composition(db, user_id: UUID, as_of: date) -> dict | None:
    try:
        result = read_observed_composition(db, user_id, as_of, top_n=5)
        return result if isinstance(result, dict) else None
    except Exception:
        return None


def read_intelligence_snapshot(
    month: str,
    user: UserResponseDTO,
    scope: AuthorizedIntelligenceScope | CertifiedLedgerScope,
    *,
    today: date | None = None,
) -> dict:
    """Assemble one bounded deterministic snapshot strictly within authorized domains."""
    reference_today = today or date.today()
    valid_month = validate_intelligence_month(month, today=reference_today)

    if isinstance(scope, AuthorizedIntelligenceScope):
        db = scope.db
        allowed = scope.allowed_domains
        ledger_scope = scope.ledger_scope
        monitor_scope = scope.wealth_scope or scope.ledger_scope
    else:
        # Backwards-compatible fallback for direct legacy caller in isolated tests
        db = scope.db
        allowed = ALL_DOMAINS
        ledger_scope = scope
        monitor_scope = scope

    allow_banking = DOMAIN_BANKING in allowed and ledger_scope is not None
    allow_wealth = DOMAIN_WEALTH in allowed

    budget = None
    cashflow = None
    recurrences = None
    completeness = None
    if allow_banking and ledger_scope is not None:
        try:
            budget = monthly_budget(valid_month, user, ledger_scope)
        except (HTTPException, ValueError):
            budget = None

        cashflow = GovernedFinancialQuery(
            LedgerMoneyResolver(ledger_scope.certificate.accounts)
        ).get_monthly_observed_cashflow(db, valid_month)

        try:
            recurrences = list_recurring_expenses(
                as_of=reference_today,
                include_occurrences=False,
                current_user=user,
                scope=ledger_scope,
            )
        except (HTTPException, ValueError):
            recurrences = None

        try:
            completeness = read_monthly_completeness(
                db,
                ledger_scope.certificate,
                [valid_month],
                current_month=reference_today.strftime("%Y-%m"),
            )[valid_month]
        except (ValueError, KeyError):
            completeness = None

    occurrences = None
    if monitor_scope is not None:
        monitor_domain = (
            "ALL"
            if (allow_banking and allow_wealth)
            else ("MACRO" if allow_wealth else "BUDGET")
        )
        try:
            occurrences = list_monitor_occurrences(user, monitor_scope, domain=monitor_domain)
        except (HTTPException, ValueError):
            occurrences = None

    income = None
    market: list[dict] | None = None
    pending_imports: list[dict] | None = None
    goal_monitoring = None
    observed_composition = None

    if allow_wealth:
        try:
            income = _optional_portfolio_fact(lambda: read_income(db, user.id, reference_today))
        except (ValueError, TypeError):
            income = None

        market = []
        for item in market_registry():
            try:
                market.append(read_market_series(db, RegistryKey(item["key"]), days=90))
            except ValueError:
                market = None
                break

        pending_rows = pending_myprofit_imports(db, user.id)
        pending_imports = [
            {"id": row.id, "provider": row.provider.value, "start_time": row.start_time.isoformat()}
            for row in pending_rows
        ]
        goal_monitoring = _read_goal_monitoring_summary(db, user.id)
        observed_composition = _read_optional_observed_composition(db, user.id, reference_today)

    wealth_home = None
    if allow_banking or allow_wealth:
        try:
            raw_home = _optional_portfolio_fact(
                lambda: map_wealth_home(
                    WealthHomeReadService().read(db, user.id, reference_month=valid_month)
                ).model_dump(mode="json")
            )
            if raw_home is not None:
                # Strip cross-domain sections strictly when only one domain is authorized
                wealth_home = {
                    "goals": raw_home["goals"]
                    if allow_wealth
                    else {"status": "UNAVAILABLE", "total_count": 0},
                    "health": raw_home["health"]
                    if allow_banking
                    else {"status": "UNAVAILABLE", "net_cashflow": None},
                    "investments": raw_home["investments"]
                    if allow_wealth
                    else {"status": "UNAVAILABLE", "investment_wealth": None},
                }
        except (ValueError, RuntimeError, TypeError):
            wealth_home = None

    return build_insights(
        month=valid_month,
        budget=budget,
        cashflow=cashflow,
        occurrences=occurrences,
        recurrences=recurrences,
        completeness=completeness,
        income=income,
        market=market,
        pending_imports=pending_imports,
        wealth_home=wealth_home,
        goal_monitoring=goal_monitoring,
        observed_composition=observed_composition,
    )
