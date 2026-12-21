"""Canonical pt-BR context localization for local LLM consumption.

Translates internal English/phase identifiers (e.g. `certified_10_5_b`, `fire_target`)
into clear Brazilian Portuguese labels exclusively inside AI prompt/context views while
preserving every canonical API identifier, decimal string, currency, and boolean verbatim.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

LOCALIZED_CONTEXT_KEY_MAP: dict[str, str] = {
    "certified_10_5_b": "patrimonio_consolidado_certificado",
    "fire_target_brl": "meta_independencia_financeira_brl",
    "fire_target": "meta_independencia_financeira",
    "fire_progress": "progresso_independencia_financeira",
    "fire_ready": "elegivel_independencia_financeira",
    "fire_status": "status_independencia_financeira",
    "monthly_retirement_spending_brl": "renda_mensal_desejada_brl",
    "monthly_retirement_spending": "renda_mensal_desejada",
    "assumed_annual_withdrawal_rate": "taxa_retirada_anual_assumida",
    "safe_withdrawal_rate": "taxa_retirada_anual_assumida",
    "initial_wealth_brl": "patrimonio_inicial_informado_brl",
    "observed_subtotal_brl": "subtotal_observado_brl",
    "coverage_state": "cobertura_dados",
    "health_gate_open": "gate_saude_aberto",
    "eligible_positions": "posicoes_elegiveis",
    "excluded_unpriced_positions": "posicoes_sem_preco",
    "planned_budget_brl": "orcamento_planejado_brl",
    "realized_budget_brl": "orcamento_realizado_brl",
    "exceeded_category": "categoria_acima_do_limite",
    "exceeded_amount_brl": "excedente_brl",
    "cap_status": "status_capacidade_financeira",
    "cap_gate": "gate_capacidade_financeira",
    "r4b_context": "contexto_somente_leitura",
    "r4_gate_open": "gate_execucao_ia_aberto",
}

PLANNING_TERMINOLOGY_GLOSSARY_PTBR: dict[str, str] = {
    "initial_wealth": "patrimônio inicial informado no cenário",
    "final_wealth": "patrimônio projetado ao final do horizonte",
    "total_contributions": "soma dos aportes mensais do cenário",
    "total_projected_growth": "crescimento projetado pelas premissas do cenário",
    "scenario_monthly_contribution": "aporte mensal assumido no cenário",
    "expected_return_rate": "taxa de retorno anual esperada (fração decimal)",
    "inflation_rate": "taxa de inflação anual assumida (quando informada)",
    "horizon_months": "horizonte da projeção em meses",
    "fire_target": "meta de independência financeira",
    "certified_10_5_b": "patrimônio consolidado certificado (não representa valor monetário)",
}


def build_localized_ai_context_payload(data: Any) -> Any:
    """Normalize internal English/phase keys to explicit pt-BR keys for local AI models.

    Prevents literal misreadings observed in R5 homologation (e.g. `certified_10_5_b`
    read as '10,5 bilhões' and `fire_target` translated as 'objetivo de incêndio') while
    preserving every financial decimal string, integer, None, and boolean value verbatim.
    """
    if isinstance(data, Mapping):
        return {
            LOCALIZED_CONTEXT_KEY_MAP.get(str(k), k): build_localized_ai_context_payload(v)
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [build_localized_ai_context_payload(item) for item in data]
    if isinstance(data, tuple):
        return tuple(build_localized_ai_context_payload(item) for item in data)
    return data
