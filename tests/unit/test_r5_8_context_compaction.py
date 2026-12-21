"""R5.8 unit & integration tests for deterministic AI context compaction and short verifiable refs."""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from uuid import uuid4

import httpx
import pytest

from backend.application.ai_runtime.audit import AIAuditEventFactory
from backend.application.ai_runtime.contracts import CertifiedSourceReference
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.domain.enums.user_role import UserRole
from backend.application.services.ai_context_compactor import (
    analyze_payload_tokens,
    compact_advisor_context,
    compact_copilot_context,
)
from backend.application.services.local_ai_operational_runtime import (
    ControlledLocalAIRuntime,
    LocalAIOperationalProfile,
)
from backend.integrations.ai.ollama_provider import OllamaAIProvider
from backend.integrations.ai.sqlite_audit import SQLiteDemoAuditSink

MODEL = "qwen3.5:4b-q4_K_M"
DIGEST = "sha256:" + "d" * 64
CHAIN_KEYS = {"r58-chain-v1": secrets.token_bytes(32)}


def _user() -> UserResponseDTO:
    return UserResponseDTO(
        id=uuid4(),
        name="Titular R58 Sintético",
        email="r58-titular@example.test",
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        last_login_at=None,
    )


def _build_large_smart_values(count: int = 23) -> tuple[list[dict], list[dict]]:
    """Build realistic synthetic SmartValue list matching real HOME tool shape (23 entries)."""
    values: list[dict] = []
    sources: list[dict] = []
    available_defs = [
        ("declared_income", "12500.00", "DECLARED", "USER_DECLARED", "AVAILABLE"),
        ("declared_monthly_expenses", "7800.50", "DECLARED", "USER_DECLARED", "AVAILABLE"),
        ("observed_monthly_income", "12100.00", "OBSERVED", "GOVERNED_LEDGER", "AVAILABLE"),
        ("observed_monthly_expenses", "6950.25", "OBSERVED", "GOVERNED_LEDGER", "AVAILABLE"),
        ("monthly_surplus", "5149.75", "DERIVED", "DETERMINISTIC_ENGINE", "AVAILABLE"),
        ("observed_subtotal_brl", "184250.45", "OBSERVED", "MYPROFIT_IMPORT", "AVAILABLE"),
        ("goals_count", 4, "DECLARED", "GOALS", "AVAILABLE"),
        ("selic", "12.25", "EXTERNAL_OBSERVATION", "BCB_SGS", "AVAILABLE"),
        ("cdi", "12.15", "EXTERNAL_OBSERVATION", "BCB_SGS", "AVAILABLE"),
        ("ipca", "4.83", "EXTERNAL_OBSERVATION", "BCB_SGS", "AVAILABLE"),
    ]
    for idx in range(count):
        if idx < len(available_defs):
            key, val, sem, src, state = available_defs[idx]
            sv = {
                "key": key,
                "value": val,
                "value_type": "DECIMAL_STRING" if isinstance(val, str) else "INTEGER",
                "semantic_type": sem,
                "owner": "SMART_CONTEXT",
                "source": src,
                "source_label": f"Fonte governada {src}",
                "state": state,
                "override_policy": "USER_EXPLICIT_ONLY",
                "scope": {"kind": "MONTHLY", "reference": "2026-12"},
                "observed_at": "2026-12-18",
                "reference_period": "2026-12",
                "freshness": "CURRENT",
                "confirmation_status": "CONFIRMED",
                "evidence": {
                    "window_start": "2026-06-01",
                    "window_end": "2026-12-18",
                    "first_occurrence_date": "2026-06-05",
                    "latest_occurrence_date": "2026-12-05",
                    "occurrence_count": 6,
                    "distinct_month_count": 6,
                    "typical_received_amount": "12100.00",
                    "risk_flags": [],
                },
            }
        else:
            key = f"unavailable_indicator_{idx}"
            sv = {
                "key": key,
                "value": None,
                "value_type": "DECIMAL_STRING",
                "semantic_type": "DERIVED",
                "owner": "SMART_CONTEXT",
                "source": "HEALTH_ENGINE",
                "source_label": "Motor de saúde financeira",
                "state": "UNAVAILABLE",
                "override_policy": "NONE",
                "unavailable_reason": "WEALTH_HOME_HEALTH_UNAVAILABLE" if idx % 2 == 0 else "INSUFFICIENT_HISTORY",
                "reason": "Cobertura histórica insuficiente para computação certificada.",
            }
        values.append(sv)
        sources.append(
            {
                "reference_id": f"read_home_context:source:{idx}",
                "source_type": sv["source"],
                "owner": "SMART_CONTEXT",
                "version": "r2-b5",
                "as_of_timestamp": "2026-12-20T12:00:00+00:00",
            }
        )
    return values, sources


