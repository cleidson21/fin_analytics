"""Deterministic context compaction and short verifiable reference mapping for local AI.

Structural design (R5.8):
- Analyzes and bounds token consumption across instructions, schema, facts, insights,
  limitations, supplementary R4-B context, and source references within the 8192-token
  window (reserving 2048 tokens for output and explicit safety margin for schema/tokenizer).
- Eliminates duplication between Advisor governed snapshots and R4-B HOME context.
- Compacts verbose SmartValue records into semantically minimal pt-BR views while
  preserving exact Decimal strings, currency, competence, authority, coverage,
  limitations, and verifiable provenance.
- Maps long canonical source reference IDs to compact server-verified identifiers
  (`R1`, `R2`, ...) and deterministically re-hydrates validated citations back to their
  canonical IDs without weakening any factual or schema validator.
- Never silently truncates facts: any omission required by budget is explicitly reported
  in `escopo_contexto` with `truncamento_silencioso=False`.
- Never mutates the full deterministic response returned to the UI.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from backend.application.ai_runtime.contracts import CertifiedSourceReference
from backend.application.services.ai_context_localization import (
    LOCALIZED_CONTEXT_KEY_MAP,
    build_localized_ai_context_payload,
)

# Window & budget reservation constants for LOCAL_ONLY Qwen 3.5 4B (8192 / 2048 profile)
DEFAULT_WINDOW_TOKENS = 8192
DEFAULT_RESERVED_OUTPUT_TOKENS = 2048
# System prompt + wire JSON schema grammar + chat framing + tokenizer overhead margin
RESERVED_FRAMING_AND_SCHEMA_TOKENS = 950
# Target ceiling for the serialized user payload (UNTRUSTED_DATA + sources) so total
# prompt stays well below 6144 max_input_tokens and leaves fast-generation headroom.
DEFAULT_MAX_USER_PAYLOAD_TOKENS = 3200
# Conservative UTF-8 bytes-per-token ratio calibrated for Portuguese + JSON + decimals
# under Qwen 3.5 BPE (empirically ~2.9–3.4 bytes/token; 2.4 gives deterministic safety).
CONSERVATIVE_BYTES_PER_TOKEN = 2.4

# Priority order for Advisor facts (lower index = higher priority)
_ADVISOR_FACT_PRIORITY: dict[str, int] = {
    "CASHFLOW_INCOME": 10,
    "CASHFLOW_EXPENSE": 11,
    "BUDGET_PLANNED": 12,
    "BUDGET_REALIZED": 13,
    "MONTHLY_COMPLETENESS": 14,
    "OBSERVED_PORTFOLIO_SUBTOTAL": 15,
    "OBSERVED_PORTFOLIO_TOP5": 16,
    "INVESTMENT_AGGREGATE": 17,
    "HEALTH_NET_CASHFLOW": 18,
    "GOALS_COUNT": 19,
    "GOALS_PROGRESS_SUMMARY": 20,
    "RECURRENCE_CONFIRMED": 21,
    "RECURRENCE_MONTHLY_ESTIMATE": 22,
    "INCOME_OBSERVED_EVENTS": 23,
    "INCOME_RECORDED": 24,
    "MONITOR_PENDING_COUNT": 25,
    "MARKET_LAST_KNOWN": 40,
}

# Advisor fact codes that already cover corresponding SmartValue keys from read_home_context
_ADVISOR_COVERED_SMART_KEYS: dict[str, frozenset[str]] = {
    "CASHFLOW_INCOME": frozenset({"monthly_income", "observed_monthly_income"}),
    "CASHFLOW_EXPENSE": frozenset({"monthly_expenses", "observed_monthly_expenses"}),
    "INVESTMENT_AGGREGATE": frozenset({"investment_wealth", "portfolio_value", "eligible_portfolio"}),
    "OBSERVED_PORTFOLIO_SUBTOTAL": frozenset({"observed_subtotal_brl", "portfolio_value"}),
    "GOALS_COUNT": frozenset({"goals", "goals_count"}),
    "HEALTH_NET_CASHFLOW": frozenset({"net_cashflow", "monthly_surplus"}),
    "MARKET_LAST_KNOWN": frozenset({"selic", "cdi", "ipca", "inflation_rate", "risk_free_rate"}),
}

_PRIMARY_MARKET_CONCEPTS = ("selic", "cdi", "ipca", "dolar", "dólar", "usd")

# Short pt-BR labels for SmartValue keys when not in LOCALIZED_CONTEXT_KEY_MAP
_SMART_VALUE_LABELS: dict[str, str] = {
    "declared_income": "renda_mensal_declarada",
    "declared_monthly_expenses": "despesas_mensais_declaradas",
    "observed_monthly_income": "receita_mensal_observada",
    "observed_monthly_expenses": "despesa_mensal_observada",
    "monthly_surplus": "saldo_mensal_disponivel",
    "emergency_reserve_months": "reserva_emergencia_meses",
    "eligible_portfolio": "carteira_elegivel",
    "investment_wealth": "patrimonio_investimentos",
    "goals": "metas_declaradas",
    "inflation_rate": "inflacao_referencia",
    "risk_free_rate": "taxa_livre_risco",
    "selic": "taxa_selic",
    "cdi": "taxa_cdi",
    "ipca": "indice_ipca",
}


def estimate_json_tokens(obj: Any) -> int:
    """Conservatively estimate BPE tokens for a compact-serialized JSON object."""
    serialized = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    raw_bytes = len(serialized.encode("utf-8"))
    if raw_bytes == 0:
        return 0
    return int(math.ceil(raw_bytes / CONSERVATIVE_BYTES_PER_TOKEN))


def estimate_source_refs_tokens(refs: Sequence[CertifiedSourceReference]) -> int:
    """Estimate tokens spent by `source_reference_ids` + `sources` envelope in _chat_payload."""
    if not refs:
        return 0
    ref_ids_list = [r.reference_id for r in refs]
    sources_list = [
        {
            "reference_id": r.reference_id,
            "source_type": r.source_type,
            "owner": r.owner,
            "version": r.version,
            "as_of_timestamp": r.as_of_timestamp.isoformat(),
        }
        for r in refs
    ]
    return estimate_json_tokens(ref_ids_list) + estimate_json_tokens(sources_list)


def analyze_payload_tokens(
    *,
    localized_context: Any,
    source_refs: Sequence[CertifiedSourceReference],
    window_tokens: int = DEFAULT_WINDOW_TOKENS,
    reserved_output_tokens: int = DEFAULT_RESERVED_OUTPUT_TOKENS,
) -> dict[str, int]:
    """Produce a deterministic component-level token breakdown for diagnostics and benchmarking."""
    context_tokens = estimate_json_tokens(localized_context)
    refs_tokens = estimate_source_refs_tokens(source_refs)
    section_breakdown: dict[str, int] = {}
    if isinstance(localized_context, Mapping):
        for key, value in localized_context.items():
            section_breakdown[str(key)] = estimate_json_tokens({key: value})
    estimated_input = RESERVED_FRAMING_AND_SCHEMA_TOKENS + context_tokens + refs_tokens
    safety_margin = window_tokens - estimated_input - reserved_output_tokens
    return {
        "window_tokens": window_tokens,
        "reserved_output_tokens": reserved_output_tokens,
        "framing_and_schema_tokens": RESERVED_FRAMING_AND_SCHEMA_TOKENS,
        "context_tokens": context_tokens,
        "source_refs_tokens": refs_tokens,
        "estimated_total_input_tokens": estimated_input,
        "safety_margin_tokens": safety_margin,
        "sections": section_breakdown,  # type: ignore[dict-item]
    }


@dataclass(frozen=True)
class CompactReferenceMap:
    """Bijective server-side mapping between compact `R1..Rn` IDs and canonical references."""

    short_to_canonical: Mapping[str, str]
    canonical_to_short: Mapping[str, str]
    short_references: tuple[CertifiedSourceReference, ...]

    @property
    def allowed_short_ids(self) -> frozenset[str]:
        return frozenset(self.short_to_canonical.keys())

    def resolve_to_canonical(self, short_ids: Sequence[str]) -> list[str]:
        """Re-hydrate validated short citation IDs back to canonical verifiable references."""
        resolved: list[str] = []
        seen: set[str] = set()
        for sid in short_ids:
            canonical = self.short_to_canonical.get(sid)
            if canonical is not None and canonical not in seen:
                seen.add(canonical)
                resolved.append(canonical)
        return resolved


@dataclass(frozen=True)
class CompactedNarrationBundle:
    """Complete deterministic bundle ready for AIRequest construction and post-validation mapping."""

    localized_context: dict[str, Any]
    ref_map: CompactReferenceMap
    metrics: dict[str, Any]


class _RefRegistry:
    """Deterministic short-ID (`R1`, `R2`, ...) allocator scoped to one request."""

    def __init__(self, *, now: datetime) -> None:
        self._now = now.astimezone(timezone.utc)
        self._canonical_to_short: dict[str, str] = {}
        self._short_to_canonical: dict[str, str] = {}
        self._refs: list[CertifiedSourceReference] = []

    def register(
        self,
        canonical_id: str,
        *,
        source_type: str = "GOVERNED_FACT",
        owner: str = "finanalytics",
        version: str = "1",
    ) -> str:
        clean_canonical = str(canonical_id).strip()
        if not clean_canonical:
            clean_canonical = "finanalytics:snapshot"
        existing = self._canonical_to_short.get(clean_canonical)
        if existing is not None:
            return existing
        short_id = f"R{len(self._refs) + 1}"
        self._canonical_to_short[clean_canonical] = short_id
        self._short_to_canonical[short_id] = clean_canonical
        safe_type = _sanitize_identifier(source_type, fallback="GOVERNED_FACT", limit=48)
        safe_owner = _sanitize_identifier(owner, fallback="finanalytics", limit=48)
        safe_version = _sanitize_identifier(version, fallback="1", limit=24)
        self._refs.append(
            CertifiedSourceReference(
                reference_id=short_id,
                source_type=safe_type,
                owner=safe_owner,
                version=safe_version,
                as_of_timestamp=self._now,
            )
        )
        return short_id

    def freeze(self) -> CompactReferenceMap:
        return CompactReferenceMap(
            short_to_canonical=dict(self._short_to_canonical),
            canonical_to_short=dict(self._canonical_to_short),
            short_references=tuple(self._refs),
        )


def _sanitize_identifier(raw: Any, *, fallback: str, limit: int) -> str:
    text = str(raw or "").strip()
    cleaned = "".join(ch if (ch.isalnum() or ch in "._:/-") else "_" for ch in text)
    cleaned = cleaned.strip("_")[:limit]
    if not cleaned or not cleaned[0].isalnum():
        return fallback
    return cleaned


def _localize_smart_key(raw_key: str) -> str:
    if raw_key in LOCALIZED_CONTEXT_KEY_MAP:
        return LOCALIZED_CONTEXT_KEY_MAP[raw_key]
    return _SMART_VALUE_LABELS.get(raw_key, raw_key)


def _advisor_fact_rank(fact: Mapping[str, Any], index: int) -> tuple[int, int]:
    code = str(fact.get("code") or "")
    base = _ADVISOR_FACT_PRIORITY.get(code, 35)
    if code == "MARKET_LAST_KNOWN":
        label_lower = str(fact.get("label") or "").lower()
        if any(token in label_lower for token in _PRIMARY_MARKET_CONCEPTS):
            base = 30
    return (base, index)


def _compact_advisor_fact(fact: Mapping[str, Any], ref_id: str) -> dict[str, Any]:
    item: dict[str, Any] = {
        "ref": ref_id,
        "indicador": fact.get("label") or fact.get("code"),
        "valor": fact.get("value"),
        "fonte": fact.get("source"),
        "referencia": fact.get("reference"),
    }
    coverage = fact.get("coverage")
    if coverage:
        item["cobertura"] = coverage
    return item


def _extract_non_duplicated_r4b_signals(
    r4b_context: Mapping[str, Any] | None,
    *,
    included_fact_codes: set[str],
    registry: _RefRegistry,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract only non-duplicated R4-B HOME signals, avoiding verbose SmartValue dumps."""
    if not isinstance(r4b_context, Mapping):
        return [], []
    context_map = r4b_context.get("context")
    if not isinstance(context_map, Mapping):
        return [], []

    covered_keys: set[str] = set()
    for code in included_fact_codes:
        covered_keys.update(_ADVISOR_COVERED_SMART_KEYS.get(code, ()))

    sources = r4b_context.get("sources") or []
    extra_available: list[dict[str, Any]] = []
    unavailable_grouped: dict[str, list[str]] = {}

    for entry_val in context_map.values():
        if not isinstance(entry_val, Mapping):
            continue
        values = entry_val.get("values")
        if not isinstance(values, (list, tuple)):
            continue
        for idx, sv in enumerate(values):
            if not isinstance(sv, Mapping):
                continue
            raw_key = str(sv.get("key") or "")
            if raw_key in covered_keys:
                continue
            src_meta = sources[idx] if idx < len(sources) and isinstance(sources[idx], Mapping) else {}
            canonical_ref = str(src_meta.get("reference_id") or f"read_home_context:source:{idx}")
            val = sv.get("value")
            loc_key = _localize_smart_key(raw_key)
            if val is not None:
                short_ref = registry.register(
                    canonical_ref,
                    source_type=str(sv.get("source") or src_meta.get("source_type") or "R4B_HOME"),
                    owner=str(sv.get("owner") or src_meta.get("owner") or "finanalytics"),
                    version=str(src_meta.get("version") or "1"),
                )
                entry: dict[str, Any] = {
                    "ref": short_ref,
                    "indicador": loc_key,
                    "valor": val,
                    "origem": sv.get("source"),
                    "autoridade": sv.get("semantic_type"),
                }
                period = sv.get("reference_period") or sv.get("observed_at") or sv.get("declared_at")
                if period:
                    entry["periodo"] = period
                if sv.get("freshness"):
                    entry["atualidade"] = sv.get("freshness")
                extra_available.append(entry)
            else:
                reason = str(sv.get("unavailable_reason") or sv.get("reason") or sv.get("state") or "UNAVAILABLE")
                bucket = unavailable_grouped.setdefault(reason, [])
                if loc_key not in bucket:
                    bucket.append(loc_key)

    unavailable_summary = [
        {"motivo": reason, "indicadores": keys}
        for reason, keys in unavailable_grouped.items()
    ]
    return extra_available, unavailable_summary


