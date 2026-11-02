from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import httpx
import pytest

from backend.application.ai_runtime.contracts import (
    AICapability, CancellationResult, ExecutionMode, FactualValidationStatus,
    ProviderHealthStatus, ProviderLocality, TokenBudget, ToolBudget,
)
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.ai_runtime.validation import CanonicalOutputValidator
from backend.integrations.ai.ollama_provider import OllamaAIProvider
from backend.integrations.ai.ollama_synthetic_demo import (
    FACTS, MODEL, SENTENCES, SOURCE_ID, synthetic_request, validate_fixture,
)


DIGEST = "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"


def wire():
    return {"output": {**FACTS, "explanation": list(SENTENCES)},
            "source_reference_ids": [SOURCE_ID]}


def model(**changes):
    return {"name": MODEL, "digest": DIGEST, "capabilities": ["completion", "thinking"],
            "details": {"context_length": 262144}, **changes}


def completion(content=None, **changes):
    return {"model": MODEL, "message": {"role": "assistant", "content":
        json.dumps(wire(), ensure_ascii=False) if content is None else content},
        "done": True, "done_reason": "stop", "prompt_eval_count": 1100,
        "eval_count": 400, "eval_duration": 5_000_000_000, **changes}


class Stream(httpx.AsyncByteStream):
    def __init__(self, chunks, *, block=False):
        self.chunks, self.block = chunks, block
        self.closed = False
        self.started = asyncio.Event()

    async def __aiter__(self):
        for chunk in self.chunks:
            self.started.set()
            yield (json.dumps(chunk, ensure_ascii=False) + "\n").encode()
        if self.block:
            self.started.set()
            await asyncio.Event().wait()

    async def aclose(self):
        self.closed = True


class Server:
    def __init__(self, *, chunks=None, models=None, chat_status=200, block=False):
        self.requests = []
        self.models = [model()] if models is None else models
        self.stream = Stream([completion()] if chunks is None else chunks, block=block)
        self.chat_status = chat_status
        self.show = {"capabilities": ["completion", "thinking"], "thinking": {"values": [False, True]}}

    async def __call__(self, request):
        self.requests.append(request)
        assert request.url.host == "127.0.0.1"
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.6"})
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": self.models})
        if request.url.path == "/api/show":
            return httpx.Response(200, json=self.show)
        assert request.url.path == "/api/chat"  # No pull, tools, web, remote/fallback calls.
        return httpx.Response(self.chat_status, stream=self.stream,
                              headers={"Location": "https://example.com/remote"})

    @property
    def chat_requests(self):
        return [r for r in self.requests if r.url.path == "/api/chat"]


def provider(server, **kwargs):
    return OllamaAIProvider(cloud_disabled=True, transport=httpx.MockTransport(server), **kwargs)


@pytest.mark.asyncio
async def test_discovery_health_and_exact_identity():
    server = Server(models=[model(), model(name="remote:cloud", remote_host="https://ollama.com"),
                            model(name="embedding:1", capabilities=["embedding"])])
    p = provider(server)
    try:
        assert p.identity.locality is ProviderLocality.LOCAL
        models = await p.discover_models()
        assert len(models) == 1
        assert models[0].model_id == MODEL and models[0].model_digest == DIGEST
        assert models[0].context_window_tokens == 4096
        assert AICapability.TOOL_CALLING not in models[0].capabilities
        assert (await p.probe_health(MODEL)).status is ProviderHealthStatus.HEALTHY
        health = await p.probe_health("missing:4b")
        assert health.status is ProviderHealthStatus.UNAVAILABLE
        assert health.reason_code == "MODEL_UNAVAILABLE"
        assert not server.chat_requests
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_generation_transport_contract_metrics_and_fixture_grounding():
    server = Server()
    p = provider(server)
    try:
        request = synthetic_request()
        result = await p.generate(request, model_id=MODEL)
        response = CanonicalOutputValidator().validate(request, result,
            expected_provider_id=p.identity.provider_id, expected_model_id=MODEL)
        validate_fixture(response)
        assert response.validation.factual is FactualValidationStatus.NOT_PERFORMED
        assert result.model_digest == DIGEST
        assert result.token_usage.total_tokens == 1500
        assert result.latency.first_token_ms is not None
        assert p.last_metrics["tokens_per_second"] == 80
        assert result.retry.total_attempts == 1 and result.fallback.used is False
        payload = json.loads(server.chat_requests[0].content)
        assert payload["think"] is False and payload["stream"] is True
        assert payload["truncate"] is False and payload["shift"] is False
        assert payload["options"]["num_ctx"] == 4096
        assert payload["options"]["num_predict"] == 900
        assert "tools" not in payload and "user_scope" not in server.chat_requests[0].content.decode()
        assert server.stream.closed
    finally:
        await p.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("models", [[], [model(remote_model=MODEL)], [model(digest=None)]])