def _build_large_advisor_result() -> dict:
    """Realistic synthetic Advisor result matching real R5.7 shape (19 facts, 9 insights, 43 refs)."""
    smart_values, home_sources = _build_large_smart_values(23)
    facts = [
        {"code": "CASHFLOW_INCOME", "label": "Receitas elegíveis observadas", "value": "12100.00 BRL", "source": "GOVERNED_CASHFLOW", "reference": "2026-12", "coverage": "GOVERNED_RECORDS_ONLY; PROVISIONAL", "href": "/transactions"},
        {"code": "CASHFLOW_EXPENSE", "label": "Despesas elegíveis observadas", "value": "6950.25 BRL", "source": "GOVERNED_CASHFLOW", "reference": "2026-12", "coverage": "GOVERNED_RECORDS_ONLY; PROVISIONAL", "href": "/transactions"},
        {"code": "BUDGET_PLANNED", "label": "Limites cadastrados", "value": "7500.00 BRL", "source": "MONTHLY_BUDGET", "reference": "2026-12", "coverage": "DECLARED_LIMITS_ONLY", "href": "/budget"},
        {"code": "BUDGET_REALIZED", "label": "Despesas elegíveis registradas", "value": "6950.25 BRL", "source": "MONTHLY_BUDGET", "reference": "2026-12", "coverage": "PARTIAL_MONTH", "href": "/budget"},
        {"code": "MONITOR_PENDING_COUNT", "label": "Ocorrências não reconhecidas", "value": "2", "source": "MONITOR", "reference": "2026-12", "coverage": "RECORDED_OCCURRENCES_ONLY", "href": "/wealth/monitor"},
        {"code": "RECURRENCE_CONFIRMED", "label": "Recorrências confirmadas", "value": "7", "source": "RECURRING_EXPENSES", "reference": "2026-12-20", "coverage": "CONFIRMED_DECISIONS_ONLY", "href": "/recurring-expenses"},
        {"code": "RECURRENCE_MONTHLY_ESTIMATE", "label": "Equivalente mensal estimado", "value": "2340.00 BRL", "source": "RECURRING_EXPENSES", "reference": "2026-12-20", "coverage": "ESTIMATE_NOT_EFFECTIVE_EXPENSE; coverage=PARTIAL", "href": "/recurring-expenses"},
        {"code": "MONTHLY_COMPLETENESS", "label": "Completude comprovada", "value": "PARTIAL", "source": "PIERRE_COMPLETENESS", "reference": "2026-12", "coverage": "CERTIFICATE_ACCOUNT_SCOPE_ONLY", "href": "/governance/quality"},
        {"code": "INCOME_OBSERVED_EVENTS", "label": "Eventos realizados registrados", "value": "14", "source": "INCOME_MYPROFIT", "reference": "2026-12-20", "coverage": "RECORDED_EVENTS_NOT_MONTH_COMPLETE", "href": "/wealth/dividends"},
        {"code": "INCOME_RECORDED", "label": "Proventos registrados MyProfit (DIVIDEND)", "value": "845.30 BRL", "source": "INCOME_MYPROFIT", "reference": "2026-12", "coverage": "SOURCE_PRESENTATION; GROSS_NET_UNCERTIFIED", "href": "/wealth/dividends"},
        {"code": "GOALS_COUNT", "label": "Metas cadastradas", "value": "4", "source": "OWNED_GOALS", "reference": "2026-12", "coverage": "COMPLETE", "href": "/wealth-intelligence/goals"},
        {"code": "GOALS_PROGRESS_SUMMARY", "label": "Metas em andamento / alcançadas", "value": "3 em andamento · 1 alcançada(s)", "source": "OWNED_GOALS", "reference": "2026-12", "coverage": "DECLARED_GOALS_MONITORING", "href": "/wealth-intelligence/goals"},
        {"code": "OBSERVED_PORTFOLIO_SUBTOTAL", "label": "Subtotal informado da carteira (MyProfit)", "value": "184250.45 BRL", "source": "OBSERVED_COMPOSITION", "reference": "2026-12-18", "coverage": "SOURCE_OBSERVED; 18/20 posições; PARTIAL", "href": "/wealth/allocation"},
        {"code": "OBSERVED_PORTFOLIO_TOP5", "label": "Concentração Top 5 (parcela coberta)", "value": "68.42718904561234567890123456%", "source": "OBSERVED_COMPOSITION", "reference": "2026-12-18", "coverage": "SOURCE_OBSERVED; 18/20 posições; PARTIAL", "href": "/wealth/allocation"},
        {"code": "MARKET_LAST_KNOWN", "label": "Taxa Selic", "value": "12.25 % a.a.", "source": "BCB_SGS", "reference": "2026-12-02", "coverage": "LAST_KNOWN; freshness=CURRENT", "href": "/wealth/market"},
        {"code": "MARKET_LAST_KNOWN", "label": "CDI", "value": "12.15 % a.a.", "source": "BCB_SGS", "reference": "2026-12-02", "coverage": "LAST_KNOWN; freshness=CURRENT", "href": "/wealth/market"},
        {"code": "MARKET_LAST_KNOWN", "label": "IPCA 12m", "value": "4.83 %", "source": "BCB_SGS", "reference": "2026-12-02", "coverage": "LAST_KNOWN; freshness=CURRENT", "href": "/wealth/market"},
        {"code": "MARKET_LAST_KNOWN", "label": "Dólar PTAX", "value": "5.78 BRL", "source": "BCB_SGS", "reference": "2026-12-02", "coverage": "LAST_KNOWN; freshness=STALE", "href": "/wealth/market"},
        {"code": "MARKET_LAST_KNOWN", "label": "IGP-M", "value": "6.12 %", "source": "BCB_SGS", "reference": "2026-12-02", "coverage": "LAST_KNOWN; freshness=STALE", "href": "/wealth/market"},
    ]
    attention = [
        {"id": "BUDGET_EXCEEDED:2026-12:pierre:Alimentação", "code": "BUDGET_EXCEEDED", "severity": "OCCURRENCE", "title": "Limite orçamentário excedido", "detail": "Alimentação: excedente observado de 320.50 BRL.", "source": "MONTHLY_BUDGET", "reference": "2026-12:pierre:Alimentação", "availability": "AVAILABLE", "href": "/budget"},
        {"id": "MONTHLY_COVERAGE:2026-12", "code": "MONTHLY_COVERAGE", "severity": "ATTENTION", "title": "Cobertura mensal não comprovada", "detail": "Competência 2026-12: PARTIAL. Não equivale a fluxo zero.", "source": "PIERRE_COMPLETENESS", "reference": "2026-12", "availability": "AVAILABLE", "href": "/governance/quality"},
    ]
    next_steps = [
        {"id": "STEP:CHECK_MONTHLY_COVERAGE", "code": "CHECK_MONTHLY_COVERAGE", "title": "Verificar cobertura da competência", "detail": "Acompanhe em Qualidade.", "href": "/governance/quality", "cta_label": "Ver Qualidade"},
        {"id": "STEP:REVIEW_MONITOR_OCCURRENCES", "code": "REVIEW_MONITOR_OCCURRENCES", "title": "Reconhecer ocorrências do Monitor", "detail": "2 ocorrências pendentes.", "href": "/wealth/monitor", "cta_label": "Abrir Monitor"},
        {"id": "STEP:COMPLETE_GOAL_CURRENT_AMOUNT", "code": "COMPLETE_GOAL_CURRENT_AMOUNT", "title": "Informar valor atual nas metas", "detail": "1 meta sem valor atual.", "href": "/wealth-intelligence/goals", "cta_label": "Atualizar metas"},
    ]
    home_ctx = {
        "tool_id": "read_home_context",
        "status": "SUCCESS",
        "completeness": "PARTIAL",
        "source_reference_ids": [s["reference_id"] for s in home_sources],
        "sources": home_sources,
        "context": {
            "read_home_context.result": {
                "content_trust": "UNTRUSTED_DATA",
                "consumer": "read_home_context",
                "feature": "HOME",
                "as_of_date": "2026-12-20",
                "values": smart_values,
            }
        },
        "missing_fields": [],
    }
    raw_refs = sorted(
        {
            *(f"{f['source']}:{f['reference']}" for f in facts),
            *(f"{a['source']}:{a['reference']}" for a in attention),
            *home_ctx["source_reference_ids"],
        }
    )
    return {
        "contract": "STRUCTURED_ADVISOR.v1",
        "month": "2026-12",
        "as_of_date": "2026-12-20",
        "generated_at": "2026-12-20T12:00:00+00:00",
        "state": "PARTIAL",
        "authorized_domains": ["BANKING", "WEALTH"],
        "summary": "Foram identificados 19 fato(s) elegível(is) e 2 ponto(s) de atenção na competência 2026-12.",
        "available_facts": facts,
        "attention_points": attention,
        "informational_notes": [],
        "next_steps": next_steps,
        "limitations": ["WEALTH_HOME_HEALTH_UNAVAILABLE"],
        "source_reference_ids": raw_refs,
        "r4b_context": home_ctx,
        "ai_context_ptbr": {
            "competencia": "2026-12",
            "fatos_disponiveis": facts,
            "pontos_de_atencao": attention,
            "limitacoes": ["WEALTH_HOME_HEALTH_UNAVAILABLE"],
            "contexto_somente_leitura": home_ctx["context"],
        },
        "allowed_tools": ["read_home_context"],
        "read_only": True,
        "llm_used": False,
        "generative_gate_state": "BLOCKED_BY_R4_GATE",
    }


