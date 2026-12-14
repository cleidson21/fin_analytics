"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Cell, Pie, PieChart, Tooltip } from "recharts";
import { ArrowUpRight, PieChart as PieChartIcon, Tag, Wallet } from "lucide-react";

import { OwnCategoriesManager } from "@/components/categories/OwnCategoriesManager";
import { PageLayout } from "@/components/layout/PageLayout";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { MonthStepper } from "@/components/ui/MonthStepper";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { getCategoryColor } from "@/lib/colors";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import {
  INCOMPATIBLE_MONEY_NOTICE,
  isIncompatibleCurrency,
  PROVISIONAL_MONEY_NOTICE,
} from "@/lib/ledgerMoney";
import { formatMonthLabel, getMonthBounds, resolveMonth } from "@/lib/period";
import { formatCurrency } from "@/lib/utils";

interface CategoryBreakdown {
  category: string;
  category_provider?: string;
  category_name?: string | null;
  total: number;
  provisional?: boolean;
}

type ViewTab = "spending" | "own";

function formatPct(value: number, total: number): string {
  if (total === 0) return "0%";
  return `${((value / total) * 100).toFixed(1)}%`;
}

function formatCategoryName(cat: CategoryBreakdown): string {
  return cat.category_provider === "finanalytics"
    ? cat.category
    : cat.category.toLowerCase().replace(/_/g, " ");
}

