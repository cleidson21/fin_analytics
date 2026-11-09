"""Shared dependency annotations for future authenticated Planning endpoints."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.database.session import get_db


CurrentPlanningUser = Annotated[UserResponseDTO, Depends(get_current_user)]
"""Authenticated user resolved through the existing async auth boundary."""


PlanningReadSession = Annotated[Session, Depends(get_db)]
"""Synchronous request-scoped session required by certified Planning readers."""


def require_disposable_budget_context():
    """This consumer is authorized only for isolated development data."""
    from fastapi import HTTPException
    from backend.core.config import settings
    from backend.database.engine import engine
    from backend.database.disposable import require_disposable_sqlite_url
    try:
        if settings.ENVIRONMENT != "development":
            raise RuntimeError("Development required")
        require_disposable_sqlite_url(engine.url, allow_memory=False)
    except Exception:
        raise HTTPException(503, detail={"code": "BUDGET_CONTEXT_DISABLED"}) from None


def get_goal_budget_context_service():
    from backend.application.services.goal_budget_context import GoalBudgetContextService
    return GoalBudgetContextService()