def _build_large_copilot_home_result() -> dict:
    smart_values, home_sources = _build_large_smart_values(23)
    return {
        "contract": "STRUCTURED_COPILOT.v1",
        "subject": "HOME",
        "as_of_date": "2026-12-20",
        "generated_at": "2026-12-20T12:00:00+00:00",
        "state": "PARTIAL",
        "answer": "Contexto mínimo parcial carregado com 23 referências verificáveis.",
        "minimal_context": {
            "read_home_context.result": {
                "content_trust": "UNTRUSTED_DATA",
                "consumer": "read_home_context",
                "feature": "HOME",
                "as_of_date": "2026-12-20",
                "values": smart_values,
            }
        },
        "owned_goal_context": None,
        "ai_context_ptbr": {
            "assunto": "Visão geral patrimonial",
            "completude": "PARTIAL",
            "contexto_minimo": {"read_home_context.result": {"values": smart_values}},
            "campos_ausentes": [],
        },
        "completeness": "PARTIAL",
        "missing_fields": [],
        "sources": home_sources,
        "source_reference_ids": [s["reference_id"] for s in home_sources],
        "executed_tools": ["read_home_context"],
        "read_only": True,
        "llm_used": False,
        "generative_gate_state": "BLOCKED_BY_R4_GATE",
    }