function CategoriesPageBody() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [viewTab, setViewTab] = useState<ViewTab>("spending");
  const [month, setMonthState] = useState<string>(() => resolveMonth(searchParams.get("month")));

  const setMonth = useCallback(
    (nextMonth: string) => {
      setMonthState(nextMonth);
      const next = new URLSearchParams(searchParams.toString());
      next.set("month", nextMonth);
      router.replace(`${pathname}?${next.toString()}`, { scroll: false });
    },
    [pathname, router, searchParams],
  );

  const budgetSubnav = useMemo(
    () => [
      { id: "limits", label: "Limites", href: `/budget?month=${encodeURIComponent(month)}`, icon: Wallet },
      { id: "categories", label: "Categorias", href: `/categories?month=${encodeURIComponent(month)}`, icon: Tag },
    ],
    [month],
  );
  const [data, setData] = useState<CategoryBreakdown[]>([]);
  const [loading, setLoading] = useState(true);
  const [currencyUnavailable, setCurrencyUnavailable] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (m: string, signal: AbortSignal) => {
    setLoading(true);
    setError(null);
    setCurrencyUnavailable(false);
    try {
      const result = await fetchFromAPI<CategoryBreakdown[]>(
        `/dashboard/categories?month=${m}`,
        { signal },
      );
      if (!signal.aborted) {
        setData((result ?? []).slice().sort((a, b) => b.total - a.total));
      }
    } catch (err) {
      if (signal.aborted) return;
      setData([]);
      if (isIncompatibleCurrency(err)) setCurrencyUnavailable(true);
      else setError(err instanceof Error ? err.message : "Não foi possível carregar categorias.");
    } finally {
      if (!signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const request = new AbortController();
    void loadData(month, request.signal);
    return () => request.abort();
  }, [month, loadData]);

  const totalGeral = useMemo(() => data.reduce((sum, c) => sum + c.total, 0), [data]);
  const maxValue = useMemo(
    () => (data.length > 0 ? Math.max(...data.map((c) => c.total)) : 1),
    [data],
  );

  const chartData = useMemo(
    () =>
      data.map((c, i) => ({
        key: `${c.category_provider ?? ""}:${c.category_name ?? c.category}`,
        name:
          c.category_provider === "finanalytics"
            ? `${formatCategoryName(c)} (Própria)`
            : formatCategoryName(c),
        value: c.total,
        color: getCategoryColor(c.category_name ?? c.category, i),
      })),
    [data],
  );

  const handleCategoryClick = (category: CategoryBreakdown) => {
    const { startDate, endDate } = getMonthBounds(month);
    router.push(
      `/transactions?startDate=${startDate}&endDate=${endDate}&category=${encodeURIComponent(
        category.category_name ?? category.category,
      )}`,
    );
  };

  return (
    <PageLayout title="Categorias" hideTitle>
      <div className="min-w-0 space-y-5">
        {/* Pillar Sub-navigation + Internal Mode Toggle + Month Stepper */}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-center gap-2">
            <h1 className="sr-only">Categorias</h1>
            <SegmentedTabs
              items={budgetSubnav}
              activeId="categories"
              ariaLabel="Subáreas de Orçamento"
            />
            <ContextualHelp
              variant="tooltip"
              label="Sobre categorias e análise mensal"
            >
              <p>
                Acompanhe o peso de cada categoria nas despesas do mês ou gerencie suas categorias
                próprias.
              </p>
            </ContextualHelp>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <SegmentedTabs
              activeId={viewTab}
              onChange={(id) => setViewTab(id as ViewTab)}
              ariaLabel="Visão de Categorias"
              items={[
                { id: "spending", label: "Análise mensal", icon: PieChartIcon },
                { id: "own", label: "Categorias próprias", icon: Tag },
              ]}
            />
            {viewTab === "spending" && <MonthStepper month={month} onChange={setMonth} />}
          </div>
        </div>

        {/* View 1 — Monthly Spending Distribution */}
        {viewTab === "spending" ? (
          <div className="space-y-4">
            {!loading && data.some((item) => item.provisional) && (
              <div role="status">
                <StatusBadge tone="warning" dot>
                  {PROVISIONAL_MONEY_NOTICE}
                </StatusBadge>
              </div>
            )}

            {error ? (
              <StatePanel kind="error" title="Categorias indisponíveis" description={error} />
            ) : currencyUnavailable && !loading ? (
              <StatePanel
                kind="unavailable"
                title="Moeda incompatível no período"
                description={`Indisponível. ${INCOMPATIBLE_MONEY_NOTICE}`}
              />
            ) : loading ? (
              <StatePanel kind="loading" description={`Carregando gastos de ${formatMonthLabel(month)}…`} />
            ) : data.length === 0 ? (
              <StatePanel
                kind="empty"
                title="Sem despesas categorizadas"
                description={`Não foram encontradas despesas classificadas em ${formatMonthLabel(month)}.`}
              />
            ) : (
              <div className="grid min-w-0 gap-5 lg:grid-cols-12">
                {/* Left summary + Donut */}
                <SurfaceCard as="article" className="lg:col-span-4">
                  <SurfaceCardHeader>
                    <SurfaceCardEyebrow>Total no mês</SurfaceCardEyebrow>
                    <StatusBadge tone="neutral">{data.length} categorias</StatusBadge>
                  </SurfaceCardHeader>
                  <SurfaceCardContent>
                    <p className="financial-figure text-2xl font-semibold tracking-tight text-foreground">
                      {formatCurrency(totalGeral)}
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Despesas em {formatMonthLabel(month)}
                    </p>

                    <div className="my-5 flex justify-center">
                      <PieChart width={180} height={180}>
                        <Pie
                          data={chartData}
                          cx="50%"
                          cy="50%"
                          innerRadius={56}
                          outerRadius={84}
                          paddingAngle={2}
                          dataKey="value"
                          startAngle={90}
                          endAngle={-270}
                          strokeWidth={0}
                          isAnimationActive={false}
                        >
                          {chartData.map((entry) => (
                            <Cell key={entry.key} fill={entry.color} />
                          ))}
                        </Pie>
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "var(--popover)",
                            borderColor: "var(--border)",
                            borderRadius: "0.625rem",
                            fontSize: "12px",
                            color: "var(--popover-foreground)",
                          }}
                          formatter={(value) => [
                            typeof value === "number" ? formatCurrency(value) : "Indisponível",
                            "Total",
                          ]}
                        />
                      </PieChart>
                    </div>

                    <div className="space-y-2 border-t border-border-subtle pt-3">
                      <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">
                        Top 3 do mês
                      </p>
                      {data.slice(0, 3).map((cat, idx) => (
                        <div
                          key={`${cat.category_provider}:${cat.category_name ?? cat.category}`}
                          className="flex items-center justify-between gap-2 text-xs"
                        >
                          <span className="flex min-w-0 items-center gap-2">
                            <span
                              aria-hidden="true"
                              className="h-2 w-2 shrink-0 rounded-full"
                              style={{ backgroundColor: getCategoryColor(cat.category, idx) }}
                            />
                            <span className="truncate capitalize text-foreground">
                              {formatCategoryName(cat)}
                            </span>
                            {cat.category_provider === "finanalytics" && (
                              <span className="shrink-0 rounded bg-brand-subtle px-1 py-0.5 text-[10px] font-medium text-brand-subtle-foreground">
                                Própria
                              </span>
                            )}
                          </span>
                          <span className="financial-figure shrink-0 font-semibold text-muted-foreground">
                            {formatPct(cat.total, totalGeral)}
                          </span>
                        </div>
                      ))}
                    </div>
                  </SurfaceCardContent>
                </SurfaceCard>

                {/* Right full ranked breakdown */}
                <SurfaceCard as="section" aria-label="Ranking por categoria" className="overflow-hidden lg:col-span-8">
                  <SurfaceCardHeader className="border-b border-border-subtle pb-3">
                    <SurfaceCardEyebrow>Detalhamento por categoria</SurfaceCardEyebrow>
                    <span className="text-xs text-muted-foreground">
                      Clique para abrir transações
                    </span>
                  </SurfaceCardHeader>
                  <div className="divide-y divide-border-subtle">
                    {data.map((cat, i) => {
                      const color = getCategoryColor(cat.category, i);
                      const barWidth = maxValue > 0 ? Math.round((cat.total / maxValue) * 100) : 0;
                      const pct = formatPct(cat.total, totalGeral);

                      return (
                        <button
                          type="button"
                          key={`${cat.category_provider}:${cat.category_name ?? cat.category}`}
                          onClick={() => handleCategoryClick(cat)}
                          className="group flex w-full cursor-pointer flex-col gap-2 px-4 py-3.5 text-left transition-colors hover:bg-surface/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring sm:px-5"
                        >
                          <div className="flex items-center justify-between gap-3">
                            <div className="flex min-w-0 items-center gap-2.5">
                              <span
                                aria-hidden="true"
                                className="h-2.5 w-2.5 shrink-0 rounded-full"
                                style={{ backgroundColor: color }}
                              />
                              <span className="truncate text-sm font-semibold capitalize text-foreground">
                                {formatCategoryName(cat)}
                              </span>
                              {cat.category_provider === "finanalytics" && (
                                <StatusBadge tone="brand">Própria</StatusBadge>
                              )}
                            </div>

                            <div className="flex shrink-0 items-center gap-3">
                              <span className="financial-figure text-sm font-semibold text-foreground">
                                {formatCurrency(cat.total)}
                              </span>
                              <span className="financial-figure min-w-[44px] text-right text-xs text-muted-foreground">
                                {pct}
                              </span>
                              <ArrowUpRight
                                aria-hidden="true"
                                className="h-3.5 w-3.5 text-muted-foreground opacity-60 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-100"
                              />
                            </div>
                          </div>

                          <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                            <div
                              className="h-full rounded-full transition-all duration-300 motion-reduce:transition-none"
                              style={{ width: `${barWidth}%`, backgroundColor: color }}
                            />
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </SurfaceCard>
              </div>
            )}
          </div>
        ) : (
          /* View 2 — Own Categories CRUD */
          <OwnCategoriesManager />
        )}
      </div>
    </PageLayout>
  );
}

export default function CategoriesPage() {
  return (
    <Suspense fallback={<div className="p-6 text-sm text-muted-foreground">Carregando categorias…</div>}>
      <CategoriesPageBody />
    </Suspense>
  );
}
