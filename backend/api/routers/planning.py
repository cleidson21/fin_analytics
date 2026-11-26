"""Authenticated transient endpoints over the certified Planning engines."""

from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from backend.api.routers.auth import LoginRequest

from backend.api.dependencies.planning import (
    CurrentPlanningUser,
    PlanningReadSession,
    CertifiedBudgetContextSession,
    BudgetCurrentUser,
    BudgetReadOnlySession,
    require_disposable_budget_context,
    get_goal_budget_context_service,
)
from backend.api.dependencies.planning_gemini_lab import gemini_lab_enabled, simulated_comparison_enabled
from backend.api.planning_errors import raise_planning_error
from backend.api.planning_ipca_reference import planning_ipca_now, read_planning_ipca_reference
from backend.api.planning_selic_reference import planning_selic_now, read_planning_selic_reference
from backend.api.planning_mapping import (
    build_goal_batch_contribution_assumptions,
    build_goal_budget_assumptions,
    build_projection_assumptions,
    build_user_initial_wealth_fact,
    map_forward_projection_result,
    map_goal_batch_contribution_preview,
    map_goal_budget_preview,
    map_goal_monitoring_overview,
    map_goal_progress,
    map_goal_planning_result,
    map_planning_goal_context,
    map_required_contribution_result,
    map_scenario_comparison_result,
    map_target_achievement_response,
)
from backend.application.dtos.planning_dto import (
    PortfolioSourcePreviewResponseDTO,
    PlanningIpcaReferenceDTO,
    PlanningSelicReferenceDTO,
    ForwardProjectionResponseDTO,
    GoalBudgetContextResponseDTO,
    GoalBatchContributionPreviewRequestDTO,
    GoalBatchContributionPreviewResponseDTO,
    GoalBudgetPreviewRequestDTO,
    GoalBudgetPreviewResponseDTO,
    GoalMonitoringOverviewResponseDTO,
    GoalProgressResponseDTO,
    GoalPathCurrentAmountInitialWealthRequestDTO,
    GoalPlanningRequestDTO,
    GoalPlanningResponseDTO,
    GoalCurrentAmountInitialWealthRequestDTO,
    InvestmentPortfolioSnapshotInitialWealthRequestDTO,
    InitialWealthSelectorRequestDTO,
    ProjectionRequestDTO,
    PlanningGoalContextResponseDTO,
    RequiredContributionRequestDTO,
    RequiredContributionResponseDTO,
    ScenarioComparisonRequestDTO,
    ScenarioComparisonResponseDTO,
    ScenarioDefinitionRequestDTO,
    TargetAchievementRequestDTO,
    TargetAchievementResponseDTO,
    UserProvidedInitialWealthRequestDTO,
    PlanningExplanationRequestDTO,
    PlanningExplanationResponseDTO,
)
from backend.application.exceptions.smart_context_ownership_error import (
    SmartContextOwnershipUnavailableError,
    SmartContextOwnershipInconsistentError,
)
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.planning_portfolio_source_resolver import (
    PlanningPortfolioSourceResolver,
)
from backend.domains.planning.assumptions import OutputMode, ProjectionAssumptions
from backend.domains.planning.facts import InitialWealthFact
from backend.domains.planning.goal_planning import GoalPlanningService
from backend.domains.planning.goal_batch_contribution import (
    GoalBatchContributionPreviewService,
    GoalBatchContributionSelection,
)
from backend.domains.planning.goal_monitoring import build_goal_monitoring_overview
from backend.domains.planning.goal_budget import (
    GoalBudgetAllocation,
    GoalBudgetPreviewService,
    GoalBudgetRequest,
    GoalBudgetScenario,
)
from backend.domains.planning.goal_progress import calculate_goal_progress
from backend.domains.planning.projection import ForwardProjectionEngine
from backend.domains.planning.readers import PlanningGoalReadQuery
from backend.domains.planning.required_contribution_solver import (
    RequiredContributionSolver,
)
from backend.domains.planning.scenario_comparison import (
    ScenarioComparisonEngine,
    ScenarioDefinition,
)
from backend.domains.planning.target_basis import TargetValueBasis
from backend.domains.planning.target_solver import TargetAchievementSolver


from backend.api.routers.planning_saved_scenarios import router as saved_scenarios_router

router = APIRouter(prefix="/planning", tags=["Planning"])
router.include_router(saved_scenarios_router)