def test_p0_advisor_compaction_slashes_tokens_preserves_decimals_and_maps_short_refs():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    advisor = _build_large_advisor_result()
    raw_snapshot = json.dumps(advisor, sort_keys=True)

    # Measure legacy uncompacted payload size
    legacy_refs = tuple(
        CertifiedSourceReference(
            reference_id=f"legacy:{idx}",
            source_type="STRUCTURED_ADVISOR_FACT",
            owner="finanalytics.advisor",
            version="1",
            as_of_timestamp=now,
        )
        for idx in range(len(advisor["source_reference_ids"]))
    )
    before = analyze_payload_tokens(
        localized_context=advisor["ai_context_ptbr"],
        source_refs=legacy_refs,
    )

    bundle = compact_advisor_context(advisor, now=now)

    # Full deterministic UI result is NEVER mutated
    assert json.dumps(advisor, sort_keys=True) == raw_snapshot

    # Dramatic token reduction with wide safety margin inside 8192 window
    assert bundle.metrics["estimated_input_tokens"] < before["estimated_total_input_tokens"] * 0.55
    assert bundle.metrics["estimated_input_tokens"] < 4200
    assert bundle.metrics["safety_margin_tokens"] > 1900

    # Short verifiable IDs (R1..Rn) handle accented references safely and re-hydrate bijectively
    assert all(r.reference_id.startswith("R") for r in bundle.ref_map.short_references)
    all_short = [r.reference_id for r in bundle.ref_map.short_references]
    rehydrated = bundle.ref_map.resolve_to_canonical(all_short)
    assert "MONTHLY_BUDGET:2026-12:pierre:Alimentação" in rehydrated
    assert "GOVERNED_CASHFLOW:2026-12" in rehydrated

    # Exact Decimal strings, currencies, limitations, and no silent truncation preserved
    ctx_json = json.dumps(bundle.localized_context, ensure_ascii=False)
    assert "184250.45 BRL" in ctx_json
    assert "68.42718904561234567890123456%" in ctx_json
    assert "320.50 BRL" in ctx_json
    assert "WEALTH_HOME_HEALTH_UNAVAILABLE" in ctx_json
    assert bundle.localized_context["escopo_contexto"]["truncamento_silencioso"] is False


