"""R5.9 P1 & P2 adversarial tests: numeric regex, ref/domain isolation, hard ceiling, and cancellation."""
from __future__ import annotations

import asyncio
import json
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx
import pytest

from backend.application.ai_runtime.audit import AIAuditEventFactory, AuditOutcome
from backend.application.ai_runtime.contracts import AICapability
from backend.application.ai_runtime.errors import AIContractError, AIErrorCode
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.ai_context_compactor import compact_advisor_context
from backend.application.services.local_ai_operational_runtime import (
    ControlledLocalAIRuntime,
    LocalAIOperationalProfile,
    _assert_grounded_numbers,
)
from backend.domain.enums.user_role import UserRole
from backend.integrations.ai.ollama_provider import OllamaAIProvider, _CAPABILITIES
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink

MODEL = "qwen3.5:4b-q4_K_M"
DIGEST = "sha256:" + "e" * 64
CHAIN_KEYS = {"r59-chain-v1": secrets.token_bytes(32)}


def _user(name: str = "Titular R59") -> UserResponseDTO:
    return UserResponseDTO(
        id=uuid4(),
        name=name,
        email=f"{uuid4().hex[:8]}@example.test",
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        last_login_at=None,
    )


def test_p1_numeric_regex_blocks_improper_equivalences_and_integer_fabrications():
    source = {
        "taxa_retirada": "0.04",
        "saldo_pequeno": "0.50 BRL",
        "top5": "68.42718904561234567890123456%",
        "limite": "4000.00 BRL",
        "valor_preciso": "12.345",
    }

    # Legitimate citations pass
    _assert_grounded_numbers(
        {
            "resumo": (
                "Taxa de retirada de 4% ao ano, limite de R$ 4.000,00 e "
                "concentração exata de 68.42718904561234567890123456%."
            )
        },
        source,
        request_id="req-ok",
    )

    # Improper monetary equivalence: 0.50 BRL must NEVER authorize R$ 50,00 or R$ 50
    for fabricated in (
        {"resumo": "Saldo de R$ 50,00 disponível."},
        {"resumo": "Saldo de R$ 50 disponível."},
        {"resumo": "Saldo de 50 BRL disponível."},
        {"resumo": "Taxa convertida indevidamente em R$ 4,00."},
        {"resumo": "Patrimônio inventado de R$ 500000."},
        {"resumo": "Patrimônio inventado de R$ 100.000."},
        {"resumo": "Patrimônio inventado de 500000 BRL."},
        {"resumo": "Valor arredondado indevidamente para 12.35."},
        {"resumo": "Percentual arredondado indevidamente para 68.43%."},
        {"resumo": "Escala alterada para 40000.00 BRL."},
    ):
        with pytest.raises(AIContractError) as exc_info:
            _assert_grounded_numbers(fabricated, source, request_id="req-bad")
        assert exc_info.value.code is AIErrorCode.OUTPUT_SOURCE_INVALID


def test_p1_domain_isolation_and_per_execution_ref_scoping():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    banking_only = {
        "month": "2026-12",
        "as_of_date": "2026-12-20",
        "state": "AVAILABLE",
        "authorized_domains": ["BANKING"],
        "available_facts": [
            {
                "code": "BUDGET_PLANNED",
                "label": "Limites cadastrados",
                "value": "5000.00 BRL",
                "source": "MONTHLY_BUDGET",
                "reference": "2026-12",
                "coverage": "DECLARED_LIMITS_ONLY",
                "href": "/budget",
            }
        ],
        "attention_points": [],
        "next_steps": [],
        "limitations": [],
        "source_reference_ids": ["MONTHLY_BUDGET:2026-12"],
        "r4b_context": None,
    }
    wealth_only = {
        "month": "2026-12",
        "as_of_date": "2026-12-20",
        "state": "AVAILABLE",
        "authorized_domains": ["WEALTH"],
        "available_facts": [
            {
                "code": "OBSERVED_PORTFOLIO_SUBTOTAL",
                "label": "Subtotal informado da carteira (MyProfit)",
                "value": "250000.00 BRL",
                "source": "OBSERVED_COMPOSITION",
                "reference": "2026-12-18",
                "coverage": "SOURCE_OBSERVED",
                "href": "/wealth/allocation",
            }
        ],
        "attention_points": [],
        "next_steps": [],
        "limitations": [],
        "source_reference_ids": ["OBSERVED_COMPOSITION:2026-12-18"],
        "r4b_context": None,
    }

    b_bundle = compact_advisor_context(banking_only, now=now)
    w_bundle = compact_advisor_context(wealth_only, now=now)

    # Both independently allocate R1, strictly scoped to their own execution and domain
    assert b_bundle.ref_map.resolve_to_canonical(["R1"]) == ["MONTHLY_BUDGET:2026-12"]
    assert w_bundle.ref_map.resolve_to_canonical(["R1"]) == ["OBSERVED_COMPOSITION:2026-12-18"]
    assert "OBSERVED_COMPOSITION" not in json.dumps(b_bundle.localized_context)
    assert "MONTHLY_BUDGET" not in json.dumps(w_bundle.localized_context)
    # Nonexistent or cross-domain canonical IDs never resolve
    assert b_bundle.ref_map.resolve_to_canonical(["R99", "OBSERVED_COMPOSITION:2026-12-18"]) == []


