import { ArrowDownRight, ArrowUpRight, Landmark, Percent } from "lucide-react";
import type { ReactNode } from "react";

import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import type {
  CashflowSummary,
  FinancialTrendDirection,
  FinancialTrendResponse,
  GlobalFinancialTrendMetric,
} from "../types";
import {
  financialTone,
  formatCompactMonth,
  formatCurrency,
  formatPercent,
  formatSignedCurrency,
  formatSignedPercent,
  formatSignedPercentagePoints,
} from "../formatters";
import { healthMetricAccents } from "../visualTokens";

const trendTone: Record<FinancialTrendDirection, string> = {
  INCREASED: "border-info/25 bg-info/10 text-info-foreground",
  DECREASED: "border-brand/25 bg-brand/10 text-brand",
  UNCHANGED: "border-border bg-surface text-muted-foreground",
  INSUFFICIENT_DATA: "border-warning/25 bg-warning/10 text-warning-foreground",
};

interface SummaryCardProps {
  label: string;
  value: string;
  trend: ReactNode;
  tone: string;
  icon: ReactNode;
  iconTone: string;
}

function SummaryCard({ label, value, trend, tone, icon, iconTone }: SummaryCardProps) {
  return (
    <SurfaceCard as="article" className="flex flex-col justify-between p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted-foreground">
            {label}
          </p>
          <p
            className={`financial-figure mt-2 break-words text-2xl font-semibold tracking-tight [overflow-wrap:anywhere] ${tone}`}
          >
            {value}
          </p>
        </div>
        <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border ${iconTone}`}>
          {icon}
        </div>
      </div>
      <div className="mt-3.5 border-t border-border-subtle pt-3">{trend}</div>
    </SurfaceCard>
  );
}

function directionSymbol(direction: FinancialTrendDirection) {
  if (direction === "INCREASED") return "↑";
  if (direction === "DECREASED") return "↓";
  if (direction === "UNCHANGED") return "=";
  return "·";
}

function TrendKpi({
  metric,
  isSavingsRate = false,
}: {
  metric: GlobalFinancialTrendMetric | undefined;
  isSavingsRate?: boolean;
}) {
  if (!metric || metric.direction === "INSUFFICIENT_DATA") {
    return (
      <span
        className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-medium ${trendTone.INSUFFICIENT_DATA}`}
      >
        Sem histórico
      </span>
    );
  }

  const badgeValue = isSavingsRate
    ? formatSignedPercentagePoints(metric.absolute_delta)
    : formatSignedPercent(metric.percentage_delta);
  const absoluteDelta = isSavingsRate ? null : formatSignedCurrency(metric.absolute_delta);

  return (
    <div className="flex flex-wrap items-center gap-2">
      <span
        className={`financial-figure inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${trendTone[metric.direction]}`}
      >
        <span aria-hidden="true">{directionSymbol(metric.direction)}</span>
        {badgeValue}
      </span>
      {absoluteDelta ? (
        <span className="financial-figure text-xs font-medium text-foreground/90">
          {absoluteDelta}
        </span>
      ) : null}
    </div>
  );
}

export function HealthSummaryCards({
  cashflow,
  trends,
}: {
  cashflow: CashflowSummary;
  trends: FinancialTrendResponse;
}) {
  const trendByMetric = new Map(trends.global.metrics.map((item) => [item.metric, item]));

  return (
    <section aria-labelledby="health-summary-title">
      <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <h2 id="health-summary-title" className="text-sm font-semibold text-foreground">
          Indicadores do mês
        </h2>
        <div className="flex flex-wrap gap-2">
          <StatusBadge tone="neutral">
            Período · {formatCompactMonth(cashflow.reference_month)}
          </StatusBadge>
          <StatusBadge tone="info">
            Comparação · {formatCompactMonth(trends.comparison_month)} →{" "}
            {formatCompactMonth(trends.trend_target_month)}
          </StatusBadge>
        </div>
      </div>

      <div className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
        <SummaryCard
          label="Receitas"
          value={
            cashflow.total_income === null ? "Indisponível" : formatCurrency(cashflow.total_income)
          }
          trend={<TrendKpi metric={trendByMetric.get("total_income")} />}
          tone={
            cashflow.total_income === null
              ? "text-unavailable-foreground"
              : "text-financial-positive"
          }
          icon={<ArrowUpRight aria-hidden="true" size={18} />}
          iconTone={healthMetricAccents.income.icon}
        />
        <SummaryCard
          label="Despesas"
          value={
            cashflow.total_expense === null
              ? "Indisponível"
              : formatCurrency(cashflow.total_expense)
          }
          trend={<TrendKpi metric={trendByMetric.get("total_expense")} />}
          tone={
            cashflow.total_expense === null
              ? "text-unavailable-foreground"
              : "text-financial-negative"
          }
          icon={<ArrowDownRight aria-hidden="true" size={18} />}
          iconTone={healthMetricAccents.expense.icon}
        />
        <SummaryCard
          label="Fluxo líquido"
          value={
            cashflow.net_cashflow === null ? "Indisponível" : formatCurrency(cashflow.net_cashflow)
          }
          trend={<TrendKpi metric={trendByMetric.get("net_cashflow")} />}
          tone={
            cashflow.net_cashflow === null
              ? "text-unavailable-foreground"
              : financialTone(cashflow.net_cashflow)
          }
          icon={<Landmark aria-hidden="true" size={18} />}
          iconTone={healthMetricAccents.net.icon}
        />
        <SummaryCard
          label="Taxa de poupança"
          value={
            cashflow.savings_rate === null ? "Indisponível" : formatPercent(cashflow.savings_rate)
          }
          trend={<TrendKpi metric={trendByMetric.get("savings_rate")} isSavingsRate />}
          tone={
            cashflow.savings_rate === null
              ? "text-unavailable-foreground"
              : financialTone(cashflow.savings_rate)
          }
          icon={<Percent aria-hidden="true" size={18} />}
          iconTone={healthMetricAccents.savings.icon}
        />
      </div>
    </section>
  );
}