def test_p0_copilot_home_compaction_groups_unavailable_and_fits_budget():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    copilot = _build_large_copilot_home_result()
    raw_snapshot = json.dumps(copilot, sort_keys=True)

    legacy_refs = tuple(
        CertifiedSourceReference(
            reference_id=src["reference_id"],
            source_type=src["source_type"],
            owner=src["owner"],
            version=src["version"],
            as_of_timestamp=now,
        )
        for src in copilot["sources"]
    )
    before = analyze_payload_tokens(
        localized_context=copilot["ai_context_ptbr"],
        source_refs=legacy_refs,
    )

    bundle = compact_copilot_context(copilot, now=now)

    assert json.dumps(copilot, sort_keys=True) == raw_snapshot
    assert bundle.metrics["estimated_input_tokens"] < before["estimated_total_input_tokens"] * 0.55
    assert bundle.metrics["estimated_input_tokens"] < 3300
    assert bundle.metrics["safety_margin_tokens"] > 2800

    # Unavailable items grouped cleanly rather than 13 separate verbose dicts
    unavail = bundle.localized_context["valores_indisponiveis_agrupados"]
    assert len(unavail) == 2
    assert sum(len(group["indicadores"]) for group in unavail) == 13

    # Canonical decimal strings preserved
    ctx_json = json.dumps(bundle.localized_context, ensure_ascii=False)
    assert "184250.45" in ctx_json
    assert "12500.00" in ctx_json
    assert bundle.localized_context["escopo_contexto"]["truncamento_silencioso"] is False


def test_p0_extreme_stress_payload_reports_explicit_omissions_never_silent_truncation():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    advisor = _build_large_advisor_result()
    # Add 70 extra market series facts to force deterministic budget selection
    for i in range(70):
        advisor["available_facts"].append(
            {
                "code": "MARKET_LAST_KNOWN",
                "label": f"Série auxiliar externa {i}",
                "value": f"{10 + i}.25 %",
                "source": "BCB_SGS",
                "reference": f"2026-11-{(i % 28) + 1:02d}",
                "coverage": "LAST_KNOWN; freshness=STALE",
                "href": "/wealth/market",
            }
        )
    bundle = compact_advisor_context(advisor, now=now, max_user_payload_tokens=1800)
    scope = bundle.localized_context["escopo_contexto"]
    assert scope["truncamento_silencioso"] is False
    assert scope["fatos_omitidos_por_orcamento"] > 0
    assert len(scope["codigos_omitidos"]) > 0
    # High-priority facts & attention points are still preserved
    assert len(bundle.localized_context["pontos_de_atencao"]) == 2
    assert bundle.metrics["estimated_input_tokens"] < 4000


