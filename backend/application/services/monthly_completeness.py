"""Batch read model over the existing certified Pierre ledger and import receipts."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import func, select, text, tuple_

from backend.domain.enums.provider_type import ProviderType
from backend.domains.pierre.data_quality import evaluate_transactions
from backend.domains.pierre.models import Transaction
from backend.domains.pierre.monetary import LedgerMoneyResolver
from backend.domains.pierre.monthly_completeness import CoverageReceipt, assess_month
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus


def read_monthly_completeness(db, certificate, months: list[str], *, current_month: str,
                              source: str | None = None) -> dict[str, dict]:
    if not months:
        return {}
    first, last = min(months), max(months)
    year, number = map(int, last.split("-"))
    after_last = f"{year + 1:04d}-01-01" if number == 12 else f"{year:04d}-{number + 1:02d}-01"
    accounts = frozenset((item.provider, item.external_id) for item in certificate.accounts
                         if source is None or item.provider == source)
    query = select(Transaction).where(text("transactions.date >= :start AND transactions.date < :end"),
                                      Transaction.provider.in_(("pierre", "PIERRE")))
    if accounts:
        query = query.where(tuple_(Transaction.account_provider, Transaction.account_external_id).in_(accounts))
    else:
        query = query.where(text("1 = 0"))
    if source is not None:
        query = query.where(Transaction.provider == source)
    transactions = db.execute(query, {"start": first + "-01", "end": after_last}).scalars().all()
    by_month = defaultdict(list)
    for transaction in transactions:
        by_month[transaction.date.strftime("%Y-%m")].append(transaction)
    logs = db.execute(select(SyncLogModel).where(
        func.lower(SyncLogModel.user_id).in_((str(certificate.user_id), certificate.user_id.hex)),
        SyncLogModel.provider == ProviderType.PIERRE,
    )).scalars().all()
    receipts = []
    for log in logs:
        metadata = log.provider_metadata if isinstance(log.provider_metadata, dict) else {}
        interval = metadata.get("date_filter")
        if not isinstance(interval, dict):
            continue
        try:
            start, end = date.fromisoformat(interval["start"]), date.fromisoformat(interval["end"])
        except (KeyError, TypeError, ValueError):
            continue
        # The current importer certifies payload completion, but its receipt
        # never attests source-wide completeness or an exact account universe.
        receipts.append(CoverageReceipt(
            start=start, end=end, account_keys=frozenset(),
            pagination_complete=log.status == SyncStatus.SUCCESS,
            source_scope_complete=False, successful=log.status == SyncStatus.SUCCESS,
            provenance=f"PIERRE_IMPORT_RUN:{log.id}",
        ))
    money = LedgerMoneyResolver(certificate.accounts)
    result = {}
    for month in months:
        rows = by_month[month]
        evaluations = evaluate_transactions(rows, money=money, account_keys=accounts, today=date.today())
        count = lambda rule, state: sum(item["rules"][rule]["state"] == state for item in evaluations)
        result[month] = assess_month(
            month=month, current_month=current_month, source=source,
            expected_accounts=accounts, receipts=receipts,
            transaction_count=len(rows),
            money_gaps=len(rows) - count("GOV.MONEY.v1", "VALID"),
            classification_gaps=len(rows) - count("GOV.CLASSIFICATION.v1", "VALID"),
            duplicate_signals=count("GOV.DUPLICATE.v1", "ATTENTION"),
            provisional_count=count("GOV.STATUS.v1", "ATTENTION"),
            status_gaps=count("GOV.STATUS.v1", "INDETERMINATE"),
            excluded_count=sum(tx.economic_classification == "IGNORAR" for tx in rows),
        )
    return result
