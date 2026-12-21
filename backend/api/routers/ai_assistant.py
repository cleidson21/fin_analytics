"""Read-only AI assistance endpoints: Local Explainer gate, Structured Advisor, and R4-B Copilot.

Operational invariants:
- Never executes live remote LLM calls or bypasses R4 / LOCAL_ONLY / durable audit gates.
- Never recalculates official financial truth inside an AI model.
- Enforces domain-exact hybrid authorization on every call.
- Rejects any non-R4-B tool or write operation with 403 TOOL_DENIED.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from backend.api.dependencies.auth import get_current_user
from backend.api.planning_mapping import (
    build_projection_assumptions,
    build_user_initial_wealth_fact,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.dtos.planning_dto import (
    ProjectionAssumptionsRequestDTO,
    UserProvidedInitialWealthRequestDTO,
)
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.application.services.explain_certified_planning_scenario import (
    approved_representation,
)
from backend.application.services.intelligence_authorization import (
    ALL_DOMAINS,
    DOMAIN_BANKING,
    DOMAIN_WEALTH,
    IntelligenceSessionContext,
    require_intelligence_session,
)
from backend.application.services.local_ai_operational_runtime import (
    ControlledLocalAIRuntime,
    LocalAIOperationalProfile,
)
from backend.integrations.ai.operational_audit import (
    compose_operational_local_ai_runtime,
)
from backend.application.services.planning_scenario_certification import (
    PlanningScenarioCertification,
)
from backend.application.services.structured_advisor_copilot import (
    CopilotSubject,
    run_structured_advisor,
    run_structured_copilot,
)
from backend.core.config import settings
from backend.domains.planning.projection import ForwardProjectionEngine

router = APIRouter(prefix="/ai", tags=["Structured AI Assistance"])

DEFAULT_LOCAL_MODEL_ID = "qwen3.5:4b-q4_K_M"
ADMITTED_LOCAL_MODEL_IDS = frozenset({"qwen3.5:4b-q4_K_M", "qwen3.5:9b-q4_K_M"})
SERVER_ALLOWED_LOCAL_MODEL_IDS = frozenset({"qwen3.5:4b-q4_K_M"})


def _resolve_preferred_model_id(preferred_model_id: str | None) -> tuple[str, str, bool]:
    """Validate requested model ID and enforce server-authoritative policy.

    Frontend preferences can never enable experimental or remote models beyond server policy.
    Returns (requested_model_id, server_effective_model_id, overridden_by_server).
    """
    requested = DEFAULT_LOCAL_MODEL_ID if preferred_model_id is None else preferred_model_id
    if requested not in ADMITTED_LOCAL_MODEL_IDS:
        raise HTTPException(
            422,
            detail={"code": "UNSUPPORTED_LOCAL_MODEL_ID"},
        )
    if requested not in SERVER_ALLOWED_LOCAL_MODEL_IDS:
        return requested, DEFAULT_LOCAL_MODEL_ID, True
    return requested, requested, False


class ExplainProjectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    initial_wealth: UserProvidedInitialWealthRequestDTO
    assumptions: ProjectionAssumptionsRequestDTO
    scenario_id: str = Field(default="declared-projection", min_length=1, max_length=64)
    preferred_model_id: str | None = Field(default=None, min_length=1, max_length=80)


class AdvisorAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    month: str | None = Field(default=None, min_length=7, max_length=7)
    domain: Literal["ALL", "BANKING", "WEALTH"] = "ALL"
    as_of_date: date | None = None
    preferred_model_id: str | None = Field(default=None, min_length=1, max_length=80)


class CopilotQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: CopilotSubject
    as_of_date: date | None = None
    goal_id: UUID | None = None
    requested_tool: str | None = Field(default=None, min_length=1, max_length=64)
    preferred_model_id: str | None = Field(default=None, min_length=1, max_length=80)


def get_local_explainer_override():
    """Test-only hook for synthetic provider injection; always None in operational runtime."""
    return None


def get_controlled_local_ai_runtime() -> ControlledLocalAIRuntime:
    """Server-authoritative LOCAL_ONLY runtime wired to dedicated operational AI audit SQLite.

    Operational defaults keep R4 gate closed (`AI_R4_GATE_OPEN=False`), Ollama execution
    disabled (`OLLAMA_EXECUTION_ENABLED=False`), and operational audit unprovisioned
    until Codex completes authorized OPS provisioning. Never silently creates stores.
    """
    return compose_operational_local_ai_runtime(
        audit_dir=settings.AI_OPERATIONAL_AUDIT_DIR,
        config_file=settings.AI_OPERATIONAL_AUDIT_CONFIG_FILE,
        endpoint=settings.OLLAMA_LOCAL_ENDPOINT,
        r4_gate_open=bool(settings.AI_R4_GATE_OPEN),
        ollama_execution_enabled=bool(settings.OLLAMA_EXECUTION_ENABLED),
        database_url=settings.DATABASE_URL,
    )


def ai_local_explanation_gate_status(
    runtime: ControlledLocalAIRuntime | None = None,
) -> dict[str, Any]:
    """Report objective operational gates without equating Ollama probe to inference authorization."""
    if runtime is not None:
        return runtime.gate_status()
    effective = get_controlled_local_ai_runtime()
    return effective.gate_status()


def _unfreeze(value: Any) -> Any:
    if isinstance(value, dict) or hasattr(value, "items"):
        return {k: _unfreeze(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_unfreeze(v) for v in value]
    return value


@router.post("/explain-projection")
async def explain_local_projection(
    body: ExplainProjectionRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    override=Depends(get_local_explainer_override),
    runtime: ControlledLocalAIRuntime = Depends(get_controlled_local_ai_runtime),
):
    """Run Planning/FIRE local explanation via ControlledLocalAIRuntime with fail-closed gates and fallback."""
    selected_model_id, _, _ = _resolve_preferred_model_id(
        body.preferred_model_id
    )
    try:
        fact = build_user_initial_wealth_fact(body.initial_wealth)
        assumptions = build_projection_assumptions(body.assumptions)
    except Exception as error:
        raise HTTPException(422, detail={"code": "EXPLAIN_PROJECTION_INVALID_INPUT"}) from error

    certification = PlanningScenarioCertification(clock=lambda: datetime.now(timezone.utc))
    engine = ForwardProjectionEngine()
    projection, receipt = certification.project_manual_demo(
        engine=engine,
        principal=current_user,
        scenario_id=body.scenario_id,
        initial_wealth=fact,
        assumptions=assumptions,
    )
    context = certification.resolve(receipt, principal=current_user)
    calculated_result = {
        "initial_wealth": format(projection.initial_wealth, "f"),
        "final_wealth": format(projection.final_wealth, "f"),
        "total_contributions": format(projection.total_contributions, "f"),
        "total_projected_growth": format(projection.total_projected_growth, "f"),
        "horizon_months": projection.horizon_months,
    }
    sources_list = [
        {
            "reference_id": ref.reference_id,
            "source_type": ref.source_type,
            "owner": ref.owner,
            "version": ref.version,
        }
        for ref in context.sources
    ]

    # Isolated synthetic test path (explicitly injected via dependency override)
    if override is not None:
        explainer, provider, model_id = override(certification, context)
        try:
            explanation = await explainer.explain(
                receipt,
                principal=current_user,
                provider=provider,
                model_id=model_id,
            )
            return {
                "state": "APPROVED",
                "llm_used": True,
                "fallback_used": False,
                "provider_id": explanation.provider_id,
                "model_id": explanation.model_id,
                "effective_model_id": explanation.model_id,
                "validation": {
                    "structure": explanation.validation.structure.value,
                    "factual": explanation.validation.factual.value,
                },
                "explanation": _unfreeze(explanation.presentation),
                "calculated_result": calculated_result,
                "sources": [
                    {
                        "reference_id": ref.reference_id,
                        "source_type": ref.source_type,
                        "owner": ref.owner,
                        "version": ref.version,
                    }
                    for ref in explanation.sources
                ],
                "gate": ai_local_explanation_gate_status(runtime),
            }
        except AIContractError as err:
            status_map = {
                AIErrorCode.AUTHORIZATION_DENIED: 403,
                AIErrorCode.PRIVACY_POLICY_DENIED: 403,
                AIErrorCode.TOOL_DENIED: 403,
                AIErrorCode.OUTPUT_SCHEMA_INVALID: 422,
                AIErrorCode.OUTPUT_SOURCE_INVALID: 422,
                AIErrorCode.TIMEOUT: 504,
            }
            raise HTTPException(
                status_map.get(err.code, 503),
                detail={"code": err.code.value},
            ) from None

    # Operational / controlled runtime path (fail-closed on audit failure, honest deterministic fallback otherwise)
    try:
        outcome = await runtime.explain_planning_with_fallback(
            receipt,
            principal=current_user,
            requested_model_id=selected_model_id,
            certification=certification,
        )
    except RequiredAuditError:
        raise HTTPException(
            503,
            detail={"code": "REQUIRED_AUDIT_UNAVAILABLE"},
        ) from None

    if outcome["state"] == "APPROVED":
        return {
            "state": "APPROVED",
            "llm_used": True,
            "fallback_used": False,
            "fallback_reason": None,
            "provider_id": outcome.get("provider_id"),
            "model_id": outcome["effective_model_id"],
            "model_version": outcome.get("model_version"),
            "selected_model_id": selected_model_id,
            "effective_model_id": outcome["effective_model_id"],
            "preference_overridden_by_server": outcome["preference_overridden_by_server"],
            "audit_verified": outcome["audit_verified"],
            "gate": outcome["gate"],
            "validation": outcome["validation"],
            "explanation": outcome["explanation"],
            "calculated_result": calculated_result,
            "sources": sources_list,
        }

    is_blocked = outcome["state"] == "BLOCKED"
    reason_text = (
        "A explicação generativa local permanece bloqueada enquanto os requisitos de R4, "
        "autorização de runtime e auditoria durável não estiverem ativos. "
        "Os fatos, premissas e limitações abaixo provêm exclusivamente do motor determinístico."
        if is_blocked
        else (
            "A execução local não foi concluída com validação factual; exibindo exclusivamente "
            "a explicação determinística do motor (fallback sem IA)."
        )
    )
    return {
        "state": outcome["state"],
        "code": "AI_LOCAL_EXECUTION_GATED" if is_blocked else outcome["fallback_reason"],
        "llm_used": False,
        "fallback_used": True,
        "fallback_reason": outcome["fallback_reason"],
        "selected_model_id": selected_model_id,
        "effective_model_id": outcome["effective_model_id"],
        "preference_overridden_by_server": outcome["preference_overridden_by_server"],
        "audit_verified": outcome["audit_verified"],
        "gate": outcome["gate"],
        "reason": reason_text,
        "explanation": outcome["explanation"],
        "calculated_result": calculated_result,
        "sources": sources_list,
    }


@router.post("/advisor/analyze")
async def analyze_with_structured_advisor(
    body: AdvisorAnalyzeRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    ctx: IntelligenceSessionContext = Depends(require_intelligence_session),
    runtime: ControlledLocalAIRuntime = Depends(get_controlled_local_ai_runtime),
):
    """Structured read-only Advisor analysis with controlled LOCAL_ONLY narration & deterministic fallback."""
    selected_model_id, _, _ = _resolve_preferred_model_id(
        body.preferred_model_id
    )
    required = (
        frozenset({DOMAIN_BANKING})
        if body.domain == "BANKING"
        else (frozenset({DOMAIN_WEALTH}) if body.domain == "WEALTH" else ALL_DOMAINS)
    )
    authorized = ctx.authorize(required, write=False)
    target_month = body.month or date.today().strftime("%Y-%m")
    deterministic = run_structured_advisor(
        scope=authorized,
        principal=current_user,
        month=target_month,
        as_of_date=body.as_of_date,
    )
    try:
        result = await runtime.narrate_advisor_with_fallback(
            deterministic,
            principal=current_user,
            requested_model_id=selected_model_id,
        )
    except RequiredAuditError:
        raise HTTPException(
            503,
            detail={"code": "REQUIRED_AUDIT_UNAVAILABLE"},
        ) from None
    result["selected_model_id"] = selected_model_id
    return result


@router.post("/copilot/query")
async def query_structured_copilot(
    body: CopilotQueryRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    ctx: IntelligenceSessionContext = Depends(require_intelligence_session),
    runtime: ControlledLocalAIRuntime = Depends(get_controlled_local_ai_runtime),
):
    """Guided read-only Copilot query strictly restricted to admitted R4-B tools with controlled local narration."""
    selected_model_id, _, _ = _resolve_preferred_model_id(
        body.preferred_model_id
    )
    required = ALL_DOMAINS if body.subject in {"HOME", "FIRE"} else frozenset({DOMAIN_WEALTH})
    authorized = ctx.authorize(required, write=False)
    try:
        deterministic = run_structured_copilot(
            db=authorized.db,
            principal=current_user,
            subject=body.subject,
            as_of_date=body.as_of_date,
            goal_id=body.goal_id,
            requested_tool=body.requested_tool,
        )
    except AIContractError as err:
        if err.code in {AIErrorCode.TOOL_DENIED, AIErrorCode.AUTHORIZATION_DENIED, AIErrorCode.PRIVACY_POLICY_DENIED}:
            raise HTTPException(403, detail={"code": err.code.value}) from None
        raise HTTPException(422, detail={"code": err.code.value}) from None
    try:
        result = await runtime.narrate_copilot_with_fallback(
            deterministic,
            principal=current_user,
            requested_model_id=selected_model_id,
        )
    except RequiredAuditError:
        raise HTTPException(
            503,
            detail={"code": "REQUIRED_AUDIT_UNAVAILABLE"},
        ) from None
    result["selected_model_id"] = selected_model_id
    return result
