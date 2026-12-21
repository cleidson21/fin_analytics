"""R5.3 Full FastAPI Operational AI Integration Tests (Planning, FIRE, Advisor, Copilot R4-B).

Verifies:
- All 4 surfaces wired through ControlledLocalAIRuntime + SQLiteDemoAuditSink + OllamaAIProvider.
- Operational default remains strictly gated (R4 closed, OLLAMA_EXECUTION_ENABLED=False, audit unprovisioned).
- Approved path records durable HMAC INTENT+RESULT with factual=VALIDATED and zero raw leaks.
- Concurrency (max_concurrency=1), provider unavailable, fabricated/invalid response, timeout,
  cancellation, and mandatory audit failure (fail-closed 503 REQUIRED_AUDIT_UNAVAILABLE).
- Deterministic fallback NEVER misrepresents output as AI-generated (llm_used=False, fallback_used=True).
"""
from __future__ import annotations

import asyncio
import json
import secrets
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.dependencies.auth import get_current_user
from backend.api.routers import ai_assistant
from backend.application.ai_runtime.audit import AIAuditEventFactory
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services import (
    intelligence_authorization as authz,
    structured_advisor_copilot as sac,
)
from backend.application.services.explain_certified_planning_scenario import approved_representation
from backend.application.services.local_ai_operational_runtime import (
    ADVISOR_TASK_KIND,
    COPILOT_TASK_KIND,
    ControlledLocalAIRuntime,
    LocalAIOperationalProfile,
    RECOMMENDED_DEFAULT_MODEL_ID,
)
from backend.application.services.planning_initial_wealth_fact_builder import (
    build_user_initial_wealth_fact,
)
from backend.application.services.planning_scenario_certification import (
    PlanningScenarioCertification,
)
from backend.domains.planning.assumptions import (
    ContributionTiming,
    OutputMode,
    ProjectionAssumptions,
    RateBasis,
    ReturnType,
)
from backend.domains.planning.projection import ForwardProjectionEngine
from backend.integrations.ai.ollama_provider import OllamaAIProvider
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink

MODEL = RECOMMENDED_DEFAULT_MODEL_ID
DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"
CHAIN_KEYS = {"r53-chain-v1": b"r53-synthetic-chain-key-32-bytes!"}


def _make_user() -> UserResponseDTO:
    now = datetime.now(timezone.utc)
    return UserResponseDTO(
        id=uuid4(),
        name="Titular R5.3",
        email="r53-titular@example.test",
        role="USER",
        is_active=True,
        is_verified=True,
        created_at=now,
        last_login_at=now,
    )


def _memory_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    return Session(engine)


