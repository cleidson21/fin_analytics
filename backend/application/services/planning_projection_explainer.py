"""Local-only financial projection explainer over ProviderNeutralAIService.

Reuses certified Engine outputs (ForwardProjectionResult), PlanningScenarioCertification,
approved_representation, PlanningExplanationFactualValidator, AIExecutionGuard, and
ProviderNeutralAIService without recalculating financial math, calling external APIs,
or enabling AI LIVE.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Callable
from uuid import uuid4

from backend.application.ai_runtime.audit import AIAuditEventFactory
from backend.application.ai_runtime.contracts import (
    AICapability,
    AIContextEntry,
    AIRequest,
    AIResponse,
    AITask,
    CostBudget,
    CostUsage,
    ExecutionMode,
    FactualValidationStatus,
    PolicyVersion,
    PrivacyClassification,
    ProviderLocality,
    RemoteProcessingConsent,
    TokenBudget,
    ToolBudget,
    ValidationSummary,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode, AIErrorMetadata
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.ports.ai_audit_telemetry import AIAuditSink, AuditGuarantee
from backend.application.ports.ai_provider import AIProvider
from backend.application.services.ai_audit_telemetry import (
    AuditEmissionErrorCode,
    RequiredAuditError,
)
from backend.application.services.ai_context_localization import (
    PLANNING_TERMINOLOGY_GLOSSARY_PTBR,
)
from backend.application.services.ai_execution_guard import (
    AIExecutionGuard,
    IsolatedExecutionPolicy,
)
from backend.application.services.explain_certified_planning_scenario import (
    BUDGET,
    POLICY,
    TASK,
    PlanningExplanationFactualValidator,
    PlanningScenarioExplanation,
)
from backend.application.services.planning_scenario_certification import (
    CertifiedPlanningScenario,
    PlanningScenarioCertification,
)
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService

DEFAULT_LOCAL_TIMEOUT = timedelta(seconds=20)


def build_local_projection_policy(
    *,
    allowed_model_ids: frozenset[str] = frozenset(),
    maximum_duration: timedelta = DEFAULT_LOCAL_TIMEOUT,
    token_ceiling: TokenBudget = BUDGET,
    allow_local_provider_discovery: bool = False,
) -> IsolatedExecutionPolicy:
    """Build strict LOCAL_ONLY fail-closed policy with zero tool calls and zero cost."""
    return IsolatedExecutionPolicy(
        allowed_task_kinds=frozenset({TASK}),
        policy_versions=POLICY,
        token_ceiling=token_ceiling,
        maximum_cost=Decimal("0"),
        currency="BRL",
        maximum_duration=maximum_duration,
        allowed_privacy=frozenset({PrivacyClassification.FINANCIAL}),
        execution_mode=ExecutionMode.LOCAL_ONLY,
        allowed_model_ids=allowed_model_ids,
        allow_local_provider_discovery=allow_local_provider_discovery,
    )


class LocalPlanningProjectionExplainer:
    """Prepares and validates local-only explanations over certified Engine projections.

    Never recalculates projection numbers, never allows tool calls or mutations,
    and rejects outputs that fabricate values, omit source bindings, or violate schema.
    """

    def __init__(
        self,
        *,
        certification: PlanningScenarioCertification,
        service: ProviderNeutralAIService,
        audit_sink: AIAuditSink,
        policy: IsolatedExecutionPolicy | None = None,
        clock: Callable[[], datetime] | None = None,
        event_factory: AIAuditEventFactory | None = None,
        require_durable_audit: bool = False,
    ) -> None:
        self._certification = certification
        self._service = service
        self._audit_sink = audit_sink
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._policy = policy or build_local_projection_policy()
        self._token_budget = self._policy.token_ceiling
        self._guard = AIExecutionGuard(service, policy=self._policy, clock=self._clock)
        self._event_factory = event_factory
        self._require_durable_audit = require_durable_audit

    async def explain(
        self,
        scenario: CertifiedPlanningScenario,
        *,
        principal: UserResponseDTO,
        provider: AIProvider,
        model_id: str,
        deadline_seconds: int = 15,
        deadline_at: datetime | None = None,
    ) -> PlanningScenarioExplanation:
        if provider.identity.locality is not ProviderLocality.LOCAL:
            raise AIContractError(
                AIErrorCode.PRIVACY_POLICY_DENIED,
                metadata=AIErrorMetadata(provider_id=provider.identity.provider_id, field="locality"),
            )
        if self._policy.allowed_model_ids and model_id not in self._policy.allowed_model_ids:
            raise AIContractError(
                AIErrorCode.MODEL_UNAVAILABLE,
                metadata=AIErrorMetadata(provider_id=provider.identity.provider_id, model_id=model_id),
            )

        context = self._certification.resolve(scenario, principal=principal)
        now = self._clock().astimezone(timezone.utc)
        validator = PlanningExplanationFactualValidator(context)
        request = AIRequest(
            request_id=uuid4().hex,
            task=AITask(TASK, "1"),
            user_scope=context.scope,
            privacy_classification=PrivacyClassification.FINANCIAL,
            remote_processing_consent=RemoteProcessingConsent(
                False, "local-only-v1", "not-requested", now
            ),
            required_capabilities=frozenset(
                {AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}
            ),
            context=(
                AIContextEntry(
                    "UNTRUSTED_DATA",
                    validator.expected,
                    tuple(s.reference_id for s in context.sources),
                ),
                AIContextEntry(
                    "GLOSSARIO_TERMINOLOGIA_PTBR",
                    PLANNING_TERMINOLOGY_GLOSSARY_PTBR,
                    tuple(s.reference_id for s in context.sources),
                ),
            ),
            source_references=context.sources,
            output_schema=validator.output_schema,
            tool_budget=ToolBudget(),  # Strictly zero tools permitted
            token_budget=self._token_budget,
            cost_budget=CostBudget(Decimal("0"), "BRL"),
            deadline_at=deadline_at if deadline_at is not None else now + timedelta(seconds=deadline_seconds),
            policy_versions=POLICY,
            execution_mode=ExecutionMode.LOCAL_ONLY,
        )

        def _factual_gate(resp: AIResponse) -> None:
            if _contains_forbidden_tool_or_action_request(resp.structured_output):
                raise AIContractError(
                    AIErrorCode.TOOL_DENIED,
                    metadata=AIErrorMetadata(
                        request_id=request.request_id,
                        provider_id=resp.provider_id,
                        model_id=resp.model_id,
                        field="forbidden_tool_request",
                    ),
                )
            validator.validate(resp)

        use_durable_runtime = self._require_durable_audit or (
            isinstance(self._audit_sink, AIAuditSink)
            and self._audit_sink.guarantee is AuditGuarantee.DURABLE
        )
        if use_durable_runtime:
            if (
                not isinstance(self._audit_sink, AIAuditSink)
                or self._audit_sink.guarantee is not AuditGuarantee.DURABLE
                or self._event_factory is None
            ):
                raise RequiredAuditError(AuditEmissionErrorCode.REQUIRED_GUARANTEE_UNAVAILABLE)
            from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime

            runtime = IsolatedAIRuntime(
                guard=self._guard,
                audit_sink=self._audit_sink,
                event_factory=self._event_factory,
                providers=(provider,),
            )
            response = await runtime.execute(
                request,
                principal=principal,
                provider=provider,
                model_id=model_id,
                cost_bound=CostUsage(Decimal("0.000000"), "BRL", False),
                factual_validator=_factual_gate,
            )
            return PlanningScenarioExplanation(
                request_id=response.request_id,
                content=response.structured_output,
                sources=response.source_references,
                validation=response.validation,
                provider_id=response.provider_id,
                model_id=response.model_id,
                model_version=response.model_version,
            )

        # Pre-dispatch guard validates principal, policy, provider/model capability, tool budget, and deadline.
        self._guard.validate(
            request,
            principal=principal,
            provider=provider,
            model_id=model_id,
            cost_bound=CostUsage(Decimal("0"), "BRL", False),
        )

        # Invoke provider via ProviderNeutralAIService bounded by the request deadline.
        remaining = self._guard.remaining_seconds(request)
        try:
            response: AIResponse = await asyncio.wait_for(
                self._service.generate(
                    request,
                    provider=provider,
                    model_id=model_id,
                ),
                timeout=remaining,
            )
        except asyncio.TimeoutError:
            raise AIContractError(
                AIErrorCode.TIMEOUT,
                metadata=AIErrorMetadata(
                    request_id=request.request_id,
                    provider_id=provider.identity.provider_id,
                    model_id=model_id,
                ),
            ) from None

        _factual_gate(response)

        validated_summary = ValidationSummary(
            structure=response.validation.structure,
            factual=FactualValidationStatus.VALIDATED,
        )
        return PlanningScenarioExplanation(
            request_id=response.request_id,
            content=response.structured_output,
            sources=response.source_references,
            validation=validated_summary,
            provider_id=response.provider_id,
            model_id=response.model_id,
            model_version=response.model_version,
        )


def _contains_forbidden_tool_or_action_request(output: object) -> bool:
    """Defense-in-depth check rejecting tool/action invocation keys inside model output."""
    forbidden_keys = {"tool_call", "tool_calls", "function_call", "execute_action", "write_operation"}
    if isinstance(output, dict):
        if any(str(k).lower() in forbidden_keys for k in output.keys()):
            return True
        return any(_contains_forbidden_tool_or_action_request(v) for v in output.values())
    if isinstance(output, (list, tuple)):
        return any(_contains_forbidden_tool_or_action_request(v) for v in output)
    return False
