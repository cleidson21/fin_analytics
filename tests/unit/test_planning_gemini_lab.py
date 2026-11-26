"""Real SDK/runtime over MockTransport, disposable audit only; no remote quota."""
import asyncio
import json
import os
from datetime import datetime, timedelta, timezone
from dataclasses import replace
from unittest.mock import Mock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies import planning_gemini_lab as dep
from backend.api.routers.planning import router
from backend.core.config import settings
from backend.database.disposable import create_disposable_root
from backend.integrations.ai.audit_demo import synthetic_scenario, write_synthetic_private_configuration
from backend.integrations.ai.gemini_provider import GeminiAIProvider
from backend.integrations.ai.planning_gemini_lab import GeminiPlanningLab, MODEL, CONSENT
from backend.integrations.ai.ollama_synthetic_demo import FACTS, COMPACT_SENTENCES, SOURCE_ID
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink
from backend.application.services.ai_execution_guard import AIExecutionGuard
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode

PATH = "/api/v1/planning/ai-lab/gemini-explanation"
BODY = {"explanation_requested": True, "consent": True, "consent_version": CONSENT}


@pytest.fixture
def api(monkeypatch):
    import backend.application.services.approved_lab_responses as cache
    monkeypatch.setattr(cache, 'approved_lab_responses', cache.ApprovedLabResponses())
    root = create_disposable_root().path
    if os.name == 'nt':
        from test_windows_audit_custody import fixture_dacl
        fixture_dacl(root)
    # Keep both custody levels inside this fixture. The validator must not rely
    # on the ACL of the shared system Temp directory above the disposable root.
    custody = root / "custody"
    custody.mkdir(mode=0o700)
    if os.name == 'nt':
        fixture_dacl(custody)
    private = custody / "audit-private.json"
    write_synthetic_private_configuration(private)
    from backend.integrations.ai.planning_gemini_lab import provision_synthetic_journal
    provision_synthetic_journal(root)
    user = synthetic_scenario().principal
    state = {"posts": 0, "status": 200, "wire": {"output": {**FACTS, "explanation": list(COMPACT_SENTENCES)}, "source_reference_ids": [SOURCE_ID]}, "text": None}
    async def transport(request):
        assert request.url.host == "generativelanguage.googleapis.com"
        if request.method == "GET":
            return httpx.Response(200, json={"models": [{"name": MODEL, "version": "1", "inputTokenLimit": 10000, "outputTokenLimit": 1024, "supportedGenerationMethods": ["generateContent"]}]})
        state["posts"] += 1
        assert b"tools" not in request.content or b'"tools":[]' in request.content
        assert SQLiteDemoAuditSink(root / "planning-gemini-audit.sqlite", configuration=__import__("backend.integrations.ai.audit_configuration", fromlist=["load_private_audit_configuration"]).load_private_audit_configuration(private)).inspect().records[-1].metadata["stage"] == "INTENT"
        if state.get("timeout"):
            raise httpx.ReadTimeout("synthetic")
        if state["status"] != 200:
            return httpx.Response(state["status"], json={"error": {"code": state["status"], "message": "synthetic", "status": "FAILURE"}})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": state["text"] or json.dumps(state["wire"])}]}, "finishReason": "STOP"}], "modelVersion": "gemini-3.5-flash-lite", "usageMetadata": {"promptTokenCount": 80, "candidatesTokenCount": 120, "totalTokenCount": 200}})
    def factory():
        return GeminiAIProvider(api_key="synthetic-test-only", transport=httpx.MockTransport(transport), structured_model_ids=frozenset({MODEL}))
    lab = GeminiPlanningLab(provider_factory=factory, audit_configuration=private, directory=root,
        allowed_users=[str(user.id)], expires_at=datetime.now(timezone.utc)+timedelta(minutes=10))
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "PLANNING_GEMINI_LAB_ENABLED", True)
    monkeypatch.setattr(settings, "PLANNING_GEMINI_LAB_PRIVATE_FILE", "private-test-only")
    monkeypatch.setattr(dep, "_instance", lambda path: lab)
    app = FastAPI(); app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app), lab, state, app, user


@pytest.mark.skipif(os.name != 'nt', reason='Native Windows custody')
def test_invalid_custody_blocks_mocked_generation(api):
    from test_windows_audit_custody import fixture_dacl
    client, lab, state, _, _ = api
    user = fixture_dacl(lab.audit_configuration.parent)
    fixture_dacl(lab.audit_configuration, f'(A;;FA;;;{user})(A;;GR;;;WD)')
    response = client.post(PATH, json=BODY)
    assert response.status_code == 503
    assert response.json()['detail']['code'] == 'AUDIT_UNAVAILABLE'
    assert state['posts'] == 0


def test_success_and_restart_cannot_replay(api):
    client, lab, state, _, user = api
    response = client.post(PATH, json=BODY)
    assert response.status_code == 200, response.text
    assert response.json()["validation"] == "VALIDATED"
    assert response.json()["output"]["initial_wealth"] == FACTS["initial_wealth"]
    assert client.post(PATH, json=BODY).status_code == 409
    reopened = GeminiPlanningLab(provider_factory=lab.provider_factory, audit_configuration=lab.audit_configuration,
        directory=lab.directory, allowed_users=[str(user.id)], expires_at=lab.expires_at)
    from backend.integrations.ai.planning_gemini_lab import LabError
    with pytest.raises(LabError): asyncio.run(reopened.execute(user, consent=CONSENT))
    assert state["posts"] == 1
    first = client.get(PATH+'/latest')
    assert first.status_code == 200
    assert client.get(PATH+'/latest').json() == first.json()
    assert state['posts'] == 1