def _projection_body(scenario_id: str = "planning-r53-1") -> dict[str, Any]:
    return {
        "scenario_id": scenario_id,
        "preferred_model_id": "qwen3.5:9b-q4_K_M",  # Frontend asks 9B; server enforces 4B
        "initial_wealth": {
            "source": "USER_PROVIDED_SCENARIO",
            "amount": "50000.00",
            "observed_at": "2026-12-18T12:00:00Z",
        },
        "assumptions": {
            "as_of_date": "2026-12-18",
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


def _mock_ollama_router(
    *,
    mode: str = "ok",
    delay_seconds: float = 0.0,
    call_counter: list[int] | None = None,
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
                                "parameter_size": "4.2B",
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
            if call_counter is not None:
                call_counter.append(1)
            if delay_seconds > 0:
                await asyncio.sleep(delay_seconds)
            if mode == "unavailable":
                return httpx.Response(503, json={"error": "overloaded"})
            if mode == "invalid_json":
                return httpx.Response(
                    200,
                    content=(
                        json.dumps(
                            {
                                "model": MODEL,
                                "message": {"role": "assistant", "content": "not-json"},
                                "done": True,
                                "done_reason": "stop",
                                "prompt_eval_count": 300,
                                "eval_count": 20,
                                "eval_duration": 500_000_000,
                            }
                        )
                        + "\n"
                    ).encode("utf-8"),
                )
            req_body = json.loads(request.content.decode("utf-8"))
            user_msg = json.loads(req_body["messages"][1]["content"])
            untrusted = user_msg["UNTRUSTED_DATA"][0]["value"]
            source_ids = [s["reference_id"] for s in user_msg["sources"]]
            props = set(req_body["format"]["properties"]["output"]["properties"].keys())

            if "scenario" in props:
                # Planning / FIRE explanation schema
                out = json.loads(json.dumps(untrusted))
                if mode == "fabricate":
                    out["scenario"]["values"]["final_wealth"] = "999999.99"
            elif "pontos_de_atencao" in props:
                # Advisor narration schema
                out = {
                    "resumo": (
                        "Patrimônio inventado de R$ 999.999,00 fora da fonte."
                        if mode == "fabricate"
                        else "Na competência 2026-12, o orçamento planejado é de R$ 4.000,00."
                    ),
                    "pontos_de_atencao": ["Categoria Alimentação acima do limite em R$ 620,50."],
                    "limitacoes": ["Diagnóstico somente leitura sem escrita financeira."],
                    "proximos_passos": ["Revisar limites do orçamento mensal."],
                }
            else:
                # Copilot R4-B narration schema
                out = {
                    "resposta": (
                        "Saldo inventado de R$ 888.888,00 não presente no contexto."
                        if mode == "fabricate"
                        else "Contexto mínimo de planejamento carregado em modo somente leitura."
                    ),
                    "fatos_verificados": ["Ferramenta somente leitura read_planning_context executada."],
                    "informacoes_ausentes": ["Renda declarada ausente."],
                    "limitacoes": ["Sem acesso a tabelas brutas ou escrita."],
                }

            wire = {"output": out, "source_reference_ids": source_ids}
            ndjson = (
                json.dumps(
                    {
                        "model": MODEL,
                        "message": {"role": "assistant", "content": json.dumps(wire, ensure_ascii=False)},
                        "done": True,
                        "done_reason": "stop",
                        "prompt_eval_count": 480,
                        "eval_count": 210,
                        "eval_duration": 3_000_000_000,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            return httpx.Response(200, content=ndjson.encode("utf-8"))
        return httpx.Response(404)

    return handler


def _build_app(
    db: Session,
    user: UserResponseDTO,
    runtime: ControlledLocalAIRuntime | None = None,
) -> TestClient:
    class _AuthorizedCtx:
        def authorize(self, required, *, write: bool = False):
            return authz.AuthorizedIntelligenceScope(
                db=db,
                owner_id=user.id,
                allowed_domains=frozenset(required),
                ledger_scope=None,
                wealth_scope=None,
            )

    app = FastAPI()
    app.include_router(ai_assistant.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[authz.require_intelligence_session] = lambda: _AuthorizedCtx()
    if runtime is not None:
        app.dependency_overrides[ai_assistant.get_controlled_local_ai_runtime] = lambda: runtime
    return TestClient(app)


def _patch_deterministic_advisor_and_copilot(monkeypatch):
    def fake_advisor(*, scope, principal, month, as_of_date=None, clock=None):
        return {
            "contract": "STRUCTURED_ADVISOR.v1",
            "month": month,
            "as_of_date": "2026-12-18",
            "generated_at": "2026-12-18T12:00:00Z",
            "state": "AVAILABLE",
            "authorized_domains": sorted(scope.allowed_domains),
            "summary": "Orçamento planejado de R$ 4.000,00 com 1 ponto de atenção.",
            "available_facts": [
                {"code": "BUDGET_PLANNED", "label": "Orçamento planejado", "value": "R$ 4.000,00", "source": "MONTHLY_BUDGET", "reference": month, "coverage": "COMPLETE", "href": "/budget"}
            ],
            "attention_points": [
                {"id": "att-1", "code": "BUDGET_OVER", "severity": "ATTENTION", "title": "Alimentação", "detail": "Excedente de R$ 620,50.", "source": "MONTHLY_BUDGET", "reference": month, "href": "/budget"}
            ],
            "informational_notes": [],
            "next_steps": [],
            "limitations": ["Diagnóstico somente leitura sem escrita financeira."],
            "source_reference_ids": [f"MONTHLY_BUDGET.{month}"],
            "r4b_context": None,
            "ai_context_ptbr": {
                "competencia": month,
                "orcamento_planejado_brl": "4000.00",
                "excedente_brl": "620.50",
                "limitacoes": ["Diagnóstico somente leitura sem escrita financeira."],
            },
            "allowed_tools": ["read_home_context"],
            "read_only": True,
            "llm_used": False,
            "generative_gate_state": "BLOCKED_BY_R4_GATE",
        }

    def fake_copilot(*, db, principal, subject, as_of_date=None, goal_id=None, requested_tool=None, clock=None):
        return {
            "contract": "STRUCTURED_COPILOT.v1",
            "subject": subject,
            "as_of_date": "2026-12-18",
            "generated_at": "2026-12-18T12:00:00Z",
            "state": "PARTIAL",
            "answer": "Contexto mínimo de planejamento carregado em modo somente leitura.",
            "minimal_context": {"planning": {"status": "PARTIAL", "currency": "BRL"}},
            "owned_goal_context": None,
            "ai_context_ptbr": {
                "assunto": subject,
                "completude": "PARTIAL",
                "campos_ausentes": ["declared_income"],
            },
            "completeness": "PARTIAL",
            "missing_fields": ["declared_income"],
            "sources": [
                {
                    "reference_id": "r4b.planning.context.v1",
                    "source_type": "R4B_TOOL",
                    "owner": "finanalytics.copilot",
                    "version": "1",
                    "as_of_timestamp": "2026-12-18T12:00:00Z",
                }
            ],
            "source_reference_ids": ["r4b.planning.context.v1"],
            "executed_tools": ["read_planning_context"],
            "read_only": True,
            "llm_used": False,
            "generative_gate_state": "BLOCKED_BY_R4_GATE",
        }

    monkeypatch.setattr(ai_assistant, "run_structured_advisor", fake_advisor)
    monkeypatch.setattr(ai_assistant, "run_structured_copilot", fake_copilot)


def test_p0_p1_operational_defaults_remain_blocked_with_honest_deterministic_fallback(monkeypatch):
    _patch_deterministic_advisor_and_copilot(monkeypatch)
    db = _memory_session()
    client = _build_app(db, _make_user())

    # Planning/FIRE
    r_plan = client.post("/api/v1/ai/explain-projection", json=_projection_body("fire-syn-default"))
    assert r_plan.status_code == 200
    p_body = r_plan.json()
    assert p_body["state"] == "BLOCKED"
    assert p_body["llm_used"] is False
    assert p_body["fallback_used"] is True
    assert p_body["effective_model_id"] == MODEL
    assert p_body["preference_overridden_by_server"] is True

    # Advisor
    r_adv = client.post(
        "/api/v1/ai/advisor/analyze",
        json={"month": "2026-12", "domain": "ALL", "preferred_model_id": "qwen3.5:9b-q4_K_M"},
    )
    assert r_adv.status_code == 200
    a_body = r_adv.json()
    assert a_body["llm_used"] is False
    assert a_body["fallback_used"] is True
    assert a_body["ai_narration"] is None
    assert a_body["effective_model_id"] == MODEL
    assert a_body["preference_overridden_by_server"] is True

    # Copilot
    r_cop = client.post(
        "/api/v1/ai/copilot/query",
        json={"subject": "PLANNING", "preferred_model_id": "qwen3.5:9b-q4_K_M"},
    )
    assert r_cop.status_code == 200
    c_body = r_cop.json()
    assert c_body["llm_used"] is False
    assert c_body["fallback_used"] is True
    assert c_body["ai_narration"] is None
    assert c_body["effective_model_id"] == MODEL
    assert c_body["preference_overridden_by_server"] is True


def test_p0_p1_all_four_surfaces_execute_and_audit_durably_through_fastapi(tmp_path: Path, monkeypatch):
    _patch_deterministic_advisor_and_copilot(monkeypatch)
    db = _memory_session()
    user = _make_user()
    audit_path = tmp_path / "r53-all-surfaces.sqlite"
    sink = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r53-chain-v1", create=True)
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r53-scope-v1")
    provider = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_router(mode="ok")),
    )
    profile = LocalAIOperationalProfile(
        r4_gate_open=True, ollama_execution_enabled=True, require_durable_audit=True
    )
    runtime = ControlledLocalAIRuntime(
        profile=profile, provider=provider, audit_sink=sink, event_factory=factory
    )
    client = _build_app(db, user, runtime=runtime)

    # 1. Planning
    r_plan = client.post("/api/v1/ai/explain-projection", json=_projection_body("planning-r53"))
    assert r_plan.status_code == 200
    assert r_plan.json()["state"] == "APPROVED"
    assert r_plan.json()["llm_used"] is True
    assert r_plan.json()["validation"]["factual"] == "VALIDATED"

    # 2. FIRE
    r_fire = client.post("/api/v1/ai/explain-projection", json=_projection_body("fire-r53"))
    assert r_fire.status_code == 200
    assert r_fire.json()["state"] == "APPROVED"
    assert r_fire.json()["llm_used"] is True

    # 3. Advisor
    r_adv = client.post("/api/v1/ai/advisor/analyze", json={"month": "2026-12", "domain": "ALL"})
    assert r_adv.status_code == 200
    a_body = r_adv.json()
    assert a_body["llm_used"] is True
    assert a_body["fallback_used"] is False
    assert a_body["generative_gate_state"] == "APPROVED_LOCAL_AI"
    assert a_body["ai_narration"]["validation"]["factual"] == "VALIDATED"

    # 4. Copilot R4-B
    r_cop = client.post("/api/v1/ai/copilot/query", json={"subject": "PLANNING"})
    assert r_cop.status_code == 200
    c_body = r_cop.json()
    assert c_body["llm_used"] is True
    assert c_body["fallback_used"] is False
    assert c_body["generative_gate_state"] == "APPROVED_LOCAL_AI"
    assert c_body["ai_narration"]["validation"]["factual"] == "VALIDATED"

    # Verify 8 chained durable audit events (4 INTENT + 4 RESULT) and zero raw leaks
    assert sink.verify() == ()
    records = sink.inspect().records
    assert len(records) == 8
    task_kinds = {r.metadata["task_kind"] for r in records}
    assert "EXPLAIN_CERTIFIED_PLANNING_SCENARIO" in task_kinds
    assert ADVISOR_TASK_KIND in task_kinds
    assert COPILOT_TASK_KIND in task_kinds
    assert b"r53-titular@example.test" not in audit_path.read_bytes()
    assert b"50000.00" not in audit_path.read_bytes()


@pytest.mark.parametrize("mode,expected_reason", [
    ("unavailable", "PROVIDER_OVERLOADED"),
    ("invalid_json", "OUTPUT_SCHEMA_INVALID"),
    ("fabricate", "OUTPUT_SOURCE_INVALID"),
])
def test_p3_failures_and_fabrications_trigger_audited_honest_deterministic_fallback(
    mode: str, expected_reason: str, tmp_path: Path, monkeypatch
):
    _patch_deterministic_advisor_and_copilot(monkeypatch)
    db = _memory_session()
    user = _make_user()
    audit_path = tmp_path / f"r53-fallback-{mode}.sqlite"
    sink = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r53-chain-v1", create=True)
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r53-scope-v1")
    provider = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_router(mode=mode)),
    )
    profile = LocalAIOperationalProfile(
        r4_gate_open=True, ollama_execution_enabled=True, require_durable_audit=True
    )
    runtime = ControlledLocalAIRuntime(
        profile=profile, provider=provider, audit_sink=sink, event_factory=factory
    )
    client = _build_app(db, user, runtime=runtime)

    # Planning fallback never claims llm_used=True
    r_plan = client.post("/api/v1/ai/explain-projection", json=_projection_body("plan-fb"))
    assert r_plan.status_code == 200
    pb = r_plan.json()
    assert pb["state"] == "FALLBACK_DETERMINISTIC"
    assert pb["llm_used"] is False
    assert pb["fallback_used"] is True
    assert pb["fallback_reason"] == expected_reason

    # Advisor fallback never claims llm_used=True
    r_adv = client.post("/api/v1/ai/advisor/analyze", json={"month": "2026-12", "domain": "ALL"})
    assert r_adv.status_code == 200
    ab = r_adv.json()
    assert ab["llm_used"] is False
    assert ab["fallback_used"] is True
    assert ab["fallback_reason"] == expected_reason
    assert ab["ai_narration"] is None

    # Copilot fallback never claims llm_used=True
    r_cop = client.post("/api/v1/ai/copilot/query", json={"subject": "PLANNING"})
    assert r_cop.status_code == 200
    cb = r_cop.json()
    assert cb["llm_used"] is False
    assert cb["fallback_used"] is True
    assert cb["fallback_reason"] == expected_reason
    assert cb["ai_narration"] is None

    # Every dispatched failure was durably audited with clean closed chain
    assert sink.verify() == ()
    result_records = [r for r in sink.inspect().records if r.metadata["stage"] == "RESULT"]
    assert len(result_records) == 3
    assert all(r.metadata["outcome"] == "FAILED" for r in result_records)
    assert all(r.metadata["error"]["code"] == expected_reason for r in result_records)


def test_p3_mandatory_audit_failure_returns_503_fail_closed_with_zero_provider_calls(monkeypatch):
    _patch_deterministic_advisor_and_copilot(monkeypatch)
    db = _memory_session()
    user = _make_user()
    calls: list[int] = []
    provider = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_router(mode="ok", call_counter=calls)),
    )
    profile = LocalAIOperationalProfile(
        r4_gate_open=True, ollama_execution_enabled=True, require_durable_audit=True
    )
    # Audit sink missing while gates are open -> MUST fail closed with 503 and ZERO provider calls!
    runtime = ControlledLocalAIRuntime(
        profile=profile, provider=provider, audit_sink=None, event_factory=None
    )
    client = _build_app(db, user, runtime=runtime)

    for path, body in (
        ("/api/v1/ai/explain-projection", _projection_body("plan-no-audit")),
        ("/api/v1/ai/advisor/analyze", {"month": "2026-12", "domain": "ALL"}),
        ("/api/v1/ai/copilot/query", {"subject": "PLANNING"}),
    ):
        res = client.post(path, json=body)
        assert res.status_code == 503
        assert res.json()["detail"]["code"] == "REQUIRED_AUDIT_UNAVAILABLE"
    assert calls == []


@pytest.mark.asyncio
async def test_p3_concurrency_timeout_and_cancellation_preserve_durable_audit_chain(tmp_path: Path):
    user = _make_user()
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
        scenario_id="conc-r53",
        initial_wealth=fact,
        assumptions=assumptions,
    )

    audit_path = tmp_path / "r53-conc.sqlite"
    sink = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r53-chain-v1", create=True)
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r53-scope-v1")

    # 1. Concurrency serialization (max_concurrency=1): 2 concurrent requests both succeed with 4 intact audit events
    provider_conc = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_router(mode="ok", delay_seconds=0.08)),
    )
    try:
        rt_conc = ControlledLocalAIRuntime(
            profile=LocalAIOperationalProfile(
                r4_gate_open=True, ollama_execution_enabled=True, timeout_seconds=5
            ),
            certification=cert,
            provider=provider_conc,
            audit_sink=sink,
            event_factory=factory,
        )
        r1, r2 = await asyncio.gather(
            rt_conc.explain_planning_with_fallback(receipt, principal=user),
            rt_conc.explain_planning_with_fallback(receipt, principal=user),
        )
        assert r1["state"] == "APPROVED" and r2["state"] == "APPROVED"
        assert sink.verify() == ()
        assert len(sink.inspect().records) == 4
    finally:
        await provider_conc.aclose()

    # 2. Timeout -> honest deterministic fallback + audited error
    provider_slow = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_router(mode="ok", delay_seconds=2.5)),
    )
    try:
        rt_slow = ControlledLocalAIRuntime(
            profile=LocalAIOperationalProfile(
                r4_gate_open=True, ollama_execution_enabled=True, timeout_seconds=1
            ),
            certification=cert,
            provider=provider_slow,
            audit_sink=sink,
            event_factory=factory,
        )
        res_to = await rt_slow.explain_planning_with_fallback(receipt, principal=user)
        assert res_to["state"] == "FALLBACK_DETERMINISTIC"
        assert res_to["llm_used"] is False
        assert res_to["fallback_used"] is True
        assert res_to["fallback_reason"] in {"TIMEOUT", "CANCELLED"}
        assert sink.verify() == ()
    finally:
        await provider_slow.aclose()

    # 3. Cancellation -> propagates CancelledError & leaves audited CANCELLED RESULT with intact chain
    provider_cancel = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(_mock_ollama_router(mode="ok", delay_seconds=5.0)),
    )
    try:
        rt_cancel = ControlledLocalAIRuntime(
            profile=LocalAIOperationalProfile(
                r4_gate_open=True, ollama_execution_enabled=True, timeout_seconds=10
            ),
            certification=cert,
            provider=provider_cancel,
            audit_sink=sink,
            event_factory=factory,
        )
        task = asyncio.create_task(rt_cancel.explain_planning_with_fallback(receipt, principal=user))
        await asyncio.sleep(0.15)
        task.cancel()
        try:
            res_cancel = await task
            assert res_cancel["state"] == "FALLBACK_DETERMINISTIC"
            assert res_cancel["llm_used"] is False
            assert res_cancel["fallback_used"] is True
            assert res_cancel["fallback_reason"] == "CANCELLED"
        except asyncio.CancelledError:
            pass
        assert sink.verify() == ()
        assert sink.inspect().records[-1].metadata["outcome"] == "CANCELLED"
    finally:
        await provider_cancel.aclose()
