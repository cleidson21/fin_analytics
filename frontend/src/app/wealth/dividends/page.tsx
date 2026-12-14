"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  CalendarDays,
  CheckCircle2,
  Coins,
  Eye,
  FilterX,
  TrendingUp,
} from "lucide-react";
import { Bar, BarChart, Cell, Tooltip, XAxis, YAxis } from "recharts";

import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SlideOverDrawer } from "@/components/ui/SlideOverDrawer";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { formatCurrencyAmount } from "@/hooks/useObservedComposition";
import { requestFromAPI } from "@/lib/api";
import {
  formatBrDate,
  formatBrDecimal,
  formatBrMonth,
  sumExactDecimalStrings,
  translateAssetClass,
  translateEventType,
  translateIncomeEventState,
} from "@/lib/formatters";
import { cn } from "@/lib/utils";

type Payment = {
  id: string;
  payment_date: string;
  asset_id: string;
  ticker: string;
  asset_class: string;
  event_type: string;
  recorded_amount: string;
  currency: string | null;
  amount_basis: string;
  source: string;
  run_id: string;
  event_state?: string;
};

type FutureEvent = {
  id: string;
  payment_date: string;
  asset_id: string;
  ticker: string;
  source: string;
  run_id: string;
  event_state: string;
};

type MonthPoint = {
  month: string;
  event_count: number;
  amount: string | null;
  currency: string | null;
  coverage: string;
  reason: string | null;
};

type RecordedMonthlyPoint = {
  month: string;
  currency: string;
  event_type: string;
  amount: string;
  event_count: number;
};

type Income = {
  state: string;
  methodology: string;
  as_of: string;
  monthly: MonthPoint[];
  observed_event_count: number;
  excluded_future_dated_count: number;
  coverage: string;
  limitations: string[];
  events: Payment[];
  future_events?: FutureEvent[];
  recorded_myprofit?: {
    state: string;
    included_count: number;
    excluded_unverified_count: number;
    excluded_conflict_count?: number;
    excluded_other_unverified_count?: number;
    auxiliary_limited_evidence_count?: number;
    excluded_future_count: number;
    amount_basis: string;
    coverage: string;
    monthly?: RecordedMonthlyPoint[];
    totals_by_currency_and_type: {
      currency: string;
      event_type: string;
      current_month: string | null;
      current_year: string | null;
      trailing_12_months: string | null;
      observed_month_average: string | null;
      observed_month_count: number;
      by_asset: { ticker: string; amount: string; share_percent: string | null }[];
      by_class: { asset_class: string; amount: string; share_percent: string | null }[];
    }[];
  };
};

type ChartPeriodOption = "6M" | "12M" | "ALL" | `YEAR:${string}`;
type ChartMetricMode = "amount" | "events";

function formatCompactAxisValue(value: number, currency: string): string {
  const prefix = currency === "BRL" ? "R$" : currency === "USD" ? "US$" : currency;
  if (Math.abs(value) >= 1000) {
    return `${prefix} ${(value / 1000).toFixed(1).replace(".", ",")}k`;
  }
  return `${prefix} ${value.toFixed(0)}`;
}

