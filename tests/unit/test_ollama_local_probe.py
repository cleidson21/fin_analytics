"""Synthetic loopback tests for local Ollama diagnostic probe (never touches real runtime)."""
from __future__ import annotations

import json

import httpx
import pytest

from backend.application.services.ollama_local_probe import (
    PRIORITY_MODEL_ID,
    probe_local_ollama,
    validate_loopback_ollama_endpoint,
)


def _mock_transport(handler) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


def _qwen_tags_handler(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/api/version":
        return httpx.Response(200, json={"version": "0.40.6"})
    if request.url.path == "/api/tags":
        return httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "qwen3.5:4b-q4_K_M",
                        "digest": "sha256:" + "a" * 64,
                        "details": {
                            "family": "qwen3",
                            "parameter_size": "4B",
                            "quantization_level": "Q4_K_M",
                        },
                    },
                    {
                        "name": "remote-cloud",
                        "remote_host": "https://cloud.example.test",
                        "digest": "sha256:" + "b" * 64,
                    },
                ]
            },
        )
    return httpx.Response(404)


@pytest.mark.asyncio
async def test_probe_identifies_service_models_and_priority_qwen_without_running_inference():
    result = await probe_local_ollama(
        endpoint="http://127.0.0.1:11434",
        local_flag_enabled=False,
        transport=_mock_transport(_qwen_tags_handler),
    )
    assert result["probe_state"] == "SERVICE_FOUND_MODELS_IDENTIFIED"
    assert result["service_available"] is True
    assert result["model_installed"] is True
    assert result["configured_policy_state"] == "EXECUTION_SUSPENDED"
    assert result["execution_policy_state"] == "EXECUTION_SUSPENDED"
    assert result["inference_authorization"]["authorized"] is False
    assert result["inference_authorization"]["state"] == "BLOCKED_BY_GATES"
    assert "R4_GATE_CLOSED" in result["inference_authorization"]["unmet_requirements"]
    assert "DURABLE_AUDIT_NOT_PROVISIONED" in result["inference_authorization"]["unmet_requirements"]
    assert result["service_version"] == "0.40.6"
    assert result["model_count"] == 1
    assert result["models"][0]["model_id"] == "qwen3.5:4b-q4_K_M"
    assert result["priority_model"] == {
        "id": PRIORITY_MODEL_ID,
        "label": "Qwen 3.5 4B",
        "detected": True,
        "matched_model_id": "qwen3.5:4b-q4_K_M",
    }
    assert result["inference_executed"] is False
    assert result["redirect_blocked"] is False


@pytest.mark.asyncio
async def test_isolated_flag_never_grants_execution_authorized_without_gates_and_model():
    def empty_tags(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.6"})
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": []})
        return httpx.Response(404)

    # Isolated local flag enabled without R4/audit/model MUST NOT claim EXECUTION_AUTHORIZED
    result_no_model = await probe_local_ollama(
        endpoint="http://[::1]:11434",
        local_flag_enabled=True,
        r4_gate_open=False,
        durable_audit_ready=False,
        transport=_mock_transport(empty_tags),
    )
    assert result_no_model["probe_state"] == "SERVICE_FOUND"
    assert result_no_model["service_available"] is True
    assert result_no_model["model_installed"] is False
    assert result_no_model["configured_policy_state"] == "LOCAL_FLAG_ENABLED"
    assert result_no_model["execution_policy_state"] == "POLICY_ENABLED_GATES_CLOSED"
    assert result_no_model["inference_authorization"]["authorized"] is False
    assert set(result_no_model["inference_authorization"]["unmet_requirements"]) == {
        "R4_GATE_CLOSED",
        "DURABLE_AUDIT_NOT_PROVISIONED",
        "PRIORITY_MODEL_NOT_INSTALLED",
    }
    assert result_no_model["reason"] == "NO_LOCAL_MODELS_INSTALLED"

    # Even with Qwen installed AND local flag enabled, closed R4/audit still blocks authorization
    result_with_model_gates_closed = await probe_local_ollama(
        endpoint="http://127.0.0.1:11434",
        local_flag_enabled=True,
        r4_gate_open=False,
        durable_audit_ready=False,
        transport=_mock_transport(_qwen_tags_handler),
    )
    assert result_with_model_gates_closed["execution_policy_state"] == "POLICY_ENABLED_GATES_CLOSED"
    assert result_with_model_gates_closed["inference_authorization"]["authorized"] is False

    # Only when ALL prerequisites hold simultaneously does effective authorization become true
    result_all_open = await probe_local_ollama(
        endpoint="http://127.0.0.1:11434",
        local_flag_enabled=True,
        r4_gate_open=True,
        durable_audit_ready=True,
        transport=_mock_transport(_qwen_tags_handler),
    )
    assert result_all_open["execution_policy_state"] == "EXECUTION_AUTHORIZED"
    assert result_all_open["inference_authorization"]["authorized"] is True
    assert result_all_open["inference_authorization"]["unmet_requirements"] == []
    assert result_all_open["inference_executed"] is False


@pytest.mark.asyncio
async def test_probe_rejects_redirects_arbitrary_urls_oversized_responses_and_connection_errors():
    for bad in (
        "http://example.com:11434",
        "https://127.0.0.1:11434",
        "http://user:pass@127.0.0.1:11434",
        "http://127.0.0.1:11434/api/tags",
        "http://127.0.0.1:11434?x=1",
    ):
        with pytest.raises(ValueError):
            validate_loopback_ollama_endpoint(bad)
        res = await probe_local_ollama(endpoint=bad)
        assert res["probe_state"] == "MISCONFIGURED_ENDPOINT"
        assert res["service_available"] is False

    redirect_res = await probe_local_ollama(
        endpoint="http://127.0.0.1:11434",
        transport=_mock_transport(
            lambda req: httpx.Response(302, headers={"Location": "http://evil.example.test"})
        ),
    )
    assert redirect_res["probe_state"] == "SERVICE_UNAVAILABLE"
    assert redirect_res["redirect_blocked"] is True
    assert redirect_res["reason"] == "REDIRECT_BLOCKED"

    huge_payload = json.dumps({"version": "0.40.6", "pad": "x" * (140 * 1024)}).encode()
    oversized_res = await probe_local_ollama(
        endpoint="http://127.0.0.1:11434",
        transport=_mock_transport(lambda req: httpx.Response(200, content=huge_payload)),
    )
    assert oversized_res["probe_state"] == "SERVICE_UNAVAILABLE"
    assert oversized_res["reason"] == "RESPONSE_TOO_LARGE"

    def fail_connect(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    unavailable_res = await probe_local_ollama(
        endpoint="http://127.0.0.1:11434",
        transport=_mock_transport(fail_connect),
    )
    assert unavailable_res["probe_state"] == "SERVICE_UNAVAILABLE"
    assert unavailable_res["reason"] == "CONNECTION_UNAVAILABLE"
