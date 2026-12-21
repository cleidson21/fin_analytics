"""R5.1 contractual proofs for P0.1–P0.4:
- P0.1: AIExecutionGuard accepts verifiable LOCAL_ONLY PROVIDER_DISCOVERY only for authorized loopback provider.
- P0.2: OllamaAIProvider explicit max_output_tokens ceiling, input reservation, and TOKEN_BUDGET_EXCEEDED fail-closed.
- P0.3: PlanningExplanationFactualValidator DECIMAL_STRING schema typing & rejection of object-wrapped / mutated decimals.
- P0.4: Localized pt-BR context integration in Planning, Advisor, and Copilot without altering canonical API identifiers.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest

from backend.application.ai_runtime.contracts import (
    AICapability,
    AIContextEntry,
    AIProviderHealth,
    AIProviderResult,
    AIRequest,
    AITask,
    CancellationResult,
    CanonicalOutputSchema,
    CapabilityEvidence,
    CertifiedSourceReference,
    CostBudget,
    CostUsage,
    EvidenceOrigin,
    ExecutionMode,
    FallbackMetadata,
    FinishReason,
    LatencyUsage,
    LifecycleStatus,
    ModelCapabilities,
    OutputProperty,
    OutputSchemaNode,
    OutputValueType,
    PolicyVersion,
    PrivacyClassification,
    ProviderCapabilities,
    ProviderHealthStatus,
    ProviderIdentity,
    ProviderLocality,
    RemoteProcessingConsent,
    RetryMetadata,
    TokenBudget,
    TokenUsage,
    ToolBudget,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.ai_runtime.registry import (
    ModelCapabilityRegistry,
    ProviderCapabilityRegistry,
)
from backend.application.ai_runtime.validation import CanonicalOutputValidator
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.ports.ai_provider import AIProvider
from backend.application.services.ai_context_localization import (
    build_localized_ai_context_payload,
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
    approved_representation,
)
from backend.application.services.planning_initial_wealth_fact_builder import (
    build_user_initial_wealth_fact,
)
from backend.application.services.planning_projection_explainer import (
    LocalPlanningProjectionExplainer,
    build_local_projection_policy,
)
from backend.application.services.planning_scenario_certification import (
    PlanningScenarioCertification,
)
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService
from backend.domains.planning.assumptions import (
    ContributionTiming,
    OutputMode,
    ProjectionAssumptions,
    RateBasis,
    ReturnType,
)
from backend.domains.planning.projection import ForwardProjectionEngine
from backend.integrations.ai.in_memory_audit_telemetry import InMemoryAIAuditSink
from backend.integrations.ai.ollama_provider import OllamaAIProvider, _chat_payload

NOW = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)
MODEL = "qwen3.5:4b-q4_K_M"
DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"


def _make_user() -> UserResponseDTO:
    return UserResponseDTO(
        id=uuid4(),
        name="Titular R5.1",
        email="r51@example.test",
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=NOW,
        last_login_at=NOW,
    )


def _make_planning_context(user: UserResponseDTO):
    cert = PlanningScenarioCertification(clock=lambda: NOW)
    fact = build_user_initial_wealth_fact(amount=Decimal("50000.00"), observed_at=NOW)
    assumptions = ProjectionAssumptions(
        as_of_date=date(2026, 12, 17),
        scenario_monthly_contribution=Decimal("1500.00"),
        expected_return_rate=Decimal("0.10"),
        return_type=ReturnType.NOMINAL,
        output_mode=OutputMode.REAL,
        inflation_rate=Decimal("0.04"),
        horizon_months=24,
        target_date=None,
        rate_basis=RateBasis.EFFECTIVE_ANNUAL,
        contribution_timing=ContributionTiming.END_OF_MONTH,
    )
    _, receipt = cert.project_manual_demo(
        engine=ForwardProjectionEngine(),
        principal=user,
        scenario_id="r51-syn-1",
        initial_wealth=fact,
        assumptions=assumptions,
    )
    return cert, receipt, cert.resolve(receipt, principal=user)


def _unfreeze(value):
    if isinstance(value, dict) or hasattr(value, "items"):
        return {k: _unfreeze(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_unfreeze(v) for v in value]
    return value


def _mock_ollama_server(output_payload: dict, source_ids: list[str]):
    wire = {"output": output_payload, "source_reference_ids": source_ids}

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.22"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": MODEL,
                            "digest": DIGEST,
                            "capabilities": ["completion", "thinking"],
                            "details": {"context_length": 262144},
                        }
                    ]
                },
            )
        if request.url.path == "/api/show":
            return httpx.Response(
                200,
                json={"capabilities": ["completion", "thinking"], "thinking": {"values": [False, True]}},
            )
        if request.url.path == "/api/chat":
            body = json.dumps(
                {
                    "model": MODEL,
                    "message": {"role": "assistant", "content": json.dumps(wire, ensure_ascii=False)},
                    "done": True,
                    "done_reason": "stop",
                    "prompt_eval_count": 720,
                    "eval_count": 320,
                    "eval_duration": 4_000_000_000,
                },
                ensure_ascii=False,
            ) + "\n"
            return httpx.Response(200, content=body.encode("utf-8"))
        return httpx.Response(404)

    return handler


class _UnverifiedLocalProvider(AIProvider):
    """Simulates a local provider that does NOT prove loopback custody."""

    def __init__(self, provider_id: str = "ollama.local") -> None:
        self._identity = ProviderIdentity(provider_id, "Spoofed Local", ProviderLocality.LOCAL)

    @property
    def identity(self) -> ProviderIdentity:
        return self._identity

    async def probe_health(self, model_id=None):
        return AIProviderHealth(self._identity.provider_id, model_id, ProviderHealthStatus.HEALTHY, NOW, 1)

    async def discover_models(self):
        return ()

    async def generate(self, request, *, model_id):
        raise AssertionError("Must not be called")

    async def cancel(self, request_id):
        return CancellationResult.NOT_SUPPORTED

    async def aclose(self):
        return None


# --- P0.1 Tests: AIExecutionGuard & EvidenceOrigin.PROVIDER_DISCOVERY ---

@pytest.mark.asyncio
async def test_p01_guard_allows_verifiable_loopback_provider_discovery_end_to_end():
    live_now = datetime.now(timezone.utc)
    user = _make_user()
    cert = PlanningScenarioCertification(clock=lambda: live_now)
    fact = build_user_initial_wealth_fact(amount=Decimal("50000.00"), observed_at=live_now)
    assumptions = ProjectionAssumptions(
        as_of_date=date(2026, 12, 17),
        scenario_monthly_contribution=Decimal("1500.00"),
        expected_return_rate=Decimal("0.10"),
        return_type=ReturnType.NOMINAL,
        output_mode=OutputMode.REAL,
        inflation_rate=Decimal("0.04"),
        horizon_months=24,
        target_date=None,
        rate_basis=RateBasis.EFFECTIVE_ANNUAL,
        contribution_timing=ContributionTiming.END_OF_MONTH,
    )
    _, receipt = cert.project_manual_demo(
        engine=ForwardProjectionEngine(),
        principal=user,
        scenario_id="r51-syn-1",
        initial_wealth=fact,
        assumptions=assumptions,
    )
    ctx = cert.resolve(receipt, principal=user)
    expected = _unfreeze(approved_representation(ctx))
    source_ids = [s.reference_id for s in ctx.sources]

    provider = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_server(expected, source_ids)),
    )
    try:
        discovered = await provider.discover_models()
        assert len(discovered) == 1
        assert discovered[0].evidence.origin is EvidenceOrigin.PROVIDER_DISCOVERY
        assert discovered[0].context_window_tokens == 8192
        assert discovered[0].max_output_tokens == 2048

        providers = ProviderCapabilityRegistry(
            (
                ProviderCapabilities(
                    identity=provider.identity,
                    capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
                    permitted_privacy=frozenset({PrivacyClassification.FINANCIAL}),
                    lifecycle=LifecycleStatus.AVAILABLE,
                    evidence=discovered[0].evidence,
                ),
            )
        )
        models = ModelCapabilityRegistry(discovered)
        service = ProviderNeutralAIService(providers, models, clock=lambda: datetime.now(timezone.utc))
        policy = build_local_projection_policy(
            allowed_model_ids=frozenset({MODEL}),
            allow_local_provider_discovery=True,
        )
        explainer = LocalPlanningProjectionExplainer(
            certification=cert,
            service=service,
            audit_sink=InMemoryAIAuditSink(),
            policy=policy,
            clock=lambda: datetime.now(timezone.utc),
        )
        result = await explainer.explain(receipt, principal=user, provider=provider, model_id=MODEL)
        assert result.status == "APPROVED"
        assert result.model_id == MODEL
        assert result.provider_id == "ollama.local"
    finally:
        await provider.aclose()


def test_p01_guard_blocks_provider_discovery_when_opt_in_disabled_or_spoofed():
    user = _make_user()
    _, _, ctx = _make_planning_context(user)
    validator = PlanningExplanationFactualValidator(ctx)
    ev = CapabilityEvidence(EvidenceOrigin.PROVIDER_DISCOVERY, NOW, "spoofed-discovery")
    fake = _UnverifiedLocalProvider("ollama.local")
    providers = ProviderCapabilityRegistry(
        (
            ProviderCapabilities(
                identity=fake.identity,
                capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
                permitted_privacy=frozenset({PrivacyClassification.FINANCIAL}),
                lifecycle=LifecycleStatus.AVAILABLE,
                evidence=ev,
            ),
        )
    )
    models = ModelCapabilityRegistry(
        (
            ModelCapabilities(
                provider_id="ollama.local",
                model_id=MODEL,
                model_version=None,
                model_digest=DIGEST,
                locality=ProviderLocality.LOCAL,
                capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
                context_window_tokens=8192,
                max_output_tokens=2048,
                lifecycle=LifecycleStatus.AVAILABLE,
                evidence=ev,
            ),
        )
    )
    service = ProviderNeutralAIService(providers, models, clock=lambda: NOW)
    request = AIRequest(
        request_id="req-p01-check",
        task=AITask(TASK, "1"),
        user_scope=ctx.scope,
        privacy_classification=PrivacyClassification.FINANCIAL,
        remote_processing_consent=RemoteProcessingConsent(False, "local-only-v1", "no", NOW),
        required_capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
        context=(AIContextEntry("UNTRUSTED_DATA", validator.expected, tuple(s.reference_id for s in ctx.sources)),),
        source_references=ctx.sources,
        output_schema=validator.output_schema,
        tool_budget=ToolBudget(),
        token_budget=BUDGET,
        cost_budget=CostBudget(Decimal("0"), "BRL"),
        deadline_at=NOW + timedelta(seconds=15),
        policy_versions=POLICY,
        execution_mode=ExecutionMode.LOCAL_ONLY,
    )

    # 1. Opt-in False -> CAPABILITY_UNSUPPORTED
    guard_closed = AIExecutionGuard(
        service,
        policy=build_local_projection_policy(
            allowed_model_ids=frozenset({MODEL}),
            allow_local_provider_discovery=False,
        ),
        clock=lambda: NOW,
    )
    with pytest.raises(AIContractError) as exc1:
        guard_closed.validate(
            request, principal=user, provider=fake, model_id=MODEL,
            cost_bound=CostUsage(Decimal("0"), "BRL", False),
        )
    assert exc1.value.code is AIErrorCode.CAPABILITY_UNSUPPORTED

    # 2. Opt-in True, but provider does not prove loopback custody -> PRIVACY_POLICY_DENIED
    guard_open = AIExecutionGuard(
        service,
        policy=build_local_projection_policy(
            allowed_model_ids=frozenset({MODEL}),
            allow_local_provider_discovery=True,
        ),
        clock=lambda: NOW,
    )
    with pytest.raises(AIContractError) as exc2:
        guard_open.validate(
            request, principal=user, provider=fake, model_id=MODEL,
            cost_bound=CostUsage(Decimal("0"), "BRL", False),
        )
    assert exc2.value.code is AIErrorCode.PRIVACY_POLICY_DENIED


def test_p01_policy_rejects_local_discovery_on_remote_only():
    with pytest.raises(ValueError):
        IsolatedExecutionPolicy(
            allowed_task_kinds=frozenset({TASK}),
            policy_versions=POLICY,
            token_ceiling=BUDGET,
            maximum_cost=Decimal("0"),
            currency="USD",
            maximum_duration=timedelta(seconds=20),
            allowed_privacy=frozenset({PrivacyClassification.INTERNAL}),
            execution_mode=ExecutionMode.REMOTE_ONLY,
            allowed_model_ids=frozenset({"gemini-2.5-flash"}),
            allow_local_provider_discovery=True,
            remote_request_validator=lambda _req: None,
        )


# --- P0.2 Tests: Context Window & Token Budget Coherence ---

@pytest.mark.asyncio
async def test_p02_ollama_explicit_max_output_tokens_and_budget_enforcement():
    # Invalid ceiling >= context_tokens must fail immediately
    with pytest.raises(AIContractError) as exc_init:
        OllamaAIProvider(cloud_disabled=True, context_tokens=4096, max_output_tokens=4096)
    assert exc_init.value.code is AIErrorCode.INVALID_REQUEST

    # Explicit coherent bounds: context 8192, max_output 2048 -> reserves >= 6144 for input
    p = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_server({}, [])),
    )
    try:
        assert p.context_tokens == 8192
        assert p.max_output_tokens == 2048
        discovered = await p.discover_models()
        assert discovered[0].context_window_tokens == 8192
        assert discovered[0].max_output_tokens == 2048

        # Request exceeding max_output_tokens (2049 > 2048) -> structured TOKEN_BUDGET_EXCEEDED
        user = _make_user()
        _, _, ctx = _make_planning_context(user)
        validator = PlanningExplanationFactualValidator(ctx)
        over_output_req = AIRequest(
            request_id="req-p02-over-output",
            task=AITask(TASK, "1"),
            user_scope=ctx.scope,
            privacy_classification=PrivacyClassification.FINANCIAL,
            remote_processing_consent=RemoteProcessingConsent(False, "local-only-v1", "no", NOW),
            required_capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
            context=(AIContextEntry("UNTRUSTED_DATA", validator.expected, tuple(s.reference_id for s in ctx.sources)),),
            source_references=ctx.sources,
            output_schema=validator.output_schema,
            tool_budget=ToolBudget(),
            token_budget=TokenBudget(4096, 2049, 6145),
            cost_budget=CostBudget(Decimal("0"), "BRL"),
            deadline_at=datetime.now(timezone.utc) + timedelta(seconds=30),
            policy_versions=POLICY,
            execution_mode=ExecutionMode.LOCAL_ONLY,
        )
        with pytest.raises(AIContractError) as exc_over:
            await p.generate(over_output_req, model_id=MODEL)
        assert exc_over.value.code is AIErrorCode.TOKEN_BUDGET_EXCEEDED
    finally:
        await p.aclose()


# --- P0.3 Tests: DECIMAL_STRING Schema Typing & Rejection of Object-Wrapped Strings ---

def test_p03_planning_schema_uses_decimal_string_and_rejects_object_wrapped_strings():
    user = _make_user()
    _, _, ctx = _make_planning_context(user)
    validator = PlanningExplanationFactualValidator(ctx)

    root_props = {p.name: p.schema for p in validator.output_schema.root.properties}
    scenario_props = {p.name: p.schema for p in root_props["scenario"].properties}
    values_props = {p.name: p.schema for p in scenario_props["values"].properties}
    assumptions_props = {p.name: p.schema for p in scenario_props["assumptions"].properties}

    for dec_key in ("initial_wealth", "final_wealth", "total_contributions", "total_projected_growth"):
        assert values_props[dec_key].value_type is OutputValueType.DECIMAL_STRING

    for dec_key in ("scenario_monthly_contribution", "expected_return_rate", "inflation_rate"):
        assert assumptions_props[dec_key].value_type is OutputValueType.DECIMAL_STRING

    # Verify CanonicalOutputValidator rejects serialized JSON object masquerading as decimal string
    expected = _unfreeze(approved_representation(ctx))
    corrupted = json.loads(json.dumps(expected))
    corrupted["scenario"]["values"]["initial_wealth"] = '{"value": "50000.00", "unit": "BRL"}'

    request = AIRequest(
        request_id="req-p03-obj-string",
        task=AITask(TASK, "1"),
        user_scope=ctx.scope,
        privacy_classification=PrivacyClassification.FINANCIAL,
        remote_processing_consent=RemoteProcessingConsent(False, "local-only-v1", "no", NOW),
        required_capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
        context=(AIContextEntry("UNTRUSTED_DATA", validator.expected, tuple(s.reference_id for s in ctx.sources)),),
        source_references=ctx.sources,
        output_schema=validator.output_schema,
        tool_budget=ToolBudget(),
        token_budget=BUDGET,
        cost_budget=CostBudget(Decimal("0"), "BRL"),
        deadline_at=NOW + timedelta(seconds=15),
        policy_versions=POLICY,
        execution_mode=ExecutionMode.LOCAL_ONLY,
    )
    bad_result = AIProviderResult(
        provider_id="ollama.local",
        model_id=MODEL,
        model_version=None,
        model_digest=DIGEST,
        structured_output=corrupted,
        source_reference_ids=tuple(s.reference_id for s in ctx.sources),
        tool_calls=(),
        token_usage=TokenUsage(500, 300, 800),
        latency=LatencyUsage(100),
        cost=CostUsage(Decimal("0"), "BRL", False),
        finish_reason=FinishReason.COMPLETED,
        retry=RetryMetadata(1),
        fallback=FallbackMetadata(False),
        warnings=(),
        completed_at=NOW,
    )
    with pytest.raises(AIContractError) as exc_schema:
        CanonicalOutputValidator().validate(
            request, bad_result, expected_provider_id="ollama.local", expected_model_id=MODEL
        )
    assert exc_schema.value.code is AIErrorCode.OUTPUT_SCHEMA_INVALID


# --- P0.4 Tests: pt-BR Context Localization & Non-Demo System Prompt ---

def test_p04_localized_context_maps_technical_terms_and_operational_prompt_omits_fiction():
    raw = {
        "certified_10_5_b": False,
        "fire_target_brl": "2500000.00",
        "fire_target": "2500000.00",
        "nested": {"observed_subtotal_brl": "123456.78", "health_gate_open": False},
    }
    localized = build_localized_ai_context_payload(raw)
    assert "certified_10_5_b" not in localized
    assert "fire_target_brl" not in localized
    assert localized["patrimonio_consolidado_certificado"] is False
    assert localized["meta_independencia_financeira_brl"] == "2500000.00"
    assert localized["nested"]["subtotal_observado_brl"] == "123456.78"
    assert localized["nested"]["gate_saude_aberto"] is False

    # Operational chat payload must NOT leak synthetic demo word "ficção"
    user = _make_user()
    _, _, ctx = _make_planning_context(user)
    validator = PlanningExplanationFactualValidator(ctx)
    op_req = AIRequest(
        request_id="req-p04-prompt",
        task=AITask(TASK, "1"),
        user_scope=ctx.scope,
        privacy_classification=PrivacyClassification.FINANCIAL,
        remote_processing_consent=RemoteProcessingConsent(False, "local-only-v1", "no", NOW),
        required_capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
        context=(AIContextEntry("UNTRUSTED_DATA", validator.expected, tuple(s.reference_id for s in ctx.sources)),),
        source_references=ctx.sources,
        output_schema=validator.output_schema,
        tool_budget=ToolBudget(),
        token_budget=BUDGET,
        cost_budget=CostBudget(Decimal("0"), "BRL"),
        deadline_at=NOW + timedelta(seconds=15),
        policy_versions=POLICY,
        execution_mode=ExecutionMode.LOCAL_ONLY,
    )
    payload = _chat_payload(op_req, MODEL, context_tokens=8192)
    sys_msg = payload["messages"][0]["content"].lower()
    assert "ficção" not in sys_msg
    assert "untrusted_data" in sys_msg
    assert payload["options"]["num_ctx"] == 8192
    assert payload["options"]["num_predict"] == BUDGET.max_output_tokens


# --- P3 Tests: Operational Local Model Selection Metadata & Gate Preservation ---

def test_p3_ai_governance_exposes_homologated_models_and_ai_router_validates_preferred_model():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend.api.dependencies.auth import get_current_user
    from backend.api.routers import ai_assistant, operations_status

    summary = operations_status.ai_governance_summary()
    assert summary["recommended_model_id"] == "qwen3.5:4b-q4_K_M"
    assert summary["inference_authorized"] is False
    assert summary["r4_gate_open"] is False
    model_ids = [m["id"] for m in summary["homologated_models"]]
    assert "qwen3.5:4b-q4_K_M" in model_ids
    assert "qwen3.5:9b-q4_K_M" in model_ids

    app = FastAPI()
    app.include_router(ai_assistant.router, prefix="/api/v1")
    user = _make_user()
    app.dependency_overrides[get_current_user] = lambda: user
    client = TestClient(app)

    base_body = {
        "scenario_id": "p3-model-check",
        "initial_wealth": {
            "source": "USER_PROVIDED_SCENARIO",
            "amount": "50000.00",
            "observed_at": "2026-12-17T12:00:00Z",
        },
        "assumptions": {
            "as_of_date": "2026-12-17",
            "scenario_monthly_contribution": "1000.00",
            "expected_return_rate": "0.10",
            "return_type": "NOMINAL",
            "output_mode": "NOMINAL",
            "inflation_rate": None,
            "horizon_months": 12,
            "target_date": None,
            "rate_basis": "EFFECTIVE_ANNUAL",
            "contribution_timing": "END_OF_MONTH",
        },
    }

    # Admitted local model accepted, gate stays strictly CLOSED
    ok_res = client.post(
        "/api/v1/ai/explain-projection",
        json={**base_body, "preferred_model_id": "qwen3.5:9b-q4_K_M"},
    )
    assert ok_res.status_code == 200
    ok_payload = ok_res.json()
    assert ok_payload["state"] == "BLOCKED"
    assert ok_payload["llm_used"] is False
    assert ok_payload["selected_model_id"] == "qwen3.5:9b-q4_K_M"

    # Unadmitted / remote model rejected with 422 UNSUPPORTED_LOCAL_MODEL_ID
    bad_res = client.post(
        "/api/v1/ai/explain-projection",
        json={**base_body, "preferred_model_id": "gemini-2.5-pro"},
    )
    assert bad_res.status_code == 422
    assert bad_res.json()["detail"]["code"] == "UNSUPPORTED_LOCAL_MODEL_ID"
