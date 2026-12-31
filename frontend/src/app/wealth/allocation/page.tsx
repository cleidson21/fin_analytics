"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowUpRight,
  FileSpreadsheet,
  LayoutGrid,
  PieChart,
  SlidersHorizontal,
  Wallet,
} from "lucide-react";

import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { IntegrationHealthSummary } from "@/components/ui/IntegrationHealthSummary";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { AllocationDonut } from "@/components/wealth/charts/AllocationDonut";
import { AllocationTreemap } from "@/components/wealth/charts/AllocationTreemap";
import { WealthChartCard } from "@/components/wealth/ui/WealthChartCard";
import { WealthKpiCard } from "@/components/wealth/ui/WealthKpiCard";
import { WealthTable } from "@/components/wealth/ui/WealthTable";
import {
  formatCurrencyAmount,
  translateObservedCompositionReason,
  useObservedComposition,
} from "@/hooks/useObservedComposition";
import { useOwnedAssets } from "@/hooks/useOwnedAssets";
import { usePortfolioReadiness } from "@/hooks/usePortfolioReadiness";
import {
  formatBrDate,
  formatBrDecimal,
  formatBrMonth,
  formatSmartQuantity,
  translateReason,
} from "@/lib/formatters";
import {
  buildOwnedAssetHref,
  translateOwnedAssetKind,
  type OwnedAssetItem,
} from "@/lib/ownedAssets";
import { cn } from "@/lib/utils";
import { DesiredAllocationPanel } from "./DesiredAllocationPanel";
import { ManualAllocationSimulator } from "./ManualAllocationSimulator";

const ASSET_LABEL_MAP: Record<string, string> = {
  FIXED_INCOME: "Renda Fixa",
  STOCK: "Ações",
  FII: "FIIs",
  ETF_GLOBAL: "ETFs Globais",
  BDR: "BDRs",
  CRYPTO: "Criptomoedas",
  OTHER: "Outros",
  Todos: "Todos",
};

const ASSET_CLASS_COLORS: Record<string, string> = {
  FIXED_INCOME: "#34d399",
  STOCK: "#38bdf8",
  FII: "#fbbf24",
  ETF_GLOBAL: "#a78bfa",
  BDR: "#fb7185",
  CRYPTO: "#f97316",
  OTHER: "#94a3b8",
};

function getTickerLabel(assetClass: string): string {
  return ASSET_LABEL_MAP[assetClass] || assetClass;
}

function getClassColor(assetClass: string): string {
  return ASSET_CLASS_COLORS[assetClass] ?? "#94a3b8";
}

function formatSharePercent(share: string | null | undefined): string {
  if (share === null || share === undefined || share === "") return "—";
  const num = Number(share);
  if (!Number.isFinite(num)) return `${formatBrDecimal(share)}%`;
  return `${num.toFixed(1).replace(".", ",")}%`;
}

const FILTER_PILLS = [
  { label: "Todos", value: "Todos" },
  { label: "Renda Fixa", value: "FIXED_INCOME" },
  { label: "Ações", value: "STOCK" },
  { label: "FIIs", value: "FII" },
  { label: "BDRs", value: "BDR" },
  { label: "ETFs Globais", value: "ETF_GLOBAL" },
  { label: "Cripto", value: "CRYPTO" },
];

