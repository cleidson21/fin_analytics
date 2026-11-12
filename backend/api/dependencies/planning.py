"""Shared dependency annotations for future authenticated Planning endpoints."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies.auth import get_current_user, oauth2_scheme
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.database.session import get_db


CurrentPlanningUser = Annotated[UserResponseDTO, Depends(get_current_user)]
"""Authenticated user resolved through the existing async auth boundary."""


PlanningReadSession = Annotated[Session, Depends(get_db)]
"""Synchronous request-scoped session required by certified Planning readers."""


def require_disposable_budget_context(request: Request = None):
    """Admit disposable data or the explicit local application's finite session."""
    from fastapi import HTTPException
    from backend.core.config import settings
    from backend.database.engine import engine
    from backend.database.disposable import require_disposable_sqlite_url
    from backend.application.services.local_ledger_scope import LedgerScopeDenied
    if request is not None and (request.client is None or request.client.host not in {'127.0.0.1', '::1'}):
        raise HTTPException(403, detail={"code": "BUDGET_CONTEXT_FORBIDDEN"})
    try:
        if settings.ENVIRONMENT != "development" or not settings.PLANNING_HEALTH_READ_ONLY_ENABLED:
            raise RuntimeError("Development required")
        authorization = getattr(request.app.state, 'health_operational_session', None) if request else None
        if authorization is None:
            require_disposable_sqlite_url(engine.url, allow_memory=False)
        else:
            from backend.application.services.health_operational_session import HealthOperationalSession
            if not isinstance(authorization, HealthOperationalSession):
                raise RuntimeError('Invalid Health authorization')
            authorization.validate(engine.url)
        return authorization
    except LedgerScopeDenied:
        raise HTTPException(403, detail={"code": "BUDGET_CONTEXT_FORBIDDEN"}) from None
    except Exception:
        raise HTTPException(503, detail={"code": "BUDGET_CONTEXT_DISABLED"}) from None


def get_goal_budget_context_service():
    from backend.application.services.goal_budget_context import GoalBudgetContextService
    return GoalBudgetContextService()


async def get_budget_read_only_session(request: Request):
    from fastapi import HTTPException
    from sqlalchemy.exc import SQLAlchemyError
    from backend.database.engine import engine
    from backend.database.health_read_only import health_read_only_session
    from backend.application.services.local_ledger_scope import LedgerScopeDenied
    authorization = require_disposable_budget_context(request)
    try:
        async with health_read_only_session(engine.url, authorization=authorization) as db:
            yield db
    except LedgerScopeDenied:
        raise HTTPException(403, detail={"code": "BUDGET_CONTEXT_FORBIDDEN"}) from None
    except (RuntimeError, OSError, SQLAlchemyError):
        raise HTTPException(503, detail={"code": "BUDGET_CONTEXT_UNAVAILABLE"}) from None


BudgetReadOnlySession = Annotated[AsyncSession, Depends(get_budget_read_only_session)]


async def get_budget_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: BudgetReadOnlySession,
):
    from backend.api.dependencies.auth import authenticate_access_token
    from backend.application.services.local_ledger_scope import HEALTH_GOAL_BUDGET_READ
    authorization = db.info.get('health_operational_session')
    return await authenticate_access_token(token, db, allowed_scope=HEALTH_GOAL_BUDGET_READ,
        required_session_id=authorization.session_id if authorization else None)


BudgetCurrentUser = Annotated[UserResponseDTO, Depends(get_budget_current_user)]


async def require_certified_budget_context(
    current_user: BudgetCurrentUser, db: BudgetReadOnlySession,
):
    """Authorize this GOAL consumer before B5 sources, in their read snapshot."""
    from fastapi import HTTPException
    from sqlalchemy.exc import SQLAlchemyError
    from backend.application.services.local_ledger_scope import (
        HEALTH_GOAL_BUDGET_READ, LedgerScopeDenied, resolve_scope,
    )
    try:
        await db.run_sync(lambda session: resolve_scope(session, current_user.id, HEALTH_GOAL_BUDGET_READ))
        yield db
    except (LedgerScopeDenied, OSError):
        await db.rollback()
        raise HTTPException(403, detail={"code": "BUDGET_CONTEXT_FORBIDDEN"}) from None
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(503, detail={"code": "BUDGET_CONTEXT_UNAVAILABLE"}) from None


CertifiedBudgetContextSession = Annotated[AsyncSession, Depends(require_certified_budget_context)]
