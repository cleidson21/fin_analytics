"""Read-only, versioned diagnostics of governed Pierre transactions (GOV-01–16)."""
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from decimal import ROUND_HALF_EVEN

VALID = "VALID"
ATTENTION = "ATTENTION"
INCONSISTENT = "INCONSISTENT"
INDETERMINATE = "INDETERMINATE"
NOT_APPLICABLE = "NOT_APPLICABLE"
RULES = (
    "GOV.IDENTITY.v1", "GOV.ACCOUNT.v1", "GOV.MONEY.v1", "GOV.TIME.v1",
    "GOV.STATUS.v1", "GOV.CLASSIFICATION.v1", "GOV.CATEGORY.v1",
    "GOV.INSTALLMENT.v1", "GOV.DUPLICATE.v1", "GOV.PIX.v1", "GOV.CARD.v1",
    "GOV.TRANSFER.v1", "GOV.BOLETO.v1", "GOV.REFUND.v1", "GOV.INVESTMENT.v1",
)
KIND_TYPES = {
    "GOV.PIX.v1": {"PIX"},
    "GOV.CARD.v1": {"CARD", "CREDIT_CARD", "CARD_PAYMENT"},
    "GOV.TRANSFER.v1": {"TRANSFER", "TED"},
    "GOV.BOLETO.v1": {"BOLETO"},
    "GOV.REFUND.v1": {"REFUND", "REVERSAL", "ESTORNO"},
    "GOV.INVESTMENT.v1": {"INVESTMENT", "INVESTMENT_TRANSFER"},
}


def _result(state: str, evidence: str) -> dict:
    return {"state": state, "evidence": evidence}


def _duplicate_key(tx) -> tuple:
    return (tx.provider, tx.account_provider, tx.account_external_id, tx.date,
            tx.amount, tx.currency, tx.type, tx.effective_description)


