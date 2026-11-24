from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CashflowSummaryResponseDTO(BaseModel):
    reference_month: str
    total_income: Decimal | None
    total_expense: Decimal | None
    net_cashflow: Decimal | None
    savings_amount: Decimal | None
    savings_rate: Optional[Decimal]
    average_monthly_income: Optional[Decimal]
    average_monthly_expense: Optional[Decimal]
    average_monthly_net_cashflow: Optional[Decimal]
    provisional: bool = False
    baseline_provisional: bool = False
    has_contributions: bool = False
    baseline_unavailable: bool = False


class MonthlyFinancialMetricsResponseDTO(BaseModel):
    reference_month: str
    total_income: Decimal | None
    total_expense: Decimal | None
    net_cashflow: Decimal | None
    savings_amount: Decimal | None
    savings_rate: Optional[Decimal]
    provisional: bool = False


class CategoryExpenseMetricResponseDTO(BaseModel):
    category: str
    expense_total: Decimal | None
    share_of_expenses: Optional[Decimal]
    rank: int | None
    provisional: bool = False


class CategoryExpenseSummaryResponseDTO(BaseModel):
    reference_month: str
    total_expense: Decimal | None
    categories: list[CategoryExpenseMetricResponseDTO]
    top_category: Optional[CategoryExpenseMetricResponseDTO]
    provisional: bool = False


class SpendingAnomalyEvaluationResponseDTO(BaseModel):
    category: str
    status: str
    current_expense: Decimal
    baseline_values: list[Decimal]
    baseline_months_used: list[str]
    baseline_reference: Optional[Decimal]
    ratio: Optional[Decimal]
    ratio_threshold: Optional[Decimal]
    baseline_floor: Optional[Decimal]
    new_expense_threshold: Optional[Decimal]


class SpendingAnomalySummaryResponseDTO(BaseModel):
    target_reference_month: str
    global_status: str
    evaluations: list[SpendingAnomalyEvaluationResponseDTO]
    anomalies: list[SpendingAnomalyEvaluationResponseDTO]
    unavailable_categories: list[str] = Field(default_factory=list)
    provisional: bool = False


class GlobalFinancialTrendMetricResponseDTO(BaseModel):
    metric: str
    current_value: Optional[Decimal]
    previous_value: Optional[Decimal]
    absolute_delta: Optional[Decimal]
    percentage_delta: Optional[Decimal]
    direction: str


class GlobalFinancialTrendResponseDTO(BaseModel):
    status: str
    metrics: list[GlobalFinancialTrendMetricResponseDTO]


class CategoryFinancialTrendResponseDTO(BaseModel):
    category: str
    current_expense: Optional[Decimal]
    previous_expense: Optional[Decimal]
    absolute_delta: Optional[Decimal]
    percentage_delta: Optional[Decimal]
    direction: str


class CategoryFinancialTrendSummaryResponseDTO(BaseModel):
    status: str
    items: list[CategoryFinancialTrendResponseDTO]


class FinancialTrendResponseDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    requested_reference_month: str
    trend_target_month: str
    comparison_month: str
    status: str
    global_: GlobalFinancialTrendResponseDTO = Field(alias="global")
    categories: CategoryFinancialTrendSummaryResponseDTO
    unavailable_categories: list[str] = Field(default_factory=list)
    provisional: bool = False