@router.get("/goals/budget-context", response_model=GoalBudgetContextResponseDTO,
            dependencies=[Depends(require_disposable_budget_context)])
async def goal_budget_context(request: Request, current_user: BudgetCurrentUser,
                        db: CertifiedBudgetContextSession, as_of_date: date, response: Response,
                        service=Depends(get_goal_budget_context_service)):
    if set(request.query_params) != {"as_of_date"} or len(request.query_params.getlist("as_of_date")) != 1:
        raise HTTPException(422, detail={"code": "BUDGET_CONTEXT_INVALID_REQUEST"})
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Pragma'] = 'no-cache'
    try:
        return await db.run_sync(lambda session: service.read(session, current_user.id, as_of_date))
    except (SmartContextOwnershipUnavailableError, SmartContextOwnershipInconsistentError):
        raise HTTPException(403, detail={"code": "BUDGET_CONTEXT_FORBIDDEN"}) from None
    except ValueError:
        raise HTTPException(422, detail={"code": "BUDGET_CONTEXT_INVALID_REQUEST"}) from None
    except Exception:
        raise HTTPException(503, detail={"code": "BUDGET_CONTEXT_UNAVAILABLE"}) from None


@router.post('/goals/budget-context/session', dependencies=[Depends(require_disposable_budget_context)])
async def health_read_only_login(request: LoginRequest, response: Response, db: BudgetReadOnlySession):
    from backend.core.container import get_authenticate_user_use_case
    from backend.application.commands.authenticate_user_command import AuthenticateUserCommand
    from backend.application.services.local_ledger_scope import (
        HEALTH_GOAL_BUDGET_READ, LedgerScopeDenied, resolve_scope,
    )
    from backend.application.exceptions.invalid_credentials_error import InvalidCredentialsError
    from backend.application.exceptions.user_not_found_error import UserNotFoundError
    from backend.application.exceptions.unauthorized_error import UnauthorizedError
    try:
        authorization = db.info.get('health_operational_session')
        result = await get_authenticate_user_use_case(db).execute(
            AuthenticateUserCommand(email=request.email, password=request.password),
            read_only_scope=HEALTH_GOAL_BUDGET_READ,
            read_only_session_id=authorization.session_id if authorization else None,
            read_only_expires_at=authorization.expires_at if authorization else None,
        )
        await db.run_sync(lambda session: resolve_scope(session, result.user.id, HEALTH_GOAL_BUDGET_READ))
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Pragma'] = 'no-cache'
        return result
    except (InvalidCredentialsError, UserNotFoundError):
        raise HTTPException(401, detail='Credenciais inválidas') from None
    except (UnauthorizedError, LedgerScopeDenied):
        raise HTTPException(403, detail='Acesso à sessão de leitura não autorizado') from None
    except ValueError:
        raise HTTPException(503, detail={'code':'BUDGET_CONTEXT_UNAVAILABLE'}) from None


@router.get("/ai-lab/status")
async def planning_lab_status(response: Response, current_user: CurrentPlanningUser) -> dict[str, bool]:
    """Report only the gates. Authorization remains operation-specific."""
    response.headers["Cache-Control"] = "no-store"
    return {
        "gemini_enabled": gemini_lab_enabled(),
        "comparison_enabled": simulated_comparison_enabled(),
    }


@router.get('/ai-lab/comparison')
async def simulated_comparison(request: Request, current_user: CurrentPlanningUser):
    from backend.application.services.simulated_planning_comparison import compare_fixture, FixtureUnavailable, UnknownScenario, FIXTURE_ID, FIXTURE_IDS
    if not simulated_comparison_enabled():
        raise HTTPException(503, detail={'code': 'COMPARISON_DISABLED'})
    if set(request.query_params)-{'scenario','fixture'} or any(len(request.query_params.getlist(key))>1 for key in ('scenario','fixture')):
        raise HTTPException(422, detail={'code': 'COMPARISON_INVALID_REQUEST'})
    reference = request.query_params.get('fixture', FIXTURE_ID)
    if reference not in FIXTURE_IDS:
        raise HTTPException(422, detail={'code': 'COMPARISON_INVALID_REQUEST'})
    try:
        scenario = request.query_params.get('scenario', 'VALID')
        if reference == FIXTURE_ID:
            return compare_fixture() if scenario == 'VALID' else compare_fixture(scenario=scenario)
        return compare_fixture(reference=reference, scenario=scenario)
    except UnknownScenario:
        raise HTTPException(422, detail={'code': 'COMPARISON_INVALID_REQUEST'}) from None
    except FixtureUnavailable:
        raise HTTPException(404, detail={'code': 'COMPARISON_FIXTURE_UNAVAILABLE'}) from None
    except Exception:
        raise HTTPException(503, detail={'code': 'COMPARISON_UNAVAILABLE'}) from None


