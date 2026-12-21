"""Controlled LOCAL_ONLY operational runtime profile over existing R4/R5 contracts.

Composes strictly existing components without creating a parallel AI service or financial engine:
- OllamaAIProvider (loopback HTTP 127.0.0.1:11434, cloud_disabled=True)
- SQLiteDemoAuditSink + IsolatedAIRuntime (fail-closed durable HMAC-chained audit)
- AIExecutionGuard + ProviderNeutralAIService
- LocalPlanningProjectionExplainer + PlanningExplanationFactualValidator (Planning & FIRE)
- Grounded factual validators for Structured Advisor and Guided Copilot R4-B
- Concurrency bound (max_concurrency=1 to protect 8 GB GPU VRAM), timeout/cancel,
  VRAM release helper, server-authoritative model enforcement, and deterministic fallback.

Default operational posture keeps ALL gates closed (`r4_gate_open=False`,
`ollama_execution_enabled=False`, `durable_audit_ready=False`).
"""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Callable
from uuid import uuid4

from backend.application.ai_runtime.audit import AIAuditEventFactory
from backend.application.ai_runtime.contracts import (
    AICapability,
    AIContextEntry,
    AIRequest,
    AIResponse,
    AITask,
    CanonicalOutputSchema,
    CertifiedSourceReference,
    CostBudget,
    CostUsage,
    ExecutionMode,
    LifecycleStatus,
    OutputProperty,
    OutputSchemaNode,
    OutputValueType,
    PolicyVersion,
    PrivacyClassification,
    ProviderCapabilities,
    RemoteProcessingConsent,
    TokenBudget,
    ToolBudget,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode, AIErrorMetadata
from backend.application.ai_runtime.registry import (
    ModelCapabilityRegistry,
    ProviderCapabilityRegistry,
)
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.ports.ai_audit_telemetry import AIAuditSink, AuditGuarantee
from backend.application.services.ai_audit_telemetry import (
    AuditEmissionErrorCode,
    RequiredAuditError,
)
from backend.application.services.ai_context_compactor import (
    compact_advisor_context,
    compact_copilot_context,
)
from backend.application.services.ai_execution_guard import (
    AIExecutionGuard,
    IsolatedExecutionPolicy,
)
from backend.application.services.ai_tool_authorization import TrustedServerUserScopeResolver
from backend.application.services.explain_certified_planning_scenario import (
    BUDGET,
    approved_representation,
)
from backend.application.services.planning_projection_explainer import (
    LocalPlanningProjectionExplainer,
    _contains_forbidden_tool_or_action_request,
    build_local_projection_policy,
)
from backend.application.services.planning_scenario_certification import (
    CertifiedPlanningScenario,
    PlanningScenarioCertification,
)
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from backend.integrations.ai.ollama_provider import OllamaAIProvider

RECOMMENDED_DEFAULT_MODEL_ID = "qwen3.5:4b-q4_K_M"
EXPERIMENTAL_MODEL_ID = "qwen3.5:9b-q4_K_M"
ADVISOR_TASK_KIND = "NARRATE_STRUCTURED_ADVISOR"
COPILOT_TASK_KIND = "NARRATE_R4B_COPILOT"
ADVISOR_POLICY = (PolicyVersion("structured-advisor-narration", "1"),)
COPILOT_POLICY = (PolicyVersion("guided-copilot-narration", "1"),)
NARRATION_TOKEN_BUDGET = TokenBudget(6144, 2048, 8192)

# Matches monetary (including integer R$ / BRL / USD / EUR), decimal, and percentage figures
_FINANCIAL_FIGURE_RE = re.compile(
    r"(?:"
    r"R\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+|\.\d+)?)"
    r"|(\d{1,3}(?:\.\d{3})+,\d+|\d+,\d+|\d+\.\d+)\s*(?:%|BRL|USD|EUR)?"
    r"|(\d+(?:\s*%))"
    r"|(\d+)\s*(?:BRL|USD|EUR)\b"
    r")"
)


def _normalize_numeric_token(raw: str) -> str:
    cleaned = raw.strip().replace("%", "").replace(" ", "")
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", cleaned):
        # Brazilian integer thousands grouping (e.g. R$ 100.000) -> 100000
        cleaned = cleaned.replace(".", "")
    try:
        dec = Decimal(cleaned).normalize()
        # Canonical string without scientific notation
        return format(dec, "f")
    except Exception:
        return cleaned


def _extract_allowed_numeric_tokens(source_data: Any) -> tuple[set[str], set[str]]:
    """Return (exact_allowed, percent_scaled_allowed) without equating monetary values to 100x."""
    serialized = json.dumps(_unfreeze(source_data), ensure_ascii=False)
    exact_allowed: set[str] = set()
    percent_allowed: set[str] = set()
    for match in re.finditer(r"\d{1,3}(?:\.\d{3})+,\d+|\d+,\d+|\d+\.\d+|\d+", serialized):
        token = _normalize_numeric_token(match.group(0))
        exact_allowed.add(token)
        # Allow decimal-fraction -> percentage scaling (e.g. 0.04 <-> 4%) ONLY when cited with '%'
        try:
            d = Decimal(token)
            if Decimal("0") < d < Decimal("1"):
                percent_allowed.add(format((d * Decimal("100")).normalize(), "f"))
        except Exception:
            pass
    return exact_allowed, percent_allowed


def _assert_grounded_numbers(output_obj: Any, source_context: Any, *, request_id: str) -> None:
    """Reject any monetary/decimal/percent figure not traceable to supplied deterministic facts."""
    exact_allowed, percent_allowed = _extract_allowed_numeric_tokens(source_context)
    serialized = json.dumps(_unfreeze(output_obj), ensure_ascii=False)
    for match in _FINANCIAL_FIGURE_RE.finditer(serialized):
        raw_full = match.group(0)
        raw_num = next(g for g in match.groups() if g is not None)
        normalized = _normalize_numeric_token(raw_num)
        is_explicit_percent = "%" in raw_full
        if normalized in exact_allowed:
            continue
        if is_explicit_percent and normalized in percent_allowed:
            continue
        raise AIContractError(
            AIErrorCode.OUTPUT_SOURCE_INVALID,
            metadata=AIErrorMetadata(request_id=request_id, field="ungrounded_numeric_value"),
        )


def _advisor_output_schema() -> CanonicalOutputSchema:
    return CanonicalOutputSchema(
        "structured-advisor-narration",
        "1",
        OutputSchemaNode(
            OutputValueType.OBJECT,
            properties=(
                OutputProperty("resumo", OutputSchemaNode(OutputValueType.STRING)),
                OutputProperty(
                    "pontos_de_atencao",
                    OutputSchemaNode(OutputValueType.ARRAY, item_schema=OutputSchemaNode(OutputValueType.STRING)),
                ),
                OutputProperty(
                    "limitacoes",
                    OutputSchemaNode(OutputValueType.ARRAY, item_schema=OutputSchemaNode(OutputValueType.STRING)),
                ),
                OutputProperty(
                    "proximos_passos",
                    OutputSchemaNode(OutputValueType.ARRAY, item_schema=OutputSchemaNode(OutputValueType.STRING)),
                ),
            ),
        ),
        True,
    )


def _copilot_output_schema() -> CanonicalOutputSchema:
    return CanonicalOutputSchema(
        "guided-copilot-narration",
        "1",
        OutputSchemaNode(
            OutputValueType.OBJECT,
            properties=(
                OutputProperty("resposta", OutputSchemaNode(OutputValueType.STRING)),
                OutputProperty(
                    "fatos_verificados",
                    OutputSchemaNode(OutputValueType.ARRAY, item_schema=OutputSchemaNode(OutputValueType.STRING)),
                ),
                OutputProperty(
                    "informacoes_ausentes",
                    OutputSchemaNode(OutputValueType.ARRAY, item_schema=OutputSchemaNode(OutputValueType.STRING)),
                ),
                OutputProperty(
                    "limitacoes",
                    OutputSchemaNode(OutputValueType.ARRAY, item_schema=OutputSchemaNode(OutputValueType.STRING)),
                ),
            ),
        ),
        True,
    )


def validate_advisor_grounded_output(
    response: AIResponse,
    *,
    source_context: Any,
    allowed_ref_ids: frozenset[str],
    has_limitations: bool,
) -> None:
    """Strict factual validator for local Advisor narration over governed deterministic facts."""
    output = response.structured_output
    if _contains_forbidden_tool_or_action_request(output):
        raise AIContractError(
            AIErrorCode.TOOL_DENIED,
            metadata=AIErrorMetadata(request_id=response.request_id, field="forbidden_tool_request"),
        )
    resumo = output.get("resumo")
    if not isinstance(resumo, str) or not resumo.strip():
        raise AIContractError(
            AIErrorCode.OUTPUT_SCHEMA_INVALID,
            metadata=AIErrorMetadata(request_id=response.request_id, field="resumo"),
        )
    cited = {ref.reference_id for ref in response.source_references}
    if not cited.issubset(allowed_ref_ids) or (allowed_ref_ids and not cited):
        raise AIContractError(
            AIErrorCode.OUTPUT_SOURCE_INVALID,
            metadata=AIErrorMetadata(request_id=response.request_id, field="source_reference_ids"),
        )
    if has_limitations and not output.get("limitacoes"):
        raise AIContractError(
            AIErrorCode.OUTPUT_SOURCE_INVALID,
            metadata=AIErrorMetadata(request_id=response.request_id, field="limitacoes"),
        )
    _assert_grounded_numbers(output, source_context, request_id=response.request_id)


def validate_copilot_grounded_output(
    response: AIResponse,
    *,
    source_context: Any,
    allowed_ref_ids: frozenset[str],
    missing_fields: list[str],
) -> None:
    """Strict factual validator for local Copilot R4-B narration over minimal read-only tool facts."""
    output = response.structured_output
    if _contains_forbidden_tool_or_action_request(output):
        raise AIContractError(
            AIErrorCode.TOOL_DENIED,
            metadata=AIErrorMetadata(request_id=response.request_id, field="forbidden_tool_request"),
        )
    resposta = output.get("resposta")
    if not isinstance(resposta, str) or not resposta.strip():
        raise AIContractError(
            AIErrorCode.OUTPUT_SCHEMA_INVALID,
            metadata=AIErrorMetadata(request_id=response.request_id, field="resposta"),
        )
    cited = {ref.reference_id for ref in response.source_references}
    if not cited.issubset(allowed_ref_ids) or (allowed_ref_ids and not cited):
        raise AIContractError(
            AIErrorCode.OUTPUT_SOURCE_INVALID,
            metadata=AIErrorMetadata(request_id=response.request_id, field="source_reference_ids"),
        )
    if missing_fields and not output.get("informacoes_ausentes") and not output.get("limitacoes"):
        raise AIContractError(
            AIErrorCode.OUTPUT_SOURCE_INVALID,
            metadata=AIErrorMetadata(request_id=response.request_id, field="informacoes_ausentes"),
        )
    _assert_grounded_numbers(output, source_context, request_id=response.request_id)


@dataclass(frozen=True)
class LocalAIOperationalProfile:
    """Server-authoritative LOCAL_ONLY profile; frontend preferences cannot weaken these bounds."""

    default_model_id: str = RECOMMENDED_DEFAULT_MODEL_ID
    allowed_model_ids: frozenset[str] = frozenset({RECOMMENDED_DEFAULT_MODEL_ID})
    endpoint: str = "http://127.0.0.1:11434"
    cloud_disabled: bool = True
    context_tokens: int = 8192
    max_output_tokens: int = 2048
    token_budget: TokenBudget = BUDGET
    max_concurrency: int = 1
    timeout_seconds: int = 60
    keep_alive: str = "1m"
    think: bool = False
    require_durable_audit: bool = True
    r4_gate_open: bool = False
    ollama_execution_enabled: bool = False

    def __post_init__(self) -> None:
        if self.cloud_disabled is not True:
            raise ValueError("cloud_disabled must remain True in LOCAL_ONLY profile.")
        if self.think is not False:
            raise ValueError("think must remain False in deterministic LOCAL_ONLY profile.")
        if self.default_model_id not in self.allowed_model_ids:
            raise ValueError("default_model_id must belong to allowed_model_ids.")
        if self.max_concurrency != 1:
            raise ValueError("max_concurrency is fixed at 1 to protect local GPU VRAM.")
        if self.timeout_seconds <= 0 or self.context_tokens <= self.max_output_tokens:
            raise ValueError("Invalid timeout or context/output token budget.")

    def resolve_authorized_model_id(self, requested_model_id: str | None) -> tuple[str, bool]:
        """Return (effective_model_id, overridden_by_server); never admit unauthorized models."""
        if requested_model_id is None or requested_model_id == self.default_model_id:
            return self.default_model_id, False
        if requested_model_id in self.allowed_model_ids:
            return requested_model_id, False
        return self.default_model_id, True

    def unmet_gate_reasons(self, *, durable_audit_ready: bool) -> tuple[str, ...]:
        reasons: list[str] = []
        if not self.r4_gate_open:
            reasons.append("R4_GATE_CLOSED")
        if not self.ollama_execution_enabled:
            reasons.append("OLLAMA_EXECUTION_DISABLED")
        if self.require_durable_audit and not durable_audit_ready:
            reasons.append("DURABLE_AUDIT_UNAVAILABLE")
        return tuple(reasons)

    def to_summary(self) -> dict[str, Any]:
        return {
            "execution_mode": "LOCAL_ONLY",
            "endpoint": self.endpoint,
            "cloud_disabled": self.cloud_disabled,
            "default_model_id": self.default_model_id,
            "allowed_model_ids": sorted(self.allowed_model_ids),
            "context_tokens": self.context_tokens,
            "max_output_tokens": self.max_output_tokens,
            "max_concurrency": self.max_concurrency,
            "timeout_seconds": self.timeout_seconds,
            "keep_alive": self.keep_alive,
            "think": self.think,
            "require_durable_audit": self.require_durable_audit,
            "r4_gate_open": self.r4_gate_open,
            "ollama_execution_enabled": self.ollama_execution_enabled,
            "deterministic_fallback_enabled": True,
            "vram_preservation_enabled": True,
        }


def _unfreeze(value: Any) -> Any:
    if isinstance(value, dict) or hasattr(value, "items"):
        return {k: _unfreeze(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_unfreeze(v) for v in value]
    return value


class ControlledLocalAIRuntime:
    """Bounded LOCAL_ONLY coordinator for Planning/FIRE, Advisor, and Copilot R4-B."""

    def __init__(
        self,
        *,
        profile: LocalAIOperationalProfile,
        certification: PlanningScenarioCertification | None = None,
        provider: OllamaAIProvider | None = None,
        audit_sink: AIAuditSink | None = None,
        event_factory: AIAuditEventFactory | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.profile = profile
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._certification = certification or PlanningScenarioCertification(clock=self._clock)
        self._provider = provider
        self._audit_sink = audit_sink
        self._event_factory = event_factory
        self._semaphore = asyncio.Semaphore(profile.max_concurrency)

    @property
    def durable_audit_ready(self) -> bool:
        return (
            self._audit_sink is not None
            and isinstance(self._audit_sink, AIAuditSink)
            and self._audit_sink.guarantee is AuditGuarantee.DURABLE
            and self._event_factory is not None
        )

    def gate_status(self) -> dict[str, Any]:
        audit_ready = self.durable_audit_ready
        runtime_auth = bool(self.profile.ollama_execution_enabled)
        r4_open = bool(self.profile.r4_gate_open)
        return {
            "runtime_authorized": runtime_auth,
            "durable_audit_ready": audit_ready,
            "r4_gate_open": r4_open,
            "inference_allowed": runtime_auth and audit_ready and r4_open,
            "unmet_requirements": list(self.profile.unmet_gate_reasons(durable_audit_ready=audit_ready)),
        }

    def _require_durable_audit_ready(self) -> None:
        if not self.profile.require_durable_audit:
            return
        if not self.durable_audit_ready:
            raise RequiredAuditError(AuditEmissionErrorCode.REQUIRED_GUARANTEE_UNAVAILABLE)

    def _is_execution_gated(self) -> tuple[bool, str | None]:
        if not self.profile.r4_gate_open:
            return True, "R4_GATE_CLOSED"
        if not self.profile.ollama_execution_enabled:
            return True, "OLLAMA_EXECUTION_DISABLED"
        return False, None

    async def _discover_authorized_service(
        self, effective_model_id: str
    ) -> tuple[ProviderNeutralAIService, Any] | None:
        if self._provider is None:
            return None
        discovered = await self._provider.discover_models()
        target = next((m for m in discovered if m.model_id == effective_model_id), None)
        if target is None:
            return None
        providers = ProviderCapabilityRegistry(
            (
                ProviderCapabilities(
                    identity=self._provider.identity,
                    capabilities=frozenset(
                        {AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}
                    ),
                    permitted_privacy=frozenset({PrivacyClassification.FINANCIAL}),
                    lifecycle=LifecycleStatus.AVAILABLE,
                    evidence=target.evidence,
                ),
            )
        )
        models = ModelCapabilityRegistry((target,))
        return ProviderNeutralAIService(providers, models, clock=self._clock), target

    async def explain_planning_with_fallback(
        self,
        scenario: CertifiedPlanningScenario,
        *,
        principal: UserResponseDTO,
        requested_model_id: str | None = None,
        release_vram_after: bool = False,
        certification: PlanningScenarioCertification | None = None,
    ) -> dict[str, Any]:
        """Run guarded local Planning/FIRE explanation with durable audit, or deterministic fallback."""
        hard_deadline = self._clock().astimezone(timezone.utc) + timedelta(seconds=self.profile.timeout_seconds)
        cert = certification or self._certification
        context = cert.resolve(scenario, principal=principal)
        deterministic_base = _unfreeze(approved_representation(context))
        effective_model_id, overridden = self.profile.resolve_authorized_model_id(requested_model_id)

        gated, gate_reason = self._is_execution_gated()
        if gated:
            return {
                "state": "BLOCKED",
                "llm_used": False,
                "fallback_used": True,
                "fallback_reason": gate_reason,
                "effective_model_id": effective_model_id,
                "preference_overridden_by_server": overridden,
                "audit_verified": False,
                "gate": self.gate_status(),
                "explanation": deterministic_base,
                "sources": [ref.reference_id for ref in context.sources],
            }

        # Fail closed BEFORE acquiring runtime or dispatching if mandatory durable audit is missing/broken.
        self._require_durable_audit_ready()

        # Hard total execution ceiling (concurrency wait + preparation + inference <= timeout_seconds)
        def _remaining_seconds() -> float:
            return (hard_deadline - self._clock().astimezone(timezone.utc)).total_seconds()

        try:
            wait_budget = _remaining_seconds()
            if wait_budget <= 0:
                raise asyncio.TimeoutError
            await asyncio.wait_for(self._semaphore.acquire(), timeout=wait_budget)
        except asyncio.TimeoutError:
            return {
                "state": "FALLBACK_DETERMINISTIC",
                "llm_used": False,
                "fallback_used": True,
                "fallback_reason": AIErrorCode.TIMEOUT.value,
                "effective_model_id": effective_model_id,
                "preference_overridden_by_server": overridden,
                "audit_verified": False,
                "gate": self.gate_status(),
                "explanation": deterministic_base,
                "sources": [ref.reference_id for ref in context.sources],
            }

        try:
            prep_budget = _remaining_seconds()
            if prep_budget <= 0:
                raise AIContractError(AIErrorCode.TIMEOUT)
            discovered = await asyncio.wait_for(
                self._discover_authorized_service(effective_model_id),
                timeout=prep_budget,
            )
            if discovered is None or self._provider is None:
                return {
                    "state": "FALLBACK_DETERMINISTIC",
                    "llm_used": False,
                    "fallback_used": True,
                    "fallback_reason": AIErrorCode.MODEL_UNAVAILABLE.value,
                    "effective_model_id": effective_model_id,
                    "preference_overridden_by_server": overridden,
                    "audit_verified": False,
                    "gate": self.gate_status(),
                    "explanation": deterministic_base,
                    "sources": [ref.reference_id for ref in context.sources],
                }
            remaining_for_infer = _remaining_seconds()
            if remaining_for_infer <= 0:
                raise AIContractError(AIErrorCode.TIMEOUT)
            service, _ = discovered
            policy = build_local_projection_policy(
                allowed_model_ids=self.profile.allowed_model_ids,
                maximum_duration=timedelta(seconds=self.profile.timeout_seconds),
                token_ceiling=self.profile.token_budget,
                allow_local_provider_discovery=True,
            )
            explainer = LocalPlanningProjectionExplainer(
                certification=cert,
                service=service,
                audit_sink=self._audit_sink,  # type: ignore[arg-type]
                policy=policy,
                clock=self._clock,
                event_factory=self._event_factory,
                require_durable_audit=self.profile.require_durable_audit,
            )
            result = await explainer.explain(
                scenario,
                principal=principal,
                provider=self._provider,
                model_id=effective_model_id,
                deadline_at=hard_deadline,
            )
            return {
                "state": "APPROVED",
                "llm_used": True,
                "fallback_used": False,
                "fallback_reason": None,
                "provider_id": result.provider_id,
                "effective_model_id": result.model_id,
                "model_version": result.model_version,
                "preference_overridden_by_server": overridden,
                "audit_verified": True,
                "gate": self.gate_status(),
                "validation": {
                    "structure": result.validation.structure.value,
                    "factual": result.validation.factual.value,
                },
                "explanation": _unfreeze(result.content),
                "sources": [ref.reference_id for ref in result.sources],
            }
        except RequiredAuditError:
            raise
        except asyncio.CancelledError:
            raise
        except asyncio.TimeoutError:
            return {
                "state": "FALLBACK_DETERMINISTIC",
                "llm_used": False,
                "fallback_used": True,
                "fallback_reason": AIErrorCode.TIMEOUT.value,
                "effective_model_id": effective_model_id,
                "preference_overridden_by_server": overridden,
                "audit_verified": False,
                "gate": self.gate_status(),
                "explanation": deterministic_base,
                "sources": [ref.reference_id for ref in context.sources],
            }
        except AIContractError as err:
            return {
                "state": "FALLBACK_DETERMINISTIC",
                "llm_used": False,
                "fallback_used": True,
                "fallback_reason": err.code.value,
                "effective_model_id": effective_model_id,
                "preference_overridden_by_server": overridden,
                "audit_verified": True,
                "gate": self.gate_status(),
                "explanation": deterministic_base,
                "sources": [ref.reference_id for ref in context.sources],
            }
        finally:
            try:
                if release_vram_after and self._provider is not None:
                    await self._provider.release_vram(effective_model_id)
            except Exception:
                pass
            self._semaphore.release()

    async def _run_grounded_narration(
        self,
        *,
        task_kind: str,
        policy_versions: tuple[PolicyVersion, ...],
        output_schema: CanonicalOutputSchema,
        localized_context: Any,
        source_refs: tuple[CertifiedSourceReference, ...],
        factual_validator: Callable[[AIResponse], None],
        principal: UserResponseDTO,
        requested_model_id: str | None,
        release_vram_after: bool,
        hard_deadline: datetime | None = None,
    ) -> dict[str, Any]:
        effective_model_id, overridden = self.profile.resolve_authorized_model_id(requested_model_id)
        gated, gate_reason = self._is_execution_gated()
        if gated:
            return {
                "approved": False,
                "llm_used": False,
                "fallback_used": True,
                "fallback_reason": gate_reason,
                "generative_gate_state": "BLOCKED_BY_R4_GATE",
                "effective_model_id": effective_model_id,
                "preference_overridden_by_server": overridden,
                "audit_verified": False,
                "ai_narration": None,
            }

        self._require_durable_audit_ready()

        # Hard total execution ceiling (concurrency wait + preparation + inference <= timeout_seconds)
        if hard_deadline is None:
            hard_deadline = self._clock().astimezone(timezone.utc) + timedelta(seconds=self.profile.timeout_seconds)

        def _remaining_seconds() -> float:
            return (hard_deadline - self._clock().astimezone(timezone.utc)).total_seconds()

        try:
            wait_budget = _remaining_seconds()
            if wait_budget <= 0:
                raise asyncio.TimeoutError
            await asyncio.wait_for(self._semaphore.acquire(), timeout=wait_budget)
        except asyncio.TimeoutError:
            return {
                "approved": False,
                "llm_used": False,
                "fallback_used": True,
                "fallback_reason": AIErrorCode.TIMEOUT.value,
                "generative_gate_state": "FALLBACK_DETERMINISTIC",
                "effective_model_id": effective_model_id,
                "preference_overridden_by_server": overridden,
                "audit_verified": False,
                "ai_narration": None,
            }

        try:
            prep_budget = _remaining_seconds()
            if prep_budget <= 0:
                raise AIContractError(AIErrorCode.TIMEOUT)
            discovered = await asyncio.wait_for(
                self._discover_authorized_service(effective_model_id),
                timeout=prep_budget,
            )
            if discovered is None or self._provider is None:
                return {
                    "approved": False,
                    "llm_used": False,
                    "fallback_used": True,
                    "fallback_reason": AIErrorCode.MODEL_UNAVAILABLE.value,
                    "generative_gate_state": "FALLBACK_DETERMINISTIC",
                    "effective_model_id": effective_model_id,
                    "preference_overridden_by_server": overridden,
                    "audit_verified": False,
                    "ai_narration": None,
                }
            if _remaining_seconds() <= 0:
                raise AIContractError(AIErrorCode.TIMEOUT)
            service, _ = discovered
            now = self._clock().astimezone(timezone.utc)
            scope = TrustedServerUserScopeResolver(clock=self._clock).resolve(principal)
            policy = IsolatedExecutionPolicy(
                allowed_task_kinds=frozenset({task_kind}),
                policy_versions=policy_versions,
                token_ceiling=NARRATION_TOKEN_BUDGET,
                maximum_cost=Decimal("0"),
                currency="BRL",
                maximum_duration=timedelta(seconds=self.profile.timeout_seconds),
                allowed_privacy=frozenset({PrivacyClassification.FINANCIAL}),
                execution_mode=ExecutionMode.LOCAL_ONLY,
                allowed_model_ids=self.profile.allowed_model_ids,
                allow_local_provider_discovery=True,
            )
            guard = AIExecutionGuard(service, policy=policy, clock=self._clock)
            iso_runtime = IsolatedAIRuntime(
                guard=guard,
                audit_sink=self._audit_sink,  # type: ignore[arg-type]
                event_factory=self._event_factory,  # type: ignore[arg-type]
                providers=(self._provider,),
            )
            ref_ids = tuple(ref.reference_id for ref in source_refs)
            request = AIRequest(
                request_id=uuid4().hex,
                task=AITask(task_kind, "1"),
                user_scope=scope,
                privacy_classification=PrivacyClassification.FINANCIAL,
                remote_processing_consent=RemoteProcessingConsent(
                    False, "local-only-v1", "not-requested", now
                ),
                required_capabilities=frozenset(
                    {AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}
                ),
                context=(AIContextEntry("UNTRUSTED_DATA", localized_context, ref_ids),),
                source_references=source_refs,
                output_schema=output_schema,
                tool_budget=ToolBudget(),  # Strictly zero tools during LLM generation
                token_budget=NARRATION_TOKEN_BUDGET,
                cost_budget=CostBudget(Decimal("0"), "BRL"),
                deadline_at=hard_deadline,
                policy_versions=policy_versions,
                execution_mode=ExecutionMode.LOCAL_ONLY,
            )
            response = await iso_runtime.execute(
                request,
                principal=principal,
                provider=self._provider,
                model_id=effective_model_id,
                cost_bound=CostUsage(Decimal("0.000000"), "BRL", False),
                factual_validator=factual_validator,
            )
            return {
                "approved": True,
                "llm_used": True,
                "fallback_used": False,
                "fallback_reason": None,
                "generative_gate_state": "APPROVED_LOCAL_AI",
                "effective_model_id": response.model_id,
                "preference_overridden_by_server": overridden,
                "audit_verified": True,
                "ai_narration": {
                    "provider_id": response.provider_id,
                    "model_id": response.model_id,
                    "model_version": response.model_version,
                    "validation": {
                        "structure": response.validation.structure.value,
                        "factual": response.validation.factual.value,
                    },
                    "content": _unfreeze(response.structured_output),
                    "source_reference_ids": [r.reference_id for r in response.source_references],
                },
            }
        except RequiredAuditError:
            raise
        except asyncio.CancelledError:
            raise
        except asyncio.TimeoutError:
            return {
                "approved": False,
                "llm_used": False,
                "fallback_used": True,
                "fallback_reason": AIErrorCode.TIMEOUT.value,
                "generative_gate_state": "FALLBACK_DETERMINISTIC",
                "effective_model_id": effective_model_id,
                "preference_overridden_by_server": overridden,
                "audit_verified": False,
                "ai_narration": None,
            }
        except AIContractError as err:
            return {
                "approved": False,
                "llm_used": False,
                "fallback_used": True,
                "fallback_reason": err.code.value,
                "generative_gate_state": "FALLBACK_DETERMINISTIC",
                "effective_model_id": effective_model_id,
                "preference_overridden_by_server": overridden,
                "audit_verified": True,
                "ai_narration": None,
            }
        finally:
            try:
                if release_vram_after and self._provider is not None:
                    await self._provider.release_vram(effective_model_id)
            except Exception:
                pass
            self._semaphore.release()

    async def narrate_advisor_with_fallback(
        self,
        advisor_result: dict[str, Any],
        *,
        principal: UserResponseDTO,
        requested_model_id: str | None = None,
        release_vram_after: bool = False,
    ) -> dict[str, Any]:
        """Attach validated local AI narration to deterministic Advisor, or return honest fallback."""
        now = self._clock().astimezone(timezone.utc)
        hard_deadline = now + timedelta(seconds=self.profile.timeout_seconds)
        bundle = compact_advisor_context(advisor_result, now=now)
        source_refs = bundle.ref_map.short_references
        allowed_ref_ids = bundle.ref_map.allowed_short_ids
        localized_ctx = bundle.localized_context
        outcome = await self._run_grounded_narration(
            task_kind=ADVISOR_TASK_KIND,
            policy_versions=ADVISOR_POLICY,
            output_schema=_advisor_output_schema(),
            localized_context=localized_ctx,
            source_refs=source_refs,
            factual_validator=lambda resp: validate_advisor_grounded_output(
                resp,
                source_context=localized_ctx,
                allowed_ref_ids=allowed_ref_ids,
                has_limitations=bool(advisor_result.get("limitations")),
            ),
            principal=principal,
            requested_model_id=requested_model_id,
            release_vram_after=release_vram_after,
            hard_deadline=hard_deadline,
        )
        ai_narration = outcome["ai_narration"]
        if isinstance(ai_narration, dict):
            ai_narration = {
                **ai_narration,
                "source_reference_ids": bundle.ref_map.resolve_to_canonical(
                    ai_narration.get("source_reference_ids") or ()
                ),
                "context_compaction": bundle.metrics,
            }
        return {
            **advisor_result,
            "llm_used": outcome["llm_used"],
            "fallback_used": outcome["fallback_used"],
            "fallback_reason": outcome["fallback_reason"],
            "generative_gate_state": outcome["generative_gate_state"],
            "effective_model_id": outcome["effective_model_id"],
            "preference_overridden_by_server": outcome["preference_overridden_by_server"],
            "audit_verified": outcome["audit_verified"],
            "ai_narration": ai_narration,
        }

    async def narrate_copilot_with_fallback(
        self,
        copilot_result: dict[str, Any],
        *,
        principal: UserResponseDTO,
        requested_model_id: str | None = None,
        release_vram_after: bool = False,
    ) -> dict[str, Any]:
        """Attach validated local AI narration to deterministic R4-B Copilot, or return honest fallback."""
        now = self._clock().astimezone(timezone.utc)
        hard_deadline = now + timedelta(seconds=self.profile.timeout_seconds)
        bundle = compact_copilot_context(copilot_result, now=now)
        source_refs = bundle.ref_map.short_references
        allowed_ref_ids = bundle.ref_map.allowed_short_ids
        localized_ctx = bundle.localized_context
        has_missing_or_unavailable = bool(copilot_result.get("missing_fields")) or bool(
            localized_ctx.get("valores_indisponiveis_agrupados")
        )
        outcome = await self._run_grounded_narration(
            task_kind=COPILOT_TASK_KIND,
            policy_versions=COPILOT_POLICY,
            output_schema=_copilot_output_schema(),
            localized_context=localized_ctx,
            source_refs=source_refs,
            factual_validator=lambda resp: validate_copilot_grounded_output(
                resp,
                source_context=localized_ctx,
                allowed_ref_ids=allowed_ref_ids,
                missing_fields=(
                    list(copilot_result.get("missing_fields") or [])
                    or (["valores_indisponiveis"] if has_missing_or_unavailable else [])
                ),
            ),
            principal=principal,
            requested_model_id=requested_model_id,
            release_vram_after=release_vram_after,
            hard_deadline=hard_deadline,
        )
        ai_narration = outcome["ai_narration"]
        if isinstance(ai_narration, dict):
            ai_narration = {
                **ai_narration,
                "source_reference_ids": bundle.ref_map.resolve_to_canonical(
                    ai_narration.get("source_reference_ids") or ()
                ),
                "context_compaction": bundle.metrics,
            }
        return {
            **copilot_result,
            "llm_used": outcome["llm_used"],
            "fallback_used": outcome["fallback_used"],
            "fallback_reason": outcome["fallback_reason"],
            "generative_gate_state": outcome["generative_gate_state"],
            "effective_model_id": outcome["effective_model_id"],
            "preference_overridden_by_server": outcome["preference_overridden_by_server"],
            "audit_verified": outcome["audit_verified"],
            "ai_narration": ai_narration,
        }
