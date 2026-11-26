"""Authenticated manual patrimonial register; existing ledger authority stays separate."""
from calendar import monthrange
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.exceptions.smart_context_ownership_error import (
    SmartContextOwnershipInconsistentError, SmartContextOwnershipUnavailableError,
)
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.database.session import get_db
from backend.domains.patrimonial.register import PatrimonialRegister, RegistryError, observed_portfolios, registry_available

router = APIRouter(prefix="/patrimonial", tags=["Patrimonial register"])
Owner = Annotated[UserResponseDTO, Depends(get_current_user)]
Database = Annotated[Session, Depends(get_db)]
Month = Annotated[str, Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]
Evidence = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,80}$")]
Kind = Literal["CASH", "INVESTMENT", "LIABILITY"]
Currency = Literal["BRL", "USD", "EUR", "GBP", "JPY"]
Amount = Annotated[str, StringConstraints(pattern=r"^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$")]


class RegistryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CertifiedAccountInput(RegistryInput):
    provider: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    external_id: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class SubjectInput(RegistryInput):
    kind: Kind
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    starts_on: date
    account: CertifiedAccountInput | None = None


class ObservationInput(RegistryInput):
    subject_id: UUID
    reference_date: date
    expected_revision: Annotated[int, Field(strict=True, ge=0)]
    amount: Amount | None
    currency: Currency | None = None
    reconciliation: Literal["UNKNOWN", "OUTSIDE", "INCLUDED", "LIABILITY"] | None = None
    evidence_reference: Evidence | None = None

    @model_validator(mode="after")
    def validate_value(self):
        if self.amount is None:
            if self.currency is not None or self.reconciliation is not None:
                raise ValueError("Invalidation cannot carry monetary values")
        elif self.currency is None or self.reconciliation is None:
            raise ValueError("Currency and reconciliation are required")
        elif self.currency == "JPY" and Decimal(self.amount) % 1:
            raise ValueError("JPY requires whole units")
        return self


class CoverageInput(RegistryInput):
    reference_date: date
    expected_revision: Annotated[int, Field(strict=True, ge=0)]
    assets_complete: Annotated[bool, Field(strict=True)]
    liabilities_complete: Annotated[bool, Field(strict=True)]
    portfolio_evidence_reference: Evidence | None = None

    @model_validator(mode="after")
    def validate_evidence(self):
        if self.assets_complete != (self.portfolio_evidence_reference is not None):
            raise ValueError("Asset coverage requires a verified reference date for the MyProfit snapshot")
        return self


def month_bounds(month: str) -> tuple[str, str]:
    year, number = (int(value) for value in month.split("-"))
    if year < 1900:
        raise HTTPException(422, detail={"code": "INVALID_REFERENCE_DATE"})
    return f"{month}-01", min(date.today(), date(year, number, monthrange(year, number)[1])).isoformat()


def _date_allowed(day: date):
    if day < date(1900, 1, 1) or day > date.today():
        raise HTTPException(422, detail={"code": "INVALID_REFERENCE_DATE"})


def _owner(db: Session, user: UserResponseDTO):
    try:
        return SingleTenantUserScopeGuard().resolve(db, user.id).user_id
    except (SmartContextOwnershipInconsistentError, SmartContextOwnershipUnavailableError):
        raise HTTPException(403, detail={"code": "PATRIMONIAL_OWNER_REQUIRED"}) from None


def _write(db, user, operation):
    try:
        if not registry_available(db):
            raise RegistryError(503, "PATRIMONIAL_SCHEMA_PENDING")
        # Reserve the writer before reading the expected revision or certification.
        db.execute(text("BEGIN IMMEDIATE"))
        register = PatrimonialRegister(db, _owner(db, user))
        result = operation(register)
        db.commit()
        return result
    except RegistryError as error:
        db.rollback()
        raise HTTPException(error.status, detail={"code": error.code}) from None
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail={"code": "PATRIMONIAL_CONFLICT"}) from None
    except OperationalError:
        db.rollback()
        raise HTTPException(503, detail={"code": "PATRIMONIAL_WRITE_UNAVAILABLE"}) from None


@router.get("/register")
def read_register(response: Response, user: Owner, db: Database, month: Month, reference_date: date | None = None):
    response.headers["Cache-Control"] = "no-store"
    db.execute(text("BEGIN"))
    owner = _owner(db, user)
    if not registry_available(db):
        return {"available": False}
    start, end = month_bounds(month)
    day = reference_date.isoformat() if reference_date is not None else None
    if day is not None and not start <= day <= end:
        raise HTTPException(422, detail={"code": "INVALID_REFERENCE_DATE"})
    return PatrimonialRegister(db, owner).register_month(month, start, end, day)


@router.post("/subjects", status_code=201)
def create_subject(request: SubjectInput, user: Owner, db: Database):
    _date_allowed(request.starts_on)
    account = (request.account.provider, request.account.external_id) if request.account is not None else None
    return _write(db, user, lambda register: {
        "id": register.create_subject(request.kind, request.label, account, request.starts_on),
    })


@router.post("/observations", status_code=201)
def append_observation(request: ObservationInput, user: Owner, db: Database):
    _date_allowed(request.reference_date)
    return _write(db, user, lambda register: {
        "revision": register.append_observation(
            request.subject_id.hex, request.reference_date, request.expected_revision,
            Decimal(request.amount) if request.amount is not None else None, request.currency,
            request.reconciliation, request.evidence_reference,
        ),
    })


@router.post("/coverage", status_code=201)
def declare_coverage(request: CoverageInput, user: Owner, db: Database):
    _date_allowed(request.reference_date)
    return _write(db, user, lambda register: {
        "revision": register.declare_coverage(
            request.reference_date, request.expected_revision, request.assets_complete,
            request.liabilities_complete, request.portfolio_evidence_reference,
        ),
    })


@router.get("/history")
def read_history(response: Response, user: Owner, db: Database, window: Literal["3M", "6M", "1A", "2A", "ALL"] = "1A"):
    response.headers["Cache-Control"] = "no-store"
    db.execute(text("BEGIN"))
    owner = _owner(db, user)
    if not registry_available(db):
        return {"available": False}
    register = PatrimonialRegister(db, owner)
    facts = observed_portfolios(db, owner)
    observed_start, observed_end = db.execute(text("""
        SELECT min(reference_date), max(reference_date)
        FROM patrimonial_observations WHERE owner_id=:owner
    """), {"owner": owner.hex}).one()
    bounds = list(facts)
    if observed_start is not None:
        bounds.extend([observed_start[:7], observed_end[:7]])
    if not bounds:
        return {"available": True, "series": []}

    start_year, start_month = map(int, min(bounds).split("-"))
    end_year, end_month = map(int, max(bounds).split("-"))
    first = start_year * 12 + start_month - 1
    last = end_year * 12 + end_month - 1
    window_size = {"3M": 3, "6M": 6, "1A": 12, "2A": 24}.get(window)
    if window_size is not None:
        first = max(first, last - window_size + 1)
    months = [f"{index // 12:04d}-{index % 12 + 1:02d}" for index in range(first, last + 1)]
    return {
        "available": True,
        "series": register.series(month_bounds(months[0])[0], month_bounds(months[-1])[1], months, facts),
    }
