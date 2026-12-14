"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Check, LayoutGrid, PiggyBank, TrendingUp, Wallet } from "lucide-react";

import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { DeltaBadge } from "@/components/ui/DeltaBadge";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  PatrimonialComposition,
  type PatrimonialCompositionData,
} from "@/components/wealth/PatrimonialComposition";
import { PatrimonialHistory } from "@/components/wealth/PatrimonialHistory";
import { GrowthComposedChart } from "@/components/wealth/charts/GrowthComposedChart";
import { WealthChartCard } from "@/components/wealth/ui/WealthChartCard";
import { WealthKpiCard } from "@/components/wealth/ui/WealthKpiCard";
import { WealthPeriodToggle } from "@/components/wealth/ui/WealthPeriodToggle";
import { WealthTable } from "@/components/wealth/ui/WealthTable";
import { useGrowthData } from "@/hooks/useGrowthData";
import {
  formatCurrencyAmount,
  useObservedComposition,
} from "@/hooks/useObservedComposition";
import { useOwnedAssets } from "@/hooks/useOwnedAssets";
import { usePortfolioReadiness } from "@/hooks/usePortfolioReadiness";
import { useWealthStore } from "@/hooks/useWealthStore";
import {
  formatBrDate,
  formatBrMonth,
  translateAssetClass,
  translateAvailability,
  translateReason,
} from "@/lib/formatters";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";
import { getCurrentMonth } from "@/lib/period";
import { formatCurrency } from "@/lib/utils";

const MONTH_NAMES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];

function displayObservedMoney(value: number | null) {
  return value === null ? "Indisponível" : formatCurrency(value);
}