export default function DividendsPage() {
  const { user, token } = useAuth();
  const [income, setIncome] = useState<Income | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [month, setMonth] = useState("");
  const [ticker, setTicker] = useState("");
  const [kind, setKind] = useState("");
  const [assetClass, setAssetClass] = useState("");
  const [currency, setCurrency] = useState("");
  const [chartPeriod, setChartPeriod] = useState<ChartPeriodOption>("12M");
  const [chartMetric, setChartMetric] = useState<ChartMetricMode>("amount");
  const [selectedChartCurrency, setSelectedChartCurrency] = useState<string>("");
  const [selectedPayment, setSelectedPayment] = useState<Payment | null>(null);

  useEffect(() => {
    setSelectedPayment(null);
    if (!user || !token) {
      setIncome(null);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    requestFromAPI<Income>("/income/payments", { signal: controller.signal })
      .then((value) => {
        if (!controller.signal.aborted) {
          setIncome(value);
          setError("");
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setIncome(null);
          setError("Histórico indisponível: escopo ou semântica da fonte indisponíveis.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [user, token]);

  const recordedMonthly = useMemo(
    () => income?.recorded_myprofit?.monthly ?? [],
    [income],
  );

  // Currencies with backend-verified monthly monetary series (never mixed)
  const monetaryCurrencies = useMemo(() => {
    const set = new Set<string>();
    for (const row of recordedMonthly) {
      if (row.currency) set.add(row.currency);
    }
    return [...set].sort((a, b) => (a === "BRL" ? -1 : b === "BRL" ? 1 : a.localeCompare(b)));
  }, [recordedMonthly]);

  const activeChartCurrency =
    selectedChartCurrency && monetaryCurrencies.includes(selectedChartCurrency)
      ? selectedChartCurrency
      : monetaryCurrencies[0] ?? "";

  const hasMonetarySeries = monetaryCurrencies.length > 0;
  const effectiveChartMetric: ChartMetricMode = hasMonetarySeries ? chartMetric : "events";

  // Map: month -> currency -> { amount, eventCount } (same-currency sums only)
  const monthlyTotalsByCurrency = useMemo(() => {
    const byMonth = new Map<string, Map<string, { amounts: string[]; eventCount: number }>>();
    for (const row of recordedMonthly) {
      let curMap = byMonth.get(row.month);
      if (!curMap) {
        curMap = new Map();
        byMonth.set(row.month, curMap);
      }
      const entry = curMap.get(row.currency) ?? { amounts: [], eventCount: 0 };
      entry.amounts.push(row.amount);
      entry.eventCount += row.event_count;
      curMap.set(row.currency, entry);
    }
    const result = new Map<string, Array<{ currency: string; amount: string; eventCount: number }>>();
    for (const [m, curMap] of byMonth.entries()) {
      const list = [...curMap.entries()]
        .sort(([a], [b]) => (a === "BRL" ? -1 : b === "BRL" ? 1 : a.localeCompare(b)))
        .map(([cur, val]) => ({
          currency: cur,
          amount: sumExactDecimalStrings(val.amounts),
          eventCount: val.eventCount,
        }));
      result.set(m, list);
    }
    return result;
  }, [recordedMonthly]);

  // Distinct years available across monthly data for period delimitation
  const availableYears = useMemo(() => {
    const years = new Set<string>();
    for (const row of income?.monthly ?? []) {
      const y = row.month.slice(0, 4);
      if (/^\d{4}$/.test(y)) years.add(y);
    }
    for (const row of recordedMonthly) {
      const y = row.month.slice(0, 4);
      if (/^\d{4}$/.test(y)) years.add(y);
    }
    return [...years].sort((a, b) => b.localeCompare(a)).slice(0, 4);
  }, [income, recordedMonthly]);

  // Trailing 12M totals per currency from backend totals_by_currency_and_type (same-currency sums only)
  const trailing12mByCurrency = useMemo(() => {
    const groups = new Map<string, string[]>();
    for (const row of income?.recorded_myprofit?.totals_by_currency_and_type ?? []) {
      if (row.trailing_12_months !== null) {
        const list = groups.get(row.currency) ?? [];
        list.push(row.trailing_12_months);
        groups.set(row.currency, list);
      }
    }
    return [...groups.entries()]
      .sort(([a], [b]) => (a === "BRL" ? -1 : b === "BRL" ? 1 : a.localeCompare(b)))
      .map(([cur, amounts]) => ({
        currency: cur,
        amount: sumExactDecimalStrings(amounts),
      }));
  }, [income]);

  const latestMonetaryMonth = useMemo(() => {
    const months = [...monthlyTotalsByCurrency.keys()].sort();
    return months.at(-1) ?? null;
  }, [monthlyTotalsByCurrency]);

  // Filtered chart dataset honoring period/year delimitation
  const fullChartSeries = useMemo(() => {
    if (effectiveChartMetric === "amount" && activeChartCurrency) {
      const rows: Array<{
        month: string;
        monthLabel: string;
        value: number;
        amountStr: string;
        event_count: number;
      }> = [];
      const sortedMonths = [...monthlyTotalsByCurrency.keys()].sort();
      for (const m of sortedMonths) {
        const entry = monthlyTotalsByCurrency.get(m)?.find((c) => c.currency === activeChartCurrency);
        if (!entry) continue;
        rows.push({
          month: m,
          monthLabel: formatBrMonth(m, "short"),
          value: Number(entry.amount),
          amountStr: entry.amount,
          event_count: entry.eventCount,
        });
      }
      return rows;
    }
    return (income?.monthly ?? []).map((item) => ({
      month: item.month,
      monthLabel: formatBrMonth(item.month, "short"),
      value: item.event_count,
      amountStr: "",
      event_count: item.event_count,
    }));
  }, [effectiveChartMetric, activeChartCurrency, monthlyTotalsByCurrency, income]);

  const chartSeries = useMemo(() => {
    if (chartPeriod === "ALL") return fullChartSeries;
    if (chartPeriod === "6M") return fullChartSeries.slice(-6);
    if (chartPeriod === "12M") return fullChartSeries.slice(-12);
    if (chartPeriod.startsWith("YEAR:")) {
      const targetYear = chartPeriod.slice(5);
      return fullChartSeries.filter((row) => row.month.startsWith(`${targetYear}-`));
    }
    return fullChartSeries;
  }, [fullChartSeries, chartPeriod]);

  const chartPeriodMonetaryTotal = useMemo(() => {
    if (effectiveChartMetric !== "amount" || !activeChartCurrency || chartSeries.length === 0) {
      return null;
    }
    const amounts = chartSeries.map((row) => row.amountStr).filter(Boolean);
    if (amounts.length === 0) return null;
    return formatCurrencyAmount(sumExactDecimalStrings(amounts), activeChartCurrency);
  }, [effectiveChartMetric, activeChartCurrency, chartSeries]);

  const events = useMemo(
    () =>
      income?.events.filter(
        (item) =>
          (!month || item.payment_date.startsWith(month)) &&
          (!ticker || item.ticker.toUpperCase().includes(ticker.trim().toUpperCase())) &&
          (!kind || item.event_type === kind) &&
          (!assetClass || item.asset_class === assetClass) &&
          (!currency || (item.currency ?? "UNVERIFIED") === currency),
      ) ?? [],
    [income, month, ticker, kind, assetClass, currency],
  );

  // Totals for the currently filtered events (strictly per verified currency; unverified counted separately)
  const filteredSummary = useMemo(() => {
    const byCurrency = new Map<string, string[]>();
    let unverifiedCount = 0;
    for (const item of events) {
      if (item.currency) {
        const list = byCurrency.get(item.currency) ?? [];
        list.push(item.recorded_amount);
        byCurrency.set(item.currency, list);
      } else {
        unverifiedCount += 1;
      }
    }
    const totals = [...byCurrency.entries()]
      .sort(([a], [b]) => (a === "BRL" ? -1 : b === "BRL" ? 1 : a.localeCompare(b)))
      .map(([cur, amounts]) => ({
        currency: cur,
        amount: sumExactDecimalStrings(amounts),
      }));
    return { totals, unverifiedCount };
  }, [events]);

  const selectedMonthBackendTotals = month ? monthlyTotalsByCurrency.get(month) ?? [] : [];
  const latestMonthBackendTotals = latestMonetaryMonth
    ? monthlyTotalsByCurrency.get(latestMonetaryMonth) ?? []
    : [];

  const kinds = useMemo(
    () => [...new Set(income?.events.map((item) => item.event_type) ?? [])].sort(),
    [income],
  );
  const classes = useMemo(
    () => [...new Set(income?.events.map((item) => item.asset_class) ?? [])].sort(),
    [income],
  );
  const currencies = useMemo(
    () => [...new Set(income?.events.map((item) => item.currency ?? "UNVERIFIED") ?? [])].sort(),
    [income],
  );

  const futureEvents = income?.future_events ?? [];
  const hasFilters = Boolean(month || ticker || kind || assetClass || currency);
  const clearFilters = () => {
    setMonth("");
    setTicker("");
    setKind("");
    setAssetClass("");
    setCurrency("");
  };

  const periodOptions: Array<{ id: ChartPeriodOption; label: string }> = [
    { id: "6M", label: "6M" },
    { id: "12M", label: "12M" },
    ...availableYears.map((year) => ({ id: `YEAR:${year}` as ChartPeriodOption, label: year })),
    { id: "ALL", label: "Tudo" },
  ];

  return (
    <div className="space-y-5">
      <h1 className="sr-only">Proventos</h1>

      {/* Compact Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {income && (
            <StatusBadge tone={income.state === "AVAILABLE" ? "positive" : "warning"} dot>
              {income.state === "AVAILABLE" ? "Cobertura disponível" : "Cobertura parcial"}
            </StatusBadge>
          )}
          <span className="text-xs text-muted-foreground">
            Pagamentos realizados (MyProfit){income ? ` · até ${formatBrDate(income.as_of)}` : ""}
          </span>
          <ContextualHelp
            variant="popover"
            icon="info"
            label="Sobre metodologia, moeda e natureza dos proventos"
            title="Metodologia e limitações dos proventos"
            technicalNote={income ? `${income.methodology} · ${income.coverage}` : undefined}
          >
            <p>
              Medida informada pelo MyProfit; <strong>não representa renda líquida consolidada</strong>{" "}
              para Planning ou FIRE e não projeta renda futura.
            </p>
            <p>
              Os totais mensais somam apenas linhas com moeda explícita no arquivo e vínculo único à
              execução, sem conversão cambial entre moedas distintas. Meses sem registro não viram
              zero.
            </p>
            <p>
              Registros com data futura no arquivo são mantidos fora do histórico realizado e não
              equivalem a anúncios oficiais CVM.
            </p>
          </ContextualHelp>
        </div>

        <Button asChild variant="outline" size="sm">
          <Link href="/wealth/market#agenda-proventos">
            Avisos oficiais CVM
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </Button>
      </div>

      {!user && (
        <StatePanel
          kind="blocked"
          title="Sessão necessária"
          description="Entre na sua conta para consultar o histórico."
          action={
            <Button asChild size="sm">
              <Link href="/login">Entrar na conta</Link>
            </Button>
          }
        />
      )}

      {loading && (
        <div role="status" className="space-y-4">
          <p className="sr-only">Carregando pagamentos…</p>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {[1, 2, 3].map((slot) => (
              <div
                key={slot}
                className="h-24 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none"
              />
            ))}
          </div>
          <div className="h-60 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
        </div>
      )}

      {error && (
        <StatePanel
          kind="error"
          title="Histórico de proventos indisponível"
          description={error}
        />
      )}

      {income && !loading && (
        <>
          {/* Top Monetary KPI Summary */}
          <section
            aria-label="Resumo mensal dos proventos"
            className="grid grid-cols-1 gap-4 sm:grid-cols-3"
          >
            {month ? (
              <FinancialKpiCard
                label={`Proventos em ${formatBrMonth(month)}`}
                value={
                  selectedMonthBackendTotals.length > 0
                    ? selectedMonthBackendTotals
                        .map((item) => formatCurrencyAmount(item.amount, item.currency))
                        .join(" · ")
                    : filteredSummary.totals.length > 0
                      ? filteredSummary.totals
                          .map((item) => formatCurrencyAmount(item.amount, item.currency))
                          .join(" · ")
                      : events.length > 0
                        ? "Moeda não comprovada"
                        : "Sem registros"
                }
                note={
                  events.length > 0
                    ? `${events.length} ${events.length === 1 ? "pagamento" : "pagamentos"} no mês${
                        filteredSummary.unverifiedCount > 0
                          ? ` · ${filteredSummary.unverifiedCount} sem moeda comprovada`
                          : " · sem conversão cambial"
                      }`
                    : "Nenhum pagamento registrado nesta competência"
                }
                unavailable={
                  selectedMonthBackendTotals.length === 0 && filteredSummary.totals.length === 0
                }
                icon={CalendarDays}
                iconClassName="border-brand/25 bg-brand/10 text-brand"
              />
            ) : (
              <FinancialKpiCard
                label={
                  latestMonetaryMonth
                    ? `Último mês (${formatBrMonth(latestMonetaryMonth)})`
                    : "Último mês com proventos"
                }
                value={
                  latestMonthBackendTotals.length > 0
                    ? latestMonthBackendTotals
                        .map((item) => formatCurrencyAmount(item.amount, item.currency))
                        .join(" · ")
                    : `${income.observed_event_count} eventos`
                }
                note={
                  latestMonthBackendTotals.length > 0
                    ? `${latestMonthBackendTotals.reduce((acc, row) => acc + row.eventCount, 0)} pagamentos elegíveis · clique em um mês abaixo para filtrar`
                    : `Referência até ${formatBrDate(income.as_of)}`
                }
                icon={Coins}
                iconClassName="border-warning/30 bg-warning/12 text-warning-foreground"
              />
            )}

            <FinancialKpiCard
              label="Últimos 12 meses"
              value={
                trailing12mByCurrency.length > 0
                  ? trailing12mByCurrency
                      .map((item) => formatCurrencyAmount(item.amount, item.currency))
                      .join(" · ")
                  : "Indisponível"
              }
              note={
                trailing12mByCurrency.length > 0
                  ? "Somatório por moeda sem conversão cambial"
                  : "Aguardando eventos com moeda comprovada"
              }
              unavailable={trailing12mByCurrency.length === 0}
              icon={TrendingUp}
              iconClassName="border-financial-positive/25 bg-financial-positive/10 text-financial-positive"
            />

            <FinancialKpiCard
              label="Cobertura do histórico"
              value={`${income.observed_event_count} pagamentos`}
              note={
                income.recorded_myprofit
                  ? `${income.recorded_myprofit.included_count} elegíveis no total${
                      income.excluded_future_dated_count > 0
                        ? ` · ${income.excluded_future_dated_count} futuros fora`
                        : ""
                    }`
                  : `Referência até ${formatBrDate(income.as_of)}`
              }
              icon={CheckCircle2}
              iconClassName="border-info/25 bg-info/12 text-info-foreground"
            />
          </section>

          {/* Monthly Chart with Period/Year Delimitation */}
          <SurfaceCard as="section" aria-label="Evolução mensal de proventos">
            <SurfaceCardHeader className="flex-col items-start gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-wrap items-center gap-2">
                <SurfaceCardEyebrow>
                  {effectiveChartMetric === "amount"
                    ? `Proventos mensais (${activeChartCurrency})`
                    : "Ocorrências mensais"}
                </SurfaceCardEyebrow>
                {chartPeriodMonetaryTotal && (
                  <StatusBadge tone="positive">
                    Total no recorte: {chartPeriodMonetaryTotal}
                  </StatusBadge>
                )}
                <ContextualHelp
                  variant="tooltip"
                  label="Sobre o gráfico mensal de proventos"
                >
                  <p>
                    {effectiveChartMetric === "amount"
                      ? "Soma mensal na moeda selecionada. Clique em qualquer barra para filtrar o mês na tabela abaixo. Meses sem evento não viram zero."
                      : "Contagem de eventos registrados por mês. Meses sem evento não viram zero."}
                  </p>
                </ContextualHelp>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {/* Period / Year pills */}
                <div
                  role="group"
                  aria-label="Delimitar período do gráfico"
                  className="inline-flex flex-wrap items-center gap-1 rounded-lg border border-border bg-surface/60 p-0.5"
                >
                  {periodOptions.map((opt) => {
                    const active = chartPeriod === opt.id;
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        aria-pressed={active}
                        onClick={() => setChartPeriod(opt.id)}
                        className={cn(
                          "rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          active
                            ? "bg-card text-foreground shadow-xs"
                            : "text-muted-foreground hover:text-foreground",
                        )}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>

                {/* Currency switcher when multiple currencies exist */}
                {monetaryCurrencies.length > 1 && effectiveChartMetric === "amount" && (
                  <div
                    role="group"
                    aria-label="Selecionar moeda do gráfico"
                    className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface/60 p-0.5"
                  >
                    {monetaryCurrencies.map((cur) => {
                      const active = activeChartCurrency === cur;
                      return (
                        <button
                          key={cur}
                          type="button"
                          aria-pressed={active}
                          onClick={() => setSelectedChartCurrency(cur)}
                          className={cn(
                            "rounded-md px-2 py-1 text-[11px] font-medium transition-colors",
                            active
                              ? "bg-brand/15 text-brand"
                              : "text-muted-foreground hover:text-foreground",
                          )}
                        >
                          {cur}
                        </button>
                      );
                    })}
                  </div>
                )}

                {/* Metric switcher (Valores vs Eventos) when monetary data is available */}
                {hasMonetarySeries && (
                  <div
                    role="group"
                    aria-label="Métrica do gráfico"
                    className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface/60 p-0.5"
                  >
                    <button
                      type="button"
                      aria-pressed={effectiveChartMetric === "amount"}
                      onClick={() => setChartMetric("amount")}
                      className={cn(
                        "rounded-md px-2 py-1 text-[11px] font-medium transition-colors",
                        effectiveChartMetric === "amount"
                          ? "bg-card text-foreground shadow-xs"
                          : "text-muted-foreground hover:text-foreground",
                      )}
                    >
                      Valores
                    </button>
                    <button
                      type="button"
                      aria-pressed={effectiveChartMetric === "events"}
                      onClick={() => setChartMetric("events")}
                      className={cn(
                        "rounded-md px-2 py-1 text-[11px] font-medium transition-colors",
                        effectiveChartMetric === "events"
                          ? "bg-card text-foreground shadow-xs"
                          : "text-muted-foreground hover:text-foreground",
                      )}
                    >
                      Eventos
                    </button>
                  </div>
                )}
              </div>
            </SurfaceCardHeader>
            <SurfaceCardContent>
              {chartSeries.length > 0 ? (
                <MeasuredChart width="100%" height={230}>
                  <BarChart
                    data={chartSeries}
                    onClick={(state) => {
                      const clickedMonth = (
                        state as { activePayload?: Array<{ payload?: { month?: string } }> }
                      )?.activePayload?.[0]?.payload?.month;
                      if (clickedMonth) {
                        setMonth((prev) => (prev === clickedMonth ? "" : clickedMonth));
                      }
                    }}
                  >
                    <XAxis
                      dataKey="monthLabel"
                      minTickGap={16}
                      tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      allowDecimals={effectiveChartMetric === "amount"}
                      width={effectiveChartMetric === "amount" ? 68 : 36}
                      tickFormatter={(val: number) =>
                        effectiveChartMetric === "amount" && activeChartCurrency
                          ? formatCompactAxisValue(val, activeChartCurrency)
                          : String(val)
                      }
                      tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      cursor={{ fill: "var(--accent)", opacity: 0.35 }}
                      content={({ active, payload }) => {
                        if (!active || !payload || payload.length === 0) return null;
                        const row = payload[0].payload as {
                          month: string;
                          amountStr: string;
                          event_count: number;
                        };
                        return (
                          <div className="rounded-xl border border-border bg-popover px-3.5 py-2.5 text-xs text-popover-foreground shadow-lg">
                            <p className="font-semibold text-foreground">
                              {formatBrMonth(row.month)}
                            </p>
                            {effectiveChartMetric === "amount" && row.amountStr ? (
                              <p className="financial-figure mt-1 text-sm font-bold text-brand">
                                {formatCurrencyAmount(row.amountStr, activeChartCurrency)}
                              </p>
                            ) : null}
                            <p className="mt-0.5 text-muted-foreground">
                              {row.event_count}{" "}
                              {row.event_count === 1 ? "pagamento" : "pagamentos"}
                            </p>
                          </div>
                        );
                      }}
                    />
                    <Bar
                      dataKey="value"
                      maxBarSize={42}
                      radius={[5, 5, 0, 0]}
                      className="cursor-pointer"
                    >
                      {chartSeries.map((entry) => (
                        <Cell
                          key={entry.month}
                          fill={
                            month && entry.month === month
                              ? "var(--brand)"
                              : month
                                ? "var(--muted-foreground)"
                                : "var(--chart-1)"
                          }
                          fillOpacity={month && entry.month !== month ? 0.35 : 0.92}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </MeasuredChart>
              ) : (
                <p className="py-8 text-center text-xs text-muted-foreground">
                  Não há pagamentos registrados para o período selecionado.
                </p>
              )}
            </SurfaceCardContent>
          </SurfaceCard>

          {/* Filterable Events History */}
          <SurfaceCard as="section" aria-label="Filtrar histórico" className="overflow-hidden">
            <div className="border-b border-border p-4 sm:p-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-xs font-semibold uppercase tracking-[0.11em] text-muted-foreground">
                    Histórico de pagamentos
                  </h2>
                  <StatusBadge tone="neutral">{events.length} no filtro</StatusBadge>
                  {month && (
                    <StatusBadge tone="positive">Competência {formatBrMonth(month)}</StatusBadge>
                  )}
                </div>
                {hasFilters && (
                  <Button variant="ghost" size="sm" onClick={clearFilters}>
                    <FilterX className="h-3.5 w-3.5" aria-hidden="true" />
                    Limpar filtros
                  </Button>
                )}
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <div>
                  <FieldLabel htmlFor="div-month">Competência</FieldLabel>
                  <Input
                    id="div-month"
                    type="month"
                    value={month}
                    onChange={(event) => setMonth(event.target.value)}
                  />
                </div>
                <div>
                  <FieldLabel htmlFor="div-ticker">Ativo</FieldLabel>
                  <Input
                    id="div-ticker"
                    value={ticker}
                    onChange={(event) => setTicker(event.target.value)}
                    placeholder="Ex.: PETR4"
                  />
                </div>
                <div>
                  <FieldLabel htmlFor="div-kind">Tipo</FieldLabel>
                  <Select
                    id="div-kind"
                    value={kind}
                    onChange={(event) => setKind(event.target.value)}
                  >
                    <option value="">Todos</option>
                    {kinds.map((item) => (
                      <option key={item} value={item}>
                        {translateEventType(item)}
                      </option>
                    ))}
                  </Select>
                </div>
                <div>
                  <FieldLabel htmlFor="div-class">Classe</FieldLabel>
                  <Select
                    id="div-class"
                    value={assetClass}
                    onChange={(event) => setAssetClass(event.target.value)}
                  >
                    <option value="">Todas</option>
                    {classes.map((item) => (
                      <option key={item} value={item}>
                        {translateAssetClass(item)}
                      </option>
                    ))}
                  </Select>
                </div>
                <div>
                  <FieldLabel htmlFor="div-currency">Moeda apresentada</FieldLabel>
                  <Select
                    id="div-currency"
                    value={currency}
                    onChange={(event) => setCurrency(event.target.value)}
                  >
                    <option value="">Todas</option>
                    {currencies.map((item) => (
                      <option key={item} value={item}>
                        {item === "UNVERIFIED" ? "Não comprovada" : item}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              {/* Selected Month / Filtered Monetary Subtotal Strip */}
              {(month || hasFilters) && events.length > 0 && (
                <div
                  role="status"
                  aria-label="Resumo do recorte selecionado"
                  className="mt-3.5 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface/65 px-3.5 py-2.5 text-xs"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-muted-foreground">
                      {month ? `Total filtrado em ${formatBrMonth(month)}:` : "Total do filtro:"}
                    </span>
                    {filteredSummary.totals.length > 0 ? (
                      filteredSummary.totals.map((item) => (
                        <span
                          key={item.currency}
                          className="financial-figure rounded-md bg-brand/10 px-2 py-0.5 font-semibold text-brand"
                        >
                          {formatCurrencyAmount(item.amount, item.currency)}
                        </span>
                      ))
                    ) : (
                      <span className="font-medium text-unavailable-foreground">
                        Sem moeda comprovada nos itens filtrados
                      </span>
                    )}
                  </div>
                  {filteredSummary.unverifiedCount > 0 && (
                    <span className="text-[11px] text-muted-foreground">
                      + {filteredSummary.unverifiedCount} evento
                      {filteredSummary.unverifiedCount === 1 ? "" : "s"} sem moeda comprovada (fora
                      da soma)
                    </span>
                  )}
                </div>
              )}
            </div>

            <div className="max-h-[480px] overflow-auto">
              <table className="w-full min-w-[680px] text-left text-xs">
                <thead className="sticky top-0 border-b border-border bg-surface/95 text-[11px] uppercase tracking-[0.08em] text-muted-foreground backdrop-blur">
                  <tr>
                    <th className="px-4 py-2.5 font-semibold">Pagamento</th>
                    <th className="px-4 py-2.5 font-semibold">Ativo</th>
                    <th className="px-4 py-2.5 font-semibold">Classe</th>
                    <th className="px-4 py-2.5 font-semibold">Tipo</th>
                    <th className="px-4 py-2.5 text-right font-semibold">Valor registrado</th>
                    <th className="px-4 py-2.5 text-right font-semibold">Origem</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle">
                  {events.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-muted-foreground">
                        Nenhum pagamento corresponde aos filtros selecionados.
                      </td>
                    </tr>
                  ) : (
                    events.map((item) => (
                      <tr key={item.id} className="transition-colors hover:bg-surface/60">
                        <td className="financial-figure px-4 py-2.5 text-foreground">
                          {formatBrDate(item.payment_date)}
                        </td>
                        <td className="px-4 py-2.5 font-semibold text-foreground">{item.ticker}</td>
                        <td className="px-4 py-2.5 text-muted-foreground">
                          {translateAssetClass(item.asset_class)}
                        </td>
                        <td className="px-4 py-2.5">
                          <StatusBadge tone="warning">
                            {translateEventType(item.event_type)}
                          </StatusBadge>
                        </td>
                        <td className="financial-figure px-4 py-2.5 text-right">
                          <span className="font-medium text-foreground">
                            {item.currency
                              ? formatCurrencyAmount(item.recorded_amount, item.currency)
                              : formatBrDecimal(item.recorded_amount)}
                          </span>
                          {!item.currency && (
                            <span className="ml-1.5 text-[11px] text-muted-foreground">
                              · moeda não comprovada
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-2.5 text-right">
                          <Button
                            variant="ghost"
                            size="sm"
                            aria-label={`Ver evidência de ${item.ticker} em ${formatBrDate(item.payment_date)}`}
                            onClick={() => setSelectedPayment(item)}
                          >
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Detalhes</span>
                          </Button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </SurfaceCard>

          {/* Future-dated records kept strictly separate from realized payments & official announcements */}
          {futureEvents.length > 0 && (
            <CollapsibleSection
              title={`Registros com data futura no arquivo (${futureEvents.length})`}
              subtitle="Não são pagamentos realizados nem anúncios oficiais"
            >
              <ul className="divide-y divide-border-subtle">
                {futureEvents.map((ev) => (
                  <li
                    key={ev.id}
                    className="flex flex-wrap items-center justify-between gap-2 py-2 text-xs"
                  >
                    <span className="font-medium text-foreground">
                      {ev.ticker} · {formatBrDate(ev.payment_date)}
                    </span>
                    <StatusBadge tone="warning">
                      {translateIncomeEventState(ev.event_state)}
                    </StatusBadge>
                  </li>
                ))}
              </ul>
            </CollapsibleSection>
          )}

          {/* Secondary Detail at the Bottom: Recorded MyProfit Aggregates by Currency & Event Type */}
          <SurfaceCard as="section" aria-label="Consolidação por moeda e tipo">
            <SurfaceCardHeader>
              <SurfaceCardEyebrow>Consolidação por moeda e tipo</SurfaceCardEyebrow>
              <StatusBadge tone="neutral">Sem conversão cambial</StatusBadge>
            </SurfaceCardHeader>
            <SurfaceCardContent className="space-y-4">
              {income.recorded_myprofit ? (
                income.recorded_myprofit.totals_by_currency_and_type.length > 0 ? (
                  <div className="space-y-3">
                    <div className="overflow-x-auto rounded-lg border border-border">
                      <table className="w-full min-w-[640px] text-left text-xs">
                        <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                          <tr>
                            <th className="px-3 py-2.5 font-semibold">Moeda</th>
                            <th className="px-3 py-2.5 font-semibold">Tipo</th>
                            <th className="px-3 py-2.5 text-right font-semibold">Mês atual</th>
                            <th className="px-3 py-2.5 text-right font-semibold">Ano atual</th>
                            <th className="px-3 py-2.5 text-right font-semibold">Últimos 12M</th>
                            <th className="px-3 py-2.5 text-right font-semibold">Média observada</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border-subtle">
                          {income.recorded_myprofit.totals_by_currency_and_type.map((item) => (
                            <tr
                              key={`${item.currency}-${item.event_type}`}
                              className="hover:bg-surface/60"
                            >
                              <td className="px-3 py-2.5 font-medium text-foreground">
                                {item.currency}
                              </td>
                              <td className="px-3 py-2.5">
                                <StatusBadge tone="warning">
                                  {translateEventType(item.event_type)}
                                </StatusBadge>
                              </td>
                              <td className="financial-figure px-3 py-2.5 text-right text-foreground">
                                {item.current_month
                                  ? formatCurrencyAmount(item.current_month, item.currency)
                                  : "Sem evidência"}
                              </td>
                              <td className="financial-figure px-3 py-2.5 text-right text-foreground">
                                {item.current_year
                                  ? formatCurrencyAmount(item.current_year, item.currency)
                                  : "Sem evidência"}
                              </td>
                              <td className="financial-figure px-3 py-2.5 text-right font-medium text-foreground">
                                {item.trailing_12_months
                                  ? formatCurrencyAmount(item.trailing_12_months, item.currency)
                                  : "Sem evidência"}
                              </td>
                              <td className="financial-figure px-3 py-2.5 text-right text-muted-foreground">
                                {item.observed_month_average
                                  ? formatCurrencyAmount(item.observed_month_average, item.currency)
                                  : "Indisponível"}{" "}
                                ({item.observed_month_count} meses)
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    {income.recorded_myprofit.totals_by_currency_and_type.map((item) => (
                      <CollapsibleSection
                        key={`${item.currency}-${item.event_type}-distribution`}
                        title={`Distribuição · ${translateEventType(item.event_type)} (${item.currency})`}
                      >
                        <div className="space-y-1.5 text-xs text-muted-foreground">
                          <p>
                            <strong className="text-foreground">Por ativo:</strong>{" "}
                            {item.by_asset
                              .map(
                                (row) =>
                                  `${row.ticker} ${formatCurrencyAmount(row.amount, item.currency)}${row.share_percent === null ? "" : ` (${formatBrDecimal(row.share_percent)}%)`}`,
                              )
                              .join(" · ") || "—"}
                          </p>
                          <p>
                            <strong className="text-foreground">Por classe:</strong>{" "}
                            {item.by_class
                              .map(
                                (row) =>
                                  `${translateAssetClass(row.asset_class)} ${formatCurrencyAmount(row.amount, item.currency)}${row.share_percent === null ? "" : ` (${formatBrDecimal(row.share_percent)}%)`}`,
                              )
                              .join(" · ") || "—"}
                          </p>
                        </div>
                      </CollapsibleSection>
                    ))}
                  </div>
                ) : (
                  <StatePanel
                    kind="unavailable"
                    compact
                    title="Consolidação por moeda"
                    description="Agregado indisponível: os eventos atuais ainda não têm moeda comprovada e correspondência única persistida com a origem."
                  />
                )
              ) : (
                <p role="status" className="text-xs text-muted-foreground">
                  Medida ainda não disponível nesta versão da API.
                </p>
              )}
            </SurfaceCardContent>
          </SurfaceCard>
        </>
      )}

      {/* Payment Evidence SlideOverDrawer */}
      <SlideOverDrawer
        open={selectedPayment !== null}
        onOpenChange={(open) => {
          if (!open) setSelectedPayment(null);
        }}
        title={
          selectedPayment
            ? `${selectedPayment.ticker} · ${translateEventType(selectedPayment.event_type)}`
            : "Evidência"
        }
        subtitle={
          selectedPayment ? `Pagamento em ${formatBrDate(selectedPayment.payment_date)}` : undefined
        }
        headerBadge={
          selectedPayment ? (
            <StatusBadge tone={selectedPayment.currency ? "positive" : "unavailable"}>
              {selectedPayment.currency ?? "Moeda não comprovada"}
            </StatusBadge>
          ) : undefined
        }
      >
        {selectedPayment && (
          <div className="space-y-4 text-xs">
            <div className="rounded-xl border border-border bg-surface/50 p-4">
              <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <dt className="text-muted-foreground">Valor registrado</dt>
                  <dd className="financial-figure mt-0.5 text-sm font-semibold text-foreground">
                    {selectedPayment.currency
                      ? formatCurrencyAmount(selectedPayment.recorded_amount, selectedPayment.currency)
                      : formatBrDecimal(selectedPayment.recorded_amount)}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Moeda apresentada</dt>
                  <dd className="mt-0.5 font-medium text-foreground">
                    {selectedPayment.currency ?? "Não comprovada (pagamento indeterminado)"}
                  </dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className="text-muted-foreground">Situação do registro</dt>
                  <dd className="mt-0.5 font-medium text-foreground">
                    {translateIncomeEventState(selectedPayment.event_state)}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Fonte</dt>
                  <dd className="mt-0.5 font-medium text-foreground">{selectedPayment.source}</dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Base técnica</dt>
                  <dd className="mt-0.5 font-mono text-[10px] text-muted-foreground">
                    {selectedPayment.amount_basis}
                  </dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className="text-muted-foreground">Execução (Run ID)</dt>
                  <dd className="mt-0.5 break-all font-mono text-[11px] text-foreground">
                    {selectedPayment.run_id}
                  </dd>
                </div>
              </dl>
            </div>
            <p className="leading-relaxed text-muted-foreground">
              Natureza bruta ou líquida e moeda efetiva do pagamento permanecem indeterminadas
              quando não comprovadas pela origem.
            </p>
          </div>
        )}
      </SlideOverDrawer>
    </div>
  );
}