@router.get('/ai-lab/gemini-explanation/latest')
async def latest_gemini_explanation(current_user: CurrentPlanningUser):
    from backend.application.services.approved_lab_responses import approved_lab_responses, RetrievalError
    if not gemini_lab_enabled():
        raise HTTPException(503, detail={'code': 'LAB_DISABLED'})
    try:
        return approved_lab_responses.latest(str(current_user.id))
    except RetrievalError as error:
        raise HTTPException(error.status, detail={'code': error.code}) from None

# This closed laboratory body never accepts a Planning result or prompt.
from pydantic import BaseModel, ConfigDict, StrictBool, field_validator
from typing import Literal


class GeminiLabRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    explanation_requested: StrictBool
    consent: StrictBool = False
    consent_version: Literal["planning-gemini-synthetic-v1"]

    @field_validator("explanation_requested")
    @classmethod
    def explicit_action(cls, value):
        if value is not True:
            raise ValueError("Explicit action required")
        return value


@router.get("/ai-lab/gemini-explanation")
async def gemini_lab_status(current_user: CurrentPlanningUser):
    from backend.api.dependencies.planning_gemini_lab import get_lab
    from backend.integrations.ai.planning_gemini_lab import LabError, MODEL, FACTS, SOURCE_ID
    lab = get_lab()
    try:
        lab.authorize(current_user)
        return {"enabled": True, "used": lab.consumed(), "model_id": MODEL, "facts": FACTS, "source": SOURCE_ID}
    except LabError as error:
        raise HTTPException(error.status, detail={"code": error.code}) from None


@router.post("/ai-lab/gemini-explanation")
async def gemini_lab_explain(request: GeminiLabRequest, current_user: CurrentPlanningUser):
    from backend.api.dependencies.planning_gemini_lab import get_lab
    from backend.integrations.ai.planning_gemini_lab import LabError, CONSENT
    from backend.application.ai_runtime.errors import AIContractError
    from backend.application.services.ai_audit_telemetry import RequiredAuditError
    lab = get_lab()
    try:
        return await lab.execute(current_user, consent=CONSENT if request.consent else None)
    except LabError as error:
        raise HTTPException(error.status, detail={"code": error.code}) from None
    except RequiredAuditError:
        raise HTTPException(503, detail={"code": "AUDIT_UNAVAILABLE"}) from None
    except AIContractError as error:
        code = error.code.value
        if code in ("OUTPUT_SCHEMA_INVALID", "OUTPUT_SOURCE_INVALID"):
            code = "EXPLANATION_REJECTED"
        raise HTTPException(422 if code == "EXPLANATION_REJECTED" else 503, detail={"code": code}) from None
    except Exception:
        raise HTTPException(503, detail={"code": "LAB_UNAVAILABLE"}) from None


@router.post("/projection/explanation", response_model=PlanningExplanationResponseDTO)
async def explain_projection(request: PlanningExplanationRequestDTO, current_user: CurrentPlanningUser):
    from backend.api.dependencies.planning_explanation import get_planning_explanation_demo
    from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
    from backend.application.services.ai_audit_telemetry import RequiredAuditError
    from backend.integrations.ai.planning_explanation_http_demo import ExplanationReferenceError
    demo = get_planning_explanation_demo()
    try:
        return await demo.explain(request.reference, current_user)
    except ExplanationReferenceError as error:
        raise HTTPException(error.status, detail={"code": error.code}) from None
    except RequiredAuditError:
        raise HTTPException(503, detail={"code": "AUDIT_UNAVAILABLE"}) from None
    except AIContractError as error:
        if error.code in (AIErrorCode.OUTPUT_SCHEMA_INVALID, AIErrorCode.OUTPUT_SOURCE_INVALID):
            raise HTTPException(422, detail={"code": "EXPLANATION_REJECTED"}) from None
        if error.code in (AIErrorCode.AUTHORIZATION_DENIED, AIErrorCode.PRIVACY_POLICY_DENIED):
            raise HTTPException(403, detail={"code": "AUTHORIZATION_DENIED"}) from None
        raise HTTPException(503, detail={"code": "EXPLANATION_UNAVAILABLE"}) from None
    except Exception:
        raise HTTPException(503, detail={"code": "EXPLANATION_UNAVAILABLE"}) from None