def compact_advisor_context(
    advisor_result: Mapping[str, Any],
    *,
    now: datetime,
    max_user_payload_tokens: int = DEFAULT_MAX_USER_PAYLOAD_TOKENS,
) -> CompactedNarrationBundle:
    """Deterministically compact Advisor context within safe token budget without silent loss."""
    registry = _RefRegistry(now=now)
    month = advisor_result.get("month")
    ref_date = advisor_result.get("as_of_date")
    domains = list(advisor_result.get("authorized_domains") or [])
    state = advisor_result.get("state")
    limitations = list(advisor_result.get("limitations") or [])
    attention_points = list(advisor_result.get("attention_points") or [])
    available_facts = list(advisor_result.get("available_facts") or [])
    next_steps = list(advisor_result.get("next_steps") or [])

    # 1. Always preserve attention points and limitations first
    compacted_attention: list[dict[str, Any]] = []
    for pt in attention_points:
        canonical_ref = f"{pt.get('source', 'ADVISOR')}:{pt.get('reference', month or 'current')}"
        short_ref = registry.register(
            canonical_ref,
            source_type=str(pt.get("source") or "STRUCTURED_ADVISOR_INSIGHT"),
            owner="finanalytics.advisor",
        )
        compacted_attention.append(
            {
                "ref": short_ref,
                "severidade": pt.get("severity"),
                "titulo": pt.get("title"),
                "detalhe": pt.get("detail"),
            }
        )

    compacted_steps = [
        {"titulo": step.get("title"), "detalhe": step.get("detail")}
        for step in next_steps[:5]
    ]

    # 2. Prioritize facts deterministically and fit within budget
    ranked_facts = sorted(
        enumerate(available_facts),
        key=lambda pair: _advisor_fact_rank(pair[1], pair[0]),
    )
    included_facts: list[dict[str, Any]] = []
    included_fact_codes: set[str] = set()
    omitted_fact_codes: list[str] = []

    base_skeleton: dict[str, Any] = {
        "competencia": month,
        "data_referencia": ref_date,
        "estado_cobertura": state,
        "dominios_autorizados": domains,
        "pontos_de_atencao": compacted_attention,
        "limitacoes": limitations,
        "proximos_passos_sugeridos": compacted_steps,
        "fatos_disponiveis": [],
    }

    for _, fact in ranked_facts:
        canonical_ref = f"{fact.get('source', 'ADVISOR')}:{fact.get('reference', month or 'current')}"
        # Tentatively compute budget before permanently adding supplementary low-priority facts
        prospective_ref_id = registry._canonical_to_short.get(
            canonical_ref, f"R{len(registry._refs) + 1}"
        )
        candidate_item = _compact_advisor_fact(fact, prospective_ref_id)
        prospective_payload = {
            **base_skeleton,
            "fatos_disponiveis": [*included_facts, candidate_item],
        }
        # Reserve room for refs array + compaction metadata (~350 tokens)
        prospective_tokens = (
            estimate_json_tokens(prospective_payload)
            + estimate_source_refs_tokens(registry._refs)
            + 380
        )
        if included_facts and prospective_tokens > max_user_payload_tokens:
            omitted_fact_codes.append(str(fact.get("code") or fact.get("label") or "FACT"))
            continue
        short_ref = registry.register(
            canonical_ref,
            source_type=str(fact.get("source") or "STRUCTURED_ADVISOR_FACT"),
            owner="finanalytics.advisor",
        )
        included_facts.append(_compact_advisor_fact(fact, short_ref))
        if fact.get("code"):
            included_fact_codes.add(str(fact["code"]))

    # 3. Attach ONLY non-duplicated R4-B signals if budget allows
    extra_r4b, unavail_r4b = _extract_non_duplicated_r4b_signals(
        advisor_result.get("r4b_context"),
        included_fact_codes=included_fact_codes,
        registry=registry,
    )
    # Trim extra_r4b only if budget would be exceeded, explicitly recording omissions
    included_extra: list[dict[str, Any]] = []
    omitted_extra = 0
    for sig in extra_r4b:
        test_payload = {
            **base_skeleton,
            "fatos_disponiveis": included_facts,
            "sinais_complementares": [*included_extra, sig],
        }
        if (
            estimate_json_tokens(test_payload) + estimate_source_refs_tokens(registry._refs) + 250
            > max_user_payload_tokens
        ):
            omitted_extra += 1
            continue
        included_extra.append(sig)

    # Ensure at least one verifiable reference exists even when all facts are empty
    if not registry._refs:
        registry.register(
            f"advisor.snapshot.{month or 'current'}",
            source_type="STRUCTURED_ADVISOR_SNAPSHOT",
            owner="finanalytics.advisor",
        )

    ref_map = registry.freeze()
    raw_total_refs = len(advisor_result.get("source_reference_ids") or ())

    compacted_ctx: dict[str, Any] = {
        "competencia": month,
        "data_referencia": ref_date,
        "estado_cobertura": state,
        "dominios_autorizados": domains,
        "fatos_disponiveis": included_facts,
        "pontos_de_atencao": compacted_attention,
        "limitacoes": limitations,
        "proximos_passos_sugeridos": compacted_steps,
    }
    if included_extra:
        compacted_ctx["sinais_complementares"] = included_extra
    if unavail_r4b:
        compacted_ctx["indicadores_indisponiveis"] = unavail_r4b[:12]

    compacted_ctx["escopo_contexto"] = {
        "fatos_totais": len(available_facts),
        "fatos_incluidos": len(included_facts),
        "fatos_omitidos_por_orcamento": len(omitted_fact_codes) + omitted_extra,
        "referencias_canonicas_totais": raw_total_refs,
        "referencias_enviadas": len(ref_map.short_references),
        "truncamento_silencioso": False,
        **({"codigos_omitidos": omitted_fact_codes} if omitted_fact_codes else {}),
    }

    localized = build_localized_ai_context_payload(compacted_ctx)
    token_report = analyze_payload_tokens(
        localized_context=localized,
        source_refs=ref_map.short_references,
    )
    return CompactedNarrationBundle(
        localized_context=localized,
        ref_map=ref_map,
        metrics={
            "estimated_input_tokens": token_report["estimated_total_input_tokens"],
            "context_tokens": token_report["context_tokens"],
            "source_refs_tokens": token_report["source_refs_tokens"],
            "safety_margin_tokens": token_report["safety_margin_tokens"],
            "short_ref_count": len(ref_map.short_references),
            "canonical_ref_count": raw_total_refs,
            "facts_included": len(included_facts),
            "facts_total": len(available_facts),
            "omitted_items_count": len(omitted_fact_codes) + omitted_extra,
            "silent_truncation": False,
        },
    )


