"""Official SDK over MockTransport only. No credentials or live generation."""

import asyncio
import json
import os
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import Mock

import httpx
import pytest

from backend.application.ai_runtime.contracts import CostUsage, CancellationResult, ExecutionMode, TokenBudget
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.services.ai_audit_telemetry import RequiredAuditError
from backend.integrations.ai.audit_demo import write_synthetic_private_configuration
from backend.integrations.ai.gemini_provider import GeminiAIProvider, GeminiFreeTierLabPermit, LIVE_LAB_MODELS
from backend.integrations.ai.gemini_synthetic_demo import laboratory_runtime
from backend.integrations.ai.ollama_synthetic_demo import FACTS, COMPACT_SENTENCES, SOURCE_ID


MODEL = "models/gemini-2.5-flash-lite"


def wire():
    return {"output": {**FACTS, "explanation": list(COMPACT_SENTENCES)}, "source_reference_ids": [SOURCE_ID]}


class Server:
    def __init__(self):
        self.calls = []
        self.status = 200
        self.payload = wire()
        self.text = None
        self.finish = "STOP"
        self.block = False
        self.entered = asyncio.Event()
        self.error = None
        self.quota = False
        self.pagination = False

    @property
    def generations(self):
        return [r for r in self.calls if r.method == "POST"]

    async def __call__(self, request):
        self.calls.append(request)
        assert request.url.host == "generativelanguage.googleapis.com"
        assert "key" not in request.url.params  # SDK uses a private request header.
        if request.method == "GET":
            if self.pagination and "pageToken" not in request.url.params:
                return httpx.Response(200, json={"models": [{"name": "models/text-embedding", "supportedGenerationMethods": ["embedContent"]}], "nextPageToken": "next"})
            return httpx.Response(200, json={"models": [
                {"name": MODEL, "displayName": "Synthetic mock of catalog entry", "version": "001",
                 "inputTokenLimit": 10000, "outputTokenLimit": 1024,
                 "supportedGenerationMethods": ["generateContent", "countTokens"]},
                {"name": "models/nano-banana-pro-preview", "supportedGenerationMethods": ["generateContent"]},
            ]})
        assert request.url.path.endswith(":generateContent")
        if self.error:
            raise self.error
        if self.block:
            self.entered.set()
            await asyncio.Event().wait()
        if self.status != 200:
            return httpx.Response(self.status, json={"error": {"code": self.status,
                "status": "RESOURCE_EXHAUSTED" if self.status == 429 else "FAILURE",
                "message": "synthetic-sensitive-canary", "details": [{"reason": "QUOTA_EXCEEDED_PER_DAY" if self.quota else "RATE_LIMIT"}]}})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [
            {"text": json.dumps(self.payload, ensure_ascii=False) if self.text is None else self.text}]},
            "finishReason": self.finish}], "modelVersion": "gemini-2.5-flash-lite-001",
            "usageMetadata": {"promptTokenCount": 80, "candidatesTokenCount": 120, "totalTokenCount": 200}})


@pytest.fixture
def server():
    return Server()


def provider(server, **kwargs):
    return GeminiAIProvider(api_key="synthetic-not-a-credential", transport=httpx.MockTransport(server),
                             structured_model_ids=frozenset({MODEL}), **kwargs)


async def setup(provider, tmp_path):
    if os.name == 'nt':
        from test_windows_audit_custody import fixture_dacl
        fixture_dacl(tmp_path)
    private = tmp_path / "private.json"
    write_synthetic_private_configuration(private)
    return await laboratory_runtime(provider, model_id=MODEL, private_configuration=private,
                                     audit_path=tmp_path / "synthetic-audit.sqlite")


async def execute(runtime, request, principal, model_id=MODEL):
    return await runtime.execute(request, principal=principal, provider_id="gemini", model_id=model_id,
                                 cost_bound=CostUsage(Decimal("0"), "USD", False))


