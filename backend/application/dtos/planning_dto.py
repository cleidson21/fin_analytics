"""Strict public Planning API DTO primitives and request boundaries."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal, Optional, Union
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StrictInt,
    StrictBool,
    WithJsonSchema,
    field_validator,
    model_validator,
)

from backend.domains.planning.assumptions import (
    ContributionTiming,
    OutputMode,
    RateBasis,
    ReturnType,
)
from backend.domains.planning.facts import InitialWealthScope, InitialWealthSource
from backend.domains.planning.required_contribution_solver import (
    RequiredContributionStatus,
)
from backend.domains.planning.goal_planning import GoalPlanningStatus
from backend.domains.planning.goal_monitoring import GoalDataFlag, GoalProgressState
from backend.domains.planning.goal_batch_contribution import (
    GOAL_BATCH_CONTRIBUTION_MAX_GOALS,
    GoalBatchContributionAvailability,
    GoalBatchContributionImpediment,
)
from backend.domains.planning.target_basis import TargetValueBasis
from backend.domains.planning.goal_budget import require_budget_money
from backend.domains.planning.target_solver import TargetAchievementStatus
from backend.domains.planning.scenario_comparison import ScenarioArchetype
from backend.domain.enums.goal_status import GoalStatus
from backend.domain.enums.goal_type import GoalType


_DECIMAL_STRING_PATTERN = re.compile(r"^-?\d+(?:\.\d+)?$")
_ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ISO_DATETIME_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}T")


def _parse_decimal_string(value: Any) -> Decimal:
    """Accept only finite non-exponent JSON decimal strings without coercion."""

    if type(value) is not str:
        raise ValueError("financial values must be decimal strings")
    if not _DECIMAL_STRING_PATTERN.fullmatch(value):
        raise ValueError("financial values must be plain decimal strings")
    try:
        decimal_value = Decimal(value)
    except (InvalidOperation, ValueError) as error:  # Defensive for Decimal variants.
        raise ValueError("financial values must be valid decimal strings") from error
    if not decimal_value.is_finite():
        raise ValueError("financial values must be finite")
    return decimal_value


def _serialize_decimal(value: Decimal) -> str:
    """Serialize certified Decimal truth without float conversion or rounding."""

    if not isinstance(value, Decimal):
        raise TypeError("financial response values must be Decimal")
    if not value.is_finite():
        raise ValueError("financial response values must be finite")
    return str(value)


def _parse_iso_date(value: Any) -> date:
    if type(value) is not str or not _ISO_DATE_PATTERN.fullmatch(value):
        raise ValueError("dates must use ISO YYYY-MM-DD strings")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError("dates must use valid ISO YYYY-MM-DD strings") from error


def _parse_iso_datetime(value: Any) -> datetime:
    if type(value) is not str or not _ISO_DATETIME_PREFIX.match(value):
        raise ValueError("timestamps must use ISO-8601 datetime strings")
    try:
        return datetime.fromisoformat(value)
    except ValueError as error:
        raise ValueError("timestamps must use valid ISO-8601 datetime strings") from error


StrictDecimalString = Annotated[
    Decimal,
    BeforeValidator(_parse_decimal_string, json_schema_input_type=str),
    PlainSerializer(_serialize_decimal, return_type=str, when_used="json"),
    WithJsonSchema(
        {
            "type": "string",
            "pattern": r"^-?\d+(?:\.\d+)?$",
            "description": "Finite plain decimal string; JSON numbers are not accepted.",
        }
    ),
]
"""Decimal-only JSON string primitive that preserves the declared scale."""

StrictISODate = Annotated[
    date,
    BeforeValidator(_parse_iso_date, json_schema_input_type=str),
    WithJsonSchema({"type": "string", "format": "date"}),
]
"""Date-only request primitive; datetimes are not accepted for monthly semantics."""

StrictISODatetime = Annotated[
    datetime,
    BeforeValidator(_parse_iso_datetime, json_schema_input_type=str),
    WithJsonSchema({"type": "string", "format": "date-time"}),
]
"""Explicit provenance timestamp primitive; no timestamp is manufactured."""


class _PlanningRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UserProvidedInitialWealthRequestDTO(_PlanningRequestDTO):
    """Caller-provided wealth, intentionally never labeled as a certified fact."""

    source: Literal[InitialWealthSource.USER_PROVIDED_SCENARIO]
    amount: StrictDecimalString
    observed_at: StrictISODatetime


class GoalCurrentAmountInitialWealthRequestDTO(_PlanningRequestDTO):
    """A selector only; future endpoints resolve its owned Goal on the server."""

    source: Literal[InitialWealthSource.GOAL_CURRENT_AMOUNT]
    goal_id: UUID


class InvestmentPortfolioSnapshotInitialWealthRequestDTO(_PlanningRequestDTO):
    """Server-resolved ADR-023 selector with no client-certified portfolio facts."""

    source: Literal[InitialWealthSource.INVESTMENT_PORTFOLIO_SNAPSHOT]


InitialWealthSelectorRequestDTO = Annotated[
    Union[
        UserProvidedInitialWealthRequestDTO,
        GoalCurrentAmountInitialWealthRequestDTO,
        InvestmentPortfolioSnapshotInitialWealthRequestDTO,
    ],
    Field(discriminator="source"),
]


class GoalPathCurrentAmountInitialWealthRequestDTO(_PlanningRequestDTO):
    """Path Goal selector; the client cannot select a second certified Goal."""

    source: Literal[InitialWealthSource.GOAL_CURRENT_AMOUNT]


GoalPlanningInitialWealthSelectorRequestDTO = Annotated[
    Union[
        UserProvidedInitialWealthRequestDTO,
        GoalPathCurrentAmountInitialWealthRequestDTO,
        InvestmentPortfolioSnapshotInitialWealthRequestDTO,
    ],
    Field(discriminator="source"),
]


class ProjectionAssumptionsRequestDTO(_PlanningRequestDTO):
    """Complete API echo of the immutable ProjectionAssumptions input contract."""

    as_of_date: StrictISODate
    scenario_monthly_contribution: StrictDecimalString
    expected_return_rate: StrictDecimalString
    return_type: ReturnType
    output_mode: OutputMode
    inflation_rate: Optional[StrictDecimalString] = None
    horizon_months: Optional[StrictInt] = None
    target_date: Optional[StrictISODate] = None
    rate_basis: RateBasis
    contribution_timing: ContributionTiming


class ProjectionRequestDTO(_PlanningRequestDTO):
    """Request for one transient certified forward projection."""

    initial_wealth: InitialWealthSelectorRequestDTO
    assumptions: ProjectionAssumptionsRequestDTO


class TargetAchievementRequestDTO(ProjectionRequestDTO):
    """Request for one target solve in the explicit output-value basis."""

    target_amount: StrictDecimalString
    target_value_basis: TargetValueBasis


class RequiredContributionRequestDTO(ProjectionRequestDTO):
    """Request for one certified required-contribution solve."""

    target_amount: StrictDecimalString
    target_value_basis: TargetValueBasis


class GoalBatchContributionAssumptionsRequestDTO(_PlanningRequestDTO):
    """Explicit shared assumptions for a batch of certified Goal solves."""

    as_of_date: StrictISODate
    expected_return_rate: StrictDecimalString
    return_type: ReturnType
    output_mode: OutputMode
    inflation_rate: Optional[StrictDecimalString] = None
    horizon_months: StrictInt
    rate_basis: RateBasis
    contribution_timing: ContributionTiming


class GoalBatchContributionPreviewRequestDTO(_PlanningRequestDTO):
    """Ordered, bounded Goal selection with no caller-supplied wealth values."""

    goal_ids: tuple[UUID, ...] = Field(
        min_length=1,
        max_length=GOAL_BATCH_CONTRIBUTION_MAX_GOALS,
    )
    assumptions: GoalBatchContributionAssumptionsRequestDTO
    target_value_basis: TargetValueBasis

    @model_validator(mode="after")
    def reject_duplicate_goal_ids(self):
        if len(set(self.goal_ids)) != len(self.goal_ids):
            raise ValueError("goal_ids must not contain duplicates")
        return self


class GoalBudgetAssumptionsRequestDTO(_PlanningRequestDTO):
    """One explicit nominal premise set shared by both distributions."""

    as_of_date: StrictISODate
    expected_return_rate: StrictDecimalString = Field(
        description="Effective annual fraction greater than -1."
    )
    return_type: Literal[ReturnType.NOMINAL]
    output_mode: Literal[OutputMode.NOMINAL]
    horizon_months: StrictInt = Field(ge=1, le=1200)
    rate_basis: Literal[RateBasis.EFFECTIVE_ANNUAL]
    contribution_timing: Literal[ContributionTiming.END_OF_MONTH]

    @field_validator("expected_return_rate")
    @classmethod
    def validate_rate(cls, value: Decimal) -> Decimal:
        if value <= Decimal("-1"):
            raise ValueError("expected_return_rate must be greater than -1")
        return value


class GoalBudgetAllocationRequestDTO(_PlanningRequestDTO):
    goal_id: UUID
    scenario_monthly_contribution: StrictDecimalString = Field(
        description="Nonnegative money with at most two fractional digits."
    )

    @field_validator("scenario_monthly_contribution")
    @classmethod
    def validate_money(cls, value: Decimal) -> Decimal:
        return require_budget_money(value)


class GoalBudgetScenarioRequestDTO(_PlanningRequestDTO):
    scenario_id: Literal["A", "B"]
    allocations: tuple[GoalBudgetAllocationRequestDTO, ...] = Field(
        min_length=1, max_length=GOAL_BATCH_CONTRIBUTION_MAX_GOALS
    )


class GoalBudgetPreviewRequestDTO(_PlanningRequestDTO):
    """Exactly A/B over the same ordered owned Goal set and monthly budget."""

    goal_ids: tuple[UUID, ...] = Field(
        min_length=1, max_length=GOAL_BATCH_CONTRIBUTION_MAX_GOALS
    )
    monthly_budget: StrictDecimalString = Field(
        description="Explicit nonnegative monthly budget, at most two fractional digits."
    )
    assumptions: GoalBudgetAssumptionsRequestDTO
    target_value_basis: Literal[TargetValueBasis.NOMINAL]
    scenarios: tuple[GoalBudgetScenarioRequestDTO, GoalBudgetScenarioRequestDTO]

    @field_validator("monthly_budget")
    @classmethod
    def validate_money(cls, value: Decimal) -> Decimal:
        return require_budget_money(value)

    @model_validator(mode="after")
    def validate_selection(self):
        if len(set(self.goal_ids)) != len(self.goal_ids):
            raise ValueError("goal_ids must not contain duplicates")
        if tuple(s.scenario_id for s in self.scenarios) != ("A", "B"):
            raise ValueError("scenarios must be ordered A then B")
        for scenario in self.scenarios:
            ids = tuple(a.goal_id for a in scenario.allocations)
            if len(set(ids)) != len(ids) or set(ids) != set(self.goal_ids):
                raise ValueError("each scenario must allocate to every selected Goal once")
        return self


class GoalPlanningRequestDTO(_PlanningRequestDTO):
    """Owned-Goal Planning request; Goal facts stay exclusively server-side."""

    initial_wealth: GoalPlanningInitialWealthSelectorRequestDTO
    assumptions: ProjectionAssumptionsRequestDTO
    target_value_basis: Optional[TargetValueBasis] = None


class ScenarioDefinitionRequestDTO(_PlanningRequestDTO):
    """One explicit ordered scenario; financial comparability stays in the domain."""

    scenario_id: str
    initial_wealth: InitialWealthSelectorRequestDTO
    assumptions: ProjectionAssumptionsRequestDTO
    label: Optional[str] = None
    archetype: Optional[ScenarioArchetype] = None


class ScenarioComparisonRequestDTO(_PlanningRequestDTO):
    """Transient request with an explicit reference and optional shared target pair."""

    scenarios: tuple[ScenarioDefinitionRequestDTO, ...]
    reference_scenario_id: str
    target_amount: Optional[StrictDecimalString] = None
    target_value_basis: Optional[TargetValueBasis] = None


class PlanningFactAsOfResponseDTO(BaseModel):
    """Public temporal anchor for a source fact."""

    reference_month: Optional[str]
    observed_at: Optional[datetime]


class PlanningFactProvenanceResponseDTO(BaseModel):
    """Public provenance excluding internal table names and SQL implementation detail."""

    source_type: Optional[str]
    goal_id: Optional[UUID]
    account_id: Optional[str]
    reference_month: Optional[str]
    run_id: Optional[str]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]


class InitialWealthFactResponseDTO(BaseModel):
    """Public, source-preserving response representation of one wealth origin."""

    source: InitialWealthSource
    amount: str
    scope: InitialWealthScope
    as_of: PlanningFactAsOfResponseDTO
    provenance: PlanningFactProvenanceResponseDTO


class PortfolioSourcePreviewResponseDTO(BaseModel):
    """Minimal ADR-023 preview without account or import-run identifiers."""

    model_config = ConfigDict(extra="forbid")
    availability: Literal["AVAILABLE"] = "AVAILABLE"
    source: Literal[InitialWealthSource.INVESTMENT_PORTFOLIO_SNAPSHOT]
    scope: Literal[InitialWealthScope.INVESTMENT_PORTFOLIO]
    amount: StrictDecimalString
    currency: Literal["BRL"] = "BRL"
    as_of_date: date
    reference_month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    source_type: Literal["MYPROFIT_EVOLUCAO"]
    snapshot_version_updated_at: datetime


class ProjectionAssumptionsResponseDTO(BaseModel):
    """String-safe response echo without changing domain Decimal values."""

    as_of_date: date
    scenario_monthly_contribution: str
    expected_return_rate: str
    return_type: ReturnType
    output_mode: OutputMode
    inflation_rate: Optional[str]
    horizon_months: Optional[int]
    target_date: Optional[date]
    rate_basis: RateBasis
    contribution_timing: ContributionTiming


class ProjectionPeriodResponseDTO(BaseModel):
    """One already-calculated monthly period; all financial values are strings."""

    period: int
    period_end: date
    opening_wealth: str
    contribution: str
    projected_return: str
    ending_wealth: str
    cumulative_contributions: str
    cumulative_projected_growth: str


class PlanningExplanationReferenceDTO(BaseModel):
    reference: str
    issued_at: datetime
    expires_at: datetime


class PlanningExplanationRequestDTO(_PlanningRequestDTO):
    reference: str = Field(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]{43}$")
    explanation_requested: StrictBool

    @field_validator("explanation_requested")
    @classmethod
    def require_explicit_request(cls, value):
        if value is not True:
            raise ValueError("an explicit explanation request is required")
        return value


class PlanningExplanationResponseDTO(BaseModel):
    status: Literal["APPROVED"]
    demonstration: Literal[True]
    provider_id: str
    model_id: str
    content: dict[str, Any]
    presentation: dict[str, Any] | None = None
    validation: dict[str, str]


class ForwardProjectionResponseDTO(BaseModel):
    """Public representation of the certified ForwardProjectionResult."""

    initial_wealth_fact: InitialWealthFactResponseDTO
    assumptions: ProjectionAssumptionsResponseDTO
    effective_projection_annual_rate: str
    monthly_equivalent_rate: str
    periods: tuple[ProjectionPeriodResponseDTO, ...]
    initial_wealth: str
    final_wealth: str
    total_contributions: str
    total_projected_growth: str
    as_of_date: date
    horizon_months: int
    explanation_reference: Optional[PlanningExplanationReferenceDTO] = Field(default=None, exclude_if=lambda v: v is None)


class TargetAchievementResultResponseDTO(BaseModel):
    """Certified target result without introducing new target-crossing logic."""

    status: TargetAchievementStatus
    target_amount: str
    initial_wealth_fact: InitialWealthFactResponseDTO
    assumptions: ProjectionAssumptionsResponseDTO
    achievement_period: Optional[int]
    achievement_date: Optional[date]
    months_required: Optional[int]
    achieved_wealth: Optional[str]
    projection_result: Optional[ForwardProjectionResponseDTO]


class TargetAchievementResponseDTO(TargetAchievementResultResponseDTO):
    """Target endpoint result plus the explicitly requested target-value basis."""

    target_value_basis: TargetValueBasis


class RequiredContributionResponseDTO(BaseModel):
    """Public representation of the certified RequiredContributionResult."""

    status: RequiredContributionStatus
    target_amount: str
    target_value_basis: TargetValueBasis
    initial_wealth_fact: InitialWealthFactResponseDTO
    assumptions_template: ProjectionAssumptionsResponseDTO
    required_monthly_contribution: str
    solved_assumptions: ProjectionAssumptionsResponseDTO
    target_achievement_result: TargetAchievementResultResponseDTO


class GoalBatchContributionAssumptionsResponseDTO(BaseModel):
    """Effective shared inputs, excluding the solver-owned contribution candidate."""

    as_of_date: date
    expected_return_rate: str
    return_type: ReturnType
    output_mode: OutputMode
    inflation_rate: Optional[str]
    horizon_months: int
    rate_basis: RateBasis
    contribution_timing: ContributionTiming


class GoalBatchContributionItemResponseDTO(BaseModel):
    """One ordered Goal result without recommendation or feasibility semantics."""

    goal_id: UUID
    name: str
    target_amount: Optional[str]
    current_amount: Optional[str]
    target_value_basis: TargetValueBasis
    assumptions: GoalBatchContributionAssumptionsResponseDTO
    availability: GoalBatchContributionAvailability
    impediment_code: Optional[GoalBatchContributionImpediment]
    calculation_status: Optional[RequiredContributionStatus]
    required_monthly_contribution: Optional[str]


class GoalBatchContributionPreviewResponseDTO(BaseModel):
    """Transient ordered contribution previews for selected owned Goals."""

    results: tuple[GoalBatchContributionItemResponseDTO, ...]


class GoalPlanningFactResponseDTO(BaseModel):
    """Public owned-Goal context, preserving Decimal values as strings."""

    goal_id: UUID
    name: str
    description: Optional[str]
    goal_type: GoalType
    status: GoalStatus
    target_amount: str
    target_date: Optional[date]
    current_amount: Optional[str]
    goal_planned_monthly_contribution: Optional[str]
    priority: Optional[int]
    linked_account_id: Optional[str]
    created_at: datetime
    updated_at: datetime


class PlannedGoalContributionBasisDTO(BaseModel):
    """Basis of the declared Goal monthly contribution in this BRL context."""

    currency: Literal["BRL"] = "BRL"
    periodicity: Literal["MONTHLY"] = "MONTHLY"
    source: Literal["GOAL_PLANNED_CONTRIBUTION"] = "GOAL_PLANNED_CONTRIBUTION"


class PlanningSelicObservationDTO(BaseModel):
    provider: Literal["BCB_SGS"]
    series_id: Literal["432"]
    unit: Literal["PERCENT_PER_YEAR"]
    value: str
    observation_date: date
    known_from: datetime
    source_url: str
    license_id: str


class PlanningSelicReferenceDTO(BaseModel):
    status: Literal[
        "AVAILABLE", "NO_OBSERVATION", "UNCONFIRMED_FRESHNESS", "DATE_OUT_OF_SCOPE",
        "TEMPORALLY_INCOMPATIBLE", "INVALID_OBSERVATION",
    ]
    as_of_date: date
    consulted_at: datetime
    freshness: Literal["CURRENT", "UNKNOWN", "STALE"] | None = None
    observation: PlanningSelicObservationDTO | None = None


class PlanningIpcaObservationDTO(BaseModel):
    provider: Literal["BCB_SGS"]
    series_id: Literal["433"]
    unit: Literal["PERCENT_MONTHLY_CHANGE"]
    source_name: Literal["IBGE"]
    value: str
    reference_period_end: date
    known_from: datetime
    source_url: str
    license_id: str


class PlanningIpcaReferenceDTO(BaseModel):
    status: Literal[
        "AVAILABLE", "NO_OBSERVATION", "UNCONFIRMED_FRESHNESS", "DATE_OUT_OF_SCOPE",
        "TEMPORALLY_INCOMPATIBLE", "INVALID_OBSERVATION",
    ]
    as_of_date: date
    consulted_at: datetime
    freshness: Literal["CURRENT", "UNKNOWN", "STALE"] | None = None
    observation: PlanningIpcaObservationDTO | None = None


class PlanningGoalContextResponseDTO(BaseModel):
    """Minimum owned-Goal context used only to seed transient Planning inputs."""

    goal_id: UUID
    name: str
    goal_type: GoalType
    status: GoalStatus
    target_amount: str
    current_amount: Optional[str]
    planned_monthly_contribution: Optional[str]
    planned_contribution_basis: PlannedGoalContributionBasisDTO = Field(
        default_factory=PlannedGoalContributionBasisDTO,
    )
    target_date: Optional[date]


class GoalProgressResponseDTO(BaseModel):
    """Decimal-safe nominal cadastral progress for one owned Goal."""

    goal_id: UUID
    name: str
    target_amount: Optional[str]
    current_amount: Optional[str]
    gap_amount: Optional[str]
    completion_percent: Optional[str]


class GoalMonitoringSummaryResponseDTO(BaseModel):
    """Count-only summary over the complete owned Goal collection."""

    total_goals: int
    not_started: int
    in_progress: int
    achieved: int
    exceeded: int
    negative_current: int
    unavailable: int


class GoalMonitoringItemResponseDTO(BaseModel):
    """Goal context plus the certified R6.2 progress and factual indicators."""

    goal_id: UUID
    name: str
    goal_type: GoalType
    status: GoalStatus
    target_amount: Optional[str]
    current_amount: Optional[str]
    planned_monthly_contribution: Optional[str]
    target_date: Optional[date]
    gap_amount: Optional[str]
    completion_percent: Optional[str]
    progress_state: GoalProgressState
    data_flags: tuple[GoalDataFlag, ...]


class GoalMonitoringOverviewResponseDTO(BaseModel):
    """Complete unpaginated monitoring read model for one authenticated user."""

    summary: GoalMonitoringSummaryResponseDTO
    goals: tuple[GoalMonitoringItemResponseDTO, ...]


class GoalPlanningResponseDTO(BaseModel):
    """Certified GoalPlanningResult without HTTP-side timing or solver logic."""

    status: GoalPlanningStatus
    goal_fact: GoalPlanningFactResponseDTO
    initial_wealth_fact: Optional[InitialWealthFactResponseDTO]
    assumptions: ProjectionAssumptionsResponseDTO
    target_value_basis: Optional[TargetValueBasis]
    target_achievement_result: Optional[TargetAchievementResultResponseDTO]


class ScenarioComparisonEntryResponseDTO(BaseModel):
    """One ordered, source-preserving comparison entry from the certified engine."""

    scenario_id: str
    label: Optional[str]
    archetype: Optional[ScenarioArchetype]
    initial_wealth_fact: InitialWealthFactResponseDTO
    assumptions: ProjectionAssumptionsResponseDTO
    projection_result: ForwardProjectionResponseDTO
    target_achievement_result: Optional[TargetAchievementResultResponseDTO]
    final_wealth_delta: str
    total_contributions_delta: str
    total_projected_growth_delta: str
    months_saved_or_lost: Optional[int]


class ScenarioComparisonResponseDTO(BaseModel):
    """Complete transient comparison without ranking or persistence semantics."""

    reference_scenario_id: str
    entries: tuple[ScenarioComparisonEntryResponseDTO, ...]
    as_of_date: date
    horizon_months: int
    output_mode: OutputMode
    contribution_timing: ContributionTiming
    target_amount: Optional[str]
    target_value_basis: Optional[TargetValueBasis]


class GoalBudgetAllocationResponseDTO(BaseModel):
    goal_id: UUID
    scenario_monthly_contribution: str


class GoalBudgetScenarioResponseDTO(BaseModel):
    scenario_id: Literal["A", "B"]
    allocations: tuple[GoalBudgetAllocationResponseDTO, ...]
    allocated_total: str
    unallocated_amount: str
    exceeded_amount: str


class GoalBudgetItemResponseDTO(BaseModel):
    goal_id: UUID
    name: str
    target_amount: Optional[str]
    current_amount: Optional[str]
    source_type: Literal["USER_GOVERNED_GOAL"]
    goal_updated_at: Optional[datetime]
    initial_wealth_fact: Optional[InitialWealthFactResponseDTO]
    availability: GoalBatchContributionAvailability
    impediment_code: Optional[GoalBatchContributionImpediment]
    comparison: Optional[ScenarioComparisonResponseDTO]


class GoalBudgetPreviewResponseDTO(BaseModel):
    monthly_budget: str
    assumptions: GoalBatchContributionAssumptionsResponseDTO
    target_value_basis: Literal[TargetValueBasis.NOMINAL]
    reference_scenario_id: Literal["A"]
    scenarios: tuple[GoalBudgetScenarioResponseDTO, GoalBudgetScenarioResponseDTO]
    results: tuple[GoalBudgetItemResponseDTO, ...]


class GoalBudgetContextResponseDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference_type: Literal["HEALTH_SAVINGS_AMOUNT"]
    value: str | None
    currency: Literal["BRL"]
    reference_period: str
    as_of_date: date
    source_as_of_date: date
    source: Literal["FINANCIAL_HEALTH"]
    semantic_type: Literal["DERIVED"]
    scope: Literal["CONSOLIDATED_HEALTH"]
    availability: str
    freshness: str | None
    eligible: bool
    ineligibility_reason: str | None