def _compact_smart_value(sv: Mapping[str, Any], short_ref: str) -> dict[str, Any]:
    """Compact an available SmartValue preserving Decimal, authority, period, scope, and freshness."""
    item: dict[str, Any] = {
        "ref": short_ref,
        "indicador": _localize_smart_key(str(sv.get("key") or "")),
        "valor": sv.get("value"),
        "origem": sv.get("source"),
        "autoridade": sv.get("semantic_type"),
    }
    period = sv.get("reference_period") or sv.get("observed_at") or sv.get("declared_at")
    if period:
        item["periodo"] = period
    if sv.get("freshness"):
        item["atualidade"] = sv.get("freshness")
    scope = sv.get("scope")
    if isinstance(scope, Mapping) and scope.get("reference"):
        item["escopo"] = scope["reference"]
    if sv.get("reason"):
        item["observacao"] = sv.get("reason")
    evidence = sv.get("evidence")
    if isinstance(evidence, Mapping):
        if evidence.get("typical_received_amount") is not None:
            item["valor_tipico_evidencia"] = evidence["typical_received_amount"]
        if evidence.get("occurrence_count") is not None:
            item["ocorrencias_evidencia"] = evidence["occurrence_count"]
    return item


def _compact_owned_goal(goal_ctx: Mapping[str, Any] | None, registry: _RefRegistry) -> dict[str, Any] | None:
    if not isinstance(goal_ctx, Mapping):
        return None
    for entry_val in goal_ctx.values():
        if not isinstance(entry_val, Mapping):
            continue
        short_ref = registry.register(
            "read_owned_goal:source:0",
            source_type="GOAL",
            owner="GOALS",
            version="planning-goal-read-v1",
        )
        compacted: dict[str, Any] = {
            "ref": short_ref,
            "nome": entry_val.get("name"),
            "tipo": entry_val.get("goal_type"),
            "status": entry_val.get("status"),
            "valor_alvo": entry_val.get("target_amount"),
            "valor_atual": entry_val.get("current_amount"),
            "aporte_mensal_planejado": entry_val.get("planned_monthly_contribution"),
            "data_alvo": entry_val.get("target_date"),
            "prioridade": entry_val.get("priority"),
        }
        return compacted
    return None


