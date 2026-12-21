"""Synthetic provider tests for LocalPlanningProjectionExplainer over ProviderNeutralAIService."""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest

from backend.application.ai_runtime.contracts import (
    AICapability,
    AIProviderHealth,
    AIProviderResult,
    AIRequest,
    CancellationResult,
    CapabilityEvidence,
    CostUsage,
    EvidenceOrigin,
    FallbackMetadata,
    FinishReason,
    LatencyUsage,
    LifecycleStatus,
    ModelCapabilities,
    PrivacyClassification,
    ProviderCapabilities,
    ProviderHealthStatus,
    ProviderIdentity,
    ProviderLocality,
    RetryMetadata,
    TokenUsage,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.ports.ai_provider import AIProvider
from backend.application.services.explain_certified_planning_scenario import (
    approved_representation,
)
from backend.application.services.planning_projection_explainer import (
    LocalPlanningProjectionExplainer,
    build_local_projection_policy,
)
from backend.application.services.planning_scenario_certification import (
    CertifiedPlanningScenario,
    PlanningScenarioCertification,
)
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService
from backend.application.ai_runtime.registry import (
    ModelCapabilityRegistry,
    ProviderCapabilityRegistry,
)
from backend.domains.planning.assumptions import (
    ContributionTiming,
    OutputMode,
    ProjectionAssumptions,
    RateBasis,
    ReturnType,
)
from backend.application.services.planning_initial_wealth_fact_builder import (
    build_user_initial_wealth_fact,
)
from backend.domains.planning.projection import ForwardProjectionEngine
from backend.integrations.ai.in_memory_audit_telemetry import InMemoryAIAuditSink


FIXED_NOW = datetime(2026, 12, 14, 21, 0, 0, tzinfo=timezone.utc)
MODEL_ID = "qwen3.5:4b-synthetic"


def _make_user(user_id=None) -> UserResponseDTO:
    return UserResponseDTO(
        id=user_id or uuid4(),
        name="Titular Sintético",
        email="titular@example.test",
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=FIXED_NOW,
        last_login_at=FIXED_NOW,
    )


def _make_certified_scenario(
    certification: PlanningScenarioCertification, user: UserResponseDTO
) -> CertifiedPlanningScenario:
    fact = build_user_initial_wealth_fact(amount=Decimal("50000.00"), observed_at=FIXED_NOW)
    assumptions = ProjectionAssumptions(
        as_of_date=date(2026, 12, 14),
        scenario_monthly_contribution=Decimal("1000.00"),
        expected_return_rate=Decimal("0.10"),
        return_type=ReturnType.NOMINAL,
        output_mode=OutputMode.NOMINAL,
        inflation_rate=None,
        horizon_months=12,
        target_date=None,
        rate_basis=RateBasis.EFFECTIVE_ANNUAL,
        contribution_timing=ContributionTiming.END_OF_MONTH,
    )
    _, receipt = certification.project_manual_demo(
        engine=ForwardProjectionEngine(),
        principal=user,
        scenario_id="syn-scenario-1",
        initial_wealth=fact,
        assumptions=assumptions,
    )
    return receipt


class _SyntheticLocalProvider(AIProvider):
    def __init__(
        self,
        *,
        locality: ProviderLocality = ProviderLocality.LOCAL,
        provider_id: str = "ollama.synthetic",
        behavior=None,
    ) -> None:
        self._identity = ProviderIdentity(provider_id, "Synthetic Local", locality)
        self._behavior = behavior

    @property
    def identity(self) -> ProviderIdentity:
        return self._identity

    async def probe_health(self, model_id: str | None = None) -> AIProviderHealth:
        return AIProviderHealth(self._identity.provider_id, ProviderHealthStatus.HEALTHY, 1)

    async def cancel(self, request_id: str) -> CancellationResult:
        return CancellationResult(request_id, False, "NOT_SUPPORTED")

    async def discover_models(self) -> tuple[ModelCapabilities, ...]:
        return ()

    async def aclose(self) -> None:
        return None

    async def generate(self, request: AIRequest, *, model_id: str) -> AIProviderResult:
        payload, refs = await self._behavior(request)
        return AIProviderResult(
            provider_id=self._identity.provider_id,
            model_id=model_id,
            model_version="synthetic-1",
            model_digest="sha256:" + "0" * 64,
            structured_output=payload,
            source_reference_ids=tuple(r.reference_id for r in refs),
            tool_calls=(),
            token_usage=TokenUsage(120, 80, 200),
            latency=LatencyUsage(15),
            cost=CostUsage(Decimal("0"), "BRL", False),
            finish_reason=FinishReason.COMPLETED,
            retry=RetryMetadata(1),
            fallback=FallbackMetadata(False),
            warnings=(),
            completed_at=FIXED_NOW,
        )


def _build_explainer(
    provider: AIProvider,
    certification: PlanningScenarioCertification | None = None,
) -> tuple[LocalPlanningProjectionExplainer, PlanningScenarioCertification]:
    cert = certification or PlanningScenarioCertification(clock=lambda: FIXED_NOW)
    evidence = CapabilityEvidence(EvidenceOrigin.SYNTHETIC_TEST, FIXED_NOW, "synthetic-test")
    providers = ProviderCapabilityRegistry(
        (
            ProviderCapabilities(
                identity=provider.identity,
                capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
                permitted_privacy=frozenset({PrivacyClassification.FINANCIAL}),
                lifecycle=LifecycleStatus.AVAILABLE,
                evidence=evidence,
            ),
        )
    )
    models = ModelCapabilityRegistry(
        (
            ModelCapabilities(
                provider_id=provider.identity.provider_id,
                model_id=MODEL_ID,
                model_version="synthetic-1",
                model_digest="sha256:" + "0" * 64,
                locality=provider.identity.locality,
                capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
                context_window_tokens=8192,
                max_output_tokens=2048,
                lifecycle=LifecycleStatus.AVAILABLE,
                evidence=evidence,
            ),
        )
    )
    service = ProviderNeutralAIService(providers, models, clock=lambda: FIXED_NOW)
    explainer = LocalPlanningProjectionExplainer(
        certification=cert,
        service=service,
        audit_sink=InMemoryAIAuditSink(),
        policy=build_local_projection_policy(allowed_model_ids=frozenset({MODEL_ID})),
        clock=lambda: FIXED_NOW,
    )
    return explainer, cert


def _unfreeze(value: Any) -> Any:
    if isinstance(value, dict) or hasattr(value, "items"):
        return {k: _unfreeze(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_unfreeze(v) for v in value]
    return value


@pytest.mark.asyncio
async def test_valid_structured_explanation_preserves_sources_premises_and_limitations():
    user = _make_user()
    cert = PlanningScenarioCertification(clock=lambda: FIXED_NOW)
    scenario = _make_certified_scenario(cert, user)
    ctx = cert.resolve(scenario, principal=user)
    expected = _unfreeze(approved_representation(ctx))

    async def ok_behavior(req: AIRequest):
        return expected, req.source_references

    provider = _SyntheticLocalProvider(behavior=ok_behavior)
    explainer, _ = _build_explainer(provider, cert)
    result = await explainer.explain(scenario, principal=user, provider=provider, model_id=MODEL_ID)

    assert result.status == "APPROVED"
    assert result.sources == ctx.sources
    assert len(result.content["important_assumptions"]) >= 4
    assert len(result.content["limitations"]) >= 2
    assert "patrimônio projetado" in result.presentation["summary"].lower()


@pytest.mark.asyncio
async def test_timeout_is_rejected_with_timeout_error():
    user = _make_user()
    cert = PlanningScenarioCertification(clock=lambda: FIXED_NOW)
    scenario = _make_certified_scenario(cert, user)

    async def slow_behavior(req: AIRequest):
        await asyncio.sleep(2.0)
        return {}, req.source_references

    provider = _SyntheticLocalProvider(behavior=slow_behavior)
    explainer, _ = _build_explainer(provider, cert)
    with pytest.raises(AIContractError) as exc:
        await explainer.explain(
            scenario, principal=user, provider=provider, model_id=MODEL_ID, deadline_seconds=1
        )
    assert exc.value.code is AIErrorCode.TIMEOUT


@pytest.mark.asyncio
async def test_invalid_schema_fabricated_number_and_forbidden_tool_request_are_rejected():
    user = _make_user()
    cert = PlanningScenarioCertification(clock=lambda: FIXED_NOW)
    scenario = _make_certified_scenario(cert, user)
    ctx = cert.resolve(scenario, principal=user)
    base_expected = _unfreeze(approved_representation(ctx))

    # 1. Invalid structure (missing required fields)
    bad_schema_provider = _SyntheticLocalProvider(behavior=lambda req: asyncio.sleep(0, result=({"summary": "only"}, req.source_references)))
    explainer_1, _ = _build_explainer(bad_schema_provider, cert)
    with pytest.raises(AIContractError) as err_schema:
        await explainer_1.explain(
            scenario, principal=user, provider=bad_schema_provider, model_id=MODEL_ID
        )
    assert err_schema.value.code is AIErrorCode.OUTPUT_SCHEMA_INVALID

    # 2. Attempt to invent / alter numeric value not produced by Engine
    tampered = _unfreeze(base_expected)
    tampered["scenario"]["values"]["final_wealth"] = "999999.99"
    tampered_provider = _SyntheticLocalProvider(behavior=lambda req: asyncio.sleep(0, result=(tampered, req.source_references)))
    explainer_2, _ = _build_explainer(tampered_provider, cert)
    with pytest.raises(AIContractError) as err_num:
        await explainer_2.explain(
            scenario, principal=user, provider=tampered_provider, model_id=MODEL_ID
        )
    assert err_num.value.code is AIErrorCode.OUTPUT_SOURCE_INVALID

    # 3. Attempt to request a forbidden tool or write operation in output
    tool_injection = {**base_expected, "tool_calls": [{"name": "update_transaction", "args": {}}]}
    tool_provider = _SyntheticLocalProvider(behavior=lambda req: asyncio.sleep(0, result=(tool_injection, req.source_references)))
    explainer_3, _ = _build_explainer(tool_provider, cert)
    with pytest.raises(AIContractError) as err_tool:
        await explainer_3.explain(
            scenario, principal=user, provider=tool_provider, model_id=MODEL_ID
        )
    assert err_tool.value.code in {AIErrorCode.OUTPUT_SCHEMA_INVALID, AIErrorCode.TOOL_DENIED}

    # 4. Missing source reference binding
    no_source_provider = _SyntheticLocalProvider(behavior=lambda req: asyncio.sleep(0, result=(base_expected, ())))
    explainer_4, _ = _build_explainer(no_source_provider, cert)
    with pytest.raises(AIContractError) as err_src:
        await explainer_4.explain(
            scenario, principal=user, provider=no_source_provider, model_id=MODEL_ID
        )
    assert err_src.value.code is AIErrorCode.OUTPUT_SOURCE_INVALID


@pytest.mark.asyncio
async def test_remote_provider_and_cross_user_principal_are_denied():
    user = _make_user()
    other_user = _make_user()
    cert = PlanningScenarioCertification(clock=lambda: FIXED_NOW)
    scenario = _make_certified_scenario(cert, user)

    remote_provider = _SyntheticLocalProvider(
        locality=ProviderLocality.REMOTE,
        provider_id="remote.blocked",
        behavior=lambda req: asyncio.sleep(0, result=({}, req.source_references)),
    )
    explainer_r, _ = _build_explainer(remote_provider, cert)
    with pytest.raises(AIContractError) as err_remote:
        await explainer_r.explain(
            scenario, principal=user, provider=remote_provider, model_id=MODEL_ID
        )
    assert err_remote.value.code is AIErrorCode.PRIVACY_POLICY_DENIED

    local_provider = _SyntheticLocalProvider(behavior=lambda req: asyncio.sleep(0, result=({}, req.source_references)))
    explainer_o, _ = _build_explainer(local_provider, cert)
    with pytest.raises(AIContractError) as err_owner:
        await explainer_o.explain(
            scenario, principal=other_user, provider=local_provider, model_id=MODEL_ID
        )
    assert err_owner.value.code is AIErrorCode.AUTHORIZATION_DENIED
