"""Income V1: observed payment events, with monetary aggregates only when comparable.

The MyProfit proventos import records `recebido` in `gross_amount`. Currency
may be evidenced by a SHA-backed source row; gross/net nature remains unknown.
Eligible rows enter only the separate recorded-by-MyProfit measure.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.application.services.planning_portfolio_source_resolver import PlanningPortfolioSourceResolver
from backend.integrations.myprofit.parser import explicit_currency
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


def _source_key(ticker: str, event_type: str, payment_date: str,
                ex_date: str | None, amount: Decimal) -> tuple:
    return (ticker, event_type, payment_date, ex_date, amount)


def _staging_index(run: SyncLogModel) -> dict[tuple, list[dict]]:
    """Index evidence once per run; retain multiplicity to reject ambiguity."""
    indexed: dict[tuple, list[dict]] = defaultdict(list)
    for row in (run.provider_metadata or {}).get("staging_rows", []):
        try:
            key = _source_key(row.get("ativo"), row.get("tipo"), row.get("data_pgto"),
                              row.get("data_com"), Decimal(str(row.get("recebido"))))
        except (AttributeError, TypeError, ValueError, InvalidOperation):
            continue
        indexed[key].append(row)
    return indexed


def source_matched_currency(event: IncomeEventModel, ticker: str, run: SyncLogModel,
                            source_index: dict[tuple, list[dict]] | None = None) -> str | None:
    """Return the source's presentation currency, never payment/native currency."""
    metadata = run.provider_metadata or {}
    digest = metadata.get("source_sha256")
    if (not isinstance(digest, str) or len(digest) != 64 or
            metadata.get("confirmed_account_id") != event.account_id):
        return None
    key = _source_key(ticker, event.event_type, event.payment_date.isoformat(),
                      event.ex_date.isoformat() if event.ex_date else None, event.gross_amount)
    matches = (source_index if source_index is not None else _staging_index(run)).get(key, [])
    if len(matches) != 1:
        return None
    # Recheck the original symbol even for staging produced before the
    # presentation/payment distinction was explicit. A generic Moeda column
    # or a portfolio-wide declaration cannot establish this measure's unit.
    source_text = (matches[0].get("monetary_source_text") or {}).get("recebido")
    currency = explicit_currency(source_text or "")
    return currency if currency in {"BRL", "USD", "EUR"} else None


