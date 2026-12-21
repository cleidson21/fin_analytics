"""Unit tests for Local Projection Explainer HTTP gate, Structured Advisor, R4-B Copilot, and AI Governance status."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.dependencies.auth import get_current_user
from backend.api.routers import ai_assistant, operations_status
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
from backend.application.ai_runtime.registry import (
    ModelCapabilityRegistry,
    ProviderCapabilityRegistry,
)
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.ports.ai_provider import AIProvider
from backend.application.services import (
    deterministic_intelligence_orchestrator as orchestrator,
    intelligence_authorization as authz,
    structured_advisor_copilot as sac,
)
from backend.application.services.explain_certified_planning_scenario import approved_representation
from backend.application.services.planning_projection_explainer import (
    LocalPlanningProjectionExplainer,
    build_local_projection_policy,
)
from backend.application.services.provider_neutral_ai import ProviderNeutralAIService
from backend.integrations.ai.in_memory_audit_telemetry import InMemoryAIAuditSink

FIXED_NOW = datetime(2026, 12, 14, 21, 0, 0, tzinfo=timezone.utc)
MODEL_ID = "qwen3.5:4b-synthetic"


def _user(uid=None) -> UserResponseDTO:
    return UserResponseDTO(
        id=uid or uuid4(),
        name="Titular IA",
        email="ia@example.test",
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=FIXED_NOW,
        last_login_at=FIXED_NOW,
    )


def _memory_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    return Session(engine)


def _unfreeze(value: Any) -> Any:
    if isinstance(value, dict) or hasattr(value, "items"):
        return {k: _unfreeze(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_unfreeze(v) for v in value]
    return value


class _SyntheticLocalProvider(AIProvider):
    def __init__(self, payload: dict[str, Any]) -> None:
        self._identity = ProviderIdentity("ollama.synthetic", "Synthetic Local", ProviderLocality.LOCAL)
        self._payload = payload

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
        return AIProviderResult(
            provider_id=self._identity.provider_id,
            model_id=model_id,
            model_version="synthetic-1",
            model_digest="sha256:" + "0" * 64,
            structured_output=self._payload,
            source_reference_ids=tuple(r.reference_id for r in request.source_references),
            tool_calls=(),
            token_usage=TokenUsage(120, 80, 200),
            latency=LatencyUsage(15),
            cost=CostUsage(Decimal("0"), "BRL", False),
            finish_reason=FinishReason.COMPLETED,
            retry=RetryMetadata(1),
            fallback=FallbackMetadata(False),
            warnings=(),
            completed_at=datetime.now(timezone.utc),
        )


def _build_synthetic_explainer_factory(*, fabricate_number: bool = False):
    def _factory(certification, context):
        now = datetime.now(timezone.utc)
        expected = _unfreeze(approved_representation(context))
        if fabricate_number:
            expected["summary"] = "O patrimônio projetado alcança R$ 999.999,99 em 24 meses."
        provider = _SyntheticLocalProvider(expected)
        evidence = CapabilityEvidence(EvidenceOrigin.SYNTHETIC_TEST, now, "synthetic-test")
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
        service = ProviderNeutralAIService(providers, models, clock=lambda: datetime.now(timezone.utc))
        explainer = LocalPlanningProjectionExplainer(
            certification=certification,
            service=service,
            audit_sink=InMemoryAIAuditSink(),
            policy=build_local_projection_policy(allowed_model_ids=frozenset({MODEL_ID})),
            clock=lambda: datetime.now(timezone.utc),
        )
        return explainer, provider, MODEL_ID

    return _factory


def _sample_projection_body() -> dict:
    return {
        "scenario_id": "fire-syn-1",
        "initial_wealth": {
            "source": "USER_PROVIDED_SCENARIO",
            "amount": "50000.00",
            "observed_at": "2026-12-14T21:00:00Z",
        },
        "assumptions": {
            "as_of_date": "2026-12-14",
            "scenario_monthly_contribution": "1500.00",
            "expected_return_rate": "0.10",
            "return_type": "NOMINAL",
            "output_mode": "NOMINAL",
            "inflation_rate": None,
            "horizon_months": 24,
            "target_date": None,
            "rate_basis": "EFFECTIVE_ANNUAL",
            "contribution_timing": "END_OF_MONTH",
        },
    }


def _make_client(db: Session, user: UserResponseDTO, *, explainer_override=None) -> TestClient:
    app = FastAPI()
    app.include_router(ai_assistant.router, prefix="/api/v1")
    app.include_router(operations_status.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[authz.require_intelligence_session] = lambda: authz.IntelligenceSessionContext(
        db=db, owner_id=user.id
    )
    if explainer_override is not None:
        app.dependency_overrides[ai_assistant.get_local_explainer_override] = lambda: explainer_override
    return TestClient(app)


def test_explain_projection_operational_mode_remains_gated_with_engine_facts():
    db = _memory_session()
    client = _make_client(db, _user())
    res = client.post("/api/v1/ai/explain-projection", json=_sample_projection_body())
    assert res.status_code == 200
    body = res.json()
    assert body["state"] == "BLOCKED"
    assert body["code"] == "AI_LOCAL_EXECUTION_GATED"
    assert body["llm_used"] is False
    assert body["gate"]["inference_allowed"] is False
    assert body["gate"]["r4_gate_open"] is False
    assert body["gate"]["durable_audit_ready"] is False
    assert body["calculated_result"]["initial_wealth"] == "50000.00"
    assert body["calculated_result"]["horizon_months"] == 24
    assert len(body["sources"]) >= 1


def test_explain_projection_synthetic_provider_approves_valid_and_rejects_fabricated_numbers():
    db = _memory_session()
    user = _user()

    # Valid synthetic provider output passes factual validator
    ok_client = _make_client(
        db, user, explainer_override=_build_synthetic_explainer_factory(fabricate_number=False)
    )
    ok_res = ok_client.post("/api/v1/ai/explain-projection", json=_sample_projection_body())
    assert ok_res.status_code == 200
    ok_body = ok_res.json()
    assert ok_body["state"] == "APPROVED"
    assert ok_body["llm_used"] is True
    assert ok_body["validation"]["factual"] == "VALIDATED"
    assert ok_body["provider_id"] == "ollama.synthetic"

    # Fabricated monetary figure is rejected by PlanningExplanationFactualValidator
    bad_client = _make_client(
        db, user, explainer_override=_build_synthetic_explainer_factory(fabricate_number=True)
    )
    bad_res = bad_client.post("/api/v1/ai/explain-projection", json=_sample_projection_body())
    assert bad_res.status_code in {422, 503}


def test_advisor_respects_hybrid_auth_and_handles_absent_facts(monkeypatch):
    db = _memory_session()
    user = _user()
    monkeypatch.setattr(authz.settings, "WEALTH_SCOPE_ENABLED", True)

    # Without scopes -> 403
    monkeypatch.setattr(authz, "_try_resolve_banking", lambda *a, **kw: None)
    monkeypatch.setattr(authz, "_try_resolve_wealth", lambda *a, **kw: (None, None))
    client = _make_client(db, user)
    denied = client.post("/api/v1/ai/advisor/analyze", json={"month": "2026-11", "domain": "ALL"})
    assert denied.status_code == 403

    # Grant both scopes with absent facts -> honest NO_FACTS response (never fabricates 0)
    monkeypatch.setattr(
        authz,
        "_try_resolve_banking",
        lambda d, uid, cap: SimpleNamespace(
            db=d, owner_id=uid, certificate=SimpleNamespace(owner_id=uid, accounts=())
        ),
    )
    monkeypatch.setattr(
        authz,
        "_try_resolve_wealth",
        lambda d, uid, cap: (SimpleNamespace(db=d, owner_id=uid), None),
    )
    monkeypatch.setattr(orchestrator, "monthly_budget", lambda *a, **kw: None)
    monkeypatch.setattr(
        orchestrator,
        "GovernedFinancialQuery",
        lambda resolver: SimpleNamespace(get_monthly_observed_cashflow=lambda *a, **kw: None),
    )
    monkeypatch.setattr(orchestrator, "LedgerMoneyResolver", lambda accounts: None)
    monkeypatch.setattr(orchestrator, "list_recurring_expenses", lambda *a, **kw: None)
    monkeypatch.setattr(orchestrator, "read_monthly_completeness", lambda *a, **kw: {})
    monkeypatch.setattr(orchestrator, "list_monitor_occurrences", lambda *a, **kw: None)
    monkeypatch.setattr(orchestrator, "read_income", lambda *a, **kw: None)
    monkeypatch.setattr(orchestrator, "market_registry", lambda: [])
    monkeypatch.setattr(orchestrator, "pending_myprofit_imports", lambda *a, **kw: [])
    monkeypatch.setattr(orchestrator, "_read_goal_monitoring_summary", lambda *a, **kw: None)
    monkeypatch.setattr(orchestrator, "_read_optional_observed_composition", lambda *a, **kw: None)
    monkeypatch.setattr(
        orchestrator,
        "WealthHomeReadService",
        lambda: SimpleNamespace(read=lambda *a, **kw: (_ for _ in ()).throw(ValueError("skip"))),
    )

    res = client.post("/api/v1/ai/advisor/analyze", json={"month": "2026-11", "domain": "ALL"})
    assert res.status_code == 200
    body = res.json()
    assert body["contract"] == "STRUCTURED_ADVISOR.v1"
    assert body["read_only"] is True
    assert body["llm_used"] is False
    assert body["available_facts"] == []
    assert "Ausência de evidência não equivale a valor zero" in body["summary"]


def test_copilot_enforces_r4b_tools_and_blocks_forbidden_tools(monkeypatch):
    db = _memory_session()
    user = _user()
    monkeypatch.setattr(authz.settings, "WEALTH_SCOPE_ENABLED", True)
    monkeypatch.setattr(
        authz, "_try_resolve_banking", lambda d, uid, cap: SimpleNamespace(db=d, owner_id=uid)
    )
    monkeypatch.setattr(
        authz,
        "_try_resolve_wealth",
        lambda d, uid, cap: (SimpleNamespace(db=d, owner_id=uid), None),
    )

    # Stub R4-B tool execution so SQLite in-memory doesn't require full schema
    def fake_tool(*, db, principal, tool_id, purpose, raw_arguments, now):
        if tool_id not in sac.ADMITTED_R4B_TOOLS:
            raise AssertionError("Should never bypass ADMITTED_R4B_TOOLS check")
        return {
            "tool_id": tool_id,
            "status": "SUCCESS",
            "completeness": "PARTIAL",
            "source_reference_ids": [f"ref:{tool_id}:2026-12-14"],
            "sources": [
                {
                    "reference_id": f"ref:{tool_id}:2026-12-14",
                    "source_type": "r2-smart-context-b7",
                    "owner": str(principal.id),
                    "version": "1.0",
                    "as_of_timestamp": FIXED_NOW.isoformat(),
                }
            ],
            "context": {purpose: {"status": "PARTIAL"}},
            "missing_fields": ["declared_income"],
        }

    monkeypatch.setattr(sac, "_execute_r4b_tool", fake_tool)
    client = _make_client(db, user)

    # Valid guided queries across all 4 subjects
    for subj, expected_tool in [
        ("HOME", "read_home_context"),
        ("PLANNING", "read_planning_context"),
        ("GOAL", "read_goal_context"),
        ("FIRE", "read_fire_context"),
    ]:
        r = client.post(
            "/api/v1/ai/copilot/query",
            json={"subject": subj, "as_of_date": "2026-12-14"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["contract"] == "STRUCTURED_COPILOT.v1"
        assert data["subject"] == subj
        assert data["executed_tools"] == [expected_tool]
        assert data["read_only"] is True
        assert data["llm_used"] is False
        assert data["source_reference_ids"] == [f"ref:{expected_tool}:2026-12-14"]

    # Forbidden non-R4-B tools MUST return 403 TOOL_DENIED
    for forbidden in ("execute_sql", "read_raw_transactions", "write_goal", "delete_import"):
        bad = client.post(
            "/api/v1/ai/copilot/query",
            json={"subject": "PLANNING", "requested_tool": forbidden},
        )
        assert bad.status_code == 403
        assert bad.json()["detail"]["code"] == "TOOL_DENIED"

    # Cross-subject tool mismatch (read_owned_goal on HOME) MUST return 403 TOOL_DENIED
    mismatch = client.post(
        "/api/v1/ai/copilot/query",
        json={"subject": "HOME", "requested_tool": "read_owned_goal"},
    )
    assert mismatch.status_code == 403
    assert mismatch.json()["detail"]["code"] == "TOOL_DENIED"


def test_operations_status_exposes_consolidated_ai_governance_without_breaking_ai_runtime():
    summary = operations_status.ai_governance_summary()
    assert summary["execution_policy"] in {"LIVE_GATED", "LOCAL_ONLY"}
    assert summary["runtime_availability"] == "NOT_PROBED"
    assert summary["priority_model"]["id"] == "qwen3.5:4b"
    assert summary["inference_authorized"] is False
    assert summary["audit_state"] == "DURABLE_AUDIT_NOT_PROVISIONED"
    assert summary["r4_gate_open"] is False
    assert summary["controlled_activation_ready"] is False
    assert len(summary["limitations"]) >= 3
    assert len(summary["controlled_activation_steps"]) >= 3
    # Ensure legacy ai_runtime_status still has exact 4 keys
    legacy = operations_status.ai_runtime_status()
    assert set(legacy.keys()) == {
        "execution_policy",
        "deterministic_state",
        "ollama_state",
        "remote_consent_state",
    }