def get_forward_projection_engine() -> ForwardProjectionEngine:
    """Provide one stateless certified engine per HTTP calculation request."""

    return ForwardProjectionEngine()


def get_target_achievement_solver() -> TargetAchievementSolver:
    """Provide the certified target solver without API-side projection logic."""

    return TargetAchievementSolver()


def get_required_contribution_solver() -> RequiredContributionSolver:
    """Provide the certified inverse solver without API-side searching."""

    return RequiredContributionSolver()


def get_goal_planning_service() -> GoalPlanningService:
    """Provide the certified Goal Planning orchestrator without API-side rules."""

    return GoalPlanningService()


def get_scenario_comparison_engine() -> ScenarioComparisonEngine:
    """Provide the certified transient comparison engine without HTTP-side math."""

    return ScenarioComparisonEngine()


def get_planning_goal_read_query() -> PlanningGoalReadQuery:
    """Provide the Decimal-safe direct Goal reader for the selected source."""

    return PlanningGoalReadQuery()


def get_planning_portfolio_source_resolver() -> PlanningPortfolioSourceResolver:
    """Provide the ADR-023 resolver, which owns portfolio scope selection."""

    return PlanningPortfolioSourceResolver()


ForwardProjectionEngineDependency = Annotated[
    ForwardProjectionEngine,
    Depends(get_forward_projection_engine),
]
TargetAchievementSolverDependency = Annotated[
    TargetAchievementSolver,
    Depends(get_target_achievement_solver),
]
RequiredContributionSolverDependency = Annotated[
    RequiredContributionSolver,
    Depends(get_required_contribution_solver),
]
GoalPlanningServiceDependency = Annotated[
    GoalPlanningService,
    Depends(get_goal_planning_service),
]
ScenarioComparisonEngineDependency = Annotated[
    ScenarioComparisonEngine,
    Depends(get_scenario_comparison_engine),
]
PlanningGoalReadQueryDependency = Annotated[
    PlanningGoalReadQuery,
    Depends(get_planning_goal_read_query),
]
PlanningPortfolioSourceResolverDependency = Annotated[
    PlanningPortfolioSourceResolver,
    Depends(get_planning_portfolio_source_resolver),
]


def get_goal_batch_contribution_preview_service(
    solver: RequiredContributionSolverDependency,
) -> GoalBatchContributionPreviewService:
    """Reuse the certified inverse solver inside the bounded batch orchestrator."""

    return GoalBatchContributionPreviewService(solver)


GoalBatchContributionPreviewServiceDependency = Annotated[
    GoalBatchContributionPreviewService,
    Depends(get_goal_batch_contribution_preview_service),
]


def get_goal_budget_preview_service(
    engine: ScenarioComparisonEngineDependency,
) -> GoalBudgetPreviewService:
    """Inject the existing certified comparison engine into budget orchestration."""

    return GoalBudgetPreviewService(engine)


GoalBudgetPreviewServiceDependency = Annotated[
    GoalBudgetPreviewService,
    Depends(get_goal_budget_preview_service),
]


def _require_matching_target_basis(
    target_value_basis: TargetValueBasis,
    assumptions: ProjectionAssumptions,
) -> None:
    """Enforce the ADR-020 value-unit match; never convert the target."""

    expected_output_mode = {
        TargetValueBasis.NOMINAL: OutputMode.NOMINAL,
        TargetValueBasis.REAL: OutputMode.REAL,
    }[target_value_basis]
    if assumptions.output_mode is not expected_output_mode:
        raise ValueError("target value basis must match projection output mode")


def _resolve_initial_wealth_fact(
    selector: InitialWealthSelectorRequestDTO,
    current_user: UserResponseDTO,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQuery,
    portfolio_resolver: PlanningPortfolioSourceResolver,
    as_of_date: date,
) -> InitialWealthFact:
    """Resolve one explicit origin; certified Goal values always come server-side."""

    if isinstance(selector, UserProvidedInitialWealthRequestDTO):
        return build_user_initial_wealth_fact(selector)

    if isinstance(selector, GoalCurrentAmountInitialWealthRequestDTO):
        goal = goal_reader.get_goal(db, selector.goal_id, current_user.id)
        if goal is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Goal not found.",
            )
        fact = goal_reader.current_amount_as_initial_wealth(goal)
        if fact is None:
            raise ValueError("selected Goal current amount is unavailable")
        return fact

    if isinstance(selector, InvestmentPortfolioSnapshotInitialWealthRequestDTO):
        return portfolio_resolver.resolve(db, current_user.id, as_of_date)

    raise TypeError("unsupported initial wealth source")


