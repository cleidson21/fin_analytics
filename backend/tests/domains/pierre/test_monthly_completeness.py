from datetime import date, datetime, timezone

from backend.domains.pierre.monthly_completeness import CoverageReceipt, assess_month


ACCOUNTS = frozenset({("pierre", "one"), ("PIERRE", "two")})
AT = datetime(2026, 12, 1, tzinfo=timezone.utc)


def receipt(**changes):
    args = dict(start=date(2026, 11, 1), end=date(2026, 11, 30),
                account_keys=ACCOUNTS, pagination_complete=True,
                source_scope_complete=True, successful=True, provenance="synthetic-receipt")
    args.update(changes)
    return CoverageReceipt(**args)


def evaluate(receipts, **changes):
    args = dict(month="2026-11", current_month="2026-12", source=None,
                expected_accounts=ACCOUNTS, receipts=receipts, transaction_count=2,
                money_gaps=0, classification_gaps=0, duplicate_signals=0,
                provisional_count=0, excluded_count=0, evaluated_at=AT)
    args.update(changes)
    return assess_month(**args)


def test_complete_requires_full_scope_account_and_pagination_receipt():
    complete = evaluate([receipt()])
    assert complete["state"] == "COMPLETE"
    assert complete["mode"] == "RECOMPUTED_CURRENT_STATE"
    assert complete["receipt_count"] == 1
    assert evaluate([receipt(end=date(2026, 11, 29))])["state"] == "INDETERMINATE"
    assert evaluate([receipt(account_keys=frozenset({("pierre", "one")}))])["state"] == "INDETERMINATE"
    assert evaluate([receipt(source_scope_complete=False)])["state"] == "INDETERMINATE"
    assert evaluate([receipt(pagination_complete=False)])["state"] == "PARTIAL"
    assert evaluate([receipt(source_scope_complete=False),
                     receipt(pagination_complete=False)])["state"] != "COMPLETE"


def test_known_gaps_open_month_and_no_data_stay_distinct():
    assert evaluate([receipt()], money_gaps=1)["state"] == "PARTIAL"
    assert evaluate([receipt()], classification_gaps=1)["state"] == "PARTIAL"
    assert evaluate([receipt()], duplicate_signals=1)["state"] == "PARTIAL"
    assert evaluate([receipt()], provisional_count=1)["state"] == "PARTIAL"
    assert evaluate([receipt()], status_gaps=1)["state"] == "PARTIAL"
    assert evaluate([], transaction_count=0)["state"] == "INDETERMINATE"
    assert evaluate([receipt()], month="2026-12")["state"] == "OPEN"
    assert evaluate([receipt()], expected_accounts=frozenset())["state"] == "INDETERMINATE"