def compact_copilot_context(
    copilot_result: Mapping[str, Any],
    *,
    now: datetime,
    max_user_payload_tokens: int = DEFAULT_MAX_USER_PAYLOAD_TOKENS,
) -> CompactedNarrationBundle:
    """Deterministically compact Copilot R4-B context across HOME/PLANNING/GOAL/FIRE."""
    registry = _RefRegistry(now=now)
    subject = str(copilot_result.get("subject") or "HOME")
    ref_date = copilot_result.get("as_of_date")
    completeness = copilot_result.get("completeness")
    state = copilot_result.get("state")
    raw_sources = list(copilot_result.get("sources") or [])
    minimal_context = copilot_result.get("minimal_context")
    owned_goal_context = copilot_result.get("owned_goal_context")
    missing_fields = list(copilot_result.get("missing_fields") or [])

    subject_labels = {
        "HOME": "Visão geral patrimonial",
        "PLANNING": "Planejamento financeiro",
        "GOAL": "Metas declaradas",
        "FIRE": "Independência financeira (FIRE)",
    }

    available_items: list[dict[str, Any]] = []
    unavailable_grouped: dict[str, list[str]] = {}
    unavailable_ref_samples: dict[str, str] = {}
    total_smart_values = 0
    omitted_items: list[str] = []

    if isinstance(minimal_context, Mapping):
        for entry_key, entry_val in minimal_context.items():
            if not isinstance(entry_val, Mapping):
                continue
            values = entry_val.get("values")
            if not isinstance(values, (list, tuple)):
                # Flat/legacy minimal_context mapping (e.g. unit fixtures without SmartValue wrapper)
                if raw_sources and isinstance(raw_sources[0], Mapping):
                    sref = registry.register(
                        str(raw_sources[0].get("reference_id") or f"copilot.{subject.lower()}.0"),
                        source_type=str(raw_sources[0].get("source_type") or "R4B_TOOL"),
                        owner=str(raw_sources[0].get("owner") or "finanalytics.copilot"),
                        version=str(raw_sources[0].get("version") or "1"),
                    )
                else:
                    sref = registry.register(f"copilot.{subject.lower()}.{entry_key}")
                available_items.append({"ref": sref, "indicador": str(entry_key), **dict(entry_val)})
                total_smart_values += 1
                continue
            total_smart_values += len(values)
            for idx, sv in enumerate(values):
                if not isinstance(sv, Mapping):
                    continue
                src_meta = (
                    raw_sources[idx]
                    if idx < len(raw_sources) and isinstance(raw_sources[idx], Mapping)
                    else {}
                )
                canonical_ref = str(
                    src_meta.get("reference_id")
                    or f"read_{subject.lower()}_context:source:{idx}"
                )
                src_type = str(sv.get("source") or src_meta.get("source_type") or "R4B_TOOL")
                src_owner = str(sv.get("owner") or src_meta.get("owner") or "finanalytics.copilot")
                src_version = str(src_meta.get("version") or "1")
                raw_key = str(sv.get("key") or f"item_{idx}")
                loc_key = _localize_smart_key(raw_key)

                if sv.get("value") is not None:
                    prospective_id = registry._canonical_to_short.get(
                        canonical_ref, f"R{len(registry._refs) + 1}"
                    )
                    candidate = _compact_smart_value(sv, prospective_id)
                    prospective_tokens = (
                        estimate_json_tokens(
                            {
                                "assunto": subject_labels.get(subject, subject),
                                "valores_disponiveis": [*available_items, candidate],
                            }
                        )
                        + estimate_source_refs_tokens(registry._refs)
                        + 500
                    )
                    if available_items and prospective_tokens > max_user_payload_tokens:
                        omitted_items.append(loc_key)
                        continue
                    short_ref = registry.register(
                        canonical_ref,
                        source_type=src_type,
                        owner=src_owner,
                        version=src_version,
                    )
                    available_items.append(_compact_smart_value(sv, short_ref))
                else:
                    reason = str(
                        sv.get("unavailable_reason")
                        or sv.get("reason")
                        or sv.get("state")
                        or "UNAVAILABLE"
                    )
                    unavailable_grouped.setdefault(reason, []).append(loc_key)
                    if reason not in unavailable_ref_samples:
                        # Register one verifiable reference per unavailable reason group
                        # so unavailable groups remain traceable without bloating `sources`.
                        unavailable_ref_samples[reason] = registry.register(
                            canonical_ref,
                            source_type=src_type,
                            owner=src_owner,
                            version=src_version,
                        )

    compacted_goal = _compact_owned_goal(owned_goal_context, registry)

    # Guarantee at least one verifiable reference even for empty/unavailable subjects
    if not registry._refs:
        if raw_sources and isinstance(raw_sources[0], Mapping):
            registry.register(
                str(raw_sources[0].get("reference_id") or f"copilot.{subject.lower()}.0"),
                source_type=str(raw_sources[0].get("source_type") or "R4B_TOOL"),
                owner=str(raw_sources[0].get("owner") or "finanalytics.copilot"),
                version=str(raw_sources[0].get("version") or "1"),
            )
        else:
            registry.register(
                f"copilot.{subject.lower()}.empty",
                source_type="R4B_TOOL",
                owner="finanalytics.copilot",
                version="1",
            )

    ref_map = registry.freeze()

    unavailable_compact = [
        {
            "ref": unavailable_ref_samples[reason],
            "motivo": reason,
            "indicadores": keys,
        }
        for reason, keys in unavailable_grouped.items()
    ]

    compacted_ctx: dict[str, Any] = {
        "assunto": subject_labels.get(subject, subject),
        "codigo_assunto": subject,
        "data_referencia": ref_date,
        "estado": state,
        "completude": completeness,
        "ferramentas_executadas": list(copilot_result.get("executed_tools") or []),
        "valores_disponiveis": available_items,
        "valores_indisponiveis_agrupados": unavailable_compact,
        "campos_ausentes": missing_fields,
    }
    if compacted_goal is not None:
        compacted_ctx["meta_selecionada"] = compacted_goal

    compacted_ctx["escopo_contexto"] = {
        "itens_totais": total_smart_values,
        "itens_disponiveis_incluidos": len(available_items),
        "itens_indisponiveis_agrupados": sum(len(v) for v in unavailable_grouped.values()),
        "itens_omitidos_por_orcamento": len(omitted_items),
        "referencias_canonicas_totais": len(raw_sources),
        "referencias_enviadas": len(ref_map.short_references),
        "truncamento_silencioso": False,
        **({"itens_omitidos": omitted_items} if omitted_items else {}),
    }

    localized = build_localized_ai_context_payload(compacted_ctx)
    token_report = analyze_payload_tokens(
        localized_context=localized,
        source_refs=ref_map.short_references,
    )
    return CompactedNarrationBundle(
        localized_context=localized,
        ref_map=ref_map,
        metrics={
            "estimated_input_tokens": token_report["estimated_total_input_tokens"],
            "context_tokens": token_report["context_tokens"],
            "source_refs_tokens": token_report["source_refs_tokens"],
            "safety_margin_tokens": token_report["safety_margin_tokens"],
            "short_ref_count": len(ref_map.short_references),
            "canonical_ref_count": len(raw_sources),
            "items_included": len(available_items),
            "items_total": total_smart_values,
            "omitted_items_count": len(omitted_items),
            "silent_truncation": False,
        },
    )