def summarize_recorded_myprofit(payments: tuple[IncomePayment, ...], today: date) -> dict:
    """Separate source measure; unknown currency never joins a monetary total."""
    realized = [row for row in payments if row.payment_date <= today]
    eligible = [row for row in realized if row.currency and row.amount.is_finite()]
    groups: dict[tuple[str, str, str], list[IncomePayment]] = defaultdict(list)
    for row in eligible:
        groups[(row.payment_date.strftime("%Y-%m"), row.currency, row.event_type)].append(row)
    monthly = [{"month": month, "currency": currency, "event_type": event_type,
                "amount": str(sum((row.amount for row in rows), Decimal(0))),
                "event_count": len(rows)}
               for (month, currency, event_type), rows in sorted(groups.items())]
    monthly_key = today.strftime("%Y-%m")
    first_trailing_year = today.year - (0 if today.month == 12 else 1)
    first_trailing_month = (today.month % 12) + 1
    trailing_start = f"{first_trailing_year:04d}-{first_trailing_month:02d}"
    totals = []
    for currency, event_type in sorted({(row.currency, row.event_type) for row in eligible}):
        subset = [row for row in eligible if (row.currency, row.event_type) == (currency, event_type)]
        month_totals: dict[str, Decimal] = defaultdict(Decimal)
        asset_totals: dict[str, Decimal] = defaultdict(Decimal)
        class_totals: dict[str, Decimal] = defaultdict(Decimal)
        for row in subset:
            month_totals[row.payment_date.strftime("%Y-%m")] += row.amount
            asset_totals[row.ticker] += row.amount
            class_totals[row.asset_class] += row.amount
        total = sum(month_totals.values(), Decimal(0))
        year_months = [value for month, value in month_totals.items() if month.startswith(str(today.year))]
        trailing_months = [value for month, value in month_totals.items() if month >= trailing_start]
        comparable_concentration = total > 0 and all(row.amount >= 0 for row in subset)
        totals.append({"currency": currency, "event_type": event_type,
            "current_month": str(month_totals[monthly_key]) if monthly_key in month_totals else None,
            "current_year": str(sum(year_months, Decimal(0))) if year_months else None,
            "trailing_12_months": str(sum(trailing_months, Decimal(0))) if trailing_months else None,
            "observed_month_average": str(total / Decimal(len(month_totals))) if month_totals else None,
            "observed_month_count": len(month_totals),
            "by_asset": [{"ticker": key, "amount": str(value),
                          "share_percent": str(value / total * Decimal(100)) if comparable_concentration else None}
                         for key, value in sorted(asset_totals.items())],
            "by_class": [{"asset_class": key, "amount": str(value),
                          "share_percent": str(value / total * Decimal(100)) if comparable_concentration else None}
                         for key, value in sorted(class_totals.items())],
            "concentration_denominator": str(total) if comparable_concentration else None})
    return {"methodology": "INC-MYPROFIT-RECORDED-V1", "state": "PARTIAL" if len(eligible) < len(realized) else "OBSERVED_ONLY",
            "currency_basis": "SOURCE_PRESENTATION; PAYMENT_CURRENCY_UNVERIFIED",
            "monthly": monthly, "totals_by_currency_and_type": totals, "included_count": len(eligible),
            "excluded_unverified_count": len(realized) - len(eligible),
            "excluded_future_count": len(payments) - len(realized),
            "observed_count": len(realized),
            "coverage": "SOURCE_MATCHED_EVENTS_ONLY; MONTH_COMPLETENESS_UNVERIFIED",
            "amount_basis": "RECEIVED_UNSPECIFIED_GROSS_OR_NET"}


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
    count = db.execute(select(func.count(IncomeEventModel.id))).scalar_one()
    if len(rows) != count:
        raise ValueError("INCOME_PROVENANCE_INCOMPLETE")
    # A new, SHA-backed upload may document an old event without rewriting its
    # original run_id. The link lives in the confirming run's metadata.
    linked_runs: dict[str, list[SyncLogModel]] = defaultdict(list)
    conflict_excluded_ids: set[str] = set()
    auxiliary_limited_ids: set[str] = set()
    evidence_runs = db.execute(select(SyncLogModel).where(
        SyncLogModel.provider == "MYPROFIT_PROVENTOS",
        SyncLogModel.status == SyncStatus.SUCCESS,
    )).scalars().all()
    for evidence_run in evidence_runs:
        try:
            if UUID(str(evidence_run.user_id)) != current_user_id:
                continue
        except (TypeError, ValueError):
            continue
        metadata = evidence_run.provider_metadata or {}
        if not metadata.get("source_sha256") or metadata.get("confirmed_account_id") != scope:
            continue
        for decision in (metadata.get("conflict_resolution") or {}).get("decisions", []):
            if decision.get("record_id"):
                conflict_excluded_ids.add(str(decision["record_id"]))
        for link in metadata.get("evidence_links", []):
            if link.get("kind") == "MYPROFIT_PROVENTOS" and link.get("record_id"):
                linked_runs[str(link["record_id"])].append(evidence_run)
                if link.get("status") == "EXISTING_LIMITED_EVIDENCE":
                    auxiliary_limited_ids.add(str(link["record_id"]))
    payments = []
    indexes: dict[str, dict[tuple, list[dict]]] = {}
    def index_for(run: SyncLogModel) -> dict[tuple, list[dict]]:
        if run.id not in indexes:
            indexes[run.id] = _staging_index(run)
        return indexes[run.id]
    for event, asset, run in rows:
        provider = run.provider.value if hasattr(run.provider, "value") else str(run.provider)
        status = run.status.value if hasattr(run.status, "value") else str(run.status)
        if (event.account_id != scope or provider != "MYPROFIT_PROVENTOS" or
                status != SyncStatus.SUCCESS.value or UUID(str(run.user_id)) != current_user_id or
                event.source_type != "MYPROFIT_PROVENTOS" or
                not isinstance(event.gross_amount, Decimal) or not event.gross_amount.is_finite()):
            raise ValueError("INCOME_SCOPE_OR_PROVENANCE_INCONSISTENT")
        currencies = {currency for evidence_run in (run, *linked_runs.get(str(event.id), []))
                      if (currency := source_matched_currency(event, asset.ticker, evidence_run,
                                                             index_for(evidence_run)))}
        payments.append(IncomePayment(
            id=event.id, payment_date=event.payment_date, asset_id=asset.id,
            ticker=asset.ticker, asset_class=asset.asset_class,
            event_type=event.event_type, amount=event.gross_amount,
            currency=next(iter(currencies)) if len(currencies) == 1 else None,
            amount_basis="RECEIVED_UNSPECIFIED_GROSS_OR_NET",
            run_id=event.run_id, source=event.source_type,
        ))
    summary = summarize_payments(tuple(payments), today)
    summary["recorded_myprofit"] = summarize_recorded_myprofit(tuple(payments), today)
    recorded = summary["recorded_myprofit"]
    recorded["excluded_conflict_count"] = sum(
        row.id in conflict_excluded_ids and row.currency is None and row.payment_date <= today
        for row in payments)
    recorded["excluded_other_unverified_count"] = (
        recorded["excluded_unverified_count"] - recorded["excluded_conflict_count"])
    recorded["auxiliary_limited_evidence_count"] = sum(
        row.id in auxiliary_limited_ids and row.payment_date <= today for row in payments)
    summary["events"] = [
        {"id": row.id, "payment_date": row.payment_date.isoformat(),
         "asset_id": row.asset_id, "ticker": row.ticker, "asset_class": row.asset_class,
         "event_type": row.event_type, "recorded_amount": str(row.amount),
         "currency": row.currency, "presentation_currency": row.currency,
         "payment_currency": None, "instrument_native_currency": None,
         "amount_basis": row.amount_basis,
         "source": row.source, "run_id": row.run_id,
         "event_state": "MYPROFIT_RECORDED_PAST"}
        for row in payments if row.payment_date <= today
    ]
    summary["future_events"] = [
        {"id": row.id, "payment_date": row.payment_date.isoformat(),
         "asset_id": row.asset_id, "ticker": row.ticker,
         "source": row.source, "run_id": row.run_id,
         "event_state": "FUTURE_DATED_NOT_OFFICIAL_ANNOUNCEMENT"}
        for row in payments if row.payment_date > today
    ]
    summary["limitations"] = ["MYPROFIT_PAYMENT_CURRENCY_UNVERIFIED",
                              "RECEIVED_GROSS_VS_NET_UNVERIFIED",
                              "MONTHLY_SOURCE_COVERAGE_UNVERIFIED",
                              "ASSET_MARKET_IDENTITY_UNVERIFIED"]
    return summary
