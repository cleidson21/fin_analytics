"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  ArrowDownRight,
  ArrowLeftRight,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  Download,
  RefreshCw,
  TrendingDown,
  TrendingUp,
  Wallet,
  XCircle,
} from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import {
  requestLedgerFromAPI as fetchFromAPI,
  isLedgerAuthorizationError,
  LEDGER_AUTHORIZATION_PENDING,
} from "@/lib/ledgerApi";
import { getCategoryColor } from "@/lib/colors";
import {
  addMonths,
  formatMonthLabel,
  getMonthBounds,
  resolveMonth,
} from "@/lib/period";
import { formatCurrency, colorForValue, cn } from "@/lib/utils";
import {
  formatBrlTotal,
  formatLedgerTransaction,
  INCOMPATIBLE_MONEY_NOTICE,
  isIncompatibleCurrency,
  PROVISIONAL_MONEY_NOTICE,
} from "@/lib/ledgerMoney";
import {
  mapTransactionWireItem,
  type MappedTransactionRow,
  type TransactionListWireItem,
} from "@/lib/operationalTransaction";
import { Button } from "@/components/ui/button";
import { DeltaBadge } from "@/components/ui/DeltaBadge";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { MonthStepper } from "@/components/ui/MonthStepper";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import {
  PatrimonialComposition,
  type PatrimonialCompositionData,
} from "@/components/wealth/PatrimonialComposition";
import type { DailyPacingPoint } from "@/components/dashboard/DashboardPacingChart";

const DashboardPacingChart = dynamic(
  () =>
    import("@/components/dashboard/DashboardPacingChart").then(
      (mod) => mod.DashboardPacingChart,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="mt-3 h-32 w-full animate-pulse rounded-lg bg-muted motion-reduce:animate-none" />
    ),
  },
);

interface PierreImportResponse {
  success: boolean;
  transactions: number;
  skipped?: number;
  errors?: number;
  status?: string;
  error_message?: string;
}

interface KpiItem {
  current: number | null;
  previous: number | null;
  delta_pct: number | null;
  provisional?: boolean;
}

type DashboardCoverageState =
  | "OBSERVED_PARTIAL"
  | "OBSERVED_WITH_PENDING"
  | "CLASSIFICATION_PENDING"
  | "NO_CLASSIFIED_RECORDS"
  | "NO_ELIGIBLE_CASHFLOW";

interface PeriodCoverage {
  state: DashboardCoverageState;
  classified_count: number;
  pending_count: number;
}

interface DashboardSummaryV2 {
  currency_status?: "BRL" | "INCOMPATIBLE_CURRENCY";
  coverage?: {
    current: PeriodCoverage;
    previous: PeriodCoverage;
  };
  month: string;
  receitas: KpiItem;
  despesas: KpiItem;
  saldo_liquido: KpiItem;
}

interface PacingV2 {
  provisional?: boolean;
  currency_status?: "BRL" | "INCOMPATIBLE_CURRENCY";
  current_month: string;
  previous_month: string;
  current_expenses: number | null;
  previous_expenses: number | null;
  delta_percentage: number | null;
  trend: string | null;
  severity: string | null;
  message: string | null;
  daily_data: DailyPacingPoint[];
}

interface HeatmapDay {
  provisional?: boolean;
  date: string;
  amount: string;
  intensity: number;
}

interface CategoryBreakdown {
  provisional?: boolean;
  category: string;
  category_provider?: string;
  category_name?: string | null;
  total: number;
}

function getCoverageDisplay(
  coverage: PeriodCoverage | undefined,
  currencyStatus: DashboardSummaryV2["currency_status"],
): { emptyLabel: string; note: string } {
  if (currencyStatus === "INCOMPATIBLE_CURRENCY") {
    return {
      emptyLabel: "Moeda indisponível",
      note: "Há lançamentos sem conversão confirmada em BRL",
    };
  }
  switch (coverage?.state) {
    case "CLASSIFICATION_PENDING":
      return {
        emptyLabel: "Classificação pendente",
        note: `${coverage.pending_count} transação${coverage.pending_count === 1 ? "" : "ões"} aguardando classificação`,
      };
    case "NO_CLASSIFIED_RECORDS":
      return {
        emptyLabel: "Sem registros",
        note: "Nenhuma transação classificada na competência",
      };
    case "NO_ELIGIBLE_CASHFLOW":
      return {
        emptyLabel: "Sem fluxo elegível",
        note: "Apenas transações ignoradas na competência",
      };
    default:
      return {
        emptyLabel: "Indisponível",
        note: "Sem dados disponíveis nesta competência",
      };
  }
}

function isNoCashflowState(state: DashboardCoverageState | undefined): boolean {
  return (
    state === "CLASSIFICATION_PENDING" ||
    state === "NO_CLASSIFIED_RECORDS" ||
    state === "NO_ELIGIBLE_CASHFLOW"
  );
}

type LoadState = {
  summary: boolean;
  pacing: boolean;
  heatmap: boolean;
  categories: boolean;
  transactions: boolean;
};

function toNumber(value: number | string | null | undefined): number {
  if (typeof value === "number") return value;
  if (typeof value === "string") {
    const parsed = Number.parseFloat(value);
    return Number.isFinite(parsed) ? parsed : 0;
  }
  return 0;
}

function formatDelta(delta: number | null) {
  if (delta === null) return "Indisponível";
  const prefix = delta > 0 ? "+" : "";
  return `${prefix}${delta.toFixed(1)}%`;
}