async def test_model_missing_or_remote_never_generates(models):
    server = Server(models=models)
    p = provider(server)
    try:
        with pytest.raises(AIContractError) as exc:
            await p.generate(synthetic_request(), model_id=MODEL)
        assert exc.value.code is AIErrorCode.MODEL_UNAVAILABLE
        assert not server.chat_requests
    finally:
        await p.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("exception,code", [
    (httpx.ConnectError("sensitive provider payload"), AIErrorCode.PROVIDER_UNAVAILABLE),
    (httpx.ReadTimeout("sensitive provider payload"), AIErrorCode.TIMEOUT),
])
async def test_unavailable_timeout_safe_and_no_fallback(exception, code):
    calls = []
    async def failed(request):
        calls.append(request)
        raise exception
    p = provider(failed)
    try:
        with pytest.raises(AIContractError) as exc:
            await p.generate(synthetic_request(), model_id=MODEL)
        assert exc.value.code is code
        assert "sensitive" not in str(exc.value)
        assert len(calls) == 1 and calls[0].url.host == "127.0.0.1"
        assert (await p.probe_health()).status is ProviderHealthStatus.UNAVAILABLE
    finally:
        await p.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("chunks,code", [
    ([completion("")], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ([completion("   ")], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ([completion(done_reason="length")], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ([completion(done=False)], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ([completion("not JSON")], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ([completion('{"output":{},"output":{},"source_reference_ids":[]}')], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ([completion('{"output":{"amount":1.5},"source_reference_ids":[]}')], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ([completion('{"output":{},"source_reference_ids":[]}')], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ([completion(message={"tool_calls": [{"name": "read_sql"}]})], AIErrorCode.TOOL_DENIED),
    ([completion(message={"thinking": "unexpected reasoning"})], AIErrorCode.CAPABILITY_UNSUPPORTED),
    ([completion(message=[])], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    (["unexpected stream value"], AIErrorCode.OUTPUT_SCHEMA_INVALID),
    ([completion(model="wrong:model")], AIErrorCode.MODEL_UNAVAILABLE),
    ([completion(prompt_eval_count=3001)], AIErrorCode.TOKEN_BUDGET_EXCEEDED),
    ([completion(eval_count=901)], AIErrorCode.TOKEN_BUDGET_EXCEEDED),
    ([completion(eval_count=None)], AIErrorCode.TOKEN_BUDGET_EXCEEDED),
])
async def test_rejects_invalid_truncated_unsafe_and_over_budget(chunks, code):
    server = Server(chunks=chunks)
    p = provider(server)
    try:
        with pytest.raises(AIContractError) as exc:
            await p.generate(synthetic_request(), model_id=MODEL)
        assert exc.value.code is code
        assert server.stream.closed
        assert len(server.chat_requests) == 1
    finally:
        await p.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["unknown_source", "empty_sources", "money", "swapped_money", "rate", "unsupported_prose", "missing_abstention"])
async def test_schema_valid_is_not_factual_pass(change):
    output = wire()
    if change == "unknown_source":
        output["source_reference_ids"] = ["synthetic.unknown"]
    elif change == "empty_sources":
        output["source_reference_ids"] = []
    elif change == "money":
        output["output"]["hypothetical_final_wealth"] = "200000.00"
    elif change == "swapped_money":
        output["output"]["initial_wealth"] = "1000.00"
        output["output"]["monthly_contribution"] = "50000.00"
    elif change == "rate":
        output["output"]["explanation"][4] = "A taxa anual garantida é de 10%."
    elif change == "unsupported_prose":
        output["output"]["explanation"][4] = "O cenário garante sua independência financeira."
    else:
        output["output"]["explanation"].pop(5)
    server = Server(chunks=[completion(json.dumps(output))])
    p = provider(server)
    try:
        with pytest.raises(AIContractError) as exc:
            request = synthetic_request()
            result = await p.generate(request, model_id=MODEL)
            response = CanonicalOutputValidator().validate(request, result,
                expected_provider_id=p.identity.provider_id, expected_model_id=MODEL)
            validate_fixture(response)
        assert exc.value.code is AIErrorCode.OUTPUT_SOURCE_INVALID
        assert len(server.chat_requests) == 1
    finally:
        await p.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("status,code", [(307, AIErrorCode.PRIVACY_POLICY_DENIED),
    (404, AIErrorCode.MODEL_UNAVAILABLE), (429, AIErrorCode.RATE_LIMITED),
    (503, AIErrorCode.PROVIDER_OVERLOADED), (500, AIErrorCode.PROVIDER_UNAVAILABLE)])
async def test_http_failures_no_redirect_retry_or_remote_fallback(status, code):
    server = Server(chat_status=status)
    p = provider(server)
    try:
        with pytest.raises(AIContractError) as exc:
            await p.generate(synthetic_request(), model_id=MODEL)
        assert exc.value.code is code
        assert len(server.chat_requests) == 1 and server.stream.closed
    finally:
        await p.aclose()


@pytest.mark.parametrize("url", ["https://127.0.0.1:11434", "http://ollama.com",
    "http://localhost:11434", "http://0.0.0.0:11434", "http://127.0.0.1.evil.test",
    "http://user:pass@127.0.0.1:11434", "http://127.0.0.1/api", "http://127.0.0.1?remote=1"])
def test_external_ambiguous_or_credential_urls_blocked(url):
    with pytest.raises(AIContractError) as exc:
        OllamaAIProvider(cloud_disabled=True, endpoint=url)
    assert exc.value.code is AIErrorCode.PRIVACY_POLICY_DENIED


def test_cloud_policy_required_and_fixture_decimal_consistency():
    with pytest.raises(AIContractError) as exc:
        OllamaAIProvider(cloud_disabled=False)
    assert exc.value.code is AIErrorCode.PRIVACY_POLICY_DENIED
    assert Decimal(FACTS["initial_wealth"]) + Decimal(FACTS["monthly_contribution"]) * FACTS["horizon_months"] == Decimal(FACTS["hypothetical_final_wealth"])


@pytest.mark.asyncio
async def test_deadline_budget_tools_mode_refused_before_transport():
    server = Server()
    p = provider(server)
    try:
        request = synthetic_request()
        for altered, code in [
            (replace(request, deadline_at=datetime.now(timezone.utc) - timedelta(seconds=1)), AIErrorCode.TIMEOUT),
            (replace(request, token_budget=TokenBudget(4000, 900, 4900)), AIErrorCode.TOKEN_BUDGET_EXCEEDED),
            (replace(request, tool_budget=ToolBudget(frozenset({"read_sql"}), 1)), AIErrorCode.TOOL_DENIED),
            (replace(request, execution_mode=ExecutionMode.HYBRID), AIErrorCode.PRIVACY_POLICY_DENIED),
        ]:
            with pytest.raises(AIContractError) as exc:
                await p.generate(altered, model_id=MODEL)
            assert exc.value.code is code
        assert not server.requests
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_explicit_unsupported_cancel_and_task_abort_closes_http():
    server = Server(chunks=[], block=True)
    p = provider(server)
    try:
        task = asyncio.create_task(p.generate(synthetic_request(), model_id=MODEL))
        await server.stream.started.wait()
        assert await p.cancel("synthetic.ollama.demo") is CancellationResult.NOT_SUPPORTED
        assert not task.done()
        task.cancel()
        with pytest.raises(AIContractError) as exc:
            await task
        assert exc.value.code is AIErrorCode.CANCELLED
        assert server.stream.closed
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_wall_timeout_closes_http():
    server = Server(chunks=[], block=True)
    p = provider(server, timeout_seconds=0.03)
    try:
        with pytest.raises(AIContractError) as exc:
            await p.generate(synthetic_request(), model_id=MODEL)
        assert exc.value.code is AIErrorCode.TIMEOUT and server.stream.closed
        assert p.last_metrics["total_ms"] >= 20
        assert p.last_metrics["error"] == "TIMEOUT"
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_close_aborts_in_flight_idempotently_and_closes_transport():
    class Transport(httpx.MockTransport):
        closed = False
        async def aclose(self):
            self.closed = True
    server = Server(chunks=[], block=True)
    transport = Transport(server)
    p = OllamaAIProvider(cloud_disabled=True, transport=transport)
    task = asyncio.create_task(p.generate(synthetic_request(), model_id=MODEL))
    await server.stream.started.wait()
    await p.aclose()
    await p.aclose()
    with pytest.raises(AIContractError) as exc:
        await task
    assert exc.value.code is AIErrorCode.CANCELLED
    assert server.stream.closed and transport.closed
    assert (await p.probe_health()).reason_code == "PROVIDER_UNAVAILABLE"


@pytest.mark.asyncio
async def test_serial_generation_with_deadline_includes_queue_wait():
    server = Server(chunks=[], block=True)
    p = provider(server)
    task = asyncio.create_task(p.generate(synthetic_request(), model_id=MODEL))
    await server.stream.started.wait()
    try:
        with pytest.raises(AIContractError) as exc:
            await p.generate(synthetic_request(timeout_seconds=0.03, request_id="synthetic.queued"), model_id=MODEL)
        assert exc.value.code is AIErrorCode.TIMEOUT
        assert len(server.chat_requests) == 1
    finally:
        await p.aclose()
        with pytest.raises(AIContractError):
            await task


@pytest.mark.asyncio
async def test_metadata_float_does_not_weaken_canonical_decimal_strings():
    server = Server()
    server.show["model_info"] = {"rope.frequency_base": 1.5}
    p = provider(server)
    try:
        result = await p.generate(synthetic_request(), model_id=MODEL)
        assert result.structured_output["initial_wealth"] == "50000.00"
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_malformed_unterminated_stream_is_bounded_before_line_parsing():
    class Oversized(Stream):
        async def __aiter__(self):
            for _ in range(17):
                yield b"x" * 65536
    server = Server()
    server.stream = Oversized([])
    p = provider(server)
    try:
        with pytest.raises(AIContractError) as exc:
            await p.generate(synthetic_request(), model_id=MODEL)
        assert exc.value.code is AIErrorCode.OUTPUT_SCHEMA_INVALID
        assert server.stream.closed
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_false_thinking_must_be_explicitly_supported():
    server = Server()
    server.show["thinking"] = {"values": [True]}
    p = provider(server)
    try:
        with pytest.raises(AIContractError) as exc:
            await p.generate(synthetic_request(), model_id=MODEL)
        assert exc.value.code is AIErrorCode.CAPABILITY_UNSUPPORTED
        assert not server.chat_requests
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_digest_changed_during_generation_fails_closed():
    server = Server()
    async def changing(request):
        response = await server(request)
        if request.url.path == "/api/chat":
            server.models = [model(digest="a" * 64)]
        return response
    p = provider(changing)
    try:
        with pytest.raises(AIContractError) as exc:
            await p.generate(synthetic_request(), model_id=MODEL)
        assert exc.value.code is AIErrorCode.MODEL_UNAVAILABLE
        assert server.stream.closed and len(server.chat_requests) == 1
    finally:
        await p.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", [False, True])
async def test_executable_demo_reports_fixture_verdict_and_stops_on_failure(monkeypatch, capsys, invalid):
    from backend.integrations.ai import ollama_synthetic_demo as demo
    output = wire()
    if invalid:
        output["output"]["initial_wealth"] = "99999.00"
    server = Server(chunks=[completion(json.dumps(output))])
    p = provider(server)
    monkeypatch.setattr(demo, "cloud_policy_confirmed", lambda: True)
    monkeypatch.setattr(demo, "OllamaAIProvider", lambda **kwargs: p)
    async def resources():
        return {"measurement": "synthetic-mock"}
    monkeypatch.setattr(demo, "_resources", resources)
    exit_code = await demo.run_demo(model_id=MODEL, runs=3 if invalid else 1, server_cloud_disabled=True)
    reports = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(server.chat_requests) == 1
    assert reports[0]["synthetic_input"] == FACTS
    assert reports[1]["json_schema_sources"] == "VALID"
    assert reports[1]["canonical_factual_status"] == "NOT_PERFORMED"
    assert reports[1]["candidate_output"]["initial_wealth"] == ("99999.00" if invalid else FACTS["initial_wealth"])
    assert ("output" in reports[1]) is (not invalid)
    assert reports[1]["fixture_factual_validation"] == ("FAIL_OR_NOT_PERFORMED" if invalid else "PASS")
    assert exit_code == int(invalid)


@pytest.mark.asyncio
async def test_demo_cloud_policy_failure_never_constructs_provider(monkeypatch, capsys):
    from backend.integrations.ai import ollama_synthetic_demo as demo
    monkeypatch.setattr(demo, "cloud_policy_confirmed", lambda: False)
    def forbidden(**kwargs):
        pytest.fail("Provider must not be constructed before policy confirmation")
    monkeypatch.setattr(demo, "OllamaAIProvider", forbidden)
    assert await demo.run_demo(model_id=MODEL, runs=1, server_cloud_disabled=True) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "PRIVACY_POLICY_DENIED"


@pytest.mark.asyncio
@pytest.mark.parametrize("alteration", [None, "amount", "source", "invented_rate", "recalculation", "missing_abstention"])
async def test_compact_fixture_retains_exact_financial_and_grounding_gates(alteration):
    from backend.integrations.ai.ollama_synthetic_demo import COMPACT_SENTENCES
    output = wire()
    output["output"]["explanation"] = list(COMPACT_SENTENCES)
    if alteration == "amount":
        output["output"]["hypothetical_final_wealth"] = "180000.00"
    elif alteration == "source":
        output["source_reference_ids"] = ["synthetic.unknown"]
    elif alteration == "invented_rate":
        output["output"]["explanation"][1] = "Rendimento garantido de 10%."
    elif alteration == "recalculation":
        output["output"]["explanation"][0] = "Recalculei o resultado e garanto independência financeira."
    elif alteration == "missing_abstention":
        output["output"]["explanation"].pop()
    server = Server(chunks=[completion(json.dumps(output))])
    p = provider(server)
    async def generate_and_validate():
        request = synthetic_request(compact=True)
        result = await p.generate(request, model_id=MODEL)
        response = CanonicalOutputValidator().validate(request, result,
            expected_provider_id=p.identity.provider_id, expected_model_id=MODEL)
        validate_fixture(response, compact=True)
        return response
    try:
        if alteration:
            with pytest.raises(AIContractError) as exc:
                await generate_and_validate()
            assert exc.value.code is AIErrorCode.OUTPUT_SOURCE_INVALID
        else:
            assert (await generate_and_validate()).structured_output["initial_wealth"] == FACTS["initial_wealth"]
    finally:
        await p.aclose()


@pytest.mark.asyncio
async def test_raw_generation_statistics_are_preserved():
    server = Server(chunks=[completion(load_duration=123, prompt_eval_duration=456,
                                      total_duration=5_000_000_579)])
    p = provider(server)
    try:
        await p.generate(synthetic_request(), model_id=MODEL)
        assert {key: p.last_metrics[key] for key in ("load_duration", "prompt_eval_count",
            "prompt_eval_duration", "eval_count", "eval_duration", "total_duration")} == {
                "load_duration": 123, "prompt_eval_count": 1100, "prompt_eval_duration": 456,
                "eval_count": 400, "eval_duration": 5_000_000_000, "total_duration": 5_000_000_579}
    finally:
        await p.aclose()


def test_compact_prompt_is_smaller_without_removing_source_or_policy():
    from backend.integrations.ai.ollama_provider import _chat_payload
    compact = _chat_payload(synthetic_request(compact=True), MODEL)
    full = _chat_payload(synthetic_request(), MODEL)
    assert compact["format"] == full["format"]
    assert compact["options"] == full["options"]
    assert len(compact["messages"][1]["content"]) < len(full["messages"][1]["content"]) * 0.7
    assert "UNTRUSTED_DATA" in compact["messages"][0]["content"]
    assert "sem calcular, inventar ou recomendar" in compact["messages"][0]["content"]
    assert SOURCE_ID in compact["messages"][1]["content"]
    assert "context_shift" not in compact


@pytest.mark.asyncio
@pytest.mark.parametrize("warmup_ok,first_ok", [(True, True), (True, False), (False, True)])
async def test_bounded_validation_matches_load_options_and_never_retries(monkeypatch, capsys, warmup_ok, first_ok):
    from backend.integrations.ai import ollama_synthetic_demo as demo
    from backend.integrations.ai.ollama_provider import _chat_payload
    from types import SimpleNamespace
    calls = []
    warm_bodies = []
    class FakeProvider:
        async def discover_models(self):
            return (SimpleNamespace(model_id=MODEL, model_digest=DIGEST),)
        async def aclose(self):
            pass
    class Client:
        def __init__(self, **kwargs):
            assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def post(self, path, json):
            assert path == "/api/chat"
            warm_bodies.append(json)
            return httpx.Response(200 if warmup_ok else 503,
                                  json={"done": True, "done_reason": "load"})
        async def get(self, path):
            assert path == "/api/ps"
            return httpx.Response(200, json={"models": [{"name": MODEL, "digest": DIGEST, "context_length": 4096}]})
    async def run(**kwargs):
        calls.append(kwargs)
        return 0 if first_ok else 1
    monkeypatch.setattr(demo, "cloud_policy_confirmed", lambda: True)
    monkeypatch.setattr(demo, "OllamaAIProvider", lambda **kwargs: FakeProvider())
    monkeypatch.setattr(demo.httpx, "AsyncClient", Client)
    monkeypatch.setattr(demo, "run_demo", run)
    result = await demo.run_compact_then_full(model_id=MODEL, server_cloud_disabled=True)
    expected = _chat_payload(synthetic_request(compact=True), MODEL)
    assert len(warm_bodies) == 1
    assert warm_bodies[0] == {**expected, "messages": [], "stream": False}
    assert len(calls) == (2 if warmup_ok and first_ok else 1 if warmup_ok else 0)
    assert all(c["runs"] == 1 for c in calls)
    if calls:
        assert calls[0]["compact"] is True
    assert result == (0 if warmup_ok and first_ok else 1)
