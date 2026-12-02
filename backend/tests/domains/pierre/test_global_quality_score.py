from backend.domains.pierre.data_quality import global_quality_score


def metric(rule, valid, evaluable, eligible=None, indeterminate=0):
    return {"rule_id": rule, "valid": valid, "evaluable": evaluable,
            "eligible": evaluable if eligible is None else eligible,
            "indeterminate": indeterminate}


def test_equal_rule_mean_uses_unrounded_ratios():
    rows = [metric(f"R{i}", value, 100) for i, value in enumerate((100, 98, 94, 100, 90, 90))]
    score = global_quality_score(rows)
    assert score["score_percent"] == "95.33"
    assert score["status"] == "COMPLETE"
    assert score["evaluable_rules"] == 6


def test_score_is_not_pooled_transaction_ratio_and_reports_partial_coverage():
    score = global_quality_score([
        metric("R1", 1, 1), metric("R2", 0, 9, eligible=10, indeterminate=1),
        metric("R3", 0, 0, eligible=2, indeterminate=2), metric("R4", 0, 0, eligible=0),
    ])
    assert score["score_percent"] == "50.00"  # pooled ratio would be 10%
    assert score["status"] == "PARTIAL"
    assert score["applicable_rules"] == 3 and score["evaluable_rules"] == 2
    assert score["indeterminate_occurrences"] == 3
    assert score["excluded_rules"] == [
        {"rule_id": "R3", "reason": "NO_EVALUABLE_ROWS"},
        {"rule_id": "R4", "reason": "NOT_APPLICABLE"},
    ]


def test_no_evaluable_rule_is_unavailable_not_zero_or_hundred():
    score = global_quality_score([metric("R1", 0, 0, eligible=1, indeterminate=1)])
    assert score["score_percent"] is None and score["status"] == "UNAVAILABLE"
