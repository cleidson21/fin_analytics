from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi import HTTPException

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.cashflow_summary_dto import (
    CategoryExpenseMonthDTO,
    CategoryExpenseTotalDTO,
    MonthlyCashflowDTO,
    MonthlyCashflowPeriodDTO,
)
from backend.application.dtos.financial_health_response_dto import (
    CashflowSummaryResponseDTO,
    CategoryFinancialTrendResponseDTO,
    CategoryFinancialTrendSummaryResponseDTO,
    CategoryExpenseMetricResponseDTO,
    CategoryExpenseSummaryResponseDTO,
    FinancialTrendResponseDTO,
    GlobalFinancialTrendMetricResponseDTO,
    GlobalFinancialTrendResponseDTO,
    MonthlyFinancialMetricsResponseDTO,
    SpendingAnomalyEvaluationResponseDTO,
    SpendingAnomalySummaryResponseDTO,
)
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.dtos.sustainable_capacity_response_dto import SustainableCapacityResponseDTO
from backend.application.services.local_ledger_scope import LedgerScopeDenied, resolve_ledger_money, resolve_scope
from backend.domains.pierre.monetary import LedgerMoneyResolver
from backend.database.session import SessionLocal
from backend.domains.health.repository import HealthFinancialQuery
from backend.domains.health.service import (
    CashflowMetricsService,
    CategoryExpenseIntelligenceService,
    HistoricalFinancialMetricsService,
    FinancialTrendService,
    SpendingAnomalyService,
)
from backend.domains.planning.sustainable_capacity import CapacityMonth, calculate_capacity, _previous
from backend.application.services.monthly_completeness import read_monthly_completeness


router = APIRouter(prefix="/financial-health", tags=["Financial Health"])