def _resolve_goal_planning_initial_wealth_fact(
    selector: UserProvidedInitialWealthRequestDTO
    | GoalPathCurrentAmountInitialWealthRequestDTO,
    goal_fact,
    current_user: UserResponseDTO,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQuery,
    portfolio_resolver: PlanningPortfolioSourceResolver,
    as_of_date: date,
) -> InitialWealthFact:
    """Resolve one Goal endpoint source; path Goal is the only Goal identity."""

    if isinstance(selector, UserProvidedInitialWealthRequestDTO):
        return build_user_initial_wealth_fact(selector)

    if isinstance(selector, GoalPathCurrentAmountInitialWealthRequestDTO):
        fact = goal_reader.current_amount_as_initial_wealth(goal_fact)
        if fact is None:
            raise ValueError("selected Goal current amount is unavailable")
        return fact

    if isinstance(selector, InvestmentPortfolioSnapshotInitialWealthRequestDTO):
        return portfolio_resolver.resolve(db, current_user.id, as_of_date)

    raise TypeError("unsupported initial wealth source")


def _build_scenario_definitions(
    requests: tuple[ScenarioDefinitionRequestDTO, ...],
    current_user: UserResponseDTO,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQuery,
    portfolio_resolver: PlanningPortfolioSourceResolver,
) -> tuple[ScenarioDefinition, ...]:
    """Resolve every selected source before one atomic domain comparison call."""

    return tuple(
        _build_scenario_definition(
            request,
            current_user,
            db,
            goal_reader,
            portfolio_resolver,
        )
        for request in requests
    )


def _build_scenario_definition(
    request: ScenarioDefinitionRequestDTO,
    current_user: UserResponseDTO,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQuery,
    portfolio_resolver: PlanningPortfolioSourceResolver,
) -> ScenarioDefinition:
    """Build one scenario after its own assumptions establish the portfolio as-of."""

    assumptions = build_projection_assumptions(request.assumptions)
    return ScenarioDefinition(
        scenario_id=request.scenario_id,
        initial_wealth_fact=_resolve_initial_wealth_fact(
            request.initial_wealth,
            current_user,
            db,
            goal_reader,
            portfolio_resolver,
            assumptions.as_of_date,
        ),
        assumptions=assumptions,
        label=request.label,
        archetype=request.archetype,
    )


@router.get(
    "/goals/overview",
    response_model=GoalMonitoringOverviewResponseDTO,
)
async def get_goal_overview(
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
) -> GoalMonitoringOverviewResponseDTO:
    """Return count-only monitoring over the complete owned Goal collection."""

    try:
        goal_facts = goal_reader.list_goals(db, current_user.id)
        if any(goal.user_id != current_user.id for goal in goal_facts):
            raise ValueError("Goal ownership boundary returned inconsistent data")
        return map_goal_monitoring_overview(
            build_goal_monitoring_overview(goal_facts)
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Goal overview could not be loaded.",
        ) from None


@router.post(
    "/goals/batch-contribution-preview",
    response_model=GoalBatchContributionPreviewResponseDTO,
)
async def batch_goal_contribution_preview(
    request: GoalBatchContributionPreviewRequestDTO,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
    service: GoalBatchContributionPreviewServiceDependency,
) -> GoalBatchContributionPreviewResponseDTO:
    """Calculate ordered Goal contributions through one owned batch read."""

    try:
        assumptions = build_goal_batch_contribution_assumptions(
            request.assumptions
        )
        _require_matching_target_basis(
            request.target_value_basis,
            assumptions,
        )
        goal_facts = goal_reader.get_goals_by_ids(
            db,
            request.goal_ids,
            current_user.id,
        )
        if len(goal_facts) != len(request.goal_ids) or any(
            goal.user_id != current_user.id for goal in goal_facts
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more Goals were not found.",
            )

        selections = tuple(
            GoalBatchContributionSelection(
                goal=goal,
                initial_wealth_fact=(
                    None
                    if goal.current_amount is None or goal.current_amount < 0
                    else goal_reader.current_amount_as_initial_wealth(goal)
                ),
            )
            for goal in goal_facts
        )
        return map_goal_batch_contribution_preview(
            service.preview(selections, assumptions),
            request.target_value_basis,
        )
    except HTTPException:
        raise
    except Exception as error:
        raise_planning_error(error)