def evaluate_transactions(transactions, *, money, account_keys: set[tuple[str, str]],
                          today: date) -> list[dict]:
    """Evaluate one bounded monthly batch; no writes, type inference or external calls."""
    duplicates = Counter(_duplicate_key(tx) for tx in transactions)
    rows = []
    for tx in transactions:
        values: dict[str, dict] = {}
        identity = all(isinstance(value, str) and value.strip() for value in
                       (tx.provider, tx.external_id, tx.account_provider, tx.account_external_id))
        values["GOV.IDENTITY.v1"] = _result(VALID if identity else INCONSISTENT,
                                            "COMPOSITE_IDENTITIES_PRESENT" if identity else "IDENTITY_COMPONENT_MISSING")
        account_ok = (tx.account_provider, tx.account_external_id) in account_keys
        values["GOV.ACCOUNT.v1"] = _result(VALID if account_ok else INCONSISTENT,
                                           "CERTIFIED_ACCOUNT_REFERENCE" if account_ok else "ACCOUNT_REFERENCE_MISSING")
        currency = tx.currency or ""
        amount = tx.amount
        if not isinstance(amount, Decimal) or not amount.is_finite() or not currency or len(currency) != 3:
            values["GOV.MONEY.v1"] = _result(INCONSISTENT, "ORIGINAL_MONEY_INVALID")
        else:
            resolved = money.resolve(tx)
            values["GOV.MONEY.v1"] = _result(
                VALID if resolved.brl_amount is not None else INDETERMINATE,
                resolved.source or resolved.reason or "NORMALIZATION_UNAVAILABLE")
        dated = isinstance(tx.date, datetime)
        values["GOV.TIME.v1"] = _result(
            INCONSISTENT if not dated else ATTENTION if tx.date.date() > today else VALID,
            "DATE_MISSING" if not dated else "FUTURE_DATED" if tx.date.date() > today else "DATE_PRESENT")
        values["GOV.STATUS.v1"] = _result(
            ATTENTION if tx.status == "PENDING" else VALID if tx.status == "POSTED" else INDETERMINATE,
            "PROVISIONAL" if tx.status == "PENDING" else "POSTED" if tx.status == "POSTED" else "STATUS_UNRECOGNIZED")
        classification = tx.economic_classification
        governance = tx.governance_status
        if governance == "PENDING" and classification is None:
            values["GOV.CLASSIFICATION.v1"] = _result(INDETERMINATE, "AWAITING_HUMAN_CLASSIFICATION")
        elif governance == "CLASSIFIED" and classification in {"ENTRADA", "SAIDA", "IGNORAR"}:
            values["GOV.CLASSIFICATION.v1"] = _result(VALID, "GOVERNED_CLASSIFICATION_PRESENT")
        else:
            values["GOV.CLASSIFICATION.v1"] = _result(INCONSISTENT, "GOVERNANCE_CLASSIFICATION_CONFLICT")
        if classification == "IGNORAR":
            values["GOV.CATEGORY.v1"] = _result(NOT_APPLICABLE, "IGNORED_TRANSACTION")
        elif (tx.effective_category or "").strip():
            values["GOV.CATEGORY.v1"] = _result(VALID, "EFFECTIVE_CATEGORY_PRESENT")
        elif (tx.category or "").strip():
            values["GOV.CATEGORY.v1"] = _result(ATTENTION, "EFFECTIVE_CATEGORY_MISSING")
        else:
            values["GOV.CATEGORY.v1"] = _result(INDETERMINATE, "SOURCE_CATEGORY_UNAVAILABLE")
        number, total = tx.installment_number, tx.total_installments
        if number is None and total is None:
            values["GOV.INSTALLMENT.v1"] = _result(NOT_APPLICABLE, "NO_INSTALLMENT_FIELDS")
        elif number is None or total is None:
            values["GOV.INSTALLMENT.v1"] = _result(INDETERMINATE, "INSTALLMENT_PAIR_INCOMPLETE")
        elif number < 1 or total < 1 or number > total:
            values["GOV.INSTALLMENT.v1"] = _result(INCONSISTENT, "INSTALLMENT_RANGE_INVALID")
        else:
            values["GOV.INSTALLMENT.v1"] = _result(VALID, "INSTALLMENT_RANGE_VALID")
        duplicate = duplicates[_duplicate_key(tx)] > 1
        values["GOV.DUPLICATE.v1"] = _result(ATTENTION if duplicate else VALID,
                                             "SAME_ACCOUNT_DATE_AMOUNT_TYPE_DESCRIPTION" if duplicate else "NO_EXACT_ECONOMIC_MATCH")
        tx_type = (tx.type or "").upper()
        for rule, types in KIND_TYPES.items():
            if tx_type not in types:
                values[rule] = _result(NOT_APPLICABLE, "EXPLICIT_TYPE_NOT_MATCHED")
            elif rule == "GOV.PIX.v1":
                present = bool(tx.payer_name or tx.receiver_name)
                values[rule] = _result(VALID if present else INDETERMINATE,
                                       "COUNTERPART_FIELD_PRESENT" if present else "SOURCE_COUNTERPART_UNAVAILABLE")
            elif rule == "GOV.CARD.v1":
                present = bool(tx.bill_id)
                values[rule] = _result(VALID if present else INDETERMINATE,
                                       "BILL_REFERENCE_PRESENT" if present else "SOURCE_BILL_REFERENCE_UNAVAILABLE")
            elif rule in {"GOV.TRANSFER.v1", "GOV.BOLETO.v1"}:
                present = bool(tx.receiver_name or tx.payer_name)
                values[rule] = _result(VALID if present else INDETERMINATE,
                                       "COUNTERPART_FIELD_PRESENT" if present else "SOURCE_COUNTERPART_UNAVAILABLE")
            elif rule == "GOV.REFUND.v1":
                values[rule] = _result(ATTENTION if classification == "SAIDA" else
                                       INDETERMINATE if classification is None else VALID,
                                       "REFUND_CLASSIFIED_AS_EXPENSE" if classification == "SAIDA" else
                                       "CLASSIFICATION_PENDING" if classification is None else "REFUND_REVIEWED")
            else:
                present = bool(tx.investment_name)
                values[rule] = _result(VALID if present else INDETERMINATE,
                                       "INVESTMENT_CONTEXT_PRESENT" if present else "INVESTMENT_CONTEXT_UNAVAILABLE")
        rows.append({"provider": tx.provider, "external_id": tx.external_id,
                     "account_provider": tx.account_provider, "account_external_id": tx.account_external_id,
                     "date": tx.date.date().isoformat() if dated else None,
                     "type": tx.type, "description": tx.effective_description,
                     "category": tx.effective_category, "rules": values})
    return rows


