"""Fail-closed owner and account scope for legacy MyProfit investment reads.

This reuses ADR-023's single-tenant and successful-run validation. It does not
authorize a first import or a new financial revision policy.
"""
from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.application.exceptions.planning_portfolio_source_error import PlanningPortfolioSourceError
from backend.application.services.planning_portfolio_source_resolver import PlanningPortfolioSourceResolver
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus


class MyProfitOwnerScopeDenied(Exception):
    pass


async def owned_myprofit_scope(
    session: AsyncSession, user_id: UUID, account_id: str | None,
    provider: ProviderType | None = None,
) -> tuple[str, tuple[str, ...]]:
    """Return one certified account and only this user's successful run IDs."""
    try:
        owner = UUID(str(user_id))
    except (TypeError, ValueError, AttributeError) as error:
        raise MyProfitOwnerScopeDenied() from error
    try:
        facts = await session.run_sync(lambda db: PlanningPortfolioSourceResolver().history(
            db, owner, date.today()))
    except PlanningPortfolioSourceError as error:
        raise MyProfitOwnerScopeDenied() from error
    scopes = {fact.provenance.account_id for fact in facts}
    if len(scopes) != 1 or None in scopes:
        raise MyProfitOwnerScopeDenied()
    canonical = next(iter(scopes))
    if account_id is not None and account_id != canonical:
        raise MyProfitOwnerScopeDenied()
    stmt = select(SyncLogModel.id).where(
        func.lower(SyncLogModel.user_id).in_((str(owner), owner.hex)),
        SyncLogModel.status == SyncStatus.SUCCESS,
    )
    if provider is not None:
        stmt = stmt.where(SyncLogModel.provider == provider)
    run_ids = tuple((await session.execute(stmt)).scalars())
    return canonical, run_ids