@pytest.mark.parametrize("field,value", [("consent", False), ("consent", None), ("model_id", MODEL), ("prompt", "anything"), ("initial_wealth", "99999.00"), ("reference", "arbitrary"), ("consent_version", "other"), ("explanation_requested", False)])
def test_closed_body_and_consent(api, field, value):
    client, _, state, _, _ = api
    assert client.post(PATH, json={**BODY, field: value}).status_code in (403, 422)
    assert state["posts"] == 0


@pytest.mark.parametrize("kind", ["off", "production", "permission", "expiry", "unauthenticated"])
def test_authorization_gate(api, monkeypatch, kind):
    client, lab, state, app, _ = api
    if kind == "off": monkeypatch.setattr(settings, "PLANNING_GEMINI_LAB_ENABLED", False)
    if kind == "production": monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    if kind == "permission": lab.allowed_users = frozenset()
    if kind == "expiry": lab.expires_at = datetime.now(timezone.utc)-timedelta(seconds=1)
    if kind == "unauthenticated": app.dependency_overrides.clear()
    assert client.post(PATH, json=BODY).status_code in (401, 403, 503)
    assert state["posts"] == 0


@pytest.mark.parametrize("kind", ["value", "source", "prose", "json"])
def test_rejects_entire_response(api, kind):
    client, _, state, _, _ = api
    if kind == "value": state["wire"]["output"]["initial_wealth"] = "99999.00"
    if kind == "source": state["wire"]["source_reference_ids"] = ["invented"]
    if kind == "prose": state["wire"]["output"]["explanation"][0] += " Retorno 7%."
    if kind == "json": state["text"] = "{invalid"
    result = client.post(PATH, json=BODY)
    assert result.status_code == 422, result.text
    assert "output" not in result.json()
    assert client.get(PATH+"/latest").status_code == 404
    assert state["posts"] == 1


@pytest.mark.parametrize("status", [429, 503, 504])
def test_provider_errors_no_retry(api, status):
    client, _, state, _, _ = api; state["status"] = status
    assert client.post(PATH, json=BODY).status_code == 503
    assert client.post(PATH, json=BODY).status_code == 409
    assert state["posts"] == 1


def test_timeout(api):
    client, _, state, _, _ = api; state["timeout"] = True
    assert client.post(PATH, json=BODY).json()["detail"]["code"] == "TIMEOUT"
    assert state["posts"] == 1


@pytest.mark.parametrize("final", [False, True])
def test_audit_failure(api, monkeypatch, final):
    client, _, state, _, _ = api
    original = SQLiteDemoAuditSink._commit
    calls = []
    def commit(self, connection):
        calls.append(1)
        if len(calls) == (3 if final else 2): raise OSError("synthetic")
        return original(self, connection)
    monkeypatch.setattr(SQLiteDemoAuditSink, "_commit", commit)
    result = client.post(PATH, json=BODY)
    assert result.status_code == 503 and "output" not in result.json()
    assert state["posts"] == (1 if final else 0)
    assert client.get(PATH+"/latest").status_code == 404


def test_guard_denial(api, monkeypatch):
    client, _, state, _, _ = api
    def deny(*a, **k): raise AIContractError(AIErrorCode.PRIVACY_POLICY_DENIED)
    monkeypatch.setattr(AIExecutionGuard, "validate", deny)
    assert client.post(PATH, json=BODY).status_code == 503
    assert state["posts"] == 0


def test_read_only_status_and_lost_journal_fail_closed(api):
    client, lab, state, _, _ = api
    assert client.get(PATH).json()["used"] is False
    lab.claim_path.rename(lab.directory / "lost-journal.sqlite")
    assert client.get(PATH).status_code == 503
    assert client.post(PATH, json=BODY).status_code == 503
    assert state["posts"] == 0


def test_cancel_consumes_authorization(api, monkeypatch):
    _, lab, state, _, user = api
    entered = asyncio.Event()
    async def cancelled_discovery(self):
        entered.set()
        await asyncio.Event().wait()
    monkeypatch.setattr(GeminiAIProvider, "discover_models", cancelled_discovery)
    async def scenario():
        task = asyncio.create_task(lab.execute(user, consent=CONSENT))
        started = asyncio.create_task(entered.wait())
        try:
            completed, _ = await asyncio.wait({started, task}, timeout=3, return_when=asyncio.FIRST_COMPLETED)
            if task in completed:
                await task
                pytest.fail("Lab finished before reaching cancellable discovery")
            assert started in completed, "Lab never reached cancellable discovery"
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            for pending in (started, task):
                if not pending.done():
                    pending.cancel()
            await asyncio.gather(started, task, return_exceptions=True)
    asyncio.run(scenario())
    assert lab.consumed() and state["posts"] == 0


def test_strict_action(api):
    client, _, state, _, _ = api
    assert client.post(PATH, json={**BODY, "explanation_requested": 1}).status_code == 422
    assert state["posts"] == 0