@router.post(
    "/goals/budget-preview",
    response_model=GoalBudgetPreviewResponseDTO,
)
async def goal_budget_preview(
    request: GoalBudgetPreviewRequestDTO,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
    service: GoalBudgetPreviewServiceDependency,
) -> GoalBudgetPreviewResponseDTO:
    """Compare equal-total A/B allocations through one owned batch Goal read."""

    try:
        assumptions = build_goal_budget_assumptions(request.assumptions)
        budget_request = GoalBudgetRequest(
            goal_ids=request.goal_ids,
            monthly_budget=request.monthly_budget,
            scenarios=tuple(
                GoalBudgetScenario(
                    scenario_id=scenario.scenario_id,
                    allocations=tuple(
                        GoalBudgetAllocation(a.goal_id, a.scenario_monthly_contribution)
                        for a in scenario.allocations
                    ),
                )
                for scenario in request.scenarios
            ),
        )
    except Exception as error:
        raise_planning_error(error)

    try:
        goals = goal_reader.get_goals_by_ids(db, request.goal_ids, current_user.id)
        if (
            len(goals) != len(request.goal_ids)
            or {goal.goal_id for goal in goals} != set(request.goal_ids)
            or any(goal.user_id != current_user.id for goal in goals)
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more Goals were not found.",
            )
        by_id = {goal.goal_id: goal for goal in goals}
        selections = tuple(
            GoalBatchContributionSelection(
                goal=by_id[goal_id],
                initial_wealth_fact=(
                    None
                    if by_id[goal_id].current_amount is None
                    or by_id[goal_id].current_amount < 0
                    else goal_reader.current_amount_as_initial_wealth(by_id[goal_id])
                ),
            )
            for goal_id in request.goal_ids
        )
        return map_goal_budget_preview(
            service.preview(selections, assumptions, budget_request)
        )
    except HTTPException:
        raise
    except Exception:
        # After input validation, reader/engine/mapper failures are internal,
        # including broken Decimal invariants. Never expose their detail as 422.
        raise_planning_error(RuntimeError())


@router.get(
    "/goals/{goal_id}/context",
    response_model=PlanningGoalContextResponseDTO,
)
async def get_goal_context(
    goal_id: UUID,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
) -> PlanningGoalContextResponseDTO:
    """Return only the approved Decimal-safe context for one owned Goal."""

    try:
        goal_fact = goal_reader.get_goal(db, goal_id, current_user.id)
        if goal_fact is None or goal_fact.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Goal not found.",
            )
        return map_planning_goal_context(goal_fact)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Planning context could not be loaded.",
        ) from None


@router.get(
    "/goals/{goal_id}/progress",
    response_model=GoalProgressResponseDTO,
)
async def get_goal_progress(
    goal_id: UUID,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
) -> GoalProgressResponseDTO:
    """Return deterministic nominal cadastral progress for one owned Goal."""

    try:
        goal_fact = goal_reader.get_goal(db, goal_id, current_user.id)
        if goal_fact is None or goal_fact.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Goal not found.",
            )
        progress = calculate_goal_progress(
            goal_fact.target_amount,
            goal_fact.current_amount,
        )
        return map_goal_progress(goal_fact, progress)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Goal progress could not be loaded.",
        ) from None


@router.get("/selic-reference", response_model=PlanningSelicReferenceDTO)
def planning_selic_reference(
    request: Request,
    response: Response,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    as_of_date: date,
    local_now: Annotated[datetime, Depends(planning_selic_now)],
) -> PlanningSelicReferenceDTO:
    """Read the current-date policy-rate reference without a provider call."""
    headers = {"Cache-Control": "no-store"}
    response.headers.update(headers)
    if list(request.query_params.keys()) != ["as_of_date"] or len(request.query_params.getlist("as_of_date")) != 1:
        raise HTTPException(422, detail={"code": "SELIC_REFERENCE_INVALID_REQUEST"}, headers=headers)
    try:
        return read_planning_selic_reference(db, as_of_date, local_now)
    except Exception:
        raise HTTPException(503, detail={"code": "SELIC_REFERENCE_READ_FAILED"}, headers=headers) from None