export default function AllocationPage() {
  const [activeFilter, setActiveFilter] = useState<string>("Todos");

  const { data: readiness } = usePortfolioReadiness();
  const {
    data: composition,
    isLoading: isCompositionLoading,
    errorStatus: compositionErrorStatus,
  } = useObservedComposition({ topN: 20 });
  const {
    data: ownedAssets,
    isLoading: isOwnedLoading,
    errorStatus: ownedErrorStatus,
  } = useOwnedAssets();
  const isOwnedError = ownedErrorStatus !== null;

  const ownedItems = useMemo(() => ownedAssets?.items ?? [], [ownedAssets]);
  const totalAssets = ownedItems.length;
  const distinctClasses = useMemo(
    () => new Set(ownedItems.map((item) => item.identity.asset_class || "OTHER")).size,
    [ownedItems],
  );
  const withReportedValueCount = useMemo(
    () => ownedItems.filter((item) => item.position.reported_current_value !== null).length,
    [ownedItems],
  );
  const filteredOwnedItems = useMemo(
    () =>
      activeFilter === "Todos"
        ? ownedItems
        : ownedItems.filter((item) => item.identity.asset_class === activeFilter),
    [ownedItems, activeFilter],
  );

  const hasComposition =
    composition !== null &&
    (composition.state === "AVAILABLE" || composition.state === "PARTIAL");
  const isPartialComposition = composition?.state === "PARTIAL";

  const byClass = useMemo(
    () => (hasComposition ? (composition?.by_class ?? []) : []),
    [hasComposition, composition],
  );
  const topPositions = useMemo(
    () => (hasComposition ? (composition?.top_positions ?? []) : []),
    [hasComposition, composition],
  );
  const top5Positions = useMemo(() => topPositions.slice(0, 5), [topPositions]);

  const donutData = useMemo(
    () =>
      byClass.map((item) => ({
        name: getTickerLabel(item.asset_class),
        value: Number(item.value),
        color: getClassColor(item.asset_class),
        formattedValue: formatCurrencyAmount(item.value, composition?.currency),
        shareLabel: formatSharePercent(item.share_percent),
      })),
    [byClass, composition?.currency],
  );

  const treemapData = useMemo(
    () =>
      topPositions
        .filter((item) => Number(item.value) > 0)
        .map((item) => ({
          name: item.source_label,
          size: Number(item.value),
          fill: getClassColor(item.asset_class),
          peso: item.share_percent !== null ? Number(item.share_percent) : undefined,
          formattedValue: formatCurrencyAmount(item.value, composition?.currency),
          shareLabel: formatSharePercent(item.share_percent),
        })),
    [topPositions, composition?.currency],
  );

  const topClass = byClass[0] ?? null;
  const largestPosition = topPositions[0] ?? null;

  return (
    <div className="space-y-7">
      <h1 className="sr-only">Alocação</h1>

      {/* SECTION 1: Observed Composition (MyProfit) + Registered Positions */}
      <section aria-label="Composição informada pelo MyProfit e posições" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="neutral">Composição informada pelo MyProfit</StatusBadge>
            {composition?.state === "AVAILABLE" && (
              <StatusBadge tone="positive">Base disponível</StatusBadge>
            )}
            {isPartialComposition && <StatusBadge tone="warning">Dados parciais</StatusBadge>}
            {composition?.state === "UNAVAILABLE" && (
              <StatusBadge tone="neutral">Composição indisponível</StatusBadge>
            )}
            {composition?.state === "BLOCKED" && (
              <StatusBadge tone="warning">Composição bloqueada</StatusBadge>
            )}
            {hasComposition && composition?.reference_date && (
              <span className="text-xs text-muted-foreground">
                Ref. {formatBrDate(composition.reference_date)}
                {composition.currency ? ` · ${composition.currency}` : ""}
              </span>
            )}
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre a composição informada pelo MyProfit"
              title="Composição informada pelo MyProfit"
              technicalNote={
                composition
                  ? [
                      `state=${composition.state}`,
                      `authority=${composition.authority}`,
                      composition.denominator ? `denominator=${composition.denominator}` : null,
                      composition.reason ? `reason=${composition.reason}` : null,
                    ]
                      .filter(Boolean)
                      .join(" · ")
                  : readiness?.reasons.length
                    ? readiness.reasons.join(" · ")
                    : undefined
              }
            >
              <p>
                A distribuição por classe e o ranking de maiores posições utilizam exclusivamente os
                valores e percentuais calculados no servidor sobre a última importação confirmada do
                MyProfit em moeda homogênea.
              </p>
              <p>
                Esta visão é descritiva da carteira informada e não substitui patrimônio líquido
                consolidado nem serve como base para planejamento de independência financeira.
              </p>
              {composition?.coverage && (
                <p>
                  Cobertura por quantidade de posições:{" "}
                  <strong className="text-foreground">
                    {composition.coverage.included} de {composition.coverage.source_rows}
                  </strong>{" "}
                  ({composition.coverage.excluded} excluída
                  {composition.coverage.excluded === 1 ? "" : "s"}). A cobertura por quantidade não
                  corresponde à cobertura monetária.
                </p>
              )}
              {composition?.excluded && composition.excluded.length > 0 && (
                <div className="space-y-1">
                  <p className="font-medium text-foreground">Linhas excluídas desta composição:</p>
                  <ul className="list-disc space-y-0.5 pl-4">
                    {composition.excluded.slice(0, 6).map((row, idx) => (
                      <li key={`${row.source_line_no ?? idx}-${row.reason}`}>
                        {row.source_line_no ? `Linha ${row.source_line_no}: ` : ""}
                        {translateObservedCompositionReason(row.reason)}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {readiness?.aggregate_observation && (
                <p>
                  Carteira agregada:{" "}
                  <strong className="text-foreground">
                    competência {formatBrMonth(readiness.aggregate_observation.reference_month)}
                  </strong>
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
        </div>

        {/* Top 3 KPIs */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <WealthKpiCard
            title={isPartialComposition ? "Subtotal parcial informado" : "Subtotal informado"}
            value={
              isCompositionLoading ? (
                "…"
              ) : hasComposition && composition?.observed_subtotal ? (
                formatCurrencyAmount(composition.observed_subtotal, composition.currency)
              ) : (
                <span className="text-unavailable-foreground">Indisponível</span>
              )
            }
            icon={Wallet}
            iconBgColor="bg-brand/10"
            iconColor="text-brand"
            sub={
              hasComposition
                ? isPartialComposition
                  ? "Somente posições cobertas · não equivale à carteira integral"
                  : `Informado pelo MyProfit (${composition?.currency ?? "moeda"})`
                : "Sem subtotal homogêneo elegível"
            }
            subType="text"
          />

          <WealthKpiCard
            title="Cobertura das posições"
            value={
              isCompositionLoading && isOwnedLoading ? (
                "…"
              ) : composition?.coverage ? (
                `${composition.coverage.included} de ${composition.coverage.source_rows}`
              ) : totalAssets > 0 ? (
                `${withReportedValueCount} de ${totalAssets}`
              ) : (
                <span className="text-unavailable-foreground">Indisponível</span>
              )
            }
            icon={FileSpreadsheet}
            iconBgColor="bg-info/12"
            iconColor="text-info-foreground"
            sub={
              composition?.coverage
                ? composition.coverage.excluded > 0
                  ? `${composition.coverage.excluded} excluída${composition.coverage.excluded === 1 ? "" : "s"} · cobertura por quantidade`
                  : "Todas as posições do arquivo cobertas"
                : readiness?.positions?.declared_reference_date
                  ? `Data declarada ${formatBrDate(readiness.positions.declared_reference_date)}`
                  : "Conforme última importação"
            }
            subType="text"
          />

          <WealthKpiCard
            title={hasComposition && topClass ? "Maior exposição por classe" : "Ativos registrados"}
            value={
              isCompositionLoading ? (
                "…"
              ) : hasComposition && topClass ? (
                <span>
                  {getTickerLabel(topClass.asset_class)}{" "}
                  <span className="text-brand">{formatSharePercent(topClass.share_percent)}</span>
                </span>
              ) : totalAssets > 0 ? (
                String(totalAssets)
              ) : (
                <span className="text-unavailable-foreground">Indisponível</span>
              )
            }
            icon={hasComposition ? PieChart : LayoutGrid}
            iconBgColor="bg-warning/12"
            iconColor="text-warning-foreground"
            sub={
              hasComposition && largestPosition
                ? `Maior posição: ${largestPosition.source_label} (${formatSharePercent(largestPosition.share_percent)})`
                : totalAssets > 0
                  ? `${distinctClasses} ${distinctClasses === 1 ? "classe distinta" : "classes distintas"}`
                  : "Nenhuma posição registrada"
            }
            subType="text"
          />
        </div>

        {/* Observed Composition States & Charts */}
        {isCompositionLoading ? (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <div className="h-[320px] animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
            <div className="h-[320px] animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
          </div>
        ) : compositionErrorStatus !== null ? (
          <StatePanel
            kind="error"
            compact
            title="Não foi possível carregar a composição"
            description="Ocorreu uma falha ao consultar a composição informada pelo MyProfit. A lista de investimentos registrados continua disponível abaixo."
          />
        ) : composition?.state === "BLOCKED" ? (
          <StatePanel
            kind="blocked"
            compact
            title="Composição bloqueada neste escopo"
            description={translateObservedCompositionReason(composition.reason)}
          />
        ) : composition?.state === "UNAVAILABLE" ? (
          <StatePanel
            kind="unavailable"
            compact
            title="Composição informada indisponível"
            description={translateObservedCompositionReason(composition.reason)}
          />
        ) : hasComposition ? (
          <div className="space-y-5">
            {isPartialComposition && composition.coverage && (
              <div
                role="status"
                className="flex flex-wrap items-start gap-2.5 rounded-xl border border-warning/30 bg-warning/8 px-4 py-3 text-xs text-foreground"
              >
                <AlertTriangle
                  className="mt-0.5 h-4 w-4 shrink-0 text-warning-foreground"
                  aria-hidden="true"
                />
                <p className="leading-relaxed">
                  <strong className="font-semibold">Dados parciais:</strong> distribuição baseada
                  nas{" "}
                  <strong className="font-semibold">
                    {composition.coverage.included} de {composition.coverage.source_rows} posições
                  </strong>{" "}
                  com valor em {composition.currency ?? "moeda homogênea"} (
                  {composition.coverage.excluded} excluída
                  {composition.coverage.excluded === 1 ? "" : "s"}). O subtotal parcial e os
                  percentuais refletem apenas a parcela coberta, não a carteira integral.
                </p>
              </div>
            )}

            {/* Donut + Treemap */}
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              <WealthChartCard
                title={
                  <div className="flex flex-wrap items-center gap-2">
                    <span>Distribuição por classe</span>
                    {isPartialComposition && <StatusBadge tone="warning">Dados parciais</StatusBadge>}
                  </div>
                }
                action={
                  <span className="text-[11px] text-muted-foreground">
                    {composition.reference_date
                      ? `MyProfit · Ref. ${formatBrDate(composition.reference_date)}${composition.currency ? ` · ${composition.currency}` : ""}`
                      : "MyProfit"}
                  </span>
                }
                flexMode
              >
                <div className="grid grid-cols-1 items-center gap-4 sm:grid-cols-5">
                  <div className="h-[220px] sm:col-span-2">
                    <AllocationDonut data={donutData} />
                  </div>
                  <div className="space-y-2.5 sm:col-span-3">
                    {byClass.map((item) => (
                      <div
                        key={item.asset_class}
                        className="flex items-center justify-between gap-3 text-xs"
                      >
                        <div className="flex min-w-0 items-center gap-2">
                          <span
                            className="h-2.5 w-2.5 shrink-0 rounded-full"
                            style={{ backgroundColor: getClassColor(item.asset_class) }}
                            aria-hidden="true"
                          />
                          <span className="truncate font-medium text-foreground">
                            {getTickerLabel(item.asset_class)}
                          </span>
                        </div>
                        <div className="flex shrink-0 items-center gap-3 text-right">
                          <span className="financial-figure text-muted-foreground">
                            {formatCurrencyAmount(item.value, composition.currency)}
                          </span>
                          <span className="financial-figure w-12 font-semibold text-foreground">
                            {formatSharePercent(item.share_percent)}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </WealthChartCard>

              <WealthChartCard
                title="Distribuição dos investimentos disponíveis"
                action={
                  <span className="text-[11px] text-muted-foreground">
                    Top {treemapData.length} posições ({composition.currency ?? "moeda"})
                  </span>
                }
                className="h-[310px]"
              >
                {treemapData.length > 0 ? (
                  <AllocationTreemap data={treemapData} />
                ) : (
                  <p className="flex h-full items-center justify-center text-xs text-muted-foreground">
                    Sem posições com valor positivo para exibir o mapa.
                  </p>
                )}
              </WealthChartCard>
            </div>

            {/* Top 5 Largest Positions & Concentration */}
            {top5Positions.length > 0 && (
              <SurfaceCard as="section" aria-label="Maiores posições e concentração">
                <SurfaceCardHeader>
                  <div className="flex flex-wrap items-center gap-2">
                    <SurfaceCardEyebrow>Maiores posições (Top {top5Positions.length})</SurfaceCardEyebrow>
                    {composition.top5_concentration_percent != null && (
                      <StatusBadge tone="info">
                        Concentração Top 5: {formatSharePercent(composition.top5_concentration_percent)}
                      </StatusBadge>
                    )}
                    {isPartialComposition && <StatusBadge tone="warning">Dados parciais</StatusBadge>}
                  </div>
                  <span className="text-[11px] text-muted-foreground">
                    Participação sobre a parcela coberta ({composition.currency ?? "moeda"})
                  </span>
                </SurfaceCardHeader>
                <SurfaceCardContent>
                  <div className="divide-y divide-border-subtle">
                    {top5Positions.map((pos, idx) => {
                      const pctNum = pos.share_percent !== null ? Number(pos.share_percent) : 0;
                      const barWidth = Number.isFinite(pctNum)
                        ? Math.min(100, Math.max(2, pctNum))
                        : 0;
                      return (
                        <div
                          key={pos.asset_id}
                          className="flex flex-col gap-2 py-2.5 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between"
                        >
                          <div className="flex min-w-0 items-center gap-3">
                            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-surface text-[11px] font-semibold text-muted-foreground">
                              {idx + 1}
                            </span>
                            <div className="min-w-0">
                              <Link
                                href={buildOwnedAssetHref(pos.asset_id)}
                                className="inline-flex items-center gap-1 truncate text-sm font-semibold text-brand hover:underline"
                              >
                                <span className="truncate">{pos.source_label}</span>
                                <ArrowUpRight className="h-3 w-3 shrink-0" aria-hidden="true" />
                              </Link>
                              <div className="mt-0.5 flex items-center gap-2">
                                <span
                                  className="h-2 w-2 rounded-full"
                                  style={{ backgroundColor: getClassColor(pos.asset_class) }}
                                  aria-hidden="true"
                                />
                                <span className="text-[11px] text-muted-foreground">
                                  {getTickerLabel(pos.asset_class)}
                                </span>
                              </div>
                            </div>
                          </div>

                          <div className="flex items-center gap-4 sm:min-w-[260px] sm:justify-end">
                            <div className="hidden h-1.5 w-24 overflow-hidden rounded-full bg-muted sm:block">
                              <div
                                className="h-full rounded-full"
                                style={{
                                  width: `${barWidth}%`,
                                  backgroundColor: getClassColor(pos.asset_class),
                                }}
                              />
                            </div>
                            <span className="financial-figure text-xs text-muted-foreground">
                              {formatCurrencyAmount(pos.value, composition.currency)}
                            </span>
                            <span className="financial-figure w-12 text-right text-xs font-semibold text-foreground">
                              {formatSharePercent(pos.share_percent)}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </SurfaceCardContent>
              </SurfaceCard>
            )}
          </div>
        ) : null}

        {/* Registered Investments Table */}
        {isOwnedError ? (
          <StatePanel
            kind="unavailable"
            compact
            title="Posições indisponíveis"
            description="Não foi possível carregar os investimentos registrados neste escopo."
          />
        ) : !isOwnedLoading && ownedItems.length === 0 ? (
          <StatePanel
            kind="empty"
            compact
            title="Nenhum investimento registrado"
            description="Importe suas posições em Governança para visualizar os ativos registrados aqui, ou utilize o simulador manual abaixo."
          />
        ) : (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              {FILTER_PILLS.map((pill) => {
                const isActive = activeFilter === pill.value;
                return (
                  <button
                    key={pill.value}
                    type="button"
                    aria-pressed={isActive}
                    onClick={() => setActiveFilter(pill.value)}
                    className={cn(
                      "rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      isActive
                        ? "border-brand/35 bg-brand/12 text-brand"
                        : "border-border bg-card text-muted-foreground hover:bg-accent hover:text-foreground",
                    )}
                  >
                    {pill.label}
                  </button>
                );
              })}
              {activeFilter !== "Todos" && (
                <span className="ml-1 text-xs text-muted-foreground">
                  {filteredOwnedItems.length}{" "}
                  {filteredOwnedItems.length === 1 ? "ativo" : "ativos"}
                </span>
              )}
            </div>

            <WealthChartCard
              title={
                <div className="flex flex-wrap items-center gap-2">
                  <span>Meus investimentos</span>
                  <StatusBadge tone="neutral">Informado pela fonte</StatusBadge>
                </div>
              }
              isLoading={isOwnedLoading}
              tableMode
            >
              <WealthTable<OwnedAssetItem>
                data={filteredOwnedItems}
                pageSize={10}
                emptyMessage="Nenhum investimento encontrado para esta classe."
                columns={[
                  {
                    header: "Ativo",
                    cell: (item) => (
                      <div className="flex flex-col">
                        <Link
                          href={buildOwnedAssetHref(item.identity.asset_id)}
                          className="font-semibold text-brand hover:underline"
                        >
                          {item.identity.source_label}
                        </Link>
                        <span className="text-[11px] text-muted-foreground">
                          {translateOwnedAssetKind(item.identity.kind)}
                        </span>
                      </div>
                    ),
                  },
                  {
                    header: "Classe",
                    cell: (item) => (
                      <StatusBadge tone="neutral">
                        {getTickerLabel(item.identity.asset_class)}
                      </StatusBadge>
                    ),
                  },
                  {
                    header: "Qtd",
                    cell: (item) => formatSmartQuantity(item.position.quantity),
                    align: "right",
                  },
                  {
                    header: "Valor informado",
                    cell: (item) =>
                      item.position.reported_current_value !== null ? (
                        <div className="flex flex-col items-end leading-tight">
                          <span className="financial-figure text-foreground">
                            {formatCurrencyAmount(
                              item.position.reported_current_value,
                              item.position.presentation_currency,
                            )}
                          </span>
                          <span className="text-[10px] text-muted-foreground">
                            {item.position.presentation_currency ?? "Informado pela fonte"}
                          </span>
                        </div>
                      ) : (
                        <span className="text-unavailable-foreground">Indisponível</span>
                      ),
                    align: "right",
                  },
                  {
                    header: "Referência",
                    cell: (item) => formatBrDate(item.position.reference_date),
                    align: "right",
                  },
                ]}
              />
            </WealthChartCard>
          </div>
        )}
      </section>

      {/* SECTION 2: Clearly separated Hypothetical / Declared Planning Zone */}
      <section
        aria-label="Planejamento e cenários declarados"
        className="space-y-4 border-t border-dashed border-border pt-6"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 text-info-foreground" aria-hidden="true" />
            <h2 className="text-sm font-semibold tracking-tight text-foreground">
              Alocação desejada e simulação manual
            </h2>
            <ContextualHelp
              variant="popover"
              label="Sobre carteira observada vs. cenários declarados"
              title="Premissas declaradas"
            >
              <p>
                As metas de alocação desejada e o simulador manual operam exclusivamente sobre
                valores informados por você. Nenhuma posição real ou ordem é alterada.
              </p>
            </ContextualHelp>
          </div>
          <StatusBadge tone="info" dot>
            Cenário hipotético
          </StatusBadge>
        </div>

        <div className="space-y-4">
          <DesiredAllocationPanel observedComposition={composition} />
          <ManualAllocationSimulator />
        </div>
      </section>

      <IntegrationHealthSummary
        variant="compact"
        sourceIds={["BRAPI", "CVM_OPEN_DATA", "BCB_SGS"]}
        title="Recência das fontes de mercado"
      />
    </div>
  );
}
