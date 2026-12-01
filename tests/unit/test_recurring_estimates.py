from backend.domains.recurring_estimates import estimate_candidates


def candidate(candidate_id, period, amount="12.00", state="CONFIRMED", coverage="COMPLETE"):
    return {"candidate_id": candidate_id, "state": state, "periodicity": period,
            "money_coverage": coverage, "duplicate_like": False,
            "occurrences": [{"occurred_on": "2026-10-05", "amount_brl": amount,
                             "money_source": "ORIGINAL_BRL"}]}


def test_four_periodicities_decimal_and_no_intermediate_rounding():
    rows, summary = estimate_candidates([
        candidate("weekly", "WEEKLY", "1.00"),
        candidate("monthly", "MONTHLY", "11.11"),
        candidate("bimonthly", "BIMONTHLY", "9.99"),
        candidate("quarterly", "QUARTERLY", "1.00"),
    ])
    assert [(row["estimated_monthly_brl"], row["annual_equivalent_brl"]) for row in rows] == [
        ("4.33", "52.00"), ("11.11", "133.32"), ("5.00", "59.94"), ("0.33", "4.00")]
    # 4.333... + 11.11 + 4.995 + 0.333... = 20.77166..., final rounding only.
    assert summary["available_monthly_brl"] == "20.77"
    assert summary["coverage"] == "COMPLETE"


def test_latest_unavailable_stale_zero_and_partial_coverage():
    missing = candidate("missing", "MONTHLY", "10.00")
    missing["occurrences"].append({"occurred_on": "2026-11-05", "amount_brl": None, "money_source": None})
    stale = candidate("stale", "MONTHLY", "20.00", state="REVIEW_REQUIRED")
    partial = candidate("partial", "MONTHLY", "0.00", coverage="PARTIAL")
    rows, summary = estimate_candidates([missing, stale, partial, candidate("pending", "MONTHLY", state="CANDIDATE")])
    assert rows[0]["estimate_reason"] == "LATEST_AMOUNT_UNAVAILABLE"
    assert rows[0]["estimated_monthly_brl"] is None
    assert rows[1]["estimated_monthly_brl"] is None
    assert rows[2]["estimated_monthly_brl"] == "0.00"
    assert rows[2]["estimate_status"] == "AVAILABLE_WITH_PARTIAL_HISTORY"
    assert summary["confirmed_count"] == 2 and summary["estimated_count"] == 1
    assert summary["available_monthly_brl"] == "0.00" and summary["coverage"] == "PARTIAL"