@pytest.mark.asyncio
async def test_p0_runtime_rehydrates_canonical_refs_and_rejects_fabricated_numbers(tmp_path):
    advisor = _build_large_advisor_result()
    copilot = _build_large_copilot_home_result()
    seen_requests: list[dict] = []

    def handler(mode: str):
        def _handle(request: httpx.Request) -> httpx.Response:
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
                                "details": {
                                    "context_length": 8192,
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
                    json={"capabilities": ["completion", "thinking"], "thinking": {"values": [True, False]}},
                )
            if request.url.path == "/api/chat":
                body = json.loads(request.content.decode("utf-8"))
                user_msg = json.loads(body["messages"][1]["content"])
                seen_requests.append(user_msg)
                src_ids = [s["reference_id"] for s in user_msg["sources"]]
                props = set(body["format"]["properties"]["output"]["properties"].keys())
                if "pontos_de_atencao" in props:
                    out = {
                        "resumo": (
                            "Valor inventado R$ 999.999,99."
                            if mode == "fabricate"
                            else "Na competência 2026-12, receitas elegíveis de 12100.00 BRL e despesas de 6950.25 BRL."
                        ),
                        "pontos_de_atencao": ["Excedente em Alimentação de 320.50 BRL."],
                        "limitacoes": ["WEALTH_HOME_HEALTH_UNAVAILABLE."],
                        "proximos_passos": ["Verificar cobertura da competência."],
                    }
                    cited = ["R999"] if mode == "bad_ref" else src_ids[:3]
                else:
                    out = {
                        "resposta": "Subtotal observado da carteira de 184250.45 e renda declarada de 12500.00.",
                        "fatos_verificados": ["Renda declarada 12500.00.", "Subtotal observado 184250.45."],
                        "informacoes_ausentes": ["WEALTH_HOME_HEALTH_UNAVAILABLE."],
                        "limitacoes": ["Cobertura parcial na data-base 2026-12-20."],
                    }
                    cited = src_ids[:2]
                ndjson = json.dumps(
                    {
                        "model": MODEL,
                        "message": {"role": "assistant", "content": json.dumps({"output": out, "source_reference_ids": cited}, ensure_ascii=False)},
                        "done": True,
                        "done_reason": "stop",
                        "prompt_eval_count": 1450,
                        "eval_count": 260,
                        "eval_duration": 2_500_000_000,
                    },
                    ensure_ascii=False,
                ) + "\n"
                return httpx.Response(200, content=ndjson.encode("utf-8"))
            return httpx.Response(404)

        return _handle

    audit_path = tmp_path / "r58-compaction.sqlite"
    sink = SQLiteDemoAuditSink(audit_path, keys=CHAIN_KEYS, active_key_id="r58-chain-v1", create=True)
    factory = AIAuditEventFactory(pseudonymization_key=secrets.token_bytes(32), key_id="r58-scope-v1")
    profile = LocalAIOperationalProfile(r4_gate_open=True, ollama_execution_enabled=True)

    # 1. Valid Advisor + Copilot runs
    provider_ok = OllamaAIProvider(
        cloud_disabled=True, context_tokens=8192, max_output_tokens=2048,
        transport=httpx.MockTransport(handler("ok")),
    )
    runtime_ok = ControlledLocalAIRuntime(profile=profile, provider=provider_ok, audit_sink=sink, event_factory=factory)
    principal = _user()

    res_adv = await runtime_ok.narrate_advisor_with_fallback(advisor, principal=principal)
    assert res_adv["llm_used"] is True
    assert res_adv["fallback_used"] is False
    assert res_adv["ai_narration"]["validation"]["factual"] == "VALIDATED"
    # Short refs sent to model, canonical refs restored in output
    assert all(s["reference_id"].startswith("R") for s in seen_requests[0]["sources"])
    assert any(":" in ref for ref in res_adv["ai_narration"]["source_reference_ids"])
    assert res_adv["ai_narration"]["context_compaction"]["silent_truncation"] is False

    res_cop = await runtime_ok.narrate_copilot_with_fallback(copilot, principal=principal)
    assert res_cop["llm_used"] is True
    assert res_cop["fallback_used"] is False
    assert res_cop["ai_narration"]["validation"]["factual"] == "VALIDATED"
    assert all(s["reference_id"].startswith("R") for s in seen_requests[1]["sources"])
    assert any(ref.startswith("read_home_context:source:") for ref in res_cop["ai_narration"]["source_reference_ids"])

    # 2. Fabricated number still blocked
    provider_fab = OllamaAIProvider(
        cloud_disabled=True, context_tokens=8192, max_output_tokens=2048,
        transport=httpx.MockTransport(handler("fabricate")),
    )
    runtime_fab = ControlledLocalAIRuntime(profile=profile, provider=provider_fab, audit_sink=sink, event_factory=factory)
    res_fab = await runtime_fab.narrate_advisor_with_fallback(advisor, principal=principal)
    assert res_fab["llm_used"] is False
    assert res_fab["fallback_reason"] == "OUTPUT_SOURCE_INVALID"

    # 3. Unknown short ref ID still blocked
    provider_badref = OllamaAIProvider(
        cloud_disabled=True, context_tokens=8192, max_output_tokens=2048,
        transport=httpx.MockTransport(handler("bad_ref")),
    )
    runtime_badref = ControlledLocalAIRuntime(profile=profile, provider=provider_badref, audit_sink=sink, event_factory=factory)
    res_badref = await runtime_badref.narrate_advisor_with_fallback(advisor, principal=principal)
    assert res_badref["llm_used"] is False
    assert res_badref["fallback_reason"] == "OUTPUT_SOURCE_INVALID"

    # Verify HMAC chain integrity (4 INTENT + 4 RESULT = 8 events) and zero raw PII/financial leaks
    assert sink.verify() == ()
    assert len(sink.inspect().records) == 8
    raw_db = audit_path.read_bytes()
    assert b"r58-titular@example.test" not in raw_db
    assert b"184250.45" not in raw_db