@pytest.mark.asyncio
async def test_pagination_and_capability_evidence_are_not_generation_proof(server):
    server.pagination = True
    p = provider(server)
    try:
        models = await p.discover_models()
        assert [m.model_id for m in models] == [MODEL]
        assert len(server.calls) == 2 and not server.generations
        assert p.catalog_metadata[0]["generation_status"] == "NOT_TESTED"
        assert p.catalog_metadata[1]["text_candidate"] is False
        assert (await p.probe_health(MODEL)).reason_code == "CATALOG_ONLY_NOT_GENERATION_PROOF"
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_guarded_success_official_sdk_and_audit_order(server, tmp_path):
    p = provider(server)
    try:
        runtime, request, principal = await setup(p, tmp_path)
        original = p.generate
        async def checked(*args, **kwargs):
            assert runtime.sink.verify() == (request.request_id,)
            assert runtime.sink.inspect().records[0].metadata["stage"] == "INTENT"
            return await original(*args, **kwargs)
        p.generate = checked
        response = await execute(runtime, request, principal)
        assert response.structured_output["initial_wealth"] == "50000.00"
        assert response.token_usage.total_tokens == 200
        assert len(server.generations) == 1
        sent = json.loads(server.generations[0].content)
        assert "synthetic-not-a-credential" not in json.dumps(sent)
        assert sent["generationConfig"]["maxOutputTokens"] == 512
        assert not sent.get("tools")
        assert runtime.sink.inspect().records[-1].metadata["outcome"] == "SUCCEEDED"
        raw = runtime.sink._path.read_bytes()
        assert b"50000.00" not in raw and b"synthetic-not-a-credential" not in raw
    finally:
        await p.aclose()


@pytest.mark.parametrize("status,quota,code", [
    (401, False, AIErrorCode.AUTHORIZATION_DENIED), (403, False, AIErrorCode.AUTHORIZATION_DENIED),
    (404, False, AIErrorCode.MODEL_UNAVAILABLE), (429, False, AIErrorCode.RATE_LIMITED),
    (429, True, AIErrorCode.QUOTA_EXHAUSTED), (500, False, AIErrorCode.PROVIDER_UNAVAILABLE),
    (503, False, AIErrorCode.PROVIDER_OVERLOADED), (504, False, AIErrorCode.TIMEOUT),
])
@pytest.mark.asyncio
async def test_safe_errors_no_sdk_retry_or_fallback(status, quota, code, server, tmp_path):
    server.status, server.quota = status, quota
    p = provider(server)
    try:
        runtime, request, principal = await setup(p, tmp_path)
        with pytest.raises(AIContractError) as error:
            await execute(runtime, request, principal)
        assert error.value.code is code
        assert "synthetic-sensitive-canary" not in str(error.value)
        assert len(server.generations) == 1
        row = runtime.sink.inspect().records[-1].metadata
        assert row["outcome"] == "FAILED" and row["error"]["code"] == code.value
    finally:
        await p.aclose()


