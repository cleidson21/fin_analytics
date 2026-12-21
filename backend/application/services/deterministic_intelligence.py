"""Factual insights and on-demand briefings over already governed read models."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal


BRIEFING_TYPES = frozenset({"DAILY", "WEEKLY", "MONTHLY", "PORTFOLIO", "BUDGET", "GOALS", "MARKET"})
INTENTS = {
    "BUDGET": ("MONTHLY_BUDGET",),
    "MONITOR": ("MONITOR",),
    "COVERAGE": ("PIERRE_COMPLETENESS",),
    "MARKET": ("BCB_SGS",),
    "INCOME": ("INCOME_MYPROFIT",),
    "GOALS": ("OWNED_GOALS",),
    "PORTFOLIO": ("WEALTH_HOME_INVESTMENTS", "OBSERVED_COMPOSITION", "INCOME_MYPROFIT"),
}


def build_insights(*, month: str, budget: dict | None, cashflow: dict | None,
                   occurrences: list[dict] | None, recurrences: dict | None,
                   completeness: dict | None, income: dict | None,
                   market: list[dict] | None, pending_imports: list[dict] | None,
                   wealth_home: dict | None = None,
                   goal_monitoring: dict | None = None,
                   observed_composition: dict | None = None) -> dict:
    items = []
    limitations = []
    facts = []
    next_steps = []
    seen_step_codes: set[str] = set()

    def add_step(code: str, title: str, detail: str, href: str, cta_label: str) -> None:
        if code in seen_step_codes:
            return
        seen_step_codes.add(code)
        next_steps.append({
            "id": f"STEP:{code}",
            "code": code,
            "title": title,
            "detail": detail,
            "href": href,
            "cta_label": cta_label,
        })

    def fact(code: str, label: str, value: str, source: str, reference: str,
             coverage: str, href: str) -> None:
        facts.append({"code": code, "label": label, "value": value, "source": source,
                      "reference": reference, "coverage": coverage, "href": href})

    def add(code: str, severity: str, title: str, detail: str, source: str,
            reference: str, href: str) -> None:
        items.append({"id": f"{code}:{reference}", "code": code, "severity": severity,
                      "title": title, "detail": detail, "source": source,
                      "reference": reference, "availability": "AVAILABLE", "href": href})

    if cashflow is None or (cashflow.get("income_brl") is None and cashflow.get("expense_brl") is None):
        limitations.append("GOVERNED_CASHFLOW_UNAVAILABLE")
    else:
        coverage = cashflow["coverage"] + ("; PROVISIONAL" if cashflow.get("provisional") else "")
        if cashflow.get("income_brl") is not None:
            fact("CASHFLOW_INCOME", "Receitas elegíveis observadas", f"{cashflow['income_brl']} BRL",
                 "GOVERNED_CASHFLOW", month, coverage, "/transactions")
        if cashflow.get("expense_brl") is not None:
            fact("CASHFLOW_EXPENSE", "Despesas elegíveis observadas", f"{cashflow['expense_brl']} BRL",
                 "GOVERNED_CASHFLOW", month, coverage, "/transactions")
        if cashflow.get("income_brl") is None or cashflow.get("expense_brl") is None:
            limitations.append("CASHFLOW_CLASS_ABSENT_NOT_ZERO")
        elif Decimal(cashflow["expense_brl"]) > Decimal(cashflow["income_brl"]):
            add("CASHFLOW_DEFICIT", "ATTENTION", "Despesas superiores às receitas observadas",
                f"Despesas {cashflow['expense_brl']} BRL; receitas {cashflow['income_brl']} BRL. "
                "Cobertura da competência não necessariamente completa.",
                "GOVERNED_CASHFLOW", month, "/transactions")

    if budget is None:
        limitations.append("MONTHLY_BUDGET_UNAVAILABLE")
    else:
        if budget.get("planned_brl") is not None:
            fact("BUDGET_PLANNED", "Limites cadastrados", f"{budget['planned_brl']} BRL",
                 "MONTHLY_BUDGET", month, "DECLARED_LIMITS_ONLY", "/budget")
        if budget.get("realized_brl") is not None:
            fact("BUDGET_REALIZED", "Despesas elegíveis registradas",
                 f"{budget['realized_brl']} BRL", "MONTHLY_BUDGET", month,
                 "PARTIAL_MONTH" if budget.get("partial_month") else "GOVERNED_EXPENSE_READ", "/budget")
        for row in budget.get("categories", []):
            identity = f"{month}:{row['category_provider']}:{row['category_name']}"
            if row.get("uncovered_count", 0):
                add("BUDGET_MONEY_GAP", "ATTENTION", "Despesa sem cobertura monetária",
                    f"{row['category_display_name']}: {row['uncovered_count']} registro(s) sem valor elegível.",
                    "MONTHLY_BUDGET", identity, "/budget")
                add_step(
                    "REVIEW_BUDGET_GAPS",
                    "Revisar lançamentos sem cobertura monetária",
                    "Há despesas no orçamento sem valor em BRL comprovado; confira a classificação em Transações.",
                    "/transactions",
                    "Revisar transações",
                )
            elif row.get("exceeded_brl") is not None and Decimal(row["exceeded_brl"]) > 0:
                add("BUDGET_EXCEEDED", "OCCURRENCE", "Limite orçamentário excedido",
                    f"{row['category_display_name']}: excedente observado de {row['exceeded_brl']} BRL.",
                    "MONTHLY_BUDGET", identity, "/budget")
            elif row.get("used_percent") is not None and Decimal(row["used_percent"]) >= 100:
                add("BUDGET_REACHED", "ATTENTION", "Limite orçamentário atingido",
                    f"{row['category_display_name']}: utilização observada de {row['used_percent']}%.",
                    "MONTHLY_BUDGET", identity, "/budget")

    if occurrences is None:
        limitations.append("MONITOR_UNAVAILABLE")
    else:
        pending_count = sum(row.get("acknowledged_at") is None for row in occurrences)
        fact("MONITOR_PENDING_COUNT", "Ocorrências não reconhecidas", str(pending_count),
             "MONITOR", month, "RECORDED_OCCURRENCES_ONLY", "/wealth/monitor")
        for row in occurrences:
            if row.get("acknowledged_at") is None:
                add("MONITOR_UNACKNOWLEDGED", "OCCURRENCE", "Ocorrência do Monitor não reconhecida",
                    f"{row['kind']} · {row['entity_key']}; avaliação em {row['observed_at']}.",
                    "MONITOR", row["id"], "/wealth/monitor")
        if pending_count > 0:
            add_step(
                "REVIEW_MONITOR_OCCURRENCES",
                "Reconhecer ocorrências do Monitor",
                f"{pending_count} ocorrência(s) aguardam conferência manual no Monitor.",
                "/wealth/monitor",
                "Abrir Monitor",
            )

    if recurrences is None:
        limitations.append("RECURRING_EXPENSES_UNAVAILABLE")
    else:
        estimate = recurrences.get("estimate_summary") or {}
        fact("RECURRENCE_CONFIRMED", "Recorrências confirmadas",
             str(estimate.get("confirmed_count", 0)), "RECURRING_EXPENSES",
             recurrences.get("as_of", month), "CONFIRMED_DECISIONS_ONLY", "/recurring-expenses")
        if estimate.get("available_monthly_brl") is not None:
            fact("RECURRENCE_MONTHLY_ESTIMATE", "Equivalente mensal estimado",
                 f"{estimate['available_monthly_brl']} BRL", "RECURRING_EXPENSES",
                 recurrences.get("as_of", month),
                 f"ESTIMATE_NOT_EFFECTIVE_EXPENSE; coverage={estimate.get('coverage', 'UNKNOWN')}",
                 "/recurring-expenses")

    if completeness is None:
        limitations.append("MONTHLY_COMPLETENESS_UNAVAILABLE")
    elif completeness.get("state") != "COMPLETE":
        add("MONTHLY_COVERAGE", "ATTENTION", "Cobertura mensal não comprovada",
            f"Competência {month}: {completeness.get('state', 'INDETERMINATE')}. Não equivale a fluxo zero.",
            "PIERRE_COMPLETENESS", month, "/governance/quality")
        add_step(
            "CHECK_MONTHLY_COVERAGE",
            "Verificar cobertura da competência",
            f"A competência {month} ainda não possui completude comprovada; acompanhe em Qualidade.",
            "/governance/quality",
            "Ver Qualidade",
        )
    if completeness is not None:
        fact("MONTHLY_COMPLETENESS", "Completude comprovada", completeness.get("state", "INDETERMINATE"),
             "PIERRE_COMPLETENESS", month, "CERTIFICATE_ACCOUNT_SCOPE_ONLY", "/governance/quality")

    if income is None:
        limitations.append("INCOME_UNAVAILABLE")
    else:
        recorded = income.get("recorded_myprofit") or {}
        fact("INCOME_OBSERVED_EVENTS", "Eventos realizados registrados", str(income.get("observed_event_count", 0)),
             "INCOME_MYPROFIT", income.get("as_of", month), "RECORDED_EVENTS_NOT_MONTH_COMPLETE", "/wealth/dividends")
        for row in recorded.get("monthly", []):
            if row.get("month") == month and row.get("amount") is not None:
                fact("INCOME_RECORDED", f"Proventos registrados MyProfit ({row['event_type']})",
                     f"{row['amount']} {row['currency']}", "INCOME_MYPROFIT", month,
                     "SOURCE_PRESENTATION; GROSS_NET_UNCERTIFIED", "/wealth/dividends")
        excluded = recorded.get("excluded_unverified_count")
        if excluded:
            add("INCOME_EVIDENCE_GAP", "ATTENTION", "Proventos sem evidência monetária suficiente",
                f"{excluded} evento(s) realizados fora da medida MyProfit agregável.",
                "INCOME_MYPROFIT", income.get("as_of", month), "/wealth/dividends")

    if market is None:
        limitations.append("MARKET_UNAVAILABLE")
    else:
        for series in market:
            if series.get("last_known"):
                observed = series["last_known"]
                fact("MARKET_LAST_KNOWN", series["concept"], f"{observed['value']} {series['unit']}",
                     "BCB_SGS", observed["observation_date"],
                     f"LAST_KNOWN; freshness={series['freshness']}", "/wealth/market")
            if series.get("last_known") and series.get("freshness") not in {"CURRENT", "FRESH"}:
                add("MARKET_FRESHNESS", "INFORMATION", "Indicador sem freshness atual comprovada",
                    f"{series['concept']}: última observação {series['last_known']['observation_date']}; freshness {series['freshness']}.",
                    "BCB_SGS", series["key"], "/wealth/market")

    if pending_imports is None:
        limitations.append("IMPORT_STATUS_UNAVAILABLE")
    else:
        for run in pending_imports:
            add("IMPORT_PENDING", "INFORMATION", "Importação pendente de revisão",
                f"Origem {run['provider']}; iniciada em {run['start_time']}. O conflito deve ser conferido na prévia.",
                "IMPORT_RUN", run["id"], f"/governance/imports/review?run={run['id']}")
        if pending_imports:
            add_step(
                "REVIEW_PENDING_IMPORTS",
                "Concluir revisão de importações pendentes",
                f"{len(pending_imports)} importação(ões) MyProfit aguardam análise de efeitos e decisão.",
                "/governance/imports",
                "Revisar importações",
            )

    if wealth_home is None:
        limitations.append("WEALTH_HOME_UNAVAILABLE")
    else:
        goals = wealth_home["goals"]
        if goals["status"] == "AVAILABLE":
            fact("GOALS_COUNT", "Metas cadastradas", str(goals["total_count"]),
                 "OWNED_GOALS", month, goals["source"]["completeness"],
                 "/wealth-intelligence/goals")
        else:
            limitations.append("OWNED_GOALS_UNAVAILABLE")
        health = wealth_home["health"]
        if health["status"] == "AVAILABLE" and health["net_cashflow"] is not None:
            fact("HEALTH_NET_CASHFLOW", "Fluxo líquido da Saúde Financeira",
                 f"{health['net_cashflow']} {health['currency']}", "WEALTH_HOME_HEALTH",
                 health["reference_month"], health["source"]["completeness"],
                 "/wealth-intelligence/health")
        else:
            limitations.append("WEALTH_HOME_HEALTH_UNAVAILABLE")
        investments = wealth_home["investments"]
        if investments["status"] == "AVAILABLE" and investments["investment_wealth"] is not None:
            fact("INVESTMENT_AGGREGATE", "Patrimônio de investimentos agregado",
                 f"{investments['investment_wealth']} {investments['currency']}",
                 "WEALTH_HOME_INVESTMENTS", investments["snapshot_reference_month"] or month,
                 investments["source"]["completeness"], "/wealth-intelligence/position")
        else:
            limitations.append("WEALTH_HOME_INVESTMENTS_UNAVAILABLE")

    if goal_monitoring is not None:
        total_goals = goal_monitoring.get("total_goals", 0)
        in_progress = goal_monitoring.get("in_progress", 0)
        achieved_total = goal_monitoring.get("achieved", 0) + goal_monitoring.get("exceeded", 0)
        missing_current = goal_monitoring.get("missing_current_count", 0)
        missing_contribution = goal_monitoring.get("missing_contribution_count", 0)
        if total_goals > 0:
            fact("GOALS_PROGRESS_SUMMARY", "Metas em andamento / alcançadas",
                 f"{in_progress} em andamento · {achieved_total} alcançada(s)",
                 "OWNED_GOALS", month, "DECLARED_GOALS_MONITORING",
                 "/wealth-intelligence/goals")
        if missing_current > 0:
            add("GOALS_MISSING_CURRENT_AMOUNT", "INFORMATION",
                "Metas sem valor atual informado",
                f"{missing_current} meta(s) ainda não possuem valor atual declarado para acompanhamento de progresso.",
                "OWNED_GOALS", month, "/wealth-intelligence/goals")
            add_step(
                "COMPLETE_GOAL_CURRENT_AMOUNT",
                "Informar valor atual nas metas",
                f"{missing_current} meta(s) estão sem valor atual declarado; atualize-as para habilitar o acompanhamento.",
                "/wealth-intelligence/goals",
                "Atualizar metas",
            )
        if missing_contribution > 0:
            add("GOALS_MISSING_CONTRIBUTION", "INFORMATION",
                "Metas sem aporte mensal planejado",
                f"{missing_contribution} meta(s) não têm aporte mensal declarado para simulações rápidas.",
                "OWNED_GOALS", month, "/wealth-intelligence/goals")
            add_step(
                "COMPLETE_GOAL_CONTRIBUTION",
                "Definir aporte mensal nas metas",
                f"{missing_contribution} meta(s) estão sem aporte mensal planejado; informe ou simule em conjunto.",
                "/wealth-intelligence/goals",
                "Simular aportes",
            )

    if observed_composition is not None and observed_composition.get("state") in {"AVAILABLE", "PARTIAL"}:
        comp_currency = observed_composition.get("currency") or "BRL"
        comp_ref = observed_composition.get("reference_date") or month
        cov = observed_composition.get("coverage") or {}
        cov_label = (
            f"SOURCE_OBSERVED; {cov.get('included', 0)}/{cov.get('source_rows', 0)} posições; "
            f"{'PARTIAL' if observed_composition.get('state') == 'PARTIAL' else 'COVERED'}"
        )
        if observed_composition.get("observed_subtotal") is not None:
            fact(
                "OBSERVED_PORTFOLIO_SUBTOTAL",
                "Subtotal informado da carteira (MyProfit)",
                f"{observed_composition['observed_subtotal']} {comp_currency}",
                "OBSERVED_COMPOSITION",
                comp_ref,
                cov_label,
                "/wealth/allocation",
            )
        if observed_composition.get("top5_concentration_percent") is not None:
            fact(
                "OBSERVED_PORTFOLIO_TOP5",
                "Concentração Top 5 (parcela coberta)",
                f"{observed_composition['top5_concentration_percent']}%",
                "OBSERVED_COMPOSITION",
                comp_ref,
                cov_label,
                "/wealth/allocation",
            )
        if observed_composition.get("state") == "PARTIAL":
            add(
                "OBSERVED_COMPOSITION_PARTIAL",
                "INFORMATION",
                "Composição da carteira com cobertura parcial",
                f"{cov.get('included', 0)} de {cov.get('source_rows', 0)} posições cobertas na referência {comp_ref}; "
                "o subtotal não representa a carteira integral.",
                "OBSERVED_COMPOSITION",
                comp_ref,
                "/wealth/allocation",
            )

    return {"contract": "DETERMINISTIC_INSIGHTS.v1", "month": month,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "state": "PARTIAL" if limitations else "AVAILABLE", "insights": items,
            "facts": facts,
            "limitations": limitations,
            "next_steps": next_steps,
            "goal_monitoring": goal_monitoring,
            "scope": "AUTHENTICATED_CERTIFIED_OWNER", "historical_mode": "RECOMPUTED_CURRENT_EVIDENCE"}


def render_briefing(snapshot: dict, kind: str, *, today: date | None = None) -> dict:
    if kind not in BRIEFING_TYPES:
        raise ValueError("BRIEFING_TYPE_INVALID")
    reference = today or date.today()
    labels = {"DAILY": "Diário", "WEEKLY": "Semanal", "MONTHLY": "Mensal",
              "PORTFOLIO": "Patrimonial", "BUDGET": "Orçamentário", "GOALS": "Metas", "MARKET": "Mercado"}
    source_filter = {"BUDGET": {"MONTHLY_BUDGET", "RECURRING_EXPENSES"}, "MARKET": {"BCB_SGS"},
                     "PORTFOLIO": {"INCOME_MYPROFIT", "WEALTH_HOME_INVESTMENTS", "OBSERVED_COMPOSITION"},
                     "GOALS": {"OWNED_GOALS"}}
    selected = [item for item in snapshot["insights"]
                if kind not in source_filter or item["source"] in source_filter[kind]]
    selected_facts = [item for item in snapshot["facts"]
                      if kind not in source_filter or item["source"] in source_filter[kind]]
    sources = sorted({item["source"] for item in selected + selected_facts})
    lines = [f"Briefing {labels[kind]} — referência {reference.isoformat()}",
             f"Competência financeira consultada: {snapshot['month']}",
             "Fatos observados no estado atual das fontes; não são fotografia histórica imutável."]
    lines.extend(f"- {item['label']}: {item['value']} (fonte {item['source']}; referência {item['reference']}; cobertura {item['coverage']})"
                 for item in selected_facts)
    lines.extend(f"- {item['title']}: {item['detail']} (fonte {item['source']}; referência {item['reference']})"
                 for item in selected)
    if not selected and not selected_facts:
        lines.append("Nenhum fato elegível para este recorte; ausência de evidência não significa valor zero.")
    if snapshot["limitations"]:
        lines.append("Limitações: " + ", ".join(snapshot["limitations"]))
    return {"kind": kind, "reference_date": reference.isoformat(), "month": snapshot["month"],
            "state": "PARTIAL" if snapshot["limitations"] or not (selected or selected_facts) else "AVAILABLE",
            "sources": sources, "coverage": snapshot["state"],
            "limitations": snapshot["limitations"] + (["NO_ELIGIBLE_FACTS_FOR_KIND"] if not (selected or selected_facts) else []),
            "content": "\n".join(lines), "generated_at": datetime.now(timezone.utc).isoformat(),
            "methodology": "DETERMINISTIC_TEMPLATE.v1", "llm_used": False}


def answer_intent(snapshot: dict, intent: str) -> dict:
    if intent not in INTENTS:
        raise ValueError("INTELLIGENCE_INTENT_UNKNOWN")
    target_sources = set(INTENTS[intent])
    facts = [item for item in snapshot["facts"] if item["source"] in target_sources]
    insights = [item for item in snapshot["insights"] if item["source"] in target_sources]
    matched_sources = sorted({item["source"] for item in facts + insights})
    return {"intent": intent, "answer": "\n".join(
        [f"{item['label']}: {item['value']} (referência {item['reference']}; cobertura {item['coverage']})" for item in facts] +
        [f"{item['title']}: {item['detail']} (referência {item['reference']})" for item in insights])
        if facts or insights else "Nenhum fato elegível para esta consulta; isso não comprova valor zero.",
        "state": "AVAILABLE" if facts or insights else "INSUFFICIENT_EVIDENCE",
        "facts": facts, "insights": insights, "sources": matched_sources,
        "month": snapshot["month"], "limitations": snapshot["limitations"],
        "model_id": "DETERMINISTIC_NO_LLM.v1", "llm_used": False,
        "provenance": "GOVERNED_READ_MODELS", "external_dispatch": False}