@router.get("/sustainable-capacity", response_model=SustainableCapacityResponseDTO)
def get_sustainable_capacity(
    margin: str = Query("0.20"),
    reserve_destination: str | None = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Expose CAP facts in Health; no Planning reader or completeness gate is bypassed."""
    try:
        rate = Decimal(margin)
        reserve = Decimal(reserve_destination) if reserve_destination is not None else None
    except InvalidOperation as exc:
        raise HTTPException(422, "Invalid decimal premise") from exc
    current_month = _current_reference_month()
    first_month = current_month
    for _ in range(12):
        first_month = _previous(first_month)
    start, _ = _month_bounds(first_month)
    end, _ = _month_bounds(current_month)
    db = SessionLocal()
    try:
        try:
            certificate = resolve_scope(db, current_user.id, "read")
        except LedgerScopeDenied as exc:
            raise HTTPException(403, "Financial scope unavailable") from exc
        money = LedgerMoneyResolver(certificate.accounts)
        rows = HealthFinancialQuery(money).get_monthly_totals(db, start, end)
        month_keys = []
        cursor = current_month
        for _ in range(12):
            cursor = _previous(cursor)
            month_keys.append(cursor)
        coverage = read_monthly_completeness(db, certificate, month_keys, current_month=current_month)
        months = [CapacityMonth(
            month=row["month"], income=row["income"], expense=row["expense"],
            complete=coverage[row["month"]]["state"] == "COMPLETE",
            provisional=row["income_provisional"] or row["expense_provisional"],
        ) for row in rows]
        try:
            return calculate_capacity(months, current_month=current_month,
                                      margin=rate, reserve_destination=reserve)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    finally:
        db.close()
ReferenceMonth = Annotated[
    str,
    Query(
        ...,
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Target reference month in YYYY-MM format.",
    ),
]


def _month_bounds(reference_month: str) -> tuple[datetime, datetime]:
    year, month = map(int, reference_month.split("-"))
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
    return datetime(year, month, 1), datetime(next_year, next_month, 1)


def _preceding_months(reference_month: str) -> list[str]:
    year, month = map(int, reference_month.split("-"))
    months = []
    for _ in range(3):
        month -= 1
        if month == 0:
            year -= 1
            month = 12
        months.append(f"{year:04d}-{month:02d}")
    return list(reversed(months))


def _current_reference_month() -> str:
    """Resolve the application's local current calendar month at the API boundary."""
    return datetime.now().strftime("%Y-%m")


def _cashflow_response(
    reference_month: str, summary, *, provisional, baseline_provisional, has_contributions, baseline_unavailable,
) -> CashflowSummaryResponseDTO:
    return CashflowSummaryResponseDTO(
        reference_month=reference_month,
        total_income=summary.total_income,
        total_expense=summary.total_expense,
        net_cashflow=summary.net_cashflow,
        savings_amount=summary.savings_amount,
        savings_rate=summary.savings_rate,
        average_monthly_income=summary.average_monthly_income,
        average_monthly_expense=summary.average_monthly_expense,
        average_monthly_net_cashflow=summary.average_monthly_net_cashflow,
        provisional=provisional,
        baseline_provisional=baseline_provisional,
        has_contributions=has_contributions,
        baseline_unavailable=baseline_unavailable,
    )


def _category_metric_response(metric, *, provisional) -> CategoryExpenseMetricResponseDTO:
    return CategoryExpenseMetricResponseDTO(
        category=metric.category,
        expense_total=metric.expense_total,
        share_of_expenses=metric.share_of_expenses,
        rank=metric.rank,
        provisional=provisional,
    )


def _anomaly_evaluation_response(evaluation) -> SpendingAnomalyEvaluationResponseDTO:
    return SpendingAnomalyEvaluationResponseDTO(
        category=evaluation.category,
        status=evaluation.status.value,
        current_expense=evaluation.current_expense,
        baseline_values=evaluation.baseline_values,
        baseline_months_used=evaluation.baseline_months_used,
        baseline_reference=evaluation.baseline_reference,
        ratio=evaluation.ratio,
        ratio_threshold=evaluation.ratio_threshold,
        baseline_floor=evaluation.baseline_floor,
        new_expense_threshold=evaluation.new_expense_threshold,
    )


def _category_rows(query: HealthFinancialQuery, db, reference_month: str) -> list[dict]:
    start_date, end_date = _month_bounds(reference_month)
    return query.get_category_expenses(db, start_date, end_date)


def _authorized_category_query(db, user_id) -> HealthFinancialQuery:
    try:
        certificate = resolve_scope(db, user_id, "read")
    except LedgerScopeDenied:
        return HealthFinancialQuery()
    from backend.domains.pierre.owned_categories import owned_labels
    db.info["owned_category_labels"] = owned_labels(db, user_id)
    return HealthFinancialQuery(LedgerMoneyResolver(certificate.accounts), include_customizations=True)


def _category_month(reference_month: str, rows: list[dict], excluded: set[str]) -> CategoryExpenseMonthDTO:
    return CategoryExpenseMonthDTO(
        reference_month=reference_month,
        category_totals=[
            CategoryExpenseTotalDTO(category=item["category"], expense_total=item["expense_total"])
            for item in rows if item["category"] not in excluded
        ],
    )


def _category_comparison(monthly_rows: dict[str, list[dict]]):
    unavailable = {
        row["category"] for rows in monthly_rows.values()
        for row in rows if row["expense_total"] is None
    }
    counts_provisional = any(
        row["provisional"] for rows in monthly_rows.values()
        for row in rows if row["category"] not in unavailable
    )
    return (
        [_category_month(month, rows, unavailable) for month, rows in monthly_rows.items()],
        sorted(unavailable),
        counts_provisional,
    )


def _history(rows):
    return HistoricalFinancialMetricsService().build([
        MonthlyCashflowPeriodDTO(
            reference_month=row["month"],
            income=row["income"],
            expense=row["expense"],
        )
        for row in rows
    ])


def _global_trend_metric_response(metric) -> GlobalFinancialTrendMetricResponseDTO:
    return GlobalFinancialTrendMetricResponseDTO(
        metric=metric.metric.value,
        current_value=metric.current_value,
        previous_value=metric.previous_value,
        absolute_delta=metric.absolute_delta,
        percentage_delta=metric.percentage_delta,
        direction=metric.direction.value,
    )


def _category_trend_response(item) -> CategoryFinancialTrendResponseDTO:
    return CategoryFinancialTrendResponseDTO(
        category=item.category,
        current_expense=item.current_expense,
        previous_expense=item.previous_expense,
        absolute_delta=item.absolute_delta,
        percentage_delta=item.percentage_delta,
        direction=item.direction.value,
    )


@router.get("/cashflow", response_model=CashflowSummaryResponseDTO)
def get_cashflow_summary(
    reference_month: ReferenceMonth,
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Return target-month cashflow plus averages from supplied closed baseline months."""
    db = SessionLocal()
    try:
        query = HealthFinancialQuery(resolve_ledger_money(db, current_user.id))
        target_start, target_end = _month_bounds(reference_month)
        cashflow_totals = query.get_cashflow(db, target_start, target_end)
        baseline_start, _ = _month_bounds(_preceding_months(reference_month)[0])
        monthly_rows = query.get_monthly_totals(db, baseline_start, target_start)
        monthly_totals = [
            MonthlyCashflowDTO(income=row["income"], expense=row["expense"])
            for row in monthly_rows
        ]
        summary = CashflowMetricsService().calculate(cashflow_totals, monthly_totals)
        return _cashflow_response(
            reference_month, summary,
            provisional=cashflow_totals["provisional"],
            has_contributions=cashflow_totals["has_contributions"],
            baseline_unavailable=any(row["income"] is None or row["expense"] is None for row in monthly_rows),
            baseline_provisional=any(
                (row["income_provisional"] and summary.average_monthly_income is not None)
                or (row["expense_provisional"] and summary.average_monthly_expense is not None)
                for row in monthly_rows
            ),
        )
    finally:
        db.close()


@router.get("/history", response_model=list[MonthlyFinancialMetricsResponseDTO])
def get_historical_financial_metrics(
    reference_month: ReferenceMonth,
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Return certified monthly history through the requested month without filling gaps."""
    db = SessionLocal()
    try:
        query = HealthFinancialQuery(resolve_ledger_money(db, current_user.id))
        _, target_end = _month_bounds(reference_month)
        rows = query.get_monthly_totals(db, datetime(1900, 1, 1), target_end)
        history = _history(rows)
        return [
            MonthlyFinancialMetricsResponseDTO(
                reference_month=item.reference_month,
                total_income=item.total_income,
                total_expense=item.total_expense,
                net_cashflow=item.net_cashflow,
                savings_amount=item.savings_amount,
                savings_rate=item.savings_rate,
                provisional=row["income_provisional"] or row["expense_provisional"],
            )
            for item, row in zip(history, rows)
        ]
    finally:
        db.close()


@router.get("/categories", response_model=CategoryExpenseSummaryResponseDTO)
def get_category_expense_intelligence(
    reference_month: ReferenceMonth,
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Return certified category totals, shares, ranking, and top category for one month."""
    db = SessionLocal()
    try:
        query = _authorized_category_query(db, current_user.id)
        rows = _category_rows(query, db, reference_month)
        provisional = any(row["provisional"] for row in rows)
        if any(row["expense_total"] is None for row in rows):
            return CategoryExpenseSummaryResponseDTO(
                reference_month=reference_month,
                total_expense=None,
                categories=[
                    CategoryExpenseMetricResponseDTO(**row, share_of_expenses=None, rank=None)
                    for row in rows
                ],
                top_category=None,
                provisional=provisional,
            )
        summary = CategoryExpenseIntelligenceService().build(
            _category_month(reference_month, rows, set()).category_totals,
        )
        flags = {row["category"]: row["provisional"] for row in rows}
        categories = [_category_metric_response(item, provisional=flags[item.category]) for item in summary.categories]
        return CategoryExpenseSummaryResponseDTO(
            reference_month=reference_month,
            total_expense=summary.total_expense,
            categories=categories,
            top_category=categories[0] if categories else None,
            provisional=provisional,
        )
    finally:
        db.close()


@router.get("/anomalies", response_model=SpendingAnomalySummaryResponseDTO)
def get_spending_anomalies(
    reference_month: ReferenceMonth,
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Return ADR-015 evaluations and deterministic anomaly signals for one target month."""
    db = SessionLocal()
    try:
        query = _authorized_category_query(db, current_user.id)
        baseline_references = _preceding_months(reference_month)
        baseline_start, _ = _month_bounds(baseline_references[0])
        target_start, _ = _month_bounds(reference_month)
        available_months = {
            row["month"]
            for row in query.get_monthly_totals(db, baseline_start, target_start)
        }
        comparisons = {
            month: _category_rows(query, db, month)
            for month in baseline_references
            if month in available_months
        }
        comparisons[reference_month] = _category_rows(query, db, reference_month)
        months, unavailable, provisional = _category_comparison(comparisons)
        summary = SpendingAnomalyService().evaluate(
            months[-1],
            months[:-1],
        )
        evaluations = [_anomaly_evaluation_response(item) for item in summary.evaluations]
        anomalies = [_anomaly_evaluation_response(item) for item in summary.anomalies]
        return SpendingAnomalySummaryResponseDTO(
            target_reference_month=summary.target_reference_month,
            global_status=summary.global_status.value,
            evaluations=evaluations,
            anomalies=anomalies,
            unavailable_categories=unavailable,
            provisional=provisional,
        )
    finally:
        db.close()


@router.get("/trends", response_model=FinancialTrendResponseDTO, response_model_by_alias=True)
def get_financial_trends(
    reference_month: ReferenceMonth,
    current_user: UserResponseDTO = Depends(get_current_user),
):
    """Expose ADR-018 trend facts derived from certified Health query results."""
    db = SessionLocal()
    try:
        query = _authorized_category_query(db, current_user.id)
        _, target_end = _month_bounds(reference_month)
        current_month = _current_reference_month()
        first_month = _preceding_months(min(reference_month, current_month))[-2]
        start, _ = _month_bounds(first_month)
        rows = query.get_monthly_totals(db, start, target_end)
        service = FinancialTrendService()
        global_summary = service.build_global(
            reference_month,
            current_month,
            _history(rows),
        )
        relevant = [row for row in rows if row["month"] in (
            global_summary.trend_target_month, global_summary.comparison_month,
        )]
        category_months, unavailable, category_provisional = _category_comparison({
            row["month"]: _category_rows(query, db, row["month"]) for row in relevant
        })
        category_summary = service.build_categories(
            reference_month,
            current_month,
            category_months,
        )
        return FinancialTrendResponseDTO(
            requested_reference_month=global_summary.requested_reference_month,
            trend_target_month=global_summary.trend_target_month,
            comparison_month=global_summary.comparison_month,
            status=global_summary.status.value,
            global_=GlobalFinancialTrendResponseDTO(
                status=global_summary.status.value,
                metrics=[
                    _global_trend_metric_response(metric)
                    for metric in global_summary.metrics
                ],
            ),
            categories=CategoryFinancialTrendSummaryResponseDTO(
                status=category_summary.status.value,
                items=[
                    _category_trend_response(item)
                    for item in category_summary.categories
                ],
            ),
            unavailable_categories=unavailable,
            provisional=category_provisional or any(
                row["income_provisional"] or row["expense_provisional"] for row in relevant
            ),
        )
    finally:
        db.close()
