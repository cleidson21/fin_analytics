"use client";

import { useState } from "react";
import Link from "next/link";
import { Activity, ArrowUpRight, Coins, Target, TrendingUp } from "lucide-react";

import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { AdvancedAlphaChart } from "@/components/wealth/charts/AdvancedAlphaChart";
import { CashflowBarChart } from "@/components/wealth/charts/CashflowBarChart";
import { WealthChartCard } from "@/components/wealth/ui/WealthChartCard";
import { WealthKpiCard } from "@/components/wealth/ui/WealthKpiCard";
import { WealthPeriodToggle } from "@/components/wealth/ui/WealthPeriodToggle";
import { WealthTable } from "@/components/wealth/ui/WealthTable";
import { useAlphaData } from "@/hooks/useAlphaData";
import { useWealthStore } from "@/hooks/useWealthStore";
import { formatBrMonth } from "@/lib/formatters";
import { cn, colorForValue, formatCurrency } from "@/lib/utils";

export default function EvolutionPage() {
  const { period, setPeriod } = useWealthStore();
  const { history, rawHistory, summary, isLoading, isError } = useAlphaData(period);

  const [showCarteira, setShowCarteira] = useState(true);
  const [showIbov, setShowIbov] = useState(true);
  const [showCdi, setShowCdi] = useState(false);
  const [showIpca, setShowIpca] = useState(false);
  const [showIfix, setShowIfix] = useState(false);
  const [showSp500, setShowSp500] = useState(false);
  const [showIdiv, setShowIdiv] = useState(false);

  const alphaIbov = summary?.alpha_vs_ibov ?? null;
  const alphaCdi = summary?.alpha_vs_cdi ?? null;
  const rentabTotal = summary?.rentabilidade_acumulada ?? null;
  const proventosTotais = summary?.proventos_totais ?? null;

  const hasAnyKpi =
    alphaIbov !== null ||
    alphaCdi !== null ||
    rentabTotal !== null ||
    proventosTotais !== null;

  const displayPct = (value: number | null) =>
    value === null ? "Indisponível" : `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
  const tablePct = (value: number | null) => (value === null ? "—" : `${value.toFixed(2)}%`);

  const tableData = [...rawHistory].reverse();
  const hasReportedReturn = history.some((point) => point.rebased_cart != null);

  const seriesToggles = [
    {
      id: "carteira",
      label: "Carteira",
      visible: true,
      active: showCarteira,
      onToggle: () => setShowCarteira((v) => !v),
      activeClass: "border-brand/40 bg-brand/12 text-brand",
    },
    {
      id: "ibov",
      label: "IBOV",
      visible: history.some((p) => p.rebased_ibov != null),
      active: showIbov,
      onToggle: () => setShowIbov((v) => !v),
      activeClass: "border-info/40 bg-info/12 text-info-foreground",
    },
    {
      id: "cdi",
      label: "CDI",
      visible: history.some((p) => p.rebased_cdi != null),
      active: showCdi,
      onToggle: () => setShowCdi((v) => !v),
      activeClass: "border-border bg-accent text-foreground",
    },
    {
      id: "ipca",
      label: "IPCA",
      visible: history.some((p) => p.rebased_ipca != null),
      active: showIpca,
      onToggle: () => setShowIpca((v) => !v),
      activeClass: "border-warning/40 bg-warning/12 text-warning-foreground",
    },
    {
      id: "ifix",
      label: "IFIX",
      visible: history.some((p) => p.rebased_ifix != null),
      active: showIfix,
      onToggle: () => setShowIfix((v) => !v),
      activeClass: "border-border bg-accent text-foreground",
    },
    {
      id: "sp500",
      label: "S&P 500",
      visible: history.some((p) => p.rebased_sp500 != null),
      active: showSp500,
      onToggle: () => setShowSp500((v) => !v),
      activeClass: "border-financial-positive/40 bg-financial-positive/10 text-financial-positive",
    },
    {
      id: "idiv",
      label: "IDIV",
      visible: history.some((p) => p.rebased_idiv != null),
      active: showIdiv,
      onToggle: () => setShowIdiv((v) => !v),
      activeClass: "border-warning/40 bg-warning/12 text-warning-foreground",
    },
  ].filter((item) => item.visible);

  return (
    <div className="space-y-5">
      <h1 className="sr-only">Evolução</h1>

      {/* Compact Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <StatusBadge tone="neutral">Reportado pela fonte</StatusBadge>
          <ContextualHelp
            variant="popover"
            icon="info"
            label="Sobre a metodologia da evolução"
            title="Escopo metodológico da evolução"
          >
            <p>
              As curvas e percentuais refletem os dados reportados pelo MyProfit. Lacunas entre
              competências são preservadas sem interpolação e zeros correspondem apenas a valores
              comprovados.
            </p>
            <p>
              Esta tela não certifica TWR, MWR ou CAGR.{" "}
              <Link
                href="/wealth/performance"
                className="inline-flex items-center gap-0.5 font-medium text-brand hover:underline"
              >
                Status de certificação
                <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
              </Link>
            </p>
          </ContextualHelp>
        </div>

        <WealthPeriodToggle active={period} onChange={setPeriod} />
      </div>

      {/* Prioritize available facts instead of 4 empty cards */}
      {!isLoading && !hasAnyKpi ? (
        <StatePanel
          kind="unavailable"
          compact
          title="Sem indicadores comparáveis no período"
          description="Nenhum percentual acumulado ou diferença frente a IBOV/CDI foi reportado pela fonte MyProfit para este recorte."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <WealthKpiCard
            title="Diferença vs IBOV"
            value={
              <span
                className={
                  alphaIbov === null ? "text-unavailable-foreground" : colorForValue(alphaIbov)
                }
              >
                {isLoading ? "…" : displayPct(alphaIbov)}
              </span>
            }
            icon={Activity}
            iconBgColor={
              alphaIbov !== null && alphaIbov < 0
                ? "bg-financial-negative/10"
                : "bg-financial-positive/10"
            }
            iconColor={
              alphaIbov !== null && alphaIbov < 0
                ? "text-financial-negative"
                : "text-financial-positive"
            }
            sub={
              isLoading ? (
                ""
              ) : (
                <span className="text-info-foreground">
                  IBOV: {tablePct(summary?.ibov_acumulado_pct ?? null)}
                </span>
              )
            }
            subType="text"
          />

          <WealthKpiCard
            title="Diferença vs CDI"
            value={
              <span
                className={
                  alphaCdi === null ? "text-unavailable-foreground" : colorForValue(alphaCdi)
                }
              >
                {isLoading ? "…" : displayPct(alphaCdi)}
              </span>
            }
            icon={Target}
            iconBgColor={
              alphaCdi !== null && alphaCdi < 0
                ? "bg-financial-negative/10"
                : "bg-financial-positive/10"
            }
            iconColor={
              alphaCdi !== null && alphaCdi < 0
                ? "text-financial-negative"
                : "text-financial-positive"
            }
            sub={
              isLoading ? (
                ""
              ) : (
                <span className="text-muted-foreground">
                  CDI: {tablePct(summary?.cdi_acumulado_pct ?? null)}
                </span>
              )
            }
            subType="text"
          />

          <WealthKpiCard
            title="Rentabilidade informada"
            value={
              <span
                className={
                  rentabTotal === null ? "text-unavailable-foreground" : colorForValue(rentabTotal)
                }
              >
                {isLoading ? "…" : displayPct(rentabTotal)}
              </span>
            }
            icon={TrendingUp}
            iconBgColor="bg-accent"
            iconColor="text-foreground"
            sub="Acumulada na fonte"
            subType="text"
          />

          <WealthKpiCard
            title="Proventos no período"
            value={
              <span
                className={
                  proventosTotais === null ? "text-unavailable-foreground" : "text-info-foreground"
                }
              >
                {isLoading
                  ? "…"
                  : proventosTotais === null
                    ? "Indisponível"
                    : formatCurrency(proventosTotais)}
              </span>
            }
            icon={Coins}
            iconBgColor="bg-info/12"
            iconColor="text-info-foreground"
            sub="MyProfit · reportado"
            subType="text"
          />
        </div>
      )}

      {/* Comparative Line Chart + Cashflow + Matrix (collapse cleanly when unavailable) */}
      {!isLoading && (isError || (!hasReportedReturn && rawHistory.length === 0)) ? null : (
        <>
          <WealthChartCard
            title="Percentuais acumulados reportados"
            isLoading={isLoading}
            isError={isError}
            className="h-[400px]"
            action={
              hasReportedReturn ? (
                <div className="flex flex-wrap items-center gap-1.5 text-xs">
                  {seriesToggles.map((toggle) => (
                    <button
                      key={toggle.id}
                      type="button"
                      aria-pressed={toggle.active}
                      onClick={toggle.onToggle}
                      className={cn(
                        "rounded-full border px-2.5 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                        toggle.active
                          ? toggle.activeClass
                          : "border-border bg-transparent text-muted-foreground hover:bg-muted hover:text-foreground",
                      )}
                    >
                      {toggle.label}
                    </button>
                  ))}
                </div>
              ) : undefined
            }
          >
            {hasReportedReturn ? (
              <AdvancedAlphaChart
                data={history}
                showCarteira={showCarteira}
                showIbov={showIbov}
                showCdi={showCdi}
                showIpca={showIpca}
                showIfix={showIfix}
                showSp500={showSp500}
                showIdiv={showIdiv}
              />
            ) : (
              <div className="flex h-full items-center justify-center">
                <p className="text-sm text-muted-foreground">
                  Sem percentuais comparáveis reportados neste período.
                </p>
              </div>
            )}
          </WealthChartCard>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <WealthChartCard
              title="Fluxo de caixa de investimentos"
              isLoading={isLoading}
              isError={isError}
              className="h-[340px]"
            >
              {rawHistory.length > 0 ? (
                <CashflowBarChart data={rawHistory} />
              ) : (
                <div className="flex h-full items-center justify-center">
                  <p className="text-sm text-muted-foreground">
                    Sem movimentações registradas no período.
                  </p>
                </div>
              )}
            </WealthChartCard>

            <WealthChartCard
              title="Matriz analítica mensal"
              isLoading={isLoading}
              isError={isError}
              tableMode
            >
              <WealthTable
                data={tableData}
                pageSize={12}
                emptyMessage="Sem competências reportadas no período."
                rowClassName={(_, index) => (index === 0 ? "bg-surface/60" : "")}
                columns={[
                  {
                    header: "Competência",
                    cell: (item) => formatBrMonth(item.month),
                    className: "font-medium text-foreground",
                  },
                  {
                    header: "Cart (Mês)",
                    cell: (item) =>
                      item.rentabilidade_mensal_pct === null
                        ? "—"
                        : `${item.rentabilidade_mensal_pct.toFixed(2)}%`,
                    align: "right",
                    headerClassName: "text-brand",
                    className: (item) =>
                      item.rentabilidade_mensal_pct === null || item.rentabilidade_mensal_pct === 0
                        ? "text-muted-foreground"
                        : `${colorForValue(item.rentabilidade_mensal_pct)} font-medium`,
                  },
                  {
                    header: "Cart (Acum)",
                    cell: (item) => tablePct(item.rentabilidade_acumulada_pct),
                    align: "right",
                    headerClassName: "text-brand",
                    className: (item) =>
                      item.rentabilidade_acumulada_pct == null ||
                      item.rentabilidade_acumulada_pct === 0
                        ? "text-muted-foreground"
                        : `${colorForValue(item.rentabilidade_acumulada_pct)} font-medium`,
                  },
                  {
                    header: "IBOV (Mês)",
                    cell: (item) => tablePct(item.ibov_mensal_pct),
                    align: "right",
                    headerClassName: "text-info-foreground",
                    className: (item) =>
                      item.ibov_mensal_pct == null || item.ibov_mensal_pct === 0
                        ? "text-muted-foreground"
                        : colorForValue(item.ibov_mensal_pct),
                  },
                  {
                    header: "IBOV (Acum)",
                    cell: (item) => tablePct(item.ibov_acumulado_pct),
                    align: "right",
                    headerClassName: "text-info-foreground",
                    className: (item) =>
                      item.ibov_acumulado_pct == null || item.ibov_acumulado_pct === 0
                        ? "text-muted-foreground"
                        : colorForValue(item.ibov_acumulado_pct),
                  },
                  {
                    header: "CDI (Mês)",
                    cell: (item) => tablePct(item.cdi_mensal_pct),
                    align: "right",
                    className: (item) =>
                      item.cdi_mensal_pct == null || item.cdi_mensal_pct === 0
                        ? "text-muted-foreground"
                        : colorForValue(item.cdi_mensal_pct),
                  },
                  {
                    header: "CDI (Acum)",
                    cell: (item) => tablePct(item.cdi_acumulado_pct),
                    align: "right",
                    className: (item) =>
                      item.cdi_acumulado_pct == null || item.cdi_acumulado_pct === 0
                        ? "text-muted-foreground"
                        : colorForValue(item.cdi_acumulado_pct),
                  },
                ]}
              />
            </WealthChartCard>
          </div>
        </>
      )}
    </div>
  );
}
