"""HTTP trusted handoff with disposable audit and no financial session queries."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies import planning_explanation as dependencies
from backend.api.routers import planning
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.ai_execution_guard import AIExecutionGuard
from backend.core.config import settings
from backend.database.session import get_db
from backend.domain.enums.user_role import UserRole
from backend.domains.planning.projection import ForwardProjectionEngine
from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider
from backend.integrations.ai.planning_explanation_http_demo import PlanningExplanationHTTPDemo


PATH = "/api/v1/planning/projection"


@pytest.fixture
def api(monkeypatch, tmp_path):
    import os
    from types import SimpleNamespace
    from backend.integrations.ai import planning_explanation_http_demo as http_demo
    directory = tmp_path / 'http-demo'
    directory.mkdir()
    if os.name == 'nt':
        from test_windows_audit_custody import fixture_dacl
        fixture_dacl(tmp_path)
        fixture_dacl(directory)
    # Real custody checks still run against a private directory and parent.
    monkeypatch.setattr(http_demo, 'create_disposable_root', lambda: SimpleNamespace(path=directory))
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "PLANNING_EXPLANATION_DEMO_ENABLED", True)
    now = [datetime.now(timezone.utc)]
    demo = PlanningExplanationHTTPDemo(clock=lambda: now[0])
    monkeypatch.setattr(dependencies, "_demo_instance", lambda: demo)
    user = [UserResponseDTO(UUID("11111111-1111-4111-8111-111111111111"), "fictional@example.test",
        "Fictional", UserRole.VIEWER, True, True, now[0], None)]
    app = FastAPI()
    app.include_router(planning.router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: user[0]
    # Manual projection and explanation must not query even a test financial DB.
    db = Mock()
    db.execute.side_effect = AssertionError("Financial DB queries forbidden")
    db.query.side_effect = AssertionError("Financial DB queries forbidden")
    app.dependency_overrides[get_db] = lambda: db
    original = ForwardProjectionEngine()
    engine = Mock(wraps=original)
    app.dependency_overrides[planning.get_forward_projection_engine] = lambda: engine
    calls = []
    generate = DeterministicFakeAIProvider.generate
    async def observed(provider, request, **kwargs):
        assert demo.sink.inspect().records[-1].metadata["stage"] == "INTENT"
        calls.append(request)
        return await generate(provider, request, **kwargs)
    monkeypatch.setattr(DeterministicFakeAIProvider, "generate", observed)
    return TestClient(app), demo, now, user, engine, calls, app


def projection(client, **changes):
    payload = {"initial_wealth": {"source": "USER_PROVIDED_SCENARIO", "amount": "50000.00",
                "observed_at": "2026-11-02T12:00:00Z"}, "assumptions": {
        "as_of_date": "2026-11-02", "scenario_monthly_contribution": "1000.00", "expected_return_rate": "0.00",
        "return_type": "NOMINAL", "output_mode": "NOMINAL", "inflation_rate": None,
        "horizon_months": 12, "target_date": None, "rate_basis": "EFFECTIVE_ANNUAL", "contribution_timing": "END_OF_MONTH"}}
    payload.update(changes)
    return client.post(PATH, json=payload)


def reference(client):
    response = projection(client)
    assert response.status_code == 200, response.text
    return response.json()["explanation_reference"]["reference"]


def explain(client, ref, **extra):
    return client.post(PATH + "/explanation", json={"reference": ref, "explanation_requested": True, **extra})


def test_end_to_end_one_calculation_owned_reference_and_real_guard(api):
    client, demo, now, user, engine, calls, _ = api
    response = projection(client)
    ref = response.json()["explanation_reference"]
    assert datetime.fromisoformat(ref["expires_at"].replace("Z", "+00:00")) - now[0] == timedelta(minutes=5)
    result = explain(client, ref["reference"])
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["status"] == "APPROVED" and data["demonstration"] is True
    assert data["provider_id"] == "planning.fake" and data["validation"]["factual"] == "VALIDATED"
    assert data["content"]["scenario"]["values"]["final_wealth"] == response.json()["final_wealth"] == "62000.00"
    assert data['presentation']['scenario'] == data['content']['scenario']
    assert 'R$ 62.000,00' in data['presentation']['summary']
    assert data['presentation']['summary'] != data['content']['summary']
    assert engine.project.call_count == 1 and len(calls) == 1
    assert demo.sink.inspect().records[-1].metadata["outcome"] == "SUCCEEDED"


def test_synthetic_a_visual_contract_uses_existing_fake_and_certification(api, monkeypatch, tmp_path):
    import json
    from datetime import date
    from decimal import Decimal
    from hashlib import sha256
    from backend.api.planning_mapping import map_forward_projection_result
    from backend.application.dtos.planning_dto import PlanningExplanationReferenceDTO
    from backend.domains.planning.assumptions import ProjectionAssumptions, ReturnType, OutputMode
    from backend.domains.planning.facts import (
        InitialWealthFact, InitialWealthSource, InitialWealthScope, PlanningFactAsOf, PlanningFactProvenance,
    )
    from backend.integrations.ai.planning_explanation_http_demo import _Entry

    client, demo, now, user, _, calls, _ = api
    projections = []
    original_project = ForwardProjectionEngine.project

    def capture(engine, *args, **kwargs):
        result = original_project(engine, *args, **kwargs)
        projections.append(result)
        return result

    monkeypatch.setattr(ForwardProjectionEngine, 'project', capture)
    fact = InitialWealthFact(InitialWealthSource.USER_PROVIDED_SCENARIO, Decimal('50000.00'),
        PlanningFactAsOf(observed_at=now[0]), InitialWealthScope.USER_PROVIDED_SCENARIO,
        PlanningFactProvenance('synthetic-fixture', 'SYNTHETIC'))
    assumptions = ProjectionAssumptions(date(2026, 11, 2), Decimal('1000.00'), Decimal('0.00'),
        ReturnType.NOMINAL, OutputMode.NOMINAL, horizon_months=12)
    receipt = demo.source.project_synthetic(principal=user[0], scenario_id='synthetic-planning-A',
        initial_wealth=fact, assumptions=assumptions, currency='BRL')
    context = demo.source.resolve(receipt, principal=user[0])
    reference = PlanningExplanationReferenceDTO(reference='x' * 43, issued_at=now[0],
        expires_at=now[0] + timedelta(minutes=5))
    # Test-only issuance into the existing owned, expiring reference store.
    demo._entries[sha256(reference.reference.encode()).digest()] = _Entry(
        receipt, str(user[0].id), reference.issued_at, reference.expires_at, demo._digest(context))
    response = explain(client, reference.reference)
    assert response.status_code == 200
    explanation = response.json()
    assert explanation['presentation']['scenario']['scenario_id'] == 'synthetic-planning-A'
    assert explanation['presentation']['source_reference_ids'] == [
        'synthetic.planning.inputs', 'planning.forward-projection']
    assert len(projections) == len(calls) == 1
    projection = map_forward_projection_result(projections[0])
    projection.explanation_reference = reference
    artifact = tmp_path / 'planning-visual-fixture.json'
    artifact.write_text(json.dumps({'projection': projection.model_dump(mode='json'),
        'explanation': explanation}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('SYNTHETIC_VISUAL_FIXTURE=' + str(artifact))


@pytest.mark.parametrize("kind", ["missing", "tampered", "expired", "owner", "lost_state", "digest"])
def test_reference_failures_have_zero_dispatch(api, kind):
    client, demo, now, user, _, calls, _ = api
    ref = reference(client)
    expected = 404
    if kind == "missing": ref = "x" * 43
    if kind == "tampered": ref = ("A" if ref[0] != "A" else "B") + ref[1:]
    if kind == "expired": now[0] += timedelta(minutes=5); expected = 410
    if kind == "owner": user[0] = replace(user[0], id=uuid4()); expected = 403
    if kind == "lost_state": demo._entries.clear()
    if kind == "digest":
        key = next(iter(demo._entries))
        demo._entries[key] = replace(demo._entries[key], digest="corrupted")
        expected = 409
    response = explain(client, ref)
    assert response.status_code == expected
    assert not calls and not demo.sink.inspect().records


@pytest.mark.parametrize("extra", [{"final_wealth": "99999.00"}, {"result": {"certified": True, "final_wealth": "99999.00"}}, {"initial_wealth": {"source": "INVESTMENT_PORTFOLIO_SNAPSHOT"}}])
def test_client_financial_json_is_never_authoritative(api, extra):
    client, demo, _, _, _, calls, _ = api
    response = explain(client, reference(client), **extra)
    assert response.status_code == 422 and not calls and not demo.sink.inspect().records


def test_json_without_server_reference_is_refused(api):
    response = api[0].post(PATH + "/explanation", json={"result": {"final_wealth": "99999.00"}, "explanation_requested": True})
    assert response.status_code == 422 and not api[5]


def test_bounded_store_eviction_does_not_certify_lost_results(api):
    client, demo = api[:2]
    demo.capacity = 1
    first = reference(client)
    second = reference(client)
    assert first != second
    assert explain(client, first).status_code == 404
    assert explain(client, second).status_code == 200


def test_incompatible_source_cannot_receive_demo_reference(api):
    client, demo, _, user, _, calls, _ = api
    from backend.application.services.planning_initial_wealth_fact_builder import build_user_initial_wealth_fact
    from decimal import Decimal
    from backend.domains.planning.facts import InitialWealthSource
    fact = build_user_initial_wealth_fact(amount=Decimal("1"), observed_at=datetime.now(timezone.utc))
    fact = replace(fact, provenance=replace(fact.provenance, source_type="INVESTMENT_PORTFOLIO_SNAPSHOT"))
    with pytest.raises(AIContractError):
        demo.source.project_manual_demo(engine=ForwardProjectionEngine(), principal=user[0],
            scenario_id="incompatible", initial_wealth=fact, assumptions=None)
    assert not calls


@pytest.mark.parametrize("failure", ["guard", "audit", "final_audit", "value", "prose"])
def test_guard_audit_and_factual_failures_never_publish_success(api, monkeypatch, failure):
    client, demo, _, _, _, calls, _ = api
    ref = reference(client)
    expected = 422
    if failure == "guard":
        monkeypatch.setattr(AIExecutionGuard, "validate", Mock(side_effect=AIContractError(AIErrorCode.AUTHORIZATION_DENIED)))
        expected = 403
    elif failure in ("audit", "final_audit"):
        expected = 503
        original = demo.sink._commit
        count = 0
        def commit(connection):
            nonlocal count
            count += 1
            if failure == "audit" or count == 2: raise OSError("synthetic disk failure")
            original(connection)
        monkeypatch.setattr(demo.sink, "_commit", commit)
    else:
        original = demo._provider
        def invalid(context, model):
            p = original(context, model)
            if failure == "prose": p._output = {**p._output, "summary": "Patrimônio garantido: 99999.00 BRL"}
            else: p._output = {**p._output, "scenario": {**p._output["scenario"], "values": {**p._output["scenario"]["values"], "final_wealth": "99999.00"}}}
            return p
        monkeypatch.setattr(demo, "_provider", invalid)
    response = explain(client, ref)
    assert response.status_code == expected and "content" not in response.json()
    assert len(calls) == (0 if failure in ("guard", "audit") else 1)
    if failure == "final_audit": assert len(demo.sink.inspect().unresolved_request_ids) == 1
    if failure in ("value", "prose"): assert demo.sink.inspect().records[-1].metadata["outcome"] == "FAILED"


@pytest.mark.parametrize("environment,enabled", [("development", False), ("production", True), ("production", False)])
def test_disabled_or_production_no_issuance_and_no_dispatch(api, monkeypatch, environment, enabled):
    client = api[0]
    ref = reference(client)
    monkeypatch.setattr(settings, "ENVIRONMENT", environment)
    monkeypatch.setattr(settings, "PLANNING_EXPLANATION_DEMO_ENABLED", enabled)
    response = projection(client)
    assert response.status_code == 200 and "explanation_reference" not in response.json()
    response = explain(client, ref)
    assert response.status_code == 503 and response.json()["detail"]["code"] == "DEMO_DISABLED"
    assert not api[5]


def test_endpoint_requires_auth_and_explicit_action(api):
    client, _, _, _, _, calls, app = api
    ref = reference(client)
    assert client.post(PATH + "/explanation", json={"reference": ref, "explanation_requested": False}).status_code == 422
    app.dependency_overrides.pop(get_current_user)
    assert explain(client, ref).status_code == 401
    assert not calls


def test_no_remote_or_financial_db_writes(api, monkeypatch):
    import socket
    import sqlite3
    client, demo = api[:2]
    monkeypatch.setattr(socket, "create_connection", Mock(side_effect=AssertionError("No network")))
    original = sqlite3.connect
    def guarded(path, *args, **kwargs):
        assert demo.sink._path.as_posix() in str(path).replace("\\", "/")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(sqlite3, "connect", guarded)
    response = explain(client, reference(client))
    assert response.status_code == 200
    assert b"62000.00" not in demo.sink._path.read_bytes()