export default function PatrimonioPage() {
  const { period, setPeriod } = useWealthStore();
  const { summary, history, milestones, nextTarget, isLoading: isGrowthLoading, isError } =
    useGrowthData(period);
  const { data: ownedAssets, isLoading: isOwnedLoading } = useOwnedAssets();
  const { data: readiness } = usePortfolioReadiness();
  const { data: composition } = useObservedComposition({ topN: 5 });
  const totalAssets = ownedAssets?.items.length ?? readiness?.positions?.snapshot_count ?? 0;
  const isAllocLoading = isOwnedLoading;
  const hasComposition =
    composition !== null &&
    (composition.state === "AVAILABLE" || composition.state === "PARTIAL") &&
    (composition.by_class?.length ?? 0) > 0;

  const [patrimonial, setPatrimonial] = useState<PatrimonialCompositionData | null | undefined>(
    undefined,
  );
  const currentMonth = useMemo(() => getCurrentMonth(), []);

  useEffect(() => {
    const controller = new AbortController();
    setPatrimonial(undefined);

    requestLedgerFromAPI<PatrimonialCompositionData>(
      `/dashboard/wealth?month=${encodeURIComponent(currentMonth)}`,
      { signal: controller.signal },
    )
      .then((payload) => {
        if (!controller.signal.aborted) setPatrimonial(payload);
      })
      .catch((caught: unknown) => {
        if (
          controller.signal.aborted ||
          (caught instanceof DOMException && caught.name === "AbortError")
        ) {
          return;
        }
        setPatrimonial(null);
      });

    return () => controller.abort();
  }, [currentMonth]);

  const isLoading = isGrowthLoading || isAllocLoading;
  const currentPat = summary?.patrimonio_atual_value ?? null;
  const growthAcc = summary?.rentabilidade_acumulada ?? null;
  const tableData = [...history].reverse();
  const latestMonth = history.at(-1);

  return (
    <div className="space-y-5">
      <h1 className="sr-only">Patrimônio</h1>

      {/* Compact Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted-foreground">
            Composição e evolução mensal observada
          </span>
          {readiness && !readiness.certified_composition_available && (
            <StatusBadge tone="warning">{translateAvailability(readiness.state)}</StatusBadge>
          )}
          <ContextualHelp
            variant="popover"
            icon="info"
            label="Sobre carteira observada e patrimônio consolidado"
            title="Carteira observada vs. patrimônio consolidado"
            technicalNote={readiness?.reasons.length ? readiness.reasons.join(" · ") : undefined}
          >
            <p>
              A evolução mensal e os marcos acompanham a carteira observada no MyProfit. A
              consolidação patrimonial (com disponibilidades bancárias e obrigações) aparece na
              composição e no histórico abaixo.
            </p>
            {readiness?.aggregate_observation && (
              <p>
                Competência agregada:{" "}
                <strong className="text-foreground">
                  {formatBrMonth(readiness.aggregate_observation.reference_month)}
                </strong>
                {readiness.positions?.declared_reference_date
                  ? ` · Data declarada das posições: ${formatBrDate(readiness.positions.declared_reference_date)}`
                  : ""}
                .
              </p>
            )}
            {readiness && readiness.reasons.length > 0 && (
              <ul className="list-disc space-y-1 pl-4">
                {readiness.reasons.slice(0, 4).map((reason) => (
                  <li key={reason}>{translateReason(reason)}</li>
                ))}
              </ul>
            )}
          </ContextualHelp>
        </div>

        <WealthPeriodToggle active={period} onChange={setPeriod} />
      </div>

      {/* Full Patrimonial Composition lives on the dedicated Patrimônio surface */}
      <PatrimonialComposition variant="full" data={patrimonial} />

      {/* Concise Observed Composition Summary Strip (explicitly separate from consolidated net worth) */}
      {hasComposition && composition && (
        <section
          aria-label="Resumo da distribuição informada pelo MyProfit"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-card px-4 py-3 text-xs"
        >
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-foreground">
              Distribuição informada pelo MyProfit:
            </span>
            <span className="financial-figure font-semibold text-foreground">
              {formatCurrencyAmount(composition.observed_subtotal, composition.currency)}
            </span>
            {composition.state === "PARTIAL" && (
              <StatusBadge tone="warning">Dados parciais</StatusBadge>
            )}
            <span className="text-muted-foreground">
              {(composition.by_class ?? [])
                .slice(0, 3)
                .map(
                  (c) =>
                    `${translateAssetClass(c.asset_class)} ${
                      c.share_percent !== null
                        ? `${Number(c.share_percent).toFixed(1).replace(".", ",")}%`
                        : "—"
                    }`,
                )
                .join(" · ")}
              {composition.reference_date ? ` · Ref. ${formatBrDate(composition.reference_date)}` : ""}
            </span>
          </div>
          <Link
            href="/wealth/allocation"
            className="font-medium text-brand hover:underline"
          >
            Ver composição detalhada →
          </Link>
        </section>
      )}

      {/* Monthly Portfolio Growth Series (collapsed cleanly when unavailable) */}
      {!isGrowthLoading && (isError || history.length === 0) ? (
        <StatePanel
          kind={isError ? "unavailable" : "empty"}
          compact
          title="Série mensal da carteira indisponível no período"
          description="Nenhuma competência mensal da carteira observada (MyProfit) foi encontrada para este recorte."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <WealthKpiCard
              title="Última competência"
              value={isGrowthLoading ? "…" : displayObservedMoney(currentPat)}
              icon={Wallet}
              iconBgColor="bg-financial-positive/10"
              iconColor="text-financial-positive"
              sub={
                summary?.reference_month
                  ? `Competência ${formatBrMonth(summary.reference_month)}`
                  : "Fonte MyProfit"
              }
              subType="text"
            />
            <WealthKpiCard
              title="Compras no último mês"
              value={isGrowthLoading ? "…" : displayObservedMoney(latestMonth?.compras_value ?? null)}
              icon={PiggyBank}
              iconBgColor="bg-info/12"
              iconColor="text-info-foreground"
              sub={
                latestMonth
                  ? `Vendas: ${displayObservedMoney(latestMonth.vendas_value)}`
                  : "Sem competência"
              }
              subType="text"
            />
            <WealthKpiCard
              title="Rentabilidade informada"
              value={
                isGrowthLoading ? (
                  "…"
                ) : growthAcc === null ? (
                  "Indisponível"
                ) : (
                  <DeltaBadge value={growthAcc} />
                )
              }
              icon={TrendingUp}
              iconBgColor="bg-accent"
              iconColor="text-foreground"
              sub="Acumulada na fonte"
              subType="text"
            />
            <WealthKpiCard
              title="Ativos observados"
              value={isLoading ? "…" : totalAssets > 0 ? String(totalAssets) : "Indisponível"}
              icon={LayoutGrid}
              iconBgColor="bg-warning/12"
              iconColor="text-warning-foreground"
              sub={
                <Link
                  href="/wealth/allocation"
                  className="font-medium text-brand transition-colors hover:underline"
                >
                  Abrir alocação →
                </Link>
              }
              subType="text"
            />
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <WealthChartCard
                title="Carteira observada e compras"
                isLoading={isGrowthLoading}
                isError={isError}
                className="h-[360px]"
              >
                <GrowthComposedChart data={history} />
              </WealthChartCard>
            </div>

            <WealthChartCard
              title="Marcos da carteira"
              isLoading={isLoading}
              isError={isError}
              flexMode
            >
              <div className="relative mt-2 flex flex-col gap-0 pl-3">
                <div className="absolute bottom-2 left-3 top-2 w-px bg-border" />

                {milestones.length === 0 ? (
                  <p className="py-4 pl-6 text-xs text-muted-foreground">
                    Nenhum marco atingido no período.
                  </p>
                ) : (
                  milestones.map((m, i) => {
                    const [y, mm] = m.date.split("-");
                    const monthIdx = Number.parseInt(mm, 10) - 1;
                    const dateStr = `${MONTH_NAMES[monthIdx] ?? mm}/${y}`;
                    return (
                      <div key={`${m.date}-${i}`} className="relative flex items-center gap-3 py-2.5 pl-6">
                        <div className="absolute left-[-11px] flex h-[22px] w-[22px] items-center justify-center rounded-full border border-brand/40 bg-brand/12">
                          <Check className="h-3 w-3 text-brand" strokeWidth={2.5} aria-hidden="true" />
                        </div>
                        <div>
                          <p className="text-sm font-medium text-foreground">{m.label}</p>
                          <p className="text-xs text-muted-foreground">{dateStr}</p>
                        </div>
                      </div>
                    );
                  })
                )}

                {currentPat !== null && currentPat > 0 && (
                  <div className="relative mt-2 flex items-center gap-3 py-2.5 pl-6">
                    <div className="absolute left-[-11px] h-[22px] w-[22px] rounded-full border border-dashed border-border bg-surface" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-brand">
                        Próximo marco: R$ {nextTarget >= 1000 ? `${nextTarget / 1000}k` : nextTarget}
                      </p>
                      <div className="mt-1.5 flex items-center gap-2.5">
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
                          <div
                            className="h-full rounded-full bg-brand/70 transition-all duration-300 motion-reduce:transition-none"
                            style={{ width: `${Math.min((currentPat / nextTarget) * 100, 100)}%` }}
                          />
                        </div>
                        <span className="financial-figure whitespace-nowrap text-xs font-medium text-brand">
                          {Math.min((currentPat / nextTarget) * 100, 100).toFixed(0)}%
                        </span>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </WealthChartCard>
          </div>

          <WealthChartCard
            title="Histórico mensal da carteira"
            isLoading={isLoading}
            isError={isError}
            tableMode
          >
            <WealthTable
              data={tableData}
              pageSize={12}
              emptyMessage="Sem competências observadas no período."
              columns={[
                {
                  header: "Competência",
                  cell: (item) => formatBrMonth(item.month),
                  className: "font-medium text-foreground",
                },
                {
                  header: "Carteira observada",
                  cell: (item) => displayObservedMoney(item.patrimonio_value),
                  align: "right",
                },
                {
                  header: "Compras",
                  cell: (item) => displayObservedMoney(item.compras_value),
                  align: "right",
                },
                {
                  header: "Vendas",
                  cell: (item) => displayObservedMoney(item.vendas_value),
                  align: "right",
                },
                {
                  header: "Proventos",
                  cell: (item) => displayObservedMoney(item.proventos_value),
                  align: "right",
                  className: "text-warning-foreground",
                },
                {
                  header: "Rentabilidade",
                  cell: (item) =>
                    item.rentabilidade_mensal_pct === null
                      ? "—"
                      : `${item.rentabilidade_mensal_pct.toFixed(2)}%`,
                  align: "right",
                },
              ]}
            />
          </WealthChartCard>
        </>
      )}

      {/* Consolidated Patrimonial Composition History */}
      <PatrimonialHistory period={period} />
    </div>
  );
}