@router.get("/ipca-reference", response_model=PlanningIpcaReferenceDTO)
def planning_ipca_reference(
    request: Request,
    response: Response,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    as_of_date: date,
    local_now: Annotated[datetime, Depends(planning_ipca_now)],
) -> PlanningIpcaReferenceDTO:
    """Read the current-date monthly IPCA reference from local observation history."""
    headers = {"Cache-Control": "no-store"}
    response.headers.update(headers)
    if len(request.query_params.multi_items()) != 1:
        raise HTTPException(422, detail={"code": "IPCA_REFERENCE_INVALID_REQUEST"}, headers=headers)
    try:
        return read_planning_ipca_reference(db, as_of_date, local_now)
    except Exception:
        raise HTTPException(503, detail={"code": "IPCA_REFERENCE_READ_FAILED"}, headers=headers) from None


@router.get("/portfolio-source-preview", response_model=PortfolioSourcePreviewResponseDTO)
def portfolio_source_preview(
    request: Request,
    response: Response,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    portfolio_resolver: PlanningPortfolioSourceResolverDependency,
    as_of_date: date,
) -> PortfolioSourcePreviewResponseDTO:
    """Resolve the same eligible origin as projection, without running an Engine."""
    from backend.application.exceptions.planning_portfolio_source_error import (
        PlanningPortfolioSourceError, PortfolioSourceFailure,
    )
    headers = {"Cache-Control": "no-store", "Pragma": "no-cache"}
    response.headers.update(headers)
    if set(request.query_params) != {"as_of_date"} or len(request.query_params.getlist("as_of_date")) != 1:
        raise HTTPException(422, detail={"code": "PORTFOLIO_PREVIEW_INVALID_REQUEST"}, headers=headers)
    try:
        fact = portfolio_resolver.resolve(db, current_user.id, as_of_date)
        return PortfolioSourcePreviewResponseDTO(
            source=fact.source, scope=fact.scope, amount=str(fact.amount),
            as_of_date=as_of_date, reference_month=fact.as_of.reference_month,
            source_type=fact.provenance.source_type,
            snapshot_version_updated_at=fact.provenance.updated_at,
        )
    except PlanningPortfolioSourceError as error:
        if error.reason is PortfolioSourceFailure.FORBIDDEN:
            raise HTTPException(403, detail={"code": "PORTFOLIO_PREVIEW_FORBIDDEN"}, headers=headers) from None
        code = {
            PortfolioSourceFailure.NO_DATA: "PORTFOLIO_PREVIEW_NO_DATA",
            PortfolioSourceFailure.NO_ELIGIBLE_AS_OF: "PORTFOLIO_PREVIEW_NO_ELIGIBLE_AS_OF",
        }.get(error.reason, "PORTFOLIO_PREVIEW_UNAVAILABLE")
        raise HTTPException(422, detail={"code": code}, headers=headers) from None
    except Exception:
        raise HTTPException(503, detail={"code": "PORTFOLIO_PREVIEW_READ_FAILED"}, headers=headers) from None


@router.post("/projection", response_model=ForwardProjectionResponseDTO)
async def project(
    request: ProjectionRequestDTO,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
    portfolio_resolver: PlanningPortfolioSourceResolverDependency,
    engine: ForwardProjectionEngineDependency,
) -> ForwardProjectionResponseDTO:
    """Delegate one generic projection to the certified forward engine."""

    try:
        assumptions = build_projection_assumptions(request.assumptions)
        initial_wealth_fact = _resolve_initial_wealth_fact(
            request.initial_wealth,
            current_user,
            db,
            goal_reader,
            portfolio_resolver,
            assumptions.as_of_date,
        )
        from backend.api.dependencies.planning_explanation import explanation_demo_enabled, get_planning_explanation_demo
        if explanation_demo_enabled() and isinstance(request.initial_wealth, UserProvidedInitialWealthRequestDTO):
            result, reference = get_planning_explanation_demo().project(
                engine=engine, principal=current_user, initial_wealth=initial_wealth_fact, assumptions=assumptions)
            response = map_forward_projection_result(result)
            response.explanation_reference = reference
            return response
        return map_forward_projection_result(engine.project(initial_wealth_fact, assumptions))
    except HTTPException:
        raise
    except Exception as error:
        raise_planning_error(error)


