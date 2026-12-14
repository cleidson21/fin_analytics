"use client";

import { Suspense, type ChangeEvent, useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { RefreshCw } from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { Input } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { fetchFromAPI } from "@/lib/api";
import { INCOMPATIBLE_MONEY_NOTICE, PROVISIONAL_MONEY_NOTICE } from "@/lib/ledgerMoney";
import { getCurrentReferenceMonth, resolveReferenceMonth } from "@/lib/wealthHome";

import { CategoryExpenseSection } from "./components/CategoryExpenseSection";
import { CategoryTrendSection } from "./components/CategoryTrendSection";
import { HealthHistorySection } from "./components/HealthHistorySection";
import { HealthSummaryCards } from "./components/HealthSummaryCards";
import { SpendingAnomalySection } from "./components/SpendingAnomalySection";
import { SustainableCapacitySection } from "./components/SustainableCapacitySection";
import type {
  CashflowSummary,
  CategoryExpenseSummary,
  FinancialTrendResponse,
  HistoricalFinancialMetric,
  SpendingAnomalySummary,
} from "./types";

type HealthData = {
  cashflow: CashflowSummary;
  history: HistoricalFinancialMetric[];
  categories: CategoryExpenseSummary;
  anomalies: SpendingAnomalySummary;
  trends: FinancialTrendResponse;
};

const pendingHealthReads = new Map<string, Promise<HealthData>>();

export function loadFinancialHealth(referenceMonth: string): Promise<HealthData> {
  const pending = pendingHealthReads.get(referenceMonth);
  if (pending) return pending;

  const query = `?reference_month=${encodeURIComponent(referenceMonth)}`;
  const request = Promise.all([
    fetchFromAPI<CashflowSummary>(`/financial-health/cashflow${query}`),
    fetchFromAPI<HistoricalFinancialMetric[]>(`/financial-health/history${query}`),
    fetchFromAPI<CategoryExpenseSummary>(`/financial-health/categories${query}`),
    fetchFromAPI<SpendingAnomalySummary>(`/financial-health/anomalies${query}`),
    fetchFromAPI<FinancialTrendResponse>(`/financial-health/trends${query}`),
  ]).then(([cashflow, history, categories, anomalies, trends]) => {
    if (!cashflow || !history || !categories || !anomalies || !trends) {
      throw new Error("Financial Health response is incomplete");
    }
    return { cashflow, history, categories, anomalies, trends };
  });

  pendingHealthReads.set(referenceMonth, request);
  const clearPending = () => {
    if (pendingHealthReads.get(referenceMonth) === request) {
      pendingHealthReads.delete(referenceMonth);
    }
  };
  void request.then(clearPending, clearPending);
  return request;
}

function HealthLoadingState() {
  return (
    <div aria-label="Carregando Saúde Financeira" aria-live="polite" className="space-y-5">
      <span className="sr-only">Carregando dados de Saúde Financeira.</span>
      <div className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
        {[1, 2, 3, 4].map((item) => (
          <div
            key={item}
            className="h-[138px] animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none"
          />
        ))}
      </div>
      <div className="h-[360px] animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
      <div className="grid gap-5 xl:grid-cols-2">
        <div className="h-[320px] animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
        <div className="h-[320px] animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
      </div>
    </div>
  );
}

export function FinancialHealthExperience() {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const searchParamsString = searchParams.toString();
  const rawMonth = searchParams.get("month");
  const { month: referenceMonth } = resolveReferenceMonth(rawMonth);
  const currentMonth = getCurrentReferenceMonth();
  const [data, setData] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const requestSequence = useRef(0);

  useEffect(() => {
    if (rawMonth === referenceMonth) return;
    const normalized = new URLSearchParams(searchParamsString);
    normalized.set("month", referenceMonth);
    router.replace(`${pathname}?${normalized.toString()}`, { scroll: false });
  }, [pathname, rawMonth, referenceMonth, router, searchParamsString]);

  const changeReferenceMonth = useCallback(
    (event: ChangeEvent<HTMLInputElement>) => {
      const resolved = resolveReferenceMonth(event.currentTarget.value);
      if (resolved.issue !== null) return;
      const next = new URLSearchParams(searchParamsString);
      next.set("month", resolved.month);
      router.push(`${pathname}?${next.toString()}`, { scroll: false });
    },
    [pathname, router, searchParamsString],
  );

  const loadHealth = useCallback(async () => {
    const requestId = ++requestSequence.current;
    setLoading(true);
    setError(null);

    try {
      const nextData = await loadFinancialHealth(referenceMonth);

      if (requestId !== requestSequence.current) return;
      setData(nextData);
    } catch {
      if (requestId !== requestSequence.current) return;
      setData(null);
      setError("Não foi possível carregar os dados de Saúde Financeira.");
    } finally {
      if (requestId === requestSequence.current) {
        setLoading(false);
      }
    }
  }, [referenceMonth]);

  useEffect(() => {
    void loadHealth();
    return () => {
      requestSequence.current += 1;
    };
  }, [loadHealth]);

  const hasProvisional =
    data !== null &&
    Boolean(
      data.cashflow.provisional ||
        data.cashflow.baseline_provisional ||
        data.trends.provisional ||
        data.anomalies.provisional ||
        data.categories.provisional,
    );

  const hasIncompatibleMoney =
    data !== null &&
    Boolean(
      data.cashflow.net_cashflow === null ||
        data.cashflow.baseline_unavailable ||
        data.trends.unavailable_categories?.length ||
        data.anomalies.unavailable_categories?.length,
    );

  return (
    <PageLayout title="Saúde Financeira" hideTitle>
      <div className="space-y-5">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="sr-only">Saúde Financeira</h1>
            <span className="text-xs text-muted-foreground">
              Diagnóstico mensal de receitas, despesas, poupança e capacidade de aporte
            </span>
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre a leitura de Saúde Financeira"
              title="Base de cálculo da Saúde Financeira"
            >
              <p>
                Os indicadores consideram apenas lançamentos classificados na competência
                selecionada. Ausência de dados ou moeda indisponível nunca são convertidos em zero.
              </p>
            </ContextualHelp>
          </div>

          <label className="flex w-full items-center gap-2 text-xs font-medium text-muted-foreground sm:w-auto">
            <span className="whitespace-nowrap">Competência</span>
            <Input
              aria-label="Mês de referência"
              type="month"
              value={referenceMonth}
              max={currentMonth}
              onChange={changeReferenceMonth}
              className="h-9 w-full sm:w-44"
            />
          </label>
        </header>

        {error ? (
          <StatePanel
            kind="error"
            title="Dados indisponíveis"
            description={error}
            action={
              <Button type="button" variant="outline" size="sm" onClick={() => void loadHealth()}>
                <RefreshCw aria-hidden="true" className="h-3.5 w-3.5" />
                Tentar novamente
              </Button>
            }
          />
        ) : null}

        {loading ? <HealthLoadingState /> : null}

        {!loading && !error && data ? (
          <main className="space-y-5">
            {(hasProvisional || hasIncompatibleMoney || data.cashflow.has_contributions === false) && (
              <div className="flex flex-wrap items-center gap-2">
                {hasProvisional && (
                  <StatusBadge tone="info">
                    <span role="status">{PROVISIONAL_MONEY_NOTICE}</span>
                  </StatusBadge>
                )}
                {hasIncompatibleMoney && (
                  <StatusBadge tone="warning">
                    <span role="status">
                      {INCOMPATIBLE_MONEY_NOTICE} Indicadores dependentes estão indisponíveis.
                    </span>
                  </StatusBadge>
                )}
                {data.cashflow.has_contributions === false && (
                  <StatusBadge tone="neutral">
                    Sem lançamentos classificados nesta competência.
                  </StatusBadge>
                )}
              </div>
            )}

            <HealthSummaryCards cashflow={data.cashflow} trends={data.trends} />
            <HealthHistorySection key={data.cashflow.reference_month} history={data.history} />
            <SustainableCapacitySection />
            <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
              <CategoryExpenseSection summary={data.categories} />
              <SpendingAnomalySection summary={data.anomalies} />
            </div>
            <CategoryTrendSection trends={data.trends} />
          </main>
        ) : null}
      </div>
    </PageLayout>
  );
}

export default function FinancialHealthPage() {
  return (
    <Suspense fallback={<HealthLoadingState />}>
      <FinancialHealthExperience />
    </Suspense>
  );
}
