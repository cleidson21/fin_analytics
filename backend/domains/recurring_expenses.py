"""Conservative, deterministic expense recurrence evidence; never a future obligation."""
from __future__ import annotations

import calendar
import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from backend.domains.smart_context.recurring_income import normalize_recurring_description


@dataclass(frozen=True)
class ExpenseObservation:
    source_key: str
    provider: str
    account_scope: str
    merchant: str
    description: str
    category_provider: str
    category_name: str
    occurred_on: date
    original_amount: Decimal
    original_currency: str
    amount_brl: Decimal | None
    money_source: str | None
    provisional: bool


def _month_index(value: date) -> int:
    return value.year * 12 + value.month - 1


def _periodicity(group: tuple[ExpenseObservation, ...], as_of: date) -> str | None:
    dates = sorted({item.occurred_on for item in group})
    weekly = [value for value in dates if value >= as_of - timedelta(days=55)]
    if len(weekly) >= 4 and all(5 <= (right - left).days <= 9
                                for left, right in zip(weekly[-4:-1], weekly[-3:])):
        return "WEEKLY"
    months = sorted({_month_index(value) for value in dates})
    six = [value for value in months if value >= _month_index(as_of) - 5]
    if len(six) >= 3:
        gaps = [right - left for left, right in zip(six[-3:-1], six[-2:])]
        if gaps == [1, 1]:
            return "MONTHLY"
        if gaps == [2, 2]:
            return "BIMONTHLY"
        return "UNDETERMINED"
    if len(months) >= 3 and [right - left for left, right in zip(months[-3:-1], months[-2:])] == [3, 3]:
        return "QUARTERLY"
    return None


def _identity(item: ExpenseObservation) -> tuple[str, str]:
    normalized = normalize_recurring_description(item.description)
    material = [1, item.provider, item.account_scope, item.original_currency,
                normalize_recurring_description(item.merchant) if item.merchant.strip() else "",
                item.category_provider, item.category_name, normalized, "SAIDA"]
    payload = json.dumps(material, ensure_ascii=False, separators=(",", ":"))
    return "rex_v1_" + hashlib.sha256(payload.encode()).hexdigest(), normalized


def detect_expenses(observations: tuple[ExpenseObservation, ...], *, as_of: date) -> list[dict]:
    """Three months in six, three quarterly observations, or four weekly observations.

    The thresholds produce candidates only. Amount equality never confirms them.
    """
    start_index = _month_index(as_of) - 11
    grouped: dict[str, list[ExpenseObservation]] = {}
    for item in observations:
        if item.occurred_on > as_of or _month_index(item.occurred_on) < start_index:
            continue
        candidate_id, _ = _identity(item)
        grouped.setdefault(candidate_id, []).append(item)
    output = []
    for candidate_id, raw in grouped.items():
        group = tuple(sorted(raw, key=lambda item: (item.occurred_on, item.source_key)))
        periodicity = _periodicity(group, as_of)
        if periodicity is None:
            continue
        latest = group[-1]
        months = tuple(sorted({item.occurred_on.strftime("%Y-%m") for item in group}))
        fingerprint_material = [(item.source_key, item.occurred_on.isoformat(),
                                 str(item.original_amount), item.original_currency,
                                 str(item.amount_brl) if item.amount_brl is not None else None,
                                 item.description, item.category_provider, item.category_name)
                                for item in group]
        fingerprint = "sha256:" + hashlib.sha256(json.dumps(
            fingerprint_material, ensure_ascii=False, separators=(",", ":")
        ).encode()).hexdigest()
        covered = all(item.amount_brl is not None for item in group)
        seen = set()
        duplicate_like = False
        for item in group:
            likeness = (item.occurred_on, item.original_amount, item.original_currency)
            duplicate_like |= likeness in seen
            seen.add(likeness)
        output.append({
            "candidate_id": candidate_id,
            "evidence_fingerprint": fingerprint,
            "display_name": latest.description,
            "category_provider": latest.category_provider,
            "category_name": latest.category_name,
            "periodicity": periodicity,
            "first_occurrence_on": group[0].occurred_on.isoformat(),
            "last_occurrence_on": latest.occurred_on.isoformat(),
            "observed_months": months,
            "occurrence_count": len(group),
            "window_start": date(start_index // 12, start_index % 12 + 1, 1).isoformat(),
            "window_end": as_of.isoformat(),
            "current_month_partial": as_of.day != calendar.monthrange(as_of.year, as_of.month)[1],
            "money_coverage": "DUPLICATE_LIKE" if duplicate_like else "COMPLETE" if covered else "PARTIAL",
            "uncovered_count": sum(item.amount_brl is None for item in group),
            "observed_total_brl": str(sum((item.amount_brl for item in group), Decimal(0))) if covered and not duplicate_like else None,
            "last_amount_brl": str(latest.amount_brl) if latest.amount_brl is not None else None,
            "duplicate_like": duplicate_like,
            "estimated_monthly_brl": None,
            "annual_equivalent_brl": None,
            "estimation_status": "METHOD_NOT_APPROVED",
            "source": "GOVERNED_PIERRE_EXPENSES",
            "occurrences": [{
                "source_key": item.source_key,
                "occurred_on": item.occurred_on.isoformat(),
                "description": item.description,
                "category_provider": item.category_provider,
                "category_name": item.category_name,
                "original_amount": str(item.original_amount),
                "original_currency": item.original_currency,
                "amount_brl": str(item.amount_brl) if item.amount_brl is not None else None,
                "money_source": item.money_source,
                "provisional": item.provisional,
            } for item in group],
        })
    return sorted(output, key=lambda item: (item["last_occurrence_on"], item["candidate_id"]), reverse=True)