@router.post(
    "/target-achievement",
    response_model=TargetAchievementResponseDTO,
)
async def target_achievement(
    request: TargetAchievementRequestDTO,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
    portfolio_resolver: PlanningPortfolioSourceResolverDependency,
    solver: TargetAchievementSolverDependency,
) -> TargetAchievementResponseDTO:
    """Delegate one target solve without a second API-side projection."""

    try:
        assumptions = build_projection_assumptions(request.assumptions)
        initial_wealth_fact = _resolve_initial_wealth_fact(
            request.initial_wealth,
            current_user,
            db,
            goal_reader,
            portfolio_resolver,
            assumptions.as_of_date,
        )
        _require_matching_target_basis(request.target_value_basis, assumptions)
        result = solver.solve(
            initial_wealth_fact,
            assumptions,
            request.target_amount,
        )
        return map_target_achievement_response(result, request.target_value_basis)
    except HTTPException:
        raise
    except Exception as error:
        raise_planning_error(error)


@router.post(
    "/required-contribution",
    response_model=RequiredContributionResponseDTO,
)
async def required_contribution(
    request: RequiredContributionRequestDTO,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
    portfolio_resolver: PlanningPortfolioSourceResolverDependency,
    solver: RequiredContributionSolverDependency,
) -> RequiredContributionResponseDTO:
    """Delegate one inverse solve without API-side cent search or rounding."""

    try:
        assumptions = build_projection_assumptions(request.assumptions)
        initial_wealth_fact = _resolve_initial_wealth_fact(
            request.initial_wealth,
            current_user,
            db,
            goal_reader,
            portfolio_resolver,
            assumptions.as_of_date,
        )
        _require_matching_target_basis(request.target_value_basis, assumptions)
        result = solver.solve(
            initial_wealth_fact,
            assumptions,
            request.target_amount,
        )
        return map_required_contribution_result(
            result,
            request.target_value_basis,
        )
    except HTTPException:
        raise
    except Exception as error:
        raise_planning_error(error)


@router.post(
    "/goals/{goal_id}/projection",
    response_model=GoalPlanningResponseDTO,
)
async def goal_projection(
    goal_id: UUID,
    request: GoalPlanningRequestDTO,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
    portfolio_resolver: PlanningPortfolioSourceResolverDependency,
    service: GoalPlanningServiceDependency,
) -> GoalPlanningResponseDTO:
    """Evaluate one owned Goal through the certified Goal Planning service."""

    try:
        goal_fact = goal_reader.get_goal(db, goal_id, current_user.id)
        if goal_fact is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Goal not found.",
            )
        assumptions = build_projection_assumptions(request.assumptions)
        applicability_result = service.preflight_applicability(
            goal_fact,
            assumptions,
            request.target_value_basis,
        )
        if applicability_result is not None:
            return map_goal_planning_result(applicability_result)
        initial_wealth_fact = _resolve_goal_planning_initial_wealth_fact(
            request.initial_wealth,
            goal_fact,
            current_user,
            db,
            goal_reader,
            portfolio_resolver,
            assumptions.as_of_date,
        )
        return map_goal_planning_result(
            service.evaluate(
                goal_fact,
                initial_wealth_fact,
                assumptions,
                request.target_value_basis,
            )
        )
    except HTTPException:
        raise
    except Exception as error:
        raise_planning_error(error)


@router.post(
    "/scenarios/compare",
    response_model=ScenarioComparisonResponseDTO,
)
async def compare_scenarios(
    request: ScenarioComparisonRequestDTO,
    current_user: CurrentPlanningUser,
    db: PlanningReadSession,
    goal_reader: PlanningGoalReadQueryDependency,
    portfolio_resolver: PlanningPortfolioSourceResolverDependency,
    engine: ScenarioComparisonEngineDependency,
) -> ScenarioComparisonResponseDTO:
    """Resolve explicit sources then delegate one ordered transient comparison."""

    try:
        scenarios = _build_scenario_definitions(
            request.scenarios,
            current_user,
            db,
            goal_reader,
            portfolio_resolver,
        )
        return map_scenario_comparison_result(
            engine.compare(
                scenarios,
                request.reference_scenario_id,
                request.target_amount,
                request.target_value_basis,
            )
        )
    except HTTPException:
        raise
    except Exception as error:
        raise_planning_error(error)