@pytest.mark.parametrize("failure,code", [
    ("json", AIErrorCode.OUTPUT_SCHEMA_INVALID), ("empty", AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ("truncated", AIErrorCode.OUTPUT_SCHEMA_INVALID), ("schema", AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ("values", AIErrorCode.OUTPUT_SOURCE_INVALID), ("sources", AIErrorCode.OUTPUT_SOURCE_INVALID),
    ("advice", AIErrorCode.OUTPUT_SOURCE_INVALID),
])
@pytest.mark.asyncio
async def test_output_and_financial_grounding_fail_before_success(failure, code, server, tmp_path):
    if failure == "json": server.text = "{invalid"
    elif failure == "empty": server.text = ""
    elif failure == "truncated": server.finish = "MAX_TOKENS"
    elif failure == "schema": server.payload["output"]["extra"] = "unknown"
    elif failure == "values": server.payload["output"]["initial_wealth"] = "50001.00"
    elif failure == "sources": server.payload["source_reference_ids"] = ["invented-financial-source"]
    elif failure == "advice": server.payload["output"]["explanation"] = ["Invista a 12% e fique rico."]
    p = provider(server)
    try:
        runtime, request, principal = await setup(p, tmp_path)
        with pytest.raises(AIContractError) as error:
            await execute(runtime, request, principal)
        assert error.value.code is code
        assert runtime.sink.inspect().records[-1].metadata["outcome"] == "FAILED"
        assert len(server.generations) == 1
    finally:
        await p.aclose()


@pytest.mark.parametrize("failure", ["audit", "local-only", "hybrid", "consent", "model", "cost", "tokens", "context"])
@pytest.mark.asyncio
async def test_predispatch_failures_have_zero_generation(failure, server, tmp_path, monkeypatch):
    p = provider(server)
    try:
        runtime, request, principal = await setup(p, tmp_path)
        if failure == "audit": monkeypatch.setattr(runtime.sink, "_commit", Mock(side_effect=OSError("disk")))
        elif failure == "local-only": request = replace(request, execution_mode=ExecutionMode.LOCAL_ONLY)
        elif failure == "hybrid": request = replace(request, execution_mode=ExecutionMode.HYBRID)
        elif failure == "consent": request = replace(request, remote_processing_consent=replace(request.remote_processing_consent, granted=False), execution_mode=ExecutionMode.HYBRID)
        elif failure == "cost": request = replace(request, cost_budget=replace(request.cost_budget, maximum=Decimal("1")))
        elif failure == "tokens": request = replace(request, token_budget=TokenBudget(4096, 513, 4609))
        elif failure == "context": request = replace(request, context=(replace(request.context[0], value={"real": "forbidden-canary"}),))
        with pytest.raises((AIContractError, RequiredAuditError)):
            await execute(runtime, request, principal, model_id="models/unavailable-model" if failure == "model" else MODEL)
        assert not server.generations
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_direct_generate_without_confirmed_intent_is_denied(server, tmp_path):
    p = provider(server)
    try:
        runtime, request, principal = await setup(p, tmp_path)
        with pytest.raises(AIContractError) as error:
            await p.generate(request, model_id=MODEL)
        assert error.value.code is AIErrorCode.AUTHORIZATION_DENIED
        assert not server.generations
    finally:
        await p.aclose()


@pytest.mark.parametrize("failure", ["timeout", "network", "final-audit"])
@pytest.mark.asyncio
async def test_transport_and_final_audit_failure(failure, server, tmp_path, monkeypatch):
    if failure == "timeout": server.error = httpx.ReadTimeout("raw sensitive payload")
    elif failure == "network": server.error = httpx.ConnectError("raw sensitive payload")
    p = provider(server)
    try:
        runtime, request, principal = await setup(p, tmp_path)
        if failure == "final-audit":
            original = runtime.sink.record_confirmed
            def final(event):
                if event.stage.value == "RESULT": raise OSError("disk")
                return original(event)
            monkeypatch.setattr(runtime.sink, "record_confirmed", final)
        with pytest.raises((AIContractError, RequiredAuditError)):
            await execute(runtime, request, principal)
        assert len(server.generations) == 1
        assert runtime.sink.verify() == ((request.request_id,) if failure == "final-audit" else ())
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_cancel_and_resource_closure(server, tmp_path):
    p = provider(server)
    runtime, request, principal = await setup(p, tmp_path)
    server.block = True
    task = asyncio.create_task(execute(runtime, request, principal))
    await asyncio.wait_for(server.entered.wait(), 3)
    assert await p.cancel(request.request_id) is CancellationResult.CANCELLED
    with pytest.raises(asyncio.CancelledError): await task
    assert runtime.sink.inspect().records[-1].metadata["outcome"] == "CANCELLED"
    await p.aclose()
    await p.aclose()
    assert p._http.is_closed and p._sync_http.is_closed


@pytest.mark.asyncio
async def test_live_generation_is_blocked_even_with_intent_and_free_model_catalog(server, tmp_path):
    # Construct real-network mode but substitute ONLY discovery from a mock.
    p = GeminiAIProvider(api_key="synthetic-not-a-credential", structured_model_ids=frozenset({MODEL}))
    mocked = provider(server)
    try:
        await mocked.discover_models()
        p._models = mocked._models
        async def discovery(): return p._models
        p.discover_models = discovery
        runtime, request, principal = await setup(p, tmp_path)
        with pytest.raises(AIContractError) as error:
            await execute(runtime, request, principal)
        assert error.value.code is AIErrorCode.COST_BUDGET_EXCEEDED
        assert not server.generations
        assert runtime.sink.inspect().records[-1].metadata["error"]["code"] == "COST_BUDGET_EXCEEDED"
    finally:
        await p.aclose()
        await mocked.aclose()


@pytest.mark.parametrize("status,expected", [(401, AIErrorCode.AUTHORIZATION_DENIED),
    (429, AIErrorCode.RATE_LIMITED), (503, AIErrorCode.PROVIDER_OVERLOADED)])
@pytest.mark.asyncio
async def test_catalog_errors_are_safe_and_do_not_retry(status, expected):
    calls = []
    def failed(request):
        calls.append(request)
        return httpx.Response(status, json={"error": {"code": status, "message": "sensitive-canary"}})
    p = GeminiAIProvider(api_key="synthetic-not-a-credential", transport=httpx.MockTransport(failed))
    try:
        with pytest.raises(AIContractError) as error:
            await p.discover_models()
        assert error.value.code is expected
        assert "sensitive-canary" not in str(error.value)
        assert len(calls) == 1
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_one_generation_per_model_even_after_new_request_id(server, tmp_path):
    p = provider(server)
    try:
        runtime, request, principal = await setup(p, tmp_path)
        await execute(runtime, request, principal)
        with pytest.raises(AIContractError) as error:
            await execute(runtime, replace(request, request_id="synthetic.second-attempt"), principal)
        assert error.value.code is AIErrorCode.QUOTA_EXHAUSTED
        assert len(server.generations) == 1
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_sdk_environment_cannot_redirect_credential_to_other_origin(server, monkeypatch):
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", "https://untrusted.example")
    p = provider(server)
    try:
        await p.discover_models()
        assert server.calls[0].url.host == "generativelanguage.googleapis.com"
    finally:
        await p.aclose()


def live_permit(**changes):
    values = dict(effective_key="synthetic-not-a-credential", confirmed_project="Default Gemini Project",
        owner_confirmed_key_match=True, owner_confirmed_free_tier=True,
        effective_source="ROOT_DOTENV_GEMINI_API_KEY",
        confirmation_reference="TSK-R4-E-LIVE-U1/OWNER_VISUAL_MATCH",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10))
    values.update(changes)
    return GeminiFreeTierLabPermit(**values)


@pytest.mark.parametrize("changes", [
    {"owner_confirmed_key_match": False}, {"owner_confirmed_free_tier": False},
    {"confirmed_project": "Other Project"}, {"effective_source": "GOOGLE_API_KEY"},
    {"expires_at": datetime(2020, 1, 1, tzinfo=timezone.utc)},
])
def test_live_permit_requires_specific_owner_confirmation(changes):
    with pytest.raises(AIContractError):
        live_permit(**changes)


def test_live_permit_key_binding_fixed_models_and_shared_budget():
    permit = live_permit()
    with pytest.raises(AIContractError): permit.validate("other-key", LIVE_LAB_MODELS[0])
    with pytest.raises(AIContractError): permit.validate("synthetic-not-a-credential", MODEL)
    for model_id in LIVE_LAB_MODELS:
        permit.claim("synthetic-not-a-credential", model_id)
        with pytest.raises(AIContractError): permit.claim("synthetic-not-a-credential", model_id)
    assert len(permit._attempted) == 3
    assert "synthetic-not-a-credential" not in repr(permit)


@pytest.mark.asyncio
async def test_live_permit_still_requires_durable_receipt(server, tmp_path):
    permit = live_permit()
    # Mock network remains in place; exercise the real-mode permit branch only.
    model = LIVE_LAB_MODELS[0]
    p = provider(server, live_permit=permit)
    p._simulation = False
    try:
        runtime, request, principal = await setup(p, tmp_path)
        with pytest.raises(AIContractError):
            await p.generate(request, model_id=model)
        assert not server.generations and not permit._attempted
        from backend.application.ai_runtime.registry import ModelCapabilityRegistry
        old = p._models[0]
        p._models = (replace(old, model_id=model),)
        runtime.guard.service._models = ModelCapabilityRegistry(p._models)
        runtime.guard.policy = replace(runtime.guard.policy, allowed_model_ids=frozenset({model}))
        await execute(runtime, request, principal, model_id=model)
        assert permit._attempted == {model}
        assert len(server.generations) == 1
    finally:
        await p.aclose()
