"""Declared scenario validation and D1–D4 operations."""
import hmac
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints, ValidationError, model_validator

from backend.api.planning_mapping import build_projection_assumptions
from backend.application.dtos.planning_dto import ProjectionAssumptionsRequestDTO, UserProvidedInitialWealthRequestDTO
from backend.application.services.planning_initial_wealth_fact_builder import build_user_initial_wealth_fact
from backend.domains.planning.projection import _require_valid_initial_wealth
from backend.infrastructure.persistence.repositories.saved_scenario_repository import SavedScenarioRepository

NAME = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=120)]
REVISION = Annotated[StrictInt, Field(ge=1, le=2**63 - 1)]


class SavedProjection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    initial_wealth: UserProvidedInitialWealthRequestDTO
    assumptions: ProjectionAssumptionsRequestDTO

    @model_validator(mode="after")
    def validate_declared_projection(self):
        wealth = self.initial_wealth
        if wealth.observed_at.utcoffset() is None:
            raise ValueError("Declared observation requires an explicit time zone.")
        try:
            wealth.observed_at.astimezone(timezone.utc)
        except OverflowError as error:
            raise ValueError("Declared observation is outside the supported range.") from error
        _require_valid_initial_wealth(build_user_initial_wealth_fact(amount=wealth.amount, observed_at=wealth.observed_at))
        build_projection_assumptions(self.assumptions)
        if self.assumptions.horizon_months is None:
            raise ValueError("Saved scenarios require a horizon in months.")
        return self

    def exact_payload(self, *, canonical=False):
        payload = self.model_dump(mode="json")
        for key, value in self.assumptions.model_dump().items():
            if isinstance(value, Decimal):
                payload["assumptions"][key] = decimal_text(value, canonical)
        payload["initial_wealth"]["amount"] = decimal_text(self.initial_wealth.amount, canonical)
        if canonical:
            payload["initial_wealth"]["observed_at"] = self.initial_wealth.observed_at.astimezone(timezone.utc).isoformat()
        return payload


def decimal_text(value: Decimal, canonical: bool) -> str:
    text = format(value, "f")
    if canonical:
        if not value:
            return "0"
        if "." in text:
            return text.rstrip("0").rstrip(".")
    return text


class SaveScenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: NAME
    projection: SavedProjection


class ReplaceSavedScenario(SaveScenario):
    expected_revision: REVISION


class SavedScenarioSummary(BaseModel):
    id: UUID
    name: str
    revision: int
    contract_version: int
    created_at: str
    updated_at: str


class SavedScenarioDetail(SavedScenarioSummary):
    # Values in the wire payload are exact plain decimal strings.
    projection: dict
    provenance: Literal["ASSUMPTION"] = "ASSUMPTION"


class CreationReceipt(BaseModel):
    id: UUID
    revision: Literal[1] = 1
    created_at: str


class SavedScenarioError(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code


def utc_now():
    return datetime.now(timezone.utc)


class SavedScenarios:
    def __init__(self, repository: SavedScenarioRepository, fingerprint_key: bytes, now: datetime):
        self.repository = repository
        self.key = fingerprint_key
        self.now = now.astimezone(timezone.utc)

    def create(self, request_key: str, payload: SaveScenario):
        canonical = json.dumps(
            {"name": payload.name, "projection": payload.projection.exact_payload(canonical=True)},
            sort_keys=True, separators=(",", ":"),
        ).encode()
        scoped_payload = self.repository.owner.bytes + canonical
        fingerprint = hmac.digest(self.key, scoped_payload, "sha256").hex()
        scenario_id = uuid4()
        now = self.now.isoformat(timespec="microseconds")
        expires = (self.now + timedelta(hours=24)).isoformat(timespec="microseconds")
        with self.repository.session.begin():
            created, receipt = self.repository.reserve_creation(request_key, scenario_id, fingerprint, now, expires)
            if created:
                self.repository.insert(scenario_id, payload.name, json.dumps(payload.projection.exact_payload()), now)
            elif not hmac.compare_digest(receipt["fingerprint"], fingerprint):
                raise SavedScenarioError(409, "SAVED_SCENARIO_CREATION_CONFLICT")
            elif self.repository.get(receipt["scenario_id"]) is None:
                raise SavedScenarioError(404, "SAVED_SCENARIO_NOT_FOUND")
        return created, CreationReceipt(id=receipt["scenario_id"], created_at=receipt["created_at"])

    def list(self):
        return self.repository.list()

    def detail(self, scenario_id: UUID):
        record = self.repository.get(scenario_id)
        if record is None:
            raise SavedScenarioError(404, "SAVED_SCENARIO_NOT_FOUND")
        return self._detail(record)

    def replace(self, scenario_id: UUID, payload: ReplaceSavedScenario):
        with self.repository.session.begin():
            record = self.repository.replace(
                scenario_id, payload.expected_revision, payload.name,
                json.dumps(payload.projection.exact_payload()), self.now.isoformat(timespec="microseconds"),
            )
            if record is None:
                self._stale_or_missing(scenario_id)
            return self._detail(record)

    def delete(self, scenario_id: UUID, expected_revision: int):
        with self.repository.session.begin():
            if not self.repository.delete(scenario_id, expected_revision):
                self._stale_or_missing(scenario_id)

    def _stale_or_missing(self, scenario_id):
        if self.repository.get(scenario_id) is None:
            raise SavedScenarioError(404, "SAVED_SCENARIO_NOT_FOUND")
        raise SavedScenarioError(409, "SAVED_SCENARIO_REVISION_CONFLICT")

    @staticmethod
    def _detail(record):
        if record["contract_version"] != 1:
            raise SavedScenarioError(409, "SAVED_SCENARIO_INCOMPATIBLE")
        try:
            projection = SavedProjection.model_validate_json(record["projection"]).exact_payload()
        except (ValidationError, ValueError) as error:
            raise SavedScenarioError(409, "SAVED_SCENARIO_INCOMPATIBLE") from error
        return SavedScenarioDetail(**{**record, "projection": projection})
