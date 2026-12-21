"""R5.2 proofs for P0 (durable R4-F/P5 SQLite audit + recovery + owner isolation) and P2 (controlled LOCAL_ONLY runtime)."""
from __future__ import annotations

import asyncio
import json
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from backend.application.ai_runtime.audit import (
    AIAuditEventFactory,
    AuditOutcome,
    AuditStage,
)
from backend.application.ai_runtime.contracts import (
    AICapability,
    CapabilityEvidence,
    CostUsage,
    EvidenceOrigin,
    FactualValidationStatus,
    LifecycleStatus,
    ModelCapabilities,
    PrivacyClassification,
    ProviderCapabilities,
    ProviderLocality,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.ai_runtime.registry import (
    ModelCapabilityRegistry,
    ProviderCapabilityRegistry,
)
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.application.services.ai_execution_guard import AIExecutionGuard
from backend.application.services.explain_certified_planning_scenario import (
    approved_representation,
)
from backend.application.services.local_ai_operational_runtime import (
    ControlledLocalAIRuntime,
    LocalAIOperationalProfile,
    RECOMMENDED_DEFAULT_MODEL_ID,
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
from backend.integrations.ai.isolated_runtime import IsolatedAIRuntime
from backend.integrations.ai.ollama_provider import OllamaAIProvider
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink

MODEL = RECOMMENDED_DEFAULT_MODEL_ID
DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"
CHAIN_KEYS = {"r52-chain-v1": b"r52-synthetic-chain-key-32-bytes!"}


def _make_user(email: str = "owner-a@example.test") -> UserResponseDTO:
    now = datetime.now(timezone.utc)
    return UserResponseDTO(
        id=uuid4(),
        name="Titular R5.2",
        email=email,
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=now,
        last_login_at=now,
    )


def _unfreeze(value):
    if isinstance(value, dict) or hasattr(value, "items"):
        return {k: _unfreeze(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_unfreeze(v) for v in value]
    return value


def _make_scenario(user: UserResponseDTO):
    now = datetime.now(timezone.utc)
    cert = PlanningScenarioCertification(clock=lambda: now)
    fact = build_user_initial_wealth_fact(amount=Decimal("50000.00"), observed_at=now)
    assumptions = ProjectionAssumptions(
        as_of_date=date(2026, 12, 18),
        scenario_monthly_contribution=Decimal("1500.00"),
        expected_return_rate=Decimal("0.10"),
        return_type=ReturnType.NOMINAL,
        output_mode=OutputMode.NOMINAL,
        inflation_rate=None,
        horizon_months=24,
        target_date=None,
        rate_basis=RateBasis.EFFECTIVE_ANNUAL,
        contribution_timing=ContributionTiming.END_OF_MONTH,
    )
    _, receipt = cert.project_manual_demo(
        engine=ForwardProjectionEngine(),
        principal=user,
        scenario_id="r52-durable-1",
        initial_wealth=fact,
        assumptions=assumptions,
    )
    ctx = cert.resolve(receipt, principal=user)
    return cert, receipt, ctx


def _mock_ollama_handler(
    output_payload: dict | None,
    source_ids: list[str],
    *,
    fail_chat: bool = False,
    delay_seconds: float = 0.0,
    unloaded_models: list[str] | None = None,
):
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
                            "details": {
                                "context_length": 262144,
                                "parameter_size": "4.7B",
                                "quantization_level": "Q4_K_M",
                            },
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
            req_body = json.loads(request.content.decode("utf-8"))
            if req_body.get("messages") == [] and req_body.get("keep_alive") == 0:
                if unloaded_models is not None:
                    unloaded_models.append(req_body["model"])
                return httpx.Response(200, json={"done": True, "done_reason": "unload"})
            if delay_seconds > 0:
                await asyncio.sleep(delay_seconds)
            if fail_chat:
                return httpx.Response(503, json={"error": "temporary overload"})
            wire = {"output": output_payload, "source_reference_ids": source_ids}
            ndjson = (
                json.dumps(
                    {
                        "model": MODEL,
                        "message": {"role": "assistant", "content": json.dumps(wire, ensure_ascii=False)},
                        "done": True,
                        "done_reason": "stop",
                        "prompt_eval_count": 640,
                        "eval_count": 310,
                        "eval_duration": 4_000_000_000,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            return httpx.Response(200, content=ndjson.encode("utf-8"))
        return httpx.Response(404)

    return handler


@pytest.mark.asyncio
async def test_p0_durable_sqlite_audit_records_full_metadata_without_leaking_prompts_or_raw(tmp_path: Path):
    user = _make_user("titular-sigiloso@example.test")
    cert, receipt, ctx = _make_scenario(user)
    expected = _unfreeze(approved_representation(ctx))
    source_ids = [s.reference_id for s in ctx.sources]
    unloaded: list[str] = []

    audit_path = tmp_path / "r52-ai-audit.sqlite"
    sink = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r52-chain-v1", create=True)
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r52-scope-v1")

    provider = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_handler(expected, source_ids, unloaded_models=unloaded)),
    )
    try:
        profile = LocalAIOperationalProfile(
            r4_gate_open=True, ollama_execution_enabled=True, require_durable_audit=True
        )
        runtime = ControlledLocalAIRuntime(
            profile=profile,
            certification=cert,
            provider=provider,
            audit_sink=sink,
            event_factory=factory,
        )
        res = await runtime.explain_planning_with_fallback(
            receipt,
            principal=user,
            requested_model_id=MODEL,
            release_vram_after=True,
        )
        assert res["state"] == "APPROVED"
        assert res["llm_used"] is True
        assert res["fallback_used"] is False
        assert res["audit_verified"] is True
        assert res["validation"]["factual"] == FactualValidationStatus.VALIDATED.value
        assert res["model_version"] == "4.7B/Q4_K_M"
        assert unloaded == [MODEL]

        # Reopen from disk and verify cryptographic chain + allowlisted metadata
        reopened = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r52-chain-v1")
        assert reopened.verify() == ()
        inspection = reopened.inspect()
        assert [r.metadata["stage"] for r in inspection.records] == ["INTENT", "RESULT"]
        result_meta = inspection.records[1].metadata
        assert result_meta["provider_id"] == "ollama.local"
        assert result_meta["model_id"] == MODEL
        assert result_meta["model_version"] == "4.7B/Q4_K_M"
        assert result_meta["model_digest"] == DIGEST
        assert result_meta["execution_mode"] == "LOCAL_ONLY"
        assert result_meta["outcome"] == "SUCCEEDED"
        assert result_meta["validation"]["factual"] == "VALIDATED"
        assert result_meta["token_usage"]["input_tokens"] == 640
        assert result_meta["token_usage"]["output_tokens"] == 310
        assert result_meta["cost"]["amount"] == "0.000000"
        assert set(result_meta["technical_reference_ids"]) == set(source_ids)

        # Ensure zero raw financial amounts, prompt text, or owner email were persisted in SQLite bytes
        raw_bytes = audit_path.read_bytes()
        for forbidden in (
            b"titular-sigiloso@example.test",
            str(user.id).encode(),
            b"50000.00",
            b"100002.70",
            b"UNTRUSTED_DATA",
            b"GLOSSARIO_TERMINOLOGIA_PTBR",
        ):
            assert forbidden not in raw_bytes
    finally:
        await provider.aclose()


@pytest.mark.asyncio
async def test_p0_fail_closed_when_required_durable_audit_is_missing_or_volatile(tmp_path: Path):
    user = _make_user()
    cert, receipt, ctx = _make_scenario(user)
    expected = _unfreeze(approved_representation(ctx))
    source_ids = [s.reference_id for s in ctx.sources]
    calls = 0

    async def spy_handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        if request.url.path == "/api/chat":
            calls += 1
        return await _mock_ollama_handler(expected, source_ids)(request)

    provider = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(spy_handler),
    )
    try:
        profile = LocalAIOperationalProfile(
            r4_gate_open=True, ollama_execution_enabled=True, require_durable_audit=True
        )
        for bad_sink in (None, InMemoryAIAuditSink()):
            runtime = ControlledLocalAIRuntime(
                profile=profile,
                certification=cert,
                provider=provider,
                audit_sink=bad_sink,
                event_factory=None,
            )
            with pytest.raises(RequiredAuditError):
                await runtime.explain_planning_with_fallback(receipt, principal=user)
        assert calls == 0
    finally:
        await provider.aclose()


def test_p0_interrupted_execution_recovery_and_strict_owner_isolation(tmp_path: Path):
    owner_a = _make_user("owner-a@example.test")
    owner_b = _make_user("owner-b@example.test")
    cert, receipt_a, ctx_a = _make_scenario(owner_a)
    now = datetime.now(timezone.utc)

    audit_path = tmp_path / "r52-recovery.sqlite"
    sink = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r52-chain-v1", create=True)
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r52-scope-v1")

    ev = CapabilityEvidence(EvidenceOrigin.PROVIDER_DISCOVERY, now, "loopback")
    provider = OllamaAIProvider(cloud_disabled=True, context_tokens=8192, max_output_tokens=2048)
    providers = ProviderCapabilityRegistry(
        (
            ProviderCapabilities(
                identity=provider.identity,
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
                model_version="4.7B/Q4_K_M",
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
    service = ProviderNeutralAIService(providers, models, clock=lambda: datetime.now(timezone.utc))
    policy = build_local_projection_policy(
        allowed_model_ids=frozenset({MODEL}),
        allow_local_provider_discovery=True,
    )
    guard = AIExecutionGuard(service, policy=policy, clock=lambda: datetime.now(timezone.utc))
    runtime = IsolatedAIRuntime(guard=guard, audit_sink=sink, event_factory=factory, providers=(provider,))

    # Simulate an abrupt process interruption right after INTENT confirmation
    from backend.application.ai_runtime.contracts import (
        AIContextEntry,
        AIRequest,
        AITask,
        CostBudget,
        ExecutionMode,
        RemoteProcessingConsent,
        ToolBudget,
    )
    from backend.application.services.explain_certified_planning_scenario import (
        BUDGET,
        POLICY,
        TASK,
        PlanningExplanationFactualValidator,
    )

    validator = PlanningExplanationFactualValidator(ctx_a)
    req_a = AIRequest(
        request_id="req-interrupted-owner-a",
        task=AITask(TASK, "1"),
        user_scope=ctx_a.scope,
        privacy_classification=PrivacyClassification.FINANCIAL,
        remote_processing_consent=RemoteProcessingConsent(False, "local-only-v1", "no", now),
        required_capabilities=frozenset({AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}),
        context=(AIContextEntry("UNTRUSTED_DATA", validator.expected, tuple(s.reference_id for s in ctx_a.sources)),),
        source_references=ctx_a.sources,
        output_schema=validator.output_schema,
        tool_budget=ToolBudget(),
        token_budget=BUDGET,
        cost_budget=CostBudget(Decimal("0"), "BRL"),
        deadline_at=now + timedelta(seconds=30),
        policy_versions=POLICY,
        execution_mode=ExecutionMode.LOCAL_ONLY,
    )
    intent_event = factory.intent(
        request=req_a,
        event_id="evt-intent-interrupted",
        correlation_id="corr-interrupted",
        started_at=now,
        provider_id="ollama.local",
        model_id=MODEL,
    )
    sink.record_confirmed(intent_event)
    assert sink.verify() == ("req-interrupted-owner-a",)

    # Owner B CANNOT see Owner A's audit records or recover Owner A's interrupted execution!
    insp_b = runtime.inspect_owned_audit(principal=owner_b)
    assert insp_b.records == ()
    assert insp_b.unresolved_request_ids == ()
    with pytest.raises(AIContractError) as exc_b:
        runtime.recover_interrupted_execution("req-interrupted-owner-a", principal=owner_b)
    assert exc_b.value.code is AIErrorCode.AUTHORIZATION_DENIED

    # Owner A sees their unresolved intent and recovers it explicitly without replaying inference
    insp_a_before = runtime.inspect_owned_audit(principal=owner_a)
    assert insp_a_before.unresolved_request_ids == ("req-interrupted-owner-a",)
    receipt = runtime.recover_interrupted_execution(
        "req-interrupted-owner-a",
        principal=owner_a,
        outcome=AuditOutcome.CANCELLED,
    )
    assert receipt.stage is AuditStage.RESULT
    assert sink.verify() == ()
    insp_a_after = runtime.inspect_owned_audit(principal=owner_a)
    assert [r.metadata["stage"] for r in insp_a_after.records] == ["INTENT", "RESULT"]
    assert insp_a_after.records[1].metadata["outcome"] == "CANCELLED"
    assert insp_a_after.records[1].metadata["error"]["code"] == "CANCELLED"


@pytest.mark.asyncio
async def test_p2_server_policy_overrides_frontend_experimental_preference_and_falls_back_deterministically(tmp_path: Path):
    user = _make_user()
    cert, receipt, ctx = _make_scenario(user)
    expected = _unfreeze(approved_representation(ctx))
    source_ids = [s.reference_id for s in ctx.sources]

    # 1. Closed R4 gate -> deterministic fallback with ZERO provider calls, overriding 9B preference to 4B
    audit_path = tmp_path / "r52-p2-fallback.sqlite"
    sink = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r52-chain-v1", create=True)
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r52-scope-v1")

    provider_ok = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_handler(expected, source_ids)),
    )
    try:
        closed_runtime = ControlledLocalAIRuntime(
            profile=LocalAIOperationalProfile(r4_gate_open=False),
            certification=cert,
            provider=provider_ok,
            audit_sink=sink,
            event_factory=factory,
        )
        blocked = await closed_runtime.explain_planning_with_fallback(
            receipt, principal=user, requested_model_id="qwen3.5:9b-q4_K_M"
        )
        assert blocked["state"] == "BLOCKED"
        assert blocked["fallback_used"] is True
        assert blocked["fallback_reason"] == "R4_GATE_CLOSED"
        assert blocked["effective_model_id"] == RECOMMENDED_DEFAULT_MODEL_ID
        assert blocked["preference_overridden_by_server"] is True
    finally:
        await provider_ok.aclose()

    # 2. Fabricated model output rejected by factual validator -> audited FAILED + deterministic fallback
    corrupted = json.loads(json.dumps(expected))
    corrupted["scenario"]["values"]["final_wealth"] = "999999.99"
    provider_bad = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_handler(corrupted, source_ids)),
    )
    try:
        open_runtime = ControlledLocalAIRuntime(
            profile=LocalAIOperationalProfile(r4_gate_open=True, ollama_execution_enabled=True),
            certification=cert,
            provider=provider_bad,
            audit_sink=sink,
            event_factory=factory,
        )
        fallback = await open_runtime.explain_planning_with_fallback(
            receipt, principal=user, requested_model_id="qwen3.5:9b-q4_K_M"
        )
        assert fallback["state"] == "FALLBACK_DETERMINISTIC"
        assert fallback["llm_used"] is False
        assert fallback["fallback_used"] is True
        assert fallback["fallback_reason"] == AIErrorCode.OUTPUT_SOURCE_INVALID.value
        assert fallback["effective_model_id"] == RECOMMENDED_DEFAULT_MODEL_ID
        assert fallback["preference_overridden_by_server"] is True
        assert fallback["explanation"]["scenario"]["values"]["final_wealth"] == expected["scenario"]["values"]["final_wealth"]

        # Verify durable audit recorded the factual rejection cleanly
        assert sink.verify() == ()
        records = sink.inspect().records
        assert records[-1].metadata["outcome"] == "FAILED"
        assert records[-1].metadata["error"]["code"] == "OUTPUT_SOURCE_INVALID"
    finally:
        await provider_bad.aclose()
