"""MON.v1 deterministic comparison of an owner-declared limit and eligible fact."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


KINDS = frozenset({"ASSET_PRICE", "MACRO", "RSI14", "BUDGET_PERCENT"})
OPERATORS = frozenset({"GT", "LT"})


@dataclass(frozen=True)
class MonitorFact:
    value: str | None
    unit: str | None
    currency: str | None
    effective_at: str | None
    source: str | None
    state: str
    evidence_key: str | None


def validate_rule(kind: str, operator: str, threshold: str, unit: str, currency: str | None) -> Decimal:
    if kind not in KINDS or operator not in OPERATORS:
        raise ValueError("Unsupported alert rule")
    try:
        value = Decimal(threshold)
    except (InvalidOperation, TypeError):
        raise ValueError("Invalid threshold") from None
    if not value.is_finite() or value < 0:
        raise ValueError("Invalid threshold")
    if kind == "RSI14" and (value > 100 or unit != "RSI" or currency is not None):
        raise ValueError("Invalid RSI limit")
    if kind == "BUDGET_PERCENT" and (unit != "PERCENT" or currency is not None):
        raise ValueError("Invalid budget percent")
    if kind == "ASSET_PRICE" and (unit != "PRICE" or not currency):
        raise ValueError("Price requires native currency")
    if kind == "MACRO" and (not unit or currency is not None):
        raise ValueError("Macro unit required")
    return value


def evaluate_rule(*, kind: str, operator: str, threshold: str, unit: str,
                  currency: str | None, enabled: bool, fact: MonitorFact) -> dict:
    limit = validate_rule(kind, operator, threshold, unit, currency)
    if not enabled:
        return {"state": "DISABLED", "fact": None}
    if fact.state != "AVAILABLE":
        return {"state": "INELIGIBLE" if fact.state in {"STALE", "INELIGIBLE"} else "UNAVAILABLE",
                "reason": fact.state, "fact": None}
    if fact.unit != unit or fact.currency != currency or not fact.effective_at or not fact.evidence_key:
        return {"state": "INELIGIBLE", "reason": "FACT_IDENTITY_OR_UNIT", "fact": None}
    try:
        observed = Decimal(fact.value)
    except (InvalidOperation, TypeError):
        return {"state": "UNAVAILABLE", "reason": "MONETARY_COVERAGE", "fact": None}
    if not observed.is_finite() or (kind in {"ASSET_PRICE", "RSI14", "BUDGET_PERCENT"} and observed < 0):
        return {"state": "INELIGIBLE", "reason": "INVALID_VALUE", "fact": None}
    if kind == "RSI14" and observed > 100:
        return {"state": "INELIGIBLE", "reason": "INVALID_RSI", "fact": None}
    satisfied = observed > limit if operator == "GT" else observed < limit
    return {"state": "SATISFIED" if satisfied else "NOT_SATISFIED",
            "fact": {"value": str(observed), "unit": unit, "currency": currency,
                     "effective_at": fact.effective_at, "source": fact.source,
                     "evidence_key": fact.evidence_key}}
