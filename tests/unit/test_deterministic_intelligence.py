from datetime import date

import pytest

from backend.application.services.deterministic_intelligence import (
    answer_intent, build_insights, render_briefing,
)


def snapshot():
    return build_insights(
        month="2026-11",
        cashflow={"income_brl": "100.00", "expense_brl": "120.00", "transaction_count": 2,
                  "provisional": False, "coverage": "GOVERNED_RECORDS_ONLY"},
        budget={"planned_brl": "100.00", "realized_brl": "120.00", "partial_month": False,
                "categories": [{"category_provider": "pierre", "category_name": "Food",
                                "category_display_name": "Alimentação", "uncovered_count": 0,
                                "exceeded_brl": "20.00", "used_percent": "120"}]},
        occurrences=[{"id": "occ-1", "kind": "MACRO", "entity_key": "SGS:432",
                      "observed_at": "2026-11-30", "acknowledged_at": None}],
        recurrences={"as_of": "2026-12-08", "estimate_summary": {"confirmed_count": 1,
                     "available_monthly_brl": "40.00", "coverage": "PARTIAL"}},
        completeness={"state": "PARTIAL"},
        income={"as_of": "2026-12-08", "observed_event_count": 2,
                "recorded_myprofit": {"excluded_unverified_count": 1,
                                      "monthly": [{"month": "2026-11", "amount": "12.34",
                                                   "currency": "BRL", "event_type": "DIVIDEND"}]}},
        market=[{"key": "SGS:432", "concept": "Meta Selic", "unit": "PERCENT_YEAR",
                 "freshness": "UNKNOWN", "last_known": {"value": "10", "observation_date": "2026-11-01"}}],
        pending_imports=[],
    )


def test_insights_keep_provenance_and_real_facts_distinct_from_alerts():
    result = snapshot()
    assert {row["code"] for row in result["insights"]} >= {
        "BUDGET_EXCEEDED", "MONITOR_UNACKNOWLEDGED", "MONTHLY_COVERAGE",
        "INCOME_EVIDENCE_GAP", "MARKET_FRESHNESS", "CASHFLOW_DEFICIT"}
    assert {row["code"] for row in result["facts"]} >= {
        "BUDGET_REALIZED", "INCOME_RECORDED", "MARKET_LAST_KNOWN"}
    assert result["historical_mode"] == "RECOMPUTED_CURRENT_EVIDENCE"
    assert answer_intent(result, "INCOME")["llm_used"] is False


def test_briefing_is_on_demand_and_uses_only_the_requested_scope():
    result = render_briefing(snapshot(), "BUDGET", today=date(2026, 12, 8))
    assert result["llm_used"] is False
    assert "120.00 BRL" in result["content"]
    assert "Meta Selic" not in result["content"]
    assert result["sources"] == ["MONTHLY_BUDGET", "RECURRING_EXPENSES"]


def test_missing_evidence_never_becomes_zero_or_complete():
    result = build_insights(month="2026-11", budget=None, cashflow=None, occurrences=None,
                            recurrences=None,
                            completeness=None, income=None, market=None, pending_imports=None)
    assert result["state"] == "PARTIAL"
    assert result["facts"] == []
    briefing = render_briefing(result, "GOALS", today=date(2026, 12, 8))
    assert briefing["state"] == "PARTIAL"
    assert "NO_ELIGIBLE_FACTS_FOR_KIND" in briefing["limitations"]
    assert "valor zero" in briefing["content"]
    with pytest.raises(ValueError):
        answer_intent(result, "MAKE_UP_DATA")


def test_expense_without_income_evidence_does_not_become_a_deficit():
    result = build_insights(
        month="2026-11", budget=None,
        cashflow={"income_brl": None, "expense_brl": "25.00", "transaction_count": 1,
                  "provisional": False, "coverage": "GOVERNED_RECORDS_ONLY"},
        occurrences=None, recurrences=None, completeness=None, income=None,
        market=None, pending_imports=None,
    )
    assert {row["code"] for row in result["facts"]} == {"CASHFLOW_EXPENSE"}
    assert "CASHFLOW_CLASS_ABSENT_NOT_ZERO" in result["limitations"]
    assert "CASHFLOW_DEFICIT" not in {row["code"] for row in result["insights"]}


def test_home_facts_keep_independent_authority_and_goal_briefing_scope():
    result = build_insights(month="2026-11", budget=None, cashflow=None,
        occurrences=None, recurrences=None, completeness=None, income=None,
        market=None, pending_imports=None,
        wealth_home={"goals": {"status": "AVAILABLE", "total_count": 2,
                     "source": {"completeness": "COMPLETE"}},
                     "health": {"status": "UNAVAILABLE", "net_cashflow": None},
                     "investments": {"status": "UNAVAILABLE", "investment_wealth": None}})
    assert next(row for row in result["facts"] if row["code"] == "GOALS_COUNT")["value"] == "2"
    assert "WEALTH_HOME_HEALTH_UNAVAILABLE" in result["limitations"]
    briefing = render_briefing(result, "GOALS", today=date(2026, 12, 8))
    assert "Metas cadastradas: 2" in briefing["content"]
    assert "OWNED_GOALS" in briefing["sources"]
