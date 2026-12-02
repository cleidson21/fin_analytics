"""String-money read contract for the governed CAP calculation."""
from typing import Literal

from pydantic import BaseModel, ConfigDict


class CapacityMonthResponseDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: str
    income: str | None
    expense: str | None
    net_cashflow: str | None
    complete: bool
    provisional: bool
    currency: str


class SustainableCapacityResponseDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["AVAILABLE", "REDUCED_COVERAGE", "UNAVAILABLE"]
    reason: str | None
    method: Literal["P25_NEAREST_RANK"]
    margin: str
    months: list[CapacityMonthResponseDTO]
    eligible_months: int
    coverage_months: int
    coverage_window: int
    period_start: str | None
    period_end: str | None
    mean: str | None
    median: str | None
    p25: str | None
    minimum: str | None
    maximum: str | None
    amplitude: str | None
    deficit_months: int | None
    deficit_frequency: str | None
    capacity_estimated: str | None
    reserve_destination: str | None
    capacity_residual: str | None
    reserve_shortfall: str | None
    provenance: str
    budget_reference: str
    recurrence_reference: str
