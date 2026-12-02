"""Purpose-scoped, evidence-based monthly coverage; never infer completeness from row count."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone


VERSION = "MONTHLY_COMPLETENESS.v1"


@dataclass(frozen=True)
class CoverageReceipt:
    start: date
    end: date  # inclusive source interval
    account_keys: frozenset[tuple[str, str]]
    pagination_complete: bool
    source_scope_complete: bool
    successful: bool
    provenance: str


def assess_month(
    *, month: str, current_month: str, source: str | None,
    expected_accounts: frozenset[tuple[str, str]], receipts: list[CoverageReceipt],
    transaction_count: int, money_gaps: int, classification_gaps: int,
    duplicate_signals: int, provisional_count: int, excluded_count: int,
    status_gaps: int = 0,
    evaluated_at: datetime | None = None,
) -> dict:
    year, number = map(int, month.split("-"))
    beginning = date(year, number, 1)
    ending = date(year + 1, 1, 1) if number == 12 else date(year, number + 1, 1)
    last_day = date.fromordinal(ending.toordinal() - 1)
    reasons: list[str] = []
    covered = [receipt for receipt in receipts if receipt.start <= beginning and receipt.end >= last_day]
    if not expected_accounts:
        reasons.append("NO_CERTIFIED_ACCOUNT_SCOPE")
    if not covered:
        reasons.append("NO_FULL_MONTH_SOURCE_RECEIPT")
    if covered and not any(receipt.successful and receipt.pagination_complete for receipt in covered):
        reasons.append("SOURCE_OR_PAGINATION_INCOMPLETE")
    if covered and not any(receipt.successful and receipt.pagination_complete and
                           receipt.source_scope_complete and receipt.account_keys == expected_accounts
                           for receipt in covered):
        reasons.append("NO_SINGLE_COMPLETE_SOURCE_ATTESTATION")
    for count, reason in ((money_gaps, "MONETARY_COVERAGE_GAP"),
                          (classification_gaps, "CLASSIFICATION_GAP"),
                          (duplicate_signals, "DUPLICATE_REVIEW_REQUIRED"),
                          (provisional_count, "PROVISIONAL_TRANSACTION"),
                          (status_gaps, "STATUS_UNDETERMINED")):
        if count:
            reasons.append(reason)
    if month >= current_month:
        state = "OPEN"
        reasons.insert(0, "CALENDAR_MONTH_NOT_CLOSED")
    elif any((money_gaps, classification_gaps, duplicate_signals, provisional_count, status_gaps)) or (
        covered and not any(receipt.successful and receipt.pagination_complete for receipt in covered)
    ):
        state = "PARTIAL"
    elif reasons:
        state = "INDETERMINATE"
    else:
        state = "COMPLETE"
    return {
        "contract_version": VERSION, "mode": "RECOMPUTED_CURRENT_STATE",
        "month": month, "source": source, "purpose": "CAP_GOVERNED_MONTHLY_CASHFLOW",
        "state": state, "reasons": reasons,
        "accounts": sorted({f"{provider}/{key}" for provider, key in expected_accounts}),
        "transaction_count": transaction_count, "receipt_count": len(covered),
        "money_gaps": money_gaps, "classification_gaps": classification_gaps,
        "duplicate_signals": duplicate_signals, "provisional_count": provisional_count,
        "status_gaps": status_gaps,
        "excluded_count": excluded_count,
        "evidence": sorted({receipt.provenance for receipt in covered}),
        "evaluated_at": (evaluated_at or datetime.now(timezone.utc)).isoformat(),
    }
