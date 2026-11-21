"""Authenticated persistence surface, separate from the projection API."""
import hmac
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from sqlalchemy.exc import SQLAlchemyError

from backend.api.dependencies.planning import CurrentPlanningUser, PlanningReadSession
from backend.application.services.saved_scenarios import (
    CreationReceipt, ReplaceSavedScenario, SaveScenario, SavedScenarioDetail, SavedScenarioError,
    SavedScenarioSummary, SavedScenarios, utc_now,
)
from backend.core.config import settings
from backend.infrastructure.persistence.repositories.saved_scenario_repository import SavedScenarioRepository

router = APIRouter(prefix="/saved-scenarios")
RevisionQuery = Annotated[int, Query(ge=1, le=2**63 - 1)]
RequestKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128,
                                   pattern=r"^[!-~]+$")]


def get_saved_scenarios(
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    now: Annotated[datetime, Depends(utc_now)],
):
    key = hmac.digest(settings.JWT_SECRET.encode(), b"finanalytics/planning/saved-scenario/create/v1", "sha256")
    return SavedScenarios(SavedScenarioRepository(db, current_user.id), key, now)


Service = Annotated[SavedScenarios, Depends(get_saved_scenarios)]


@contextmanager
def scenario_errors(response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    try:
        yield
    except SavedScenarioError as error:
        raise HTTPException(error.status, {"code": error.code}) from error
    except (SQLAlchemyError, ValueError, OverflowError) as error:
        raise HTTPException(500, "Internal Planning error.") from error


@router.post("", response_model=CreationReceipt, status_code=201, responses={200: {"model": CreationReceipt}})
def create(payload: SaveScenario, response: Response, service: Service, key: RequestKey):
    with scenario_errors(response):
        created, receipt = service.create(key, payload)
        response.status_code = 201 if created else 200
        return receipt


@router.get("", response_model=list[SavedScenarioSummary])
def list_owned(response: Response, service: Service):
    with scenario_errors(response):
        return service.list()


@router.get("/{scenario_id}", response_model=SavedScenarioDetail)
def detail(scenario_id: UUID, response: Response, service: Service):
    with scenario_errors(response):
        return service.detail(scenario_id)


@router.put("/{scenario_id}", response_model=SavedScenarioDetail)
def replace(scenario_id: UUID, payload: ReplaceSavedScenario, response: Response, service: Service):
    with scenario_errors(response):
        return service.replace(scenario_id, payload)


@router.delete("/{scenario_id}", status_code=204)
def delete(scenario_id: UUID, expected_revision: RevisionQuery, response: Response, service: Service):
    with scenario_errors(response):
        service.delete(scenario_id, expected_revision)
