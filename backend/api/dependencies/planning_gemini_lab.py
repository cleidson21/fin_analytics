"""Independent, default-off Gemini laboratory gate."""
from functools import lru_cache
from fastapi import HTTPException
from backend.core.config import settings
from backend.integrations.ai.planning_gemini_lab import configured_lab, LabError


@lru_cache(maxsize=1)
def _instance(path):
    return configured_lab(path)


def get_lab():
    if settings.ENVIRONMENT != "development" or not settings.PLANNING_GEMINI_LAB_ENABLED:
        raise HTTPException(503, detail={"code": "LAB_DISABLED"})
    try:
        if not settings.PLANNING_GEMINI_LAB_PRIVATE_FILE:
            raise LabError("LAB_UNAVAILABLE", 503)
        return _instance(settings.PLANNING_GEMINI_LAB_PRIVATE_FILE)
    except LabError as error:
        raise HTTPException(error.status, detail={"code": error.code}) from None
