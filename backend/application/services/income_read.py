"""Income V1: observed payment events, with monetary aggregates only when comparable.

The current MyProfit proventos import records `recebido` in `gross_amount` but
does not carry a verified currency or gross/net basis. That source is deliberately
kept out of currency totals until an explicit source contract supplies both.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.application.services.planning_portfolio_source_resolver import PlanningPortfolioSourceResolver
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel


@dataclass(frozen=True)
class IncomePayment:
    id: str
    payment_date: date
    asset_id: str
    ticker: str
    asset_class: str
    event_type: str
    amount: Decimal
    currency: str | None
    amount_basis: str
    run_id: str
    source: str


def summarize_payments(payments: tuple[IncomePayment, ...], today: date) -> dict:
    """No unknown month is a zero; no unknown currency enters a total."""
    realized = tuple(row for row in payments if row.payment_date <= today)
    by_month: dict[str, list[IncomePayment]] = defaultdict(list)
    for row in realized:
        by_month[row.payment_date.strftime("%Y-%m")].append(row)
    monthly = []
    for month, rows in sorted(by_month.items()):
        currencies = {row.currency for row in rows}
        bases = {row.amount_basis for row in rows}
        comparable = len(currencies) == 1 and None not in currencies and len(bases) == 1 and \
            next(iter(bases)) in {"GROSS", "NET"}
        monthly.append({
            "month": month,
            "event_count": len(rows),
            "amount": str(sum((row.amount for row in rows), Decimal(0))) if comparable else None,
            "currency": next(iter(currencies)) if comparable else None,
            "coverage": "OBSERVED_EVENTS_ONLY",
            "reason": None if comparable else "CURRENCY_OR_AMOUNT_BASIS_UNVERIFIED",
        })
    return {"state": "PARTIAL" if any(row["amount"] is None for row in monthly) else "OBSERVED_ONLY",
            "methodology": "INC-V1.1", "as_of": today.isoformat(),
            "monthly": monthly, "observed_event_count": len(realized),
            "excluded_future_dated_count": len(payments) - len(realized),
            "coverage": "PAYMENT_EVENTS_RECORDED; MONTH_COMPLETENESS_NOT_CERTIFIED"}


def read_income(db: Session, current_user_id: UUID, today: date) -> dict:
    """Reuse ADR-023's guarded canonical MyProfit scope, then verify event runs."""
    facts = PlanningPortfolioSourceResolver().history(db, current_user_id, today)
    scopes = {fact.provenance.account_id for fact in facts}
    if len(scopes) != 1 or None in scopes:
        raise ValueError("CANONICAL_MYPROFIT_SCOPE_UNAVAILABLE")
    scope = next(iter(scopes))
    rows = db.execute(select(IncomeEventModel, AssetModel, SyncLogModel)
        .join(AssetModel, IncomeEventModel.asset_id == AssetModel.id)
        .join(SyncLogModel, IncomeEventModel.run_id == SyncLogModel.id)
        .order_by(IncomeEventModel.payment_date, IncomeEventModel.id)).all()
    # Every imported income row must belong to the one guarded investment scope.
    # An orphan run or additional account makes the complete read unavailable.
    count = db.execute(select(IncomeEventModel.id)).all()
    if len(rows) != len(count):
        raise ValueError("INCOME_PROVENANCE_INCOMPLETE")
    payments = []
    for event, asset, run in rows:
        provider = run.provider.value if hasattr(run.provider, "value") else str(run.provider)
        status = run.status.value if hasattr(run.status, "value") else str(run.status)
        if (event.account_id != scope or provider != "MYPROFIT_PROVENTOS" or
                status != SyncStatus.SUCCESS.value or UUID(str(run.user_id)) != current_user_id or
                event.source_type != "MYPROFIT_PROVENTOS" or
                not isinstance(event.gross_amount, Decimal) or not event.gross_amount.is_finite()):
            raise ValueError("INCOME_SCOPE_OR_PROVENANCE_INCONSISTENT")
        payments.append(IncomePayment(
            id=event.id, payment_date=event.payment_date, asset_id=asset.id,
            ticker=asset.ticker, asset_class=asset.asset_class,
            event_type=event.event_type, amount=event.gross_amount,
            currency=None, amount_basis="RECEIVED_UNSPECIFIED_GROSS_OR_NET",
            run_id=event.run_id, source=event.source_type,
        ))
    summary = summarize_payments(tuple(payments), today)
    summary["events"] = [
        {"id": row.id, "payment_date": row.payment_date.isoformat(),
         "asset_id": row.asset_id, "ticker": row.ticker, "asset_class": row.asset_class,
         "event_type": row.event_type, "recorded_amount": str(row.amount),
         "currency": row.currency, "amount_basis": row.amount_basis,
         "source": row.source, "run_id": row.run_id}
        for row in payments if row.payment_date <= today
    ]
    summary["limitations"] = ["MYPROFIT_PAYMENT_CURRENCY_UNVERIFIED",
                              "RECEIVED_GROSS_VS_NET_UNVERIFIED",
                              "MONTHLY_SOURCE_COVERAGE_UNVERIFIED",
                              "ASSET_MARKET_IDENTITY_UNVERIFIED"]
    return summary
