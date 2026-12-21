"""Structured, read-only Advisor and Copilot built strictly over R4-B tools and governed snapshots.

Reuses read_only_ai_tools.py (SmartContextReadOnlyToolHandler, OwnedGoalReadOnlyToolHandler,
ReadOnlyToolExecutor, build_r4b_tool_registry) and deterministic intelligence snapshots.
Never executes arbitrary SQL, reads RAW tables, writes financial data, or enables live LLM.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID, uuid4

from backend.application.ai_runtime.contracts import (
    AICapability,
    AIRequest,
    AITask,
    CanonicalOutputSchema,
    CostBudget,
    ExecutionMode,
    OutputSchemaNode,
    OutputValueType,
    PolicyVersion,
    PrivacyClassification,
    RemoteProcessingConsent,
    TokenBudget,
    ToolBudget,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode, AIErrorMetadata
from backend.application.ai_runtime.tool_contracts import ToolExecutionState
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.ai_context_localization import (
    build_localized_ai_context_payload,
)
from backend.application.services.ai_tool_authorization import TrustedServerUserScopeResolver
from backend.application.services.deterministic_intelligence_orchestrator import (
    read_intelligence_snapshot,
)
from backend.application.services.intelligence_authorization import AuthorizedIntelligenceScope
from backend.application.services.read_only_ai_tools import (
    ReadOnlyToolExecutor,
    build_r4b_tool_registry,
)

CopilotSubject = Literal["HOME", "PLANNING", "GOAL", "FIRE"]

SUBJECT_TOOL_MAP: dict[CopilotSubject, tuple[str, str]] = {
    "HOME": ("read_home_context", "home.context"),
    "PLANNING": ("read_planning_context", "planning.context"),
    "GOAL": ("read_goal_context", "goal.context"),
    "FIRE": ("read_fire_context", "fire.context"),
}

ADMITTED_R4B_TOOLS = frozenset(
    {
        "read_home_context",
        "read_planning_context",
        "read_goal_context",
        "read_fire_context",
        "read_owned_goal",
    }
)


def _unfreeze_payload(value: Any) -> Any:
    if isinstance(value, dict) or hasattr(value, "items"):
        return {k: _unfreeze_payload(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_unfreeze_payload(v) for v in value]
    return value


def _build_tool_request(
    *,
    principal: UserResponseDTO,
    purpose: str,
    allowed_tools: frozenset[str],
    now: datetime,
) -> AIRequest:
    scope = TrustedServerUserScopeResolver(lambda: now).resolve(principal)
    return AIRequest(
        request_id=uuid4().hex,
        task=AITask(purpose, "1"),
        user_scope=scope,
        privacy_classification=PrivacyClassification.FINANCIAL,
        remote_processing_consent=RemoteProcessingConsent(
            False, "local-only-v1", "not-requested", now
        ),
        required_capabilities=frozenset({AICapability.STRUCTURED_OUTPUT}),
        context=(),
        source_references=(),
        output_schema=CanonicalOutputSchema(
            "r4b-readonly-tool-envelope",
            "1",
            OutputSchemaNode(OutputValueType.OBJECT, properties=()),
            True,
        ),
        tool_budget=ToolBudget(
            allowed_tool_ids=allowed_tools,
            max_calls=len(allowed_tools),
        ),
        token_budget=TokenBudget(2048, 512, 2560),
        cost_budget=CostBudget(Decimal("0"), "BRL"),
        deadline_at=now + timedelta(seconds=10),
        policy_versions=(PolicyVersion("r4b-readonly", "1"),),
        execution_mode=ExecutionMode.LOCAL_ONLY,
    )


def _execute_r4b_tool(
    *,
    db: Any,
    principal: UserResponseDTO,
    tool_id: str,
    purpose: str,
    raw_arguments: dict[str, str],
    now: datetime,
) -> dict[str, Any]:
    """Execute one explicitly admitted R4-B read-only tool through ReadOnlyToolExecutor."""
    if tool_id not in ADMITTED_R4B_TOOLS:
        raise AIContractError(
            AIErrorCode.TOOL_DENIED,
            metadata=AIErrorMetadata(field=tool_id),
        )
    registry = build_r4b_tool_registry()
    executor = ReadOnlyToolExecutor(registry, clock=lambda: now)
    request = _build_tool_request(
        principal=principal,
        purpose=purpose,
        allowed_tools=frozenset({tool_id}),
        now=now,
    )
    state = ToolExecutionState(request_id=request.request_id)
    result = executor.execute(
        request=request,
        principal=principal,
        tool_id=tool_id,
        raw_arguments=raw_arguments,
        db=db,
        state=state,
    )
    context_map = {
        entry.key: _unfreeze_payload(entry.value)
        for entry in result.context
    }
    missing_fields = [
        entry.key
        for entry in result.context
        if entry.value is None
        or (isinstance(entry.value, dict) and entry.value.get("status") in {"UNAVAILABLE", "ABSENT"})
    ]
    return {
        "tool_id": result.tool_id,
        "status": result.status.value,
        "completeness": result.completeness.value,
        "source_reference_ids": [ref.reference_id for ref in result.source_references],
        "sources": [
            {
                "reference_id": ref.reference_id,
                "source_type": ref.source_type,
                "owner": ref.owner,
                "version": ref.version,
                "as_of_timestamp": ref.as_of_timestamp.isoformat(),
            }
            for ref in result.source_references
        ],
        "context": context_map,
        "missing_fields": missing_fields,
    }


def run_structured_advisor(
    *,
    scope: AuthorizedIntelligenceScope,
    principal: UserResponseDTO,
    month: str,
    as_of_date: date | None = None,
    clock=None,
) -> dict[str, Any]:
    """Produce a structured, read-only financial diagnosis using governed facts and R4-B tools."""
    now = (clock or (lambda: datetime.now(timezone.utc)))().astimezone(timezone.utc)
    ref_date = as_of_date or date.today()
    snapshot = read_intelligence_snapshot(month, principal, scope, today=ref_date)

    # Read minimal R4-B HOME context through the closed read-only executor (fail-soft if unavailable)
    r4b_context: dict[str, Any] | None = None
    try:
        r4b_context = _execute_r4b_tool(
            db=scope.db,
            principal=principal,
            tool_id="read_home_context",
            purpose="home.context",
            raw_arguments={"as_of_date": ref_date.isoformat()},
            now=now,
        )
    except Exception:
        r4b_context = None

    facts = snapshot.get("facts") or []
    insights = snapshot.get("insights") or []
    next_steps = snapshot.get("next_steps") or []
    limitations = list(snapshot.get("limitations") or [])

    attention_points = [
        item for item in insights if item.get("severity") in {"OCCURRENCE", "ATTENTION"}
    ]
    informational = [item for item in insights if item.get("severity") == "INFORMATION"]

    if not facts and not insights:
        summary = (
            "Não há fatos elegíveis suficientes nesta competência para compor um diagnóstico. "
            "Ausência de evidência não equivale a valor zero."
        )
    elif attention_points:
        summary = (
            f"Foram identificados {len(facts)} fato(s) elegível(is) e "
            f"{len(attention_points)} ponto(s) de atenção na competência {snapshot['month']}."
        )
    else:
        summary = (
            f"Foram consolidados {len(facts)} fato(s) elegível(is) na competência {snapshot['month']}, "
            "sem ocorrências críticas abertas no recorte autorizado."
        )

    source_refs = sorted(
        {
            *(f"{item['source']}:{item['reference']}" for item in facts),
            *(f"{item['source']}:{item['reference']}" for item in insights),
            *((r4b_context or {}).get("source_reference_ids") or ()),
        }
    )

    ai_context_ptbr = build_localized_ai_context_payload(
        {
            "competencia": snapshot["month"],
            "data_referencia": ref_date.isoformat(),
            "dominios_autorizados": sorted(scope.allowed_domains),
            "fatos_disponiveis": facts,
            "pontos_de_atencao": attention_points,
            "limitacoes": limitations,
            "r4b_context": (r4b_context or {}).get("context"),
        }
    )

    return {
        "contract": "STRUCTURED_ADVISOR.v1",
        "month": snapshot["month"],
        "as_of_date": ref_date.isoformat(),
        "generated_at": now.isoformat(),
        "state": snapshot["state"],
        "authorized_domains": sorted(scope.allowed_domains),
        "summary": summary,
        "available_facts": facts,
        "attention_points": attention_points,
        "informational_notes": informational,
        "next_steps": next_steps,
        "limitations": limitations,
        "source_reference_ids": source_refs,
        "r4b_context": r4b_context,
        "ai_context_ptbr": ai_context_ptbr,
        "allowed_tools": ["read_home_context"],
        "read_only": True,
        "llm_used": False,
        "generative_gate_state": "BLOCKED_BY_R4_GATE",
    }


def run_structured_copilot(
    *,
    db: Any,
    principal: UserResponseDTO,
    subject: CopilotSubject,
    as_of_date: date | None = None,
    goal_id: UUID | None = None,
    requested_tool: str | None = None,
    clock=None,
) -> dict[str, Any]:
    """Execute one read-only guided Copilot query strictly via admitted R4-B tools."""
    if requested_tool is not None and requested_tool not in ADMITTED_R4B_TOOLS:
        raise AIContractError(
            AIErrorCode.TOOL_DENIED,
            metadata=AIErrorMetadata(field=requested_tool),
        )
    if subject not in SUBJECT_TOOL_MAP:
        raise AIContractError(
            AIErrorCode.INVALID_REQUEST,
            metadata=AIErrorMetadata(field="subject"),
        )

    now = (clock or (lambda: datetime.now(timezone.utc)))().astimezone(timezone.utc)
    ref_date = as_of_date or date.today()
    tool_id, purpose = SUBJECT_TOOL_MAP[subject]

    if requested_tool is not None:
        if requested_tool == "read_owned_goal":
            if subject != "GOAL" or goal_id is None:
                raise AIContractError(
                    AIErrorCode.TOOL_DENIED,
                    metadata=AIErrorMetadata(field="read_owned_goal"),
                )
        elif requested_tool != tool_id:
            raise AIContractError(
                AIErrorCode.TOOL_DENIED,
                metadata=AIErrorMetadata(field=requested_tool),
            )

    primary = _execute_r4b_tool(
        db=db,
        principal=principal,
        tool_id=tool_id,
        purpose=purpose,
        raw_arguments={"as_of_date": ref_date.isoformat()},
        now=now,
    )
    executed_tools = [tool_id]
    owned_goal_result: dict[str, Any] | None = None

    if subject == "GOAL" and goal_id is not None:
        owned_goal_result = _execute_r4b_tool(
            db=db,
            principal=principal,
            tool_id="read_owned_goal",
            purpose="goal.context",
            raw_arguments={"goal_id": str(goal_id)},
            now=now,
        )
        executed_tools.append("read_owned_goal")

    sources = list(primary["sources"])
    source_refs = list(primary["source_reference_ids"])
    missing = list(primary["missing_fields"])
    if owned_goal_result:
        sources.extend(owned_goal_result["sources"])
        source_refs.extend(owned_goal_result["source_reference_ids"])
        missing.extend(owned_goal_result["missing_fields"])

    subject_labels = {
        "HOME": "Visão geral patrimonial",
        "PLANNING": "Planejamento financeiro",
        "GOAL": "Metas declaradas",
        "FIRE": "Independência financeira (FIRE)",
    }
    if primary["completeness"] == "UNAVAILABLE" or not source_refs:
        answer = (
            f"Contexto mínimo de {subject_labels[subject]} sem evidências completas na data "
            f"{ref_date.isoformat()}. Ausência de fatos não indica valor zero."
        )
        state = "INSUFFICIENT_EVIDENCE"
    elif primary["completeness"] == "PARTIAL":
        answer = (
            f"Contexto mínimo parcial de {subject_labels[subject]} carregado via "
            f"ferramenta somente leitura ({', '.join(executed_tools)}) com "
            f"{len(source_refs)} referência(s) verificável(is)."
        )
        state = "PARTIAL"
    else:
        answer = (
            f"Contexto mínimo de {subject_labels[subject]} carregado exclusivamente via "
            f"ferramenta somente leitura ({', '.join(executed_tools)}) com "
            f"{len(source_refs)} referência(s) verificável(is)."
        )
        state = "AVAILABLE"

    ai_context_ptbr = build_localized_ai_context_payload(
        {
            "assunto": subject_labels[subject],
            "data_referencia": ref_date.isoformat(),
            "completude": primary["completeness"],
            "contexto_minimo": primary["context"],
            "meta_selecionada": owned_goal_result["context"] if owned_goal_result else None,
            "campos_ausentes": missing,
        }
    )

    return {
        "contract": "STRUCTURED_COPILOT.v1",
        "subject": subject,
        "as_of_date": ref_date.isoformat(),
        "generated_at": now.isoformat(),
        "state": state,
        "answer": answer,
        "minimal_context": primary["context"],
        "owned_goal_context": owned_goal_result["context"] if owned_goal_result else None,
        "ai_context_ptbr": ai_context_ptbr,
        "completeness": primary["completeness"],
        "missing_fields": missing,
        "sources": sources,
        "source_reference_ids": source_refs,
        "executed_tools": executed_tools,
        "read_only": True,
        "llm_used": False,
        "generative_gate_state": "BLOCKED_BY_R4_GATE",
    }