@pytest.mark.asyncio
async def test_p2_cancellation_records_cancelled_result_releases_semaphore_and_does_not_claim_gpu_stop(
    tmp_path,
):
    # Provider explicitly does NOT claim GPU cancellation capability
    assert AICapability.CANCELLATION not in _CAPABILITIES

    chat_started = asyncio.Event()
    release_stream = asyncio.Event()

    async def slow_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.25"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": MODEL,
                            "digest": DIGEST,
                            "capabilities": ["completion"],
                            "details": {"context_length": 8192, "parameter_size": "4.2B", "quantization_level": "Q4_K_M"},
                        }
                    ]
                },
            )
        if request.url.path == "/api/show":
            return httpx.Response(
                200,
                json={"capabilities": ["completion", "thinking"], "thinking": {"values": [True, False]}},
            )
        if request.url.path == "/api/chat":
            if not chat_started.is_set():
                chat_started.set()
                await release_stream.wait()
            body = json.loads(request.content.decode("utf-8"))
            user_msg = json.loads(body["messages"][1]["content"])
            src_ids = [s["reference_id"] for s in user_msg["sources"]]
            out = {
                "resumo": "Orçamento de 5000.00 BRL verificado.",
                "pontos_de_atencao": [],
                "limitacoes": [],
                "proximos_passos": [],
            }
            ndjson = json.dumps(
                {
                    "model": MODEL,
                    "message": {"role": "assistant", "content": json.dumps({"output": out, "source_reference_ids": src_ids})},
                    "done": True,
                    "done_reason": "stop",
                    "prompt_eval_count": 300,
                    "eval_count": 60,
                    "eval_duration": 500_000_000,
                }
            ) + "\n"
            return httpx.Response(200, content=ndjson.encode("utf-8"))
        return httpx.Response(404)

    audit_path = tmp_path / "r59-cancel.sqlite"
    sink = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r59-chain-v1", create=True)
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r59-scope-v1")
    provider = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(slow_handler),
    )
    runtime = ControlledLocalAIRuntime(
        profile=LocalAIOperationalProfile(r4_gate_open=True, ollama_execution_enabled=True, timeout_seconds=60),
        provider=provider,
        audit_sink=sink,
        event_factory=factory,
    )
    advisor = {
        "month": "2026-12",
        "as_of_date": "2026-12-20",
        "state": "AVAILABLE",
        "authorized_domains": ["BANKING"],
        "available_facts": [
            {"code": "BUDGET_PLANNED", "label": "Limites", "value": "5000.00 BRL", "source": "MONTHLY_BUDGET", "reference": "2026-12", "coverage": "DECLARED_LIMITS_ONLY", "href": "/budget"}
        ],
        "attention_points": [],
        "next_steps": [],
        "limitations": [],
        "source_reference_ids": ["MONTHLY_BUDGET:2026-12"],
        "r4b_context": None,
    }
    principal = _user()

    # Start task and cancel mid-flight (simulating client AbortController disconnect)
    task = asyncio.create_task(runtime.narrate_advisor_with_fallback(advisor, principal=principal))
    await asyncio.wait_for(chat_started.wait(), timeout=5.0)
    task.cancel()
    try:
        cancelled_res = await task
    except asyncio.CancelledError:
        cancelled_res = None
    if cancelled_res is not None:
        assert cancelled_res["llm_used"] is False
        assert cancelled_res["fallback_used"] is True
        assert cancelled_res["fallback_reason"] == AIErrorCode.CANCELLED.value

    # Audit MUST contain paired INTENT + RESULT(CANCELLED), zero orphaned intents, valid HMAC chain
    assert sink.verify() == ()
    inspected = sink.inspect()
    assert len(inspected.records) == 2
    assert inspected.unresolved_request_ids == ()
    assert inspected.records[1].metadata["outcome"] == AuditOutcome.CANCELLED.value

    # Semaphore MUST have been released: a subsequent request runs immediately and succeeds
    release_stream.set()
    res = await runtime.narrate_advisor_with_fallback(advisor, principal=principal)
    assert res["llm_used"] is True
    assert sink.verify() == ()
    assert len(sink.inspect().records) == 4
    await provider.aclose()


@pytest.mark.asyncio
async def test_p1_hard_total_ceiling_bounds_wait_plus_inference(tmp_path):
    """Hard total timeout ceiling must count concurrency wait against remaining inference budget."""
    audit_path = tmp_path / "r59-ceiling.sqlite"
    sink = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r59-chain-v1", create=True)
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r59-scope-v1")

    # Simulate clock advancing 2s while waiting on semaphore with a 2s hard ceiling
    base = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    ticks = iter([base, base, base + timedelta(seconds=3), base + timedelta(seconds=3)])

    def fake_clock() -> datetime:
        return next(ticks, base + timedelta(seconds=3))

    provider = OllamaAIProvider(
        cloud_disabled=True,
        context_tokens=8192,
        max_output_tokens=2048,
        transport=httpx.MockTransport(lambda req: httpx.Response(503)),
    )
    runtime = ControlledLocalAIRuntime(
        profile=LocalAIOperationalProfile(r4_gate_open=True, ollama_execution_enabled=True, timeout_seconds=2),
        provider=provider,
        audit_sink=sink,
        event_factory=factory,
        clock=fake_clock,
    )
    advisor = {
        "month": "2026-12",
        "as_of_date": "2026-12-20",
        "state": "AVAILABLE",
        "authorized_domains": ["BANKING"],
        "available_facts": [],
        "attention_points": [],
        "next_steps": [],
        "limitations": [],
        "source_reference_ids": [],
        "r4b_context": None,
    }
    res = await runtime.narrate_advisor_with_fallback(advisor, principal=_user())
    assert res["llm_used"] is False
    assert res["fallback_used"] is True
    assert res["fallback_reason"] == AIErrorCode.TIMEOUT.value
    await provider.aclose()