def summarize(rows: list[dict], *, month: str, source: str | None) -> dict:
    metrics = []
    affected = set()
    for rule in RULES:
        counts = Counter(row["rules"][rule]["state"] for row in rows)
        eligible = len(rows) - counts[NOT_APPLICABLE]
        evaluable = counts[VALID] + counts[ATTENTION] + counts[INCONSISTENT]
        rule_affected = { (row["provider"], row["external_id"]) for row in rows
                          if row["rules"][rule]["state"] in {ATTENTION, INCONSISTENT} }
        affected |= rule_affected
        metrics.append({"rule_id": rule, "eligible": eligible, "evaluable": evaluable,
                        "valid": counts[VALID], "attention": counts[ATTENTION],
                        "inconsistent": counts[INCONSISTENT], "indeterminate": counts[INDETERMINATE],
                        "not_applicable": counts[NOT_APPLICABLE],
                        "issue_occurrences": counts[ATTENTION] + counts[INCONSISTENT],
                        "affected_transactions": len(rule_affected),
                        "quality_percent": str((Decimal(counts[VALID]) * 100 / evaluable).quantize(Decimal("0.01"))) if evaluable else None,
                        "coverage_percent": str((Decimal(evaluable) * 100 / eligible).quantize(Decimal("0.01"))) if eligible else None,
                        "numerator": counts[VALID], "denominator": evaluable,
                        "eligibility": "EXPLICIT_TYPE" if rule in KIND_TYPES else
                                       "INSTALLMENT_FIELDS" if rule == "GOV.INSTALLMENT.v1" else
                                       "NON_IGNORED" if rule == "GOV.CATEGORY.v1" else "ALL_TRANSACTIONS"})
    return {"month": month, "source": source, "mode": "RECOMPUTED_CURRENT_STATE",
            "transactions_analyzed": len(rows),
            "issue_occurrences": sum(item["issue_occurrences"] for item in metrics),
            "affected_transactions": len(affected), "rules": metrics,
            "global_score": global_quality_score(metrics)}


def global_quality_score(metrics: list[dict]) -> dict:
    """SCORE-01–14: equal rule weights, with coverage kept outside the score."""
    included = []
    excluded = []
    values = []
    applicable = 0
    for item in metrics:
        if item["eligible"] == 0:
            excluded.append({"rule_id": item["rule_id"], "reason": "NOT_APPLICABLE"})
            continue
        applicable += 1
        if item["evaluable"] == 0:
            excluded.append({"rule_id": item["rule_id"], "reason": "NO_EVALUABLE_ROWS"})
            continue
        included.append(item["rule_id"])
        values.append(Decimal(item["valid"]) / Decimal(item["evaluable"]))
    partial = any(item["eligible"] > item["evaluable"] for item in metrics)
    score = (sum(values, Decimal(0)) * Decimal(100) / len(values)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_EVEN) if values else None
    return {"method_version": "SCORE.EQUAL_RULE_MEAN.v1",
            "status": "UNAVAILABLE" if score is None else "PARTIAL" if partial else "COMPLETE",
            "score_percent": str(score) if score is not None else None,
            "applicable_rules": applicable, "evaluable_rules": len(values),
            "indeterminate_occurrences": sum(item["indeterminate"] for item in metrics),
            "included_rules": included, "excluded_rules": excluded,
            "population": "GOVERNED_PIERRE_TRANSACTIONS_RECOMPUTED_CURRENT_STATE"}
