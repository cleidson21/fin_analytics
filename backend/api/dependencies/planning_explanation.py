"""Explicit development gate, checked on issuance and every explanation request."""

from functools import lru_cache

from fastapi import HTTPException
from backend.core.config import settings


def explanation_demo_enabled():
    return settings.ENVIRONMENT == "development" and settings.PLANNING_EXPLANATION_DEMO_ENABLED is True


@lru_cache(maxsize=1)
def _demo_instance():
    from backend.integrations.ai.planning_explanation_http_demo import PlanningExplanationHTTPDemo
    return PlanningExplanationHTTPDemo()


def get_planning_explanation_demo():
    if not explanation_demo_enabled():
        raise HTTPException(503, detail={"code": "DEMO_DISABLED"})
    try:
        return _demo_instance()
    except Exception:
        raise HTTPException(503, detail={"code": "AUDIT_UNAVAILABLE"}) from None