function categoryLabel(category: string) {
  return category.toLowerCase().replace(/_/g, " ");
}

function capitalizeFirst(value: string) {
  if (!value) return value;
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function formatTxDate(value: string) {
  const dt = new Date(`${value}T00:00:00`);
  if (Number.isNaN(dt.getTime())) {
    return value;
  }

  return dt.toLocaleDateString("pt-BR", { day: "2-digit", month: "short" });
}

function getTxVisual(tx: MappedTransactionRow) {
  const ec = tx.natureza?.toUpperCase();
  if (ec === "ENTRADA") {
    return {
      Icon: ArrowUpRight,
      box: "border-financial-positive/25 bg-financial-positive/10 text-financial-positive",
      value: "text-financial-positive",
    };
  }

  if (ec === "SAIDA") {
    return {
      Icon: ArrowDownRight,
      box: "border-financial-negative/25 bg-financial-negative/10 text-financial-negative",
      value: "text-financial-negative",
    };
  }

  if (ec === "IGNORAR") {
    return {
      Icon: ArrowRight,
      box: "border-border bg-muted text-muted-foreground",
      value: "text-muted-foreground",
    };
  }

  return {
    Icon: ArrowLeftRight,
    box: "border-warning/30 bg-warning/12 text-warning-foreground",
    value: "text-warning-foreground",
  };
}

function getHeatmapCellStyle(intensity: number): {
  bg: string;
  textClass: string;
} {
  if (intensity >= 0.75) {
    return { bg: "rgba(194, 65, 36, 0.92)", textClass: "text-white font-semibold" };
  }
  if (intensity >= 0.5) {
    return { bg: "rgba(210, 82, 46, 0.74)", textClass: "text-white font-semibold" };
  }
  if (intensity >= 0.3) {
    return { bg: "rgba(216, 98, 56, 0.45)", textClass: "text-foreground font-medium" };
  }
  return { bg: "rgba(216, 98, 56, 0.22)", textClass: "text-foreground font-medium" };
}

function LoadingBar({ width = "w-32", height = "h-5" }: { width?: string; height?: string }) {
  return <div className={`${height} ${width} animate-pulse rounded-md bg-muted motion-reduce:animate-none`} />;
}

export function DashboardPage() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [currentMonth, setCurrentMonth] = useState<string>(() =>
    resolveMonth(searchParams?.get("month")),
  );
  const prevMonth = useMemo(() => addMonths(currentMonth, -1), [currentMonth]);
  const monthBounds = useMemo(() => getMonthBounds(currentMonth), [currentMonth]);
  const monthLabel = useMemo(() => formatMonthLabel(currentMonth), [currentMonth]);

  const handleMonthChange = useCallback(
    (nextMonth: string) => {
      setCurrentMonth(nextMonth);
      const params = new URLSearchParams(searchParams?.toString() ?? "");
      params.set("month", nextMonth);
      router.replace?.(`${pathname}?${params.toString()}`, { scroll: false });
    },
    [pathname, router, searchParams],
  );

  const [summary, setSummary] = useState<DashboardSummaryV2 | null>(null);
  const [wealth, setWealth] = useState<PatrimonialCompositionData | null>();
  const [pacing, setPacing] = useState<PacingV2 | null>(null);
  const [heatmap, setHeatmap] = useState<HeatmapDay[] | null>(null);
  const [catsCurrent, setCatsCurrent] = useState<CategoryBreakdown[] | null>(null);
  const [catsPrev, setCatsPrev] = useState<CategoryBreakdown[] | null>(null);
  const [recentTxs, setRecentTxs] = useState<MappedTransactionRow[] | null>(null);

  const [loading, setLoading] = useState<LoadState>({
    summary: true,
    pacing: true,
    heatmap: true,
    categories: true,
    transactions: true,
  });

  type ImportStatus = "idle" | "loading" | "success" | "error";
  interface ImportResult {
    status: string;
    imported: number;
    skipped: number;
    errors: number;
    duration_seconds?: number;
    error_message?: string;
  }

  const [importStatus, setImportStatus] = useState<ImportStatus>("idle");
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [lastSyncAt, setLastSyncAt] = useState<string | null>(null);
  const [authorizationError, setAuthorizationError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const importBusy = useRef(false);

  useEffect(() => {
    setLastSyncAt(localStorage.getItem("pierre_last_sync"));
  }, []);

  const handleImportPierre = useCallback(async () => {
    if (importBusy.current) return;
    importBusy.current = true;
    setImportStatus("loading");
    setImportResult(null);
    try {
      const result = await fetchFromAPI<PierreImportResponse>("/pierre/import", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ start_date: null, end_date: null }),
      });
      if (!result) throw new Error("Sem resposta do servidor");

      const success =
        result.success === true &&
        (result.errors ?? 0) === 0 &&
        Number.isSafeInteger(result.transactions) &&
        result.transactions >= 0 &&
        result.status !== "partial" &&
        result.status !== "failed";
      const mappedResult: ImportResult = {
        status: success ? "success" : "failed",
        imported: result.transactions || 0,
        skipped: result.skipped ?? 0,
        errors: success ? 0 : 1,
        error_message:
          result.error_message ||
          (success
            ? undefined
            : "Importação não concluída; confirme o resultado antes de tentar novamente"),
      };

      setImportResult(mappedResult);
      setImportStatus(success ? "success" : "error");
      if (success) {
        setAuthorizationError(null);
        setRefreshKey((value) => value + 1);
        const now = new Date().toLocaleString("pt-BR");
        setLastSyncAt(now);
        if (typeof window !== "undefined") localStorage.setItem("pierre_last_sync", now);
      }
    } catch (err) {
      if (isLedgerAuthorizationError(err)) {
        setAuthorizationError(LEDGER_AUTHORIZATION_PENDING);
        setLastSyncAt(null);
      }
      setImportResult({
        status: "failed",
        imported: 0,
        skipped: 0,
        errors: 1,
        error_message: err instanceof Error ? err.message : "Importação não concluída",
      });
      setImportStatus("error");
    } finally {
      importBusy.current = false;
    }
  }, []);

  useEffect(() => {
    let active = true;

    async function loadDashboardData() {
      setLoading({
        summary: true,
        pacing: true,
        heatmap: true,
        categories: true,
        transactions: true,
      });

      const [
        summaryData,
        pacingData,
        heatmapData,
        categoriesCurrent,
        categoriesPrev,
        recentTransactions,
      ] = await Promise.allSettled([
        fetchFromAPI<DashboardSummaryV2>(`/dashboard/summary-v2?month=${currentMonth}`),
        fetchFromAPI<PacingV2>(`/dashboard/pacing-v2?month=${currentMonth}`),
        fetchFromAPI<HeatmapDay[]>(`/dashboard/heatmap?month=${currentMonth}`),
        fetchFromAPI<CategoryBreakdown[]>(`/dashboard/categories?month=${currentMonth}`),
        fetchFromAPI<CategoryBreakdown[]>(`/dashboard/categories?month=${prevMonth}`),
        fetchFromAPI<{ items: TransactionListWireItem[]; total: number }>(
          "/governance/transactions?page_size=5&view=operational",
        ),
      ]);

      if (!active) {
        return;
      }

      const denied = [
        summaryData,
        pacingData,
        heatmapData,
        categoriesCurrent,
        categoriesPrev,
        recentTransactions,
      ].some((result) => result.status === "rejected" && isLedgerAuthorizationError(result.reason));
      const failed = [
        summaryData,
        pacingData,
        heatmapData,
        categoriesCurrent,
        categoriesPrev,
        recentTransactions,
      ].some((result) => result.status === "rejected" && !isIncompatibleCurrency(result.reason));
      setAuthorizationError(
        denied
          ? LEDGER_AUTHORIZATION_PENDING
          : failed
            ? "Dados financeiros indisponíveis. Tente novamente."
            : null,
      );
      if (failed) {
        setSummary(null);
        setPacing(null);
        setHeatmap(null);
        setCatsCurrent(null);
        setCatsPrev(null);
        setRecentTxs(null);
        setLastSyncAt(null);
        setLoading({
          summary: false,
          pacing: false,
          heatmap: false,
          categories: false,
          transactions: false,
        });
        return;
      }

      const getValue = <T,>(result: PromiseSettledResult<T | null>): T | null =>
        result.status === "fulfilled" ? result.value : null;

      setSummary(getValue(summaryData));
      setPacing(getValue(pacingData));
      setHeatmap(getValue(heatmapData));
      setCatsCurrent(getValue(categoriesCurrent));
      setCatsPrev(getValue(categoriesPrev));

      const rawTxs = getValue(recentTransactions)?.items ?? [];
      setRecentTxs(rawTxs.map(mapTransactionWireItem));

      setLoading({
        summary: false,
        pacing: false,
        heatmap: false,
        categories: false,
        transactions: false,
      });
    }

    void loadDashboardData();

    return () => {
      active = false;
    };
  }, [currentMonth, prevMonth, refreshKey]);

  useEffect(() => {
    const controller = new AbortController();
    void fetchFromAPI<PatrimonialCompositionData>(`/dashboard/wealth?month=${currentMonth}`, {
      signal: controller.signal,
    })
      .then((result) => {
        if (!controller.signal.aborted) setWealth(result);
      })
      .catch(() => {
        if (!controller.signal.aborted) setWealth(null);
      });
    return () => controller.abort();
  }, [currentMonth, refreshKey]);

  const pushTransactionsRange = (startDate: string, endDate: string, category?: string) => {
    const base = `/transactions?startDate=${encodeURIComponent(startDate)}&endDate=${encodeURIComponent(endDate)}`;
    const withCategory = category ? `${base}&category=${encodeURIComponent(category)}` : base;
    router.push(withCategory);
  };

  const categoryStats = useMemo(() => {
    const keyOf = (item: CategoryBreakdown) =>
      `${item.category_provider ?? ""}:${item.category_name ?? item.category}`;
    const current = (catsCurrent ?? []).slice().sort((a, b) => b.total - a.total);
    const prevMap = new Map((catsPrev ?? []).map((item) => [keyOf(item), item.total]));
    const maxCurrent = current[0]?.total ?? 0;

    const ranked = current.map((item) => {
      const key = keyOf(item);
      const previous = prevMap.get(key);
      const hasPrevious = typeof previous === "number";
      const delta =
        hasPrevious && previous !== 0
          ? ((item.total - previous) / Math.abs(previous)) * 100
          : null;

      return {
        key,
        category: item.category,
        category_provider: item.category_provider,
        category_name: item.category_name,
        current: item.total,
        previous: catsPrev ? (previous ?? null) : null,
        delta,
        isNew: catsPrev !== null && !hasPrevious,
        sharePct: maxCurrent > 0 ? Math.min(100, (item.total / maxCurrent) * 100) : 0,
      };
    });

    const top5 = ranked.slice(0, 5);
    const highestPositive = ranked
      .filter((item) => item.delta !== null && item.delta > 0)
      .sort((a, b) => (b.delta ?? 0) - (a.delta ?? 0))[0];

    return { top5, highestPositive };
  }, [catsCurrent, catsPrev]);

  const { insightsTitle, titleColor, accentBorder } = useMemo(() => {
    if (
      categoryStats.highestPositive?.delta !== null &&
      categoryStats.highestPositive?.delta !== undefined
    ) {
      return {
        insightsTitle: `${capitalizeFirst(categoryLabel(categoryStats.highestPositive.category))} subiu ${categoryStats.highestPositive.delta.toFixed(0)}%. Vale revisar.`,
        titleColor: "text-warning-foreground",
        accentBorder: "border-l-warning",
      };
    }

    const receitaDelta = summary?.receitas?.delta_pct;
    if (receitaDelta == null) {
      return {
        insightsTitle: "Variação de receitas indisponível",
        titleColor: "text-muted-foreground",
        accentBorder: "border-l-border",
      };
    }
    const insightsTitle =
      receitaDelta > 0
        ? "Receitas em alta no mês"
        : receitaDelta < 0
          ? "Receitas em recuo no mês"
          : "Receitas estáveis no mês";

    return {
      insightsTitle,
      titleColor: receitaDelta >= 0 ? "text-financial-positive" : "text-warning-foreground",
      accentBorder: receitaDelta >= 0 ? "border-l-brand" : "border-l-warning",
    };
  }, [categoryStats.highestPositive, summary?.receitas?.delta_pct]);

  const heatmapGrid = useMemo(() => {
    const days = heatmap ?? [];
    if (days.length === 0) {
      return [] as Array<HeatmapDay | null>;
    }

    const firstWeekday = new Date(`${days[0].date}T00:00:00`).getDay();
    return [...Array(firstWeekday).fill(null), ...days];
  }, [heatmap]);

  const heatmapTotals = useMemo(() => {
    const days = heatmap ?? [];
    const total = days.reduce((acc, day) => acc + toNumber(day.amount), 0);
    const average = days.length > 0 ? total / days.length : 0;
    return { total, average };
  }, [heatmap]);

  if (authorizationError) {
    const isBlocked = authorizationError === LEDGER_AUTHORIZATION_PENDING;
    return (
      <PageLayout title="Visão Geral" subtitle={`Competência: ${monthLabel}`} hideTitle={true}>
        <div className="space-y-4">
          <header className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-xl font-semibold tracking-tight text-foreground sm:text-2xl">
                Controle Financeiro
              </h1>
              <p className="mt-0.5 text-xs text-muted-foreground">{monthLabel}</p>
            </div>
          </header>

          <StatePanel
            kind={isBlocked ? "blocked" : "error"}
            title={isBlocked ? "Autorização financeira pendente" : "Leitura financeira indisponível"}
            description={authorizationError}
            action={
              <Button
                type="button"
                variant="outline"
                size="default"
                onClick={handleImportPierre}
                disabled={importStatus === "loading"}
              >
                {importStatus === "loading" ? (
                  <>
                    <RefreshCw aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
                    Importando…
                  </>
                ) : (
                  <>
                    <Download aria-hidden="true" className="h-3.5 w-3.5" />
                    Importar Dados
                  </>
                )}
              </Button>
            }
            footer={
              importStatus === "error" && importResult
                ? (importResult.error_message ?? "Importação não concluída")
                : undefined
            }
          />
        </div>
      </PageLayout>
    );
  }

  const hasProvisional =
    summary?.receitas.provisional ||
    summary?.despesas.provisional ||
    pacing?.provisional ||
    heatmap?.some((day) => day.provisional) ||
    catsCurrent?.some((item) => item.provisional) ||
    catsPrev?.some((item) => item.provisional);

  const currentCoverage = summary?.coverage?.current;
  const coverageDisplay = getCoverageDisplay(currentCoverage, summary?.currency_status);
  const noCurrentCashflow = isNoCashflowState(currentCoverage?.state);

  const hasPacingIncompatibleCurrency = Boolean(
    pacing &&
      pacing.currency_status === "INCOMPATIBLE_CURRENCY" &&
      (pacing.current_expenses === null || pacing.previous_expenses === null),
  );

  const hasIncompatibleCurrency =
    summary?.currency_status === "INCOMPATIBLE_CURRENCY" ||
    hasPacingIncompatibleCurrency ||
    (!loading.heatmap && heatmap === null) ||
    (!loading.categories && (catsCurrent === null || catsPrev === null));

  return (
    <PageLayout title="Visão Geral" subtitle={`Competência: ${monthLabel}`} hideTitle={true}>
      <div className="min-w-0 space-y-5 text-foreground">
        {/* Slim Command Bar: Month Stepper + Pierre Sync */}
        <header className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="sr-only">Visão Geral</h1>
            <MonthStepper month={currentMonth} onChange={handleMonthChange} />
            {lastSyncAt && (
              <span className="text-xs text-muted-foreground">Última sync: {lastSyncAt}</span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {importStatus === "success" && importResult && (
              <StatusBadge tone="positive">
                <CheckCircle2 aria-hidden="true" className="h-3 w-3" />
                {importResult.imported} importadas, {importResult.skipped} ignoradas
              </StatusBadge>
            )}
            {importStatus === "error" && importResult && (
              <StatusBadge tone="negative">
                <XCircle aria-hidden="true" className="h-3 w-3" />
                {importResult.error_message ?? "Erro na importação"}
              </StatusBadge>
            )}
            <Button
              type="button"
              variant="outline"
              size="default"
              onClick={handleImportPierre}
              disabled={importStatus === "loading"}
              className="border-brand/30 bg-brand-subtle text-brand-subtle-foreground hover:bg-brand-subtle/80"
            >
              {importStatus === "loading" ? (
                <>
                  <RefreshCw aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
                  Importando…
                </>
              ) : (
                <>
                  <Download aria-hidden="true" className="h-3.5 w-3.5" />
                  Importar Dados
                </>
              )}
            </Button>
          </div>
        </header>

        {/* Governance & currency status notices */}
        {(hasProvisional ||
          hasIncompatibleCurrency ||
          (currentCoverage && currentCoverage.pending_count > 0)) && (
          <div className="space-y-2">
            {currentCoverage && currentCoverage.pending_count > 0 && (
              <div
                role="status"
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-warning/30 bg-warning/[0.08] px-3.5 py-2 text-xs text-warning-foreground"
              >
                <span>
                  <strong className="financial-figure">{currentCoverage.pending_count}</strong>{" "}
                  {currentCoverage.pending_count === 1
                    ? "transação aguarda classificação nesta competência"
                    : "transações aguardam classificação nesta competência"}
                  {currentCoverage.state === "CLASSIFICATION_PENDING"
                    ? " — os totais ficam indisponíveis até a classificação."
                    : " — os totais refletem apenas as transações já classificadas."}
                </span>
                <Link
                  href="/governance/classify"
                  className="font-semibold underline underline-offset-2 hover:opacity-80"
                >
                  Classificar agora
                </Link>
              </div>
            )}
            {hasProvisional && (
              <p
                role="status"
                className="rounded-lg border border-warning/30 bg-warning/[0.08] px-3.5 py-2 text-xs font-medium text-warning-foreground"
              >
                {PROVISIONAL_MONEY_NOTICE}
              </p>
            )}
            {hasIncompatibleCurrency && (
              <p
                role="status"
                className="rounded-lg border border-border bg-surface px-3.5 py-2 text-xs text-muted-foreground"
              >
                {INCOMPATIBLE_MONEY_NOTICE}
              </p>
            )}
          </div>
        )}

        {/* Row 1 — Monthly Cashflow KPIs */}
        <section aria-label="Indicadores do mês" className="grid gap-4 md:grid-cols-3">
          {loading.summary || !summary ? (
            Array.from({ length: 3 }).map((_, index) => (
              <FinancialKpiCard key={`kpi-loading-${index}`} label="" value="" loading />
            ))
          ) : (
            <>
              <FinancialKpiCard
                label="Receitas"
                value={
                  summary.receitas.current !== null
                    ? formatBrlTotal(summary.receitas.current)
                    : coverageDisplay.emptyLabel
                }
                unavailable={summary.receitas.current === null}
                valueClassName={
                  summary.receitas.current === null ? undefined : "text-financial-positive"
                }
                icon={TrendingUp}
                iconClassName="border-financial-positive/20 bg-financial-positive/10 text-financial-positive"
                badge={
                  summary.receitas.delta_pct !== null ? (
                    <DeltaBadge value={summary.receitas.delta_pct} invertido={false} />
                  ) : undefined
                }
                note={
                  summary.receitas.current === null
                    ? coverageDisplay.note
                    : summary.receitas.delta_pct === null
                      ? "Variação indisponível sem base anterior"
                      : "vs. mês anterior"
                }
              />

              <FinancialKpiCard
                label="Despesas"
                value={
                  summary.despesas.current !== null
                    ? formatBrlTotal(summary.despesas.current)
                    : coverageDisplay.emptyLabel
                }
                unavailable={summary.despesas.current === null}
                valueClassName={
                  summary.despesas.current === null ? undefined : "text-financial-negative"
                }
                icon={TrendingDown}
                iconClassName="border-financial-negative/20 bg-financial-negative/10 text-financial-negative"
                badge={
                  summary.despesas.delta_pct !== null ? (
                    <DeltaBadge value={summary.despesas.delta_pct} invertido={true} />
                  ) : undefined
                }
                note={
                  summary.despesas.current === null
                    ? coverageDisplay.note
                    : summary.despesas.delta_pct === null
                      ? "Variação indisponível sem base anterior"
                      : "vs. mês anterior"
                }
              />

              <FinancialKpiCard
                label="Resultado do Período"
                value={
                  summary.saldo_liquido.current !== null
                    ? formatBrlTotal(summary.saldo_liquido.current)
                    : coverageDisplay.emptyLabel
                }
                unavailable={summary.saldo_liquido.current === null}
                valueClassName={
                  summary.saldo_liquido.current === null
                    ? undefined
                    : colorForValue(summary.saldo_liquido.current)
                }
                icon={Wallet}
                badge={
                  summary.saldo_liquido.delta_pct !== null ? (
                    <DeltaBadge value={summary.saldo_liquido.delta_pct} invertido={false} />
                  ) : undefined
                }
                note={
                  summary.saldo_liquido.current === null
                    ? coverageDisplay.note
                    : summary.saldo_liquido.delta_pct === null
                      ? "Receitas menos despesas · variação indisponível"
                      : "Receitas menos despesas."
                }
              />
            </>
          )}
        </section>

        {/* Row 2 — Compact Patrimonial Summary with Progressive Disclosure */}
        <PatrimonialComposition data={wealth} variant="compact" />

        {/* Row 3 — Monthly Insight + Lazy-Loaded Expense Pacing Chart */}
        <section className="grid min-w-0 gap-4 xl:grid-cols-12">
          <SurfaceCard
            as="article"
            interactive
            className={cn("border-l-2 xl:col-span-5", accentBorder)}
          >
            <SurfaceCardHeader>
              <SurfaceCardEyebrow>Leitura do mês</SurfaceCardEyebrow>
              <button
                type="button"
                onClick={() => pushTransactionsRange(monthBounds.startDate, monthBounds.endDate)}
                className="inline-flex cursor-pointer items-center gap-1 rounded-md text-xs font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                ver transações
                <ArrowUpRight aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
            </SurfaceCardHeader>

            <SurfaceCardContent>
              {loading.summary || !summary ? (
                <div className="space-y-3">
                  <LoadingBar width="w-60" height="h-7" />
                  <LoadingBar width="w-40" height="h-4" />
                  <div className="grid gap-2.5 pt-2 sm:grid-cols-3">
                    <LoadingBar width="w-full" height="h-14" />
                    <LoadingBar width="w-full" height="h-14" />
                    <LoadingBar width="w-full" height="h-14" />
                  </div>
                </div>
              ) : (
                <>
                  <h3 className={cn("text-xl font-semibold leading-snug tracking-tight sm:text-2xl", titleColor)}>
                    {insightsTitle}
                  </h3>
                  <p className="mt-1.5 text-xs text-muted-foreground">
                    Despesas classificadas da competência {monthLabel}.
                  </p>

                  <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                    <div className="min-w-0 rounded-lg border border-border-subtle bg-surface/80 p-3">
                      <p className="text-[11px] font-medium text-muted-foreground">Média diária</p>
                      <p className="financial-figure mt-1 truncate text-sm font-semibold text-foreground">
                        {!heatmap || noCurrentCashflow
                          ? coverageDisplay.emptyLabel
                          : formatCurrency(heatmapTotals.average)}
                      </p>
                    </div>
                    <div className="min-w-0 rounded-lg border border-border-subtle bg-surface/80 p-3">
                      <p className="text-[11px] font-medium text-muted-foreground">Variação %</p>
                      <p className="financial-figure mt-1 truncate text-sm font-semibold text-foreground">
                        {formatDelta(summary.despesas.delta_pct)}
                      </p>
                    </div>
                    <div className="min-w-0 rounded-lg border border-border-subtle bg-surface/80 p-3">
                      <p className="text-[11px] font-medium text-muted-foreground">Maior categoria</p>
                      <p className="mt-1 truncate text-sm font-semibold capitalize text-foreground">
                        {categoryStats.top5[0]
                          ? categoryLabel(categoryStats.top5[0].category)
                          : "Indisponível"}
                      </p>
                    </div>
                  </div>
                </>
              )}
            </SurfaceCardContent>
          </SurfaceCard>

          <SurfaceCard as="article" className="xl:col-span-7">
            <SurfaceCardHeader>
              <SurfaceCardEyebrow>Ritmo de gastos</SurfaceCardEyebrow>
              <button
                type="button"
                onClick={() => pushTransactionsRange(monthBounds.startDate, monthBounds.endDate)}
                className="inline-flex cursor-pointer items-center gap-1 rounded-md text-xs font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                ver todas
                <ArrowUpRight aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
            </SurfaceCardHeader>

            <SurfaceCardContent>
              {loading.pacing || !pacing ? (
                <div className="space-y-3">
                  <LoadingBar width="w-36" height="h-7" />
                  <LoadingBar width="w-full" height="h-28" />
                </div>
              ) : (
                <>
                  <div className="flex flex-wrap items-baseline justify-between gap-3">
                    <p
                      className={cn(
                        "financial-figure text-2xl font-semibold tracking-tight",
                        pacing.current_expenses === null || noCurrentCashflow
                          ? "text-lg font-medium text-unavailable-foreground"
                          : "text-foreground",
                      )}
                    >
                      {noCurrentCashflow
                        ? coverageDisplay.emptyLabel
                        : formatBrlTotal(pacing.current_expenses)}
                    </p>
                    {pacing.delta_percentage !== null && !noCurrentCashflow ? (
                      <DeltaBadge value={pacing.delta_percentage} invertido={true} />
                    ) : (
                      !noCurrentCashflow &&
                      pacing.current_expenses !== null && (
                        <span className="text-xs text-muted-foreground">
                          Variação indisponível
                        </span>
                      )
                    )}
                  </div>

                  {(pacing.current_expenses !== null || pacing.previous_expenses !== null) && (
                    <DashboardPacingChart
                      data={pacing.daily_data}
                      showCurrent={pacing.current_expenses !== null}
                      showPrevious={pacing.previous_expenses !== null}
                    />
                  )}

                  <div className="mt-3 flex flex-wrap items-center gap-4 border-t border-border-subtle pt-2.5 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1.5">
                      <span className="h-[2px] w-4 rounded-full bg-financial-positive" />
                      Este mês{pacing.current_expenses === null && " · Indisponível"}
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="h-0 w-4 border-t border-dashed border-muted-foreground" />
                      Mês passado{pacing.previous_expenses === null && " · Indisponível"}
                    </span>
                  </div>
                </>
              )}
            </SurfaceCardContent>
          </SurfaceCard>
        </section>

        {/* Row 4 — Daily Heatmap + Top Categories */}
        <section className="grid min-w-0 gap-4 xl:grid-cols-12">
          <SurfaceCard as="article" className="xl:col-span-5">
            <SurfaceCardHeader>
              <div>
                <SurfaceCardEyebrow>Mapa de calor diário</SurfaceCardEyebrow>
                {loading.heatmap ? (
                  <div className="mt-2 space-y-1.5">
                    <LoadingBar width="w-32" height="h-6" />
                    <LoadingBar width="w-24" height="h-4" />
                  </div>
                ) : !heatmap || noCurrentCashflow ? (
                  <p className="mt-2 text-sm font-medium text-unavailable-foreground">
                    {!heatmap ? "Moeda indisponível" : coverageDisplay.emptyLabel}
                  </p>
                ) : (
                  <div className="mt-1.5 flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                    <p className="financial-figure text-2xl font-semibold tracking-tight text-foreground">
                      {formatCurrency(heatmapTotals.total)}
                    </p>
                    <p className="financial-figure text-xs text-muted-foreground">
                      Média diária: {formatCurrency(heatmapTotals.average)}
                    </p>
                  </div>
                )}
              </div>
              <button
                type="button"
                onClick={() => pushTransactionsRange(monthBounds.startDate, monthBounds.endDate)}
                className="inline-flex shrink-0 cursor-pointer items-center gap-1 rounded-md text-xs font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                ver mais
                <ArrowUpRight aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
            </SurfaceCardHeader>

            <SurfaceCardContent>
              {loading.heatmap ? (
                <div className="grid grid-cols-7 gap-1.5">
                  {Array.from({ length: 35 }).map((_, index) => (
                    <div
                      key={`heat-loading-${index}`}
                      className="h-7 animate-pulse rounded-md bg-muted motion-reduce:animate-none"
                    />
                  ))}
                </div>
              ) : (
                heatmap && (
                  <>
                    <div className="grid grid-cols-7 gap-1.5 text-center text-[11px] font-semibold text-muted-foreground">
                      {"DSTQQSS".split("").map((day, index) => (
                        <span key={`${day}-${index}`}>{day}</span>
                      ))}
                    </div>

                    <div className="mt-1.5 grid grid-cols-7 gap-1.5">
                      {heatmapGrid.map((day, index) => {
                        if (!day) {
                          return <div key={`empty-${index}`} className="h-7 rounded-md bg-transparent" />;
                        }

                        const dayNumber = new Date(`${day.date}T00:00:00`).getDate();

                        if (day.intensity <= 0) {
                          return (
                            <div
                              key={day.date}
                              className="financial-figure flex h-7 cursor-default items-center justify-center rounded-md bg-[var(--heatmap-empty)] text-[11px] font-medium text-[var(--heatmap-empty-foreground)]"
                            >
                              {dayNumber}
                            </div>
                          );
                        }

                        const cell = getHeatmapCellStyle(day.intensity);
                        return (
                          <button
                            type="button"
                            key={day.date}
                            title={`${day.date} · ${formatCurrency(toNumber(day.amount))}`}
                            className={cn(
                              "financial-figure flex h-7 cursor-pointer items-center justify-center rounded-md text-[11px] transition-all hover:ring-2 hover:ring-ring focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                              cell.textClass,
                            )}
                            style={{ backgroundColor: cell.bg }}
                            onClick={() => pushTransactionsRange(day.date, day.date)}
                            aria-label={`Abrir transações do dia ${day.date}`}
                          >
                            {dayNumber}
                          </button>
                        );
                      })}
                    </div>

                    <div className="mt-3 flex items-center justify-end gap-1.5 text-[11px] text-muted-foreground">
                      <span>Menos</span>
                      {[0.22, 0.45, 0.74, 0.92].map((alpha, index) => (
                        <span
                          key={`legend-${index}`}
                          className="h-3 w-3 rounded-[3px]"
                          style={{ backgroundColor: `rgba(210, 82, 46, ${alpha})` }}
                        />
                      ))}
                      <span>Mais</span>
                    </div>
                  </>
                )
              )}
            </SurfaceCardContent>
          </SurfaceCard>

          <SurfaceCard as="article" className="xl:col-span-7">
            <SurfaceCardHeader>
              <SurfaceCardEyebrow>Principais categorias</SurfaceCardEyebrow>
              <button
                type="button"
                onClick={() => router.push(`/categories?month=${encodeURIComponent(currentMonth)}`)}
                className="inline-flex shrink-0 cursor-pointer items-center gap-1 rounded-md text-xs font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                ver mais
                <ArrowUpRight aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
            </SurfaceCardHeader>

            <SurfaceCardContent>
              {loading.categories ? (
                <div className="space-y-2.5">
                  {Array.from({ length: 5 }).map((_, index) => (
                    <LoadingBar key={`cat-loading-${index}`} width="w-full" height="h-9" />
                  ))}
                </div>
              ) : !catsCurrent ? (
                <p className="text-sm font-medium text-unavailable-foreground">Indisponível</p>
              ) : categoryStats.top5.length === 0 ? (
                <p className="text-sm text-muted-foreground">Nenhuma despesa categorizada no período.</p>
              ) : (
                <div className="w-full overflow-x-auto">
                  <table className="w-full border-collapse text-left">
                    <thead>
                      <tr className="border-b border-border-subtle text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                        <th className="pb-2 pr-2 font-semibold">Categoria</th>
                        <th className="pb-2 px-2 text-right font-semibold">Atual</th>
                        <th className="pb-2 px-2 text-right font-semibold">Variação</th>
                        <th className="hidden pb-2 pl-2 text-right font-semibold sm:table-cell">
                          Anterior
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {categoryStats.top5.map((item, index) => {
                        const tone =
                          item.delta === null
                            ? "neutral"
                            : item.delta < 0
                              ? "positive"
                              : item.delta > 0
                                ? "negative"
                                : "neutral";
                        const color = getCategoryColor(item.category, index);

                        return (
                          <tr
                            key={item.key}
                            onClick={() =>
                              pushTransactionsRange(
                                monthBounds.startDate,
                                monthBounds.endDate,
                                item.category_name ?? item.category,
                              )
                            }
                            onKeyDown={(event) => {
                              if (event.key === "Enter" || event.key === " ") {
                                event.preventDefault();
                                pushTransactionsRange(
                                  monthBounds.startDate,
                                  monthBounds.endDate,
                                  item.category_name ?? item.category,
                                );
                              }
                            }}
                            tabIndex={0}
                            role="button"
                            className="group cursor-pointer transition-colors hover:bg-surface/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                          >
                            <td className="py-2.5 pr-2">
                              <div className="flex items-center gap-2">
                                <span
                                  aria-hidden="true"
                                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                                  style={{ backgroundColor: color }}
                                />
                                <span className="truncate text-sm font-medium capitalize text-foreground">
                                  {categoryLabel(item.category)}
                                </span>
                                {item.category_provider === "finanalytics" && (
                                  <span className="shrink-0 rounded bg-brand-subtle px-1 py-0.5 text-[10px] font-medium text-brand-subtle-foreground">
                                    Própria
                                  </span>
                                )}
                              </div>
                              <div className="mt-1.5 h-1 w-full max-w-[140px] overflow-hidden rounded-full bg-muted">
                                <div
                                  className="h-full rounded-full"
                                  style={{
                                    width: `${item.sharePct}%`,
                                    backgroundColor: color,
                                  }}
                                />
                              </div>
                            </td>
                            <td className="financial-figure whitespace-nowrap px-2 py-2.5 text-right text-sm font-semibold text-foreground">
                              {formatCurrency(item.current)}
                            </td>
                            <td className="whitespace-nowrap px-2 py-2.5 text-right">
                              <StatusBadge tone={tone} className="financial-figure">
                                {item.isNew
                                  ? "novo"
                                  : item.previous === null || item.delta === null
                                    ? "Indisponível"
                                    : formatDelta(item.delta)}
                              </StatusBadge>
                            </td>
                            <td className="financial-figure hidden whitespace-nowrap py-2.5 pl-2 text-right text-sm text-muted-foreground sm:table-cell">
                              {item.isNew ? "Sem gasto" : formatBrlTotal(item.previous)}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </SurfaceCardContent>
          </SurfaceCard>
        </section>

        {/* Row 5 — Recent Transactions */}
        <SurfaceCard as="section" aria-label="Transações recentes">
          <SurfaceCardHeader>
            <SurfaceCardEyebrow>Transações recentes</SurfaceCardEyebrow>
            <button
              type="button"
              onClick={() => pushTransactionsRange(monthBounds.startDate, monthBounds.endDate)}
              className="inline-flex cursor-pointer items-center gap-1 rounded-md text-xs font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              ver todas
              <ArrowUpRight aria-hidden="true" className="h-3.5 w-3.5" />
            </button>
          </SurfaceCardHeader>

          <SurfaceCardContent>
            {loading.transactions || !recentTxs ? (
              <div className="space-y-2.5">
                {Array.from({ length: 5 }).map((_, index) => (
                  <LoadingBar key={`tx-loading-${index}`} width="w-full" height="h-10" />
                ))}
              </div>
            ) : recentTxs.length === 0 ? (
              <p className="py-4 text-sm text-muted-foreground">
                Nenhuma transação classificada encontrada recentemente.
              </p>
            ) : (
              <div className="divide-y divide-border-subtle">
                {recentTxs.slice(0, 5).map((tx) => {
                  const { Icon, box, value } = getTxVisual(tx);

                  return (
                    <article
                      key={tx.id}
                      className="flex items-center justify-between gap-3 py-3 first:pt-1 last:pb-1"
                    >
                      <div className="flex min-w-0 items-center gap-3">
                        <div
                          aria-hidden="true"
                          className={cn(
                            "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border",
                            box,
                          )}
                        >
                          <Icon className="h-3.5 w-3.5" />
                        </div>

                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-foreground">
                            {tx.description}
                          </p>
                          <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
                            {tx.categoryDisplayName && (
                              <span className="rounded border border-border-subtle bg-surface px-1.5 py-0.5 text-[11px] font-medium capitalize text-foreground/80">
                                {categoryLabel(tx.categoryDisplayName)}
                              </span>
                            )}
                            {tx.account && <span className="truncate">{tx.account}</span>}
                            <span className="financial-figure">{formatTxDate(tx.date)}</span>
                          </div>
                        </div>
                      </div>

                      <p
                        className={cn(
                          "financial-figure shrink-0 whitespace-nowrap text-sm font-semibold sm:text-[15px]",
                          value,
                        )}
                      >
                        {formatLedgerTransaction(tx.amount, tx.currency, tx.monetary)}
                      </p>
                    </article>
                  );
                })}
              </div>
            )}
          </SurfaceCardContent>
        </SurfaceCard>
      </div>
    </PageLayout>
  );
}
