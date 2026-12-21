"""Unit tests for enriched Deterministic Intelligence insights, intents and orchestrator."""
from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException

from backend.application.services.deterministic_intelligence import (
    answer_intent,
    build_insights,
    render_briefing,
)
from backend.application.services.deterministic_intelligence_orchestrator import (
    validate_intelligence_month,
)


def test_goal_monitoring_and_observed_composition_produce_facts_and_next_steps():
    result = build_insights(
        month="2026-11",
        budget=None,
        cashflow=None,
        occurrences=[],
        recurrences=None,
        completeness={"state": "PARTIAL"},
        income=None,
        market=None,
        pending_imports=[
            {"id": "run-1", "provider": "MYPROFIT_EVOLUCAO", "start_time": "2026-11-30T10:00:00Z"}
        ],
        wealth_home=None,
        goal_monitoring={
            "total_goals": 3,
            "not_started": 0,
            "in_progress": 1,
            "achieved": 1,
            "exceeded": 0,
            "negative_current": 0,
            "unavailable": 1,
            "missing_current_count": 1,
            "missing_contribution_count": 2,
        },
        observed_composition={
            "state": "PARTIAL",
            "currency": "BRL",
            "reference_date": "2026-11-30",
            "observed_subtotal": "125000.50",
            "top5_concentration_percent": "78.4",
            "coverage": {"included": 8, "source_rows": 10, "excluded": 2},
        },
    )

    fact_codes = {f["code"] for f in result["facts"]}
    assert "GOALS_PROGRESS_SUMMARY" in fact_codes
    assert "OBSERVED_PORTFOLIO_SUBTOTAL" in fact_codes
    assert "OBSERVED_PORTFOLIO_TOP5" in fact_codes

    insight_codes = {i["code"] for i in result["insights"]}
    assert "GOALS_MISSING_CURRENT_AMOUNT" in insight_codes
    assert "GOALS_MISSING_CONTRIBUTION" in insight_codes
    assert "OBSERVED_COMPOSITION_PARTIAL" in insight_codes

    step_codes = {s["code"] for s in result["next_steps"]}
    assert step_codes >= {
        "CHECK_MONTHLY_COVERAGE",
        "REVIEW_PENDING_IMPORTS",
        "COMPLETE_GOAL_CURRENT_AMOUNT",
        "COMPLETE_GOAL_CONTRIBUTION",
    }

    goals_answer = answer_intent(result, "GOALS")
    assert goals_answer["state"] == "AVAILABLE"
    assert goals_answer["llm_used"] is False
    assert "OWNED_GOALS" in goals_answer["sources"]

    portfolio_answer = answer_intent(result, "PORTFOLIO")
    assert portfolio_answer["state"] == "AVAILABLE"
    assert "OBSERVED_COMPOSITION" in portfolio_answer["sources"]
    assert "125000.50 BRL" in portfolio_answer["answer"]

    briefing = render_briefing(result, "PORTFOLIO", today=date(2026, 12, 8))
    assert "OBSERVED_COMPOSITION" in briefing["sources"]
    assert "78.4%" in briefing["content"]


def test_validate_intelligence_month_rejects_future_and_malformed():
    assert validate_intelligence_month("2026-11", today=date(2026, 12, 14)) == "2026-11"
    with pytest.raises(HTTPException) as exc:
        validate_intelligence_month("2027-01", today=date(2026, 12, 14))
    assert exc.value.status_code == 422
    with pytest.raises(HTTPException):
        validate_intelligence_month("2026-13", today=date(2026, 12, 14))
