"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  Coins,
  Compass,
  Layers,
  PieChart,
  TrendingUp,
  Wallet,
} from "lucide-react";

import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { IntegrationHealthSummary } from "@/components/ui/IntegrationHealthSummary";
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
import { AllocationDonut } from "@/components/wealth/charts/AllocationDonut";
import { WealthKpiCard } from "@/components/wealth/ui/WealthKpiCard";
import { WealthPeriodToggle } from "@/components/wealth/ui/WealthPeriodToggle";
import { useAuth } from "@/contexts/AuthContext";
import { useAlphaData } from "@/hooks/useAlphaData";
import {
  formatCurrencyAmount,
  translateObservedCompositionReason,
  useObservedComposition,
} from "@/hooks/useObservedComposition";
import { useOwnedAssets } from "@/hooks/useOwnedAssets";
import { usePortfolioReadiness } from "@/hooks/usePortfolioReadiness";
import { useWealthStore } from "@/hooks/useWealthStore";
import { requestFromAPI } from "@/lib/api";
import {
  formatBrDate,
  formatBrDecimal,
  formatBrMonth,
  translateAssetClass,
  translateAvailability,
  translateReason,
} from "@/lib/formatters";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";
import { getCurrentMonth } from "@/lib/period";
import { cn, colorForValue } from "@/lib/utils";

type IncomePaymentsSummary = {
  observed_event_count: number;
  recorded_myprofit?: {
    state: string;
    included_count: number;
    totals_by_currency_and_type: {
      currency: string;
      event_type: string;
      trailing_12_months: string | null;
      observed_month_average: string | null;
      observed_month_count: number;
    }[];
  };
};

const COMPOSITION_CLASS_COLORS: Record<string, string> = {
  FIXED_INCOME: "#34d399",
  STOCK: "#38bdf8",
  FII: "#fbbf24",
  ETF_GLOBAL: "#a78bfa",
  BDR: "#fb7185",
  CRYPTO: "#f97316",
  OTHER: "#94a3b8",
};

const QUICK_LINKS: Array<{
  href: string;
  icon: typeof Wallet;
  title: string;
  description: string;
  iconBoxClass: string;
}> = [
  {
    href: "/wealth/patrimonio",
    icon: Wallet,
    title: "Patrimônio e histórico",
    description: "Composição completa, evolução mensal e marcos",
    iconBoxClass: "border-financial-positive/25 bg-financial-positive/10 text-financial-positive",
  },
  {
    href: "/wealth/allocation",
    icon: PieChart,
    title: "Alocação e simulador",
    description: "Meus investimentos, metas declaradas e simulação manual",
    iconBoxClass: "border-info/30 bg-info/12 text-info-foreground",
  },
  {
    href: "/wealth/dividends",
    icon: Coins,
    title: "Proventos",
    description: "Pagamentos realizados e cobertura por moeda",
    iconBoxClass: "border-warning/30 bg-warning/12 text-warning-foreground",
  },
  {
    href: "/wealth/evolution",
    icon: TrendingUp,
    title: "Evolução e benchmarks",
    description: "Percentuais reportados frente a IBOV e CDI",
    iconBoxClass: "border-border bg-surface text-foreground",
  },
  {
    href: "/wealth/market",
    icon: Compass,
    title: "Mercado",
    description: "Macro BCB, acompanhamento, explorar e monitor",
    iconBoxClass: "border-brand/25 bg-brand/10 text-brand",
  },
];

export default function WealthOverviewPage() {
  const { user, token } = useAuth();
  const { period, setPeriod } = useWealthStore();
  const { summary: alphaSummary, isLoading: isAlphaLoading } = useAlphaData(period);
  const { data: ownedAssets, isLoading: isOwnedLoading } = useOwnedAssets();
  const { data: readiness } = usePortfolioReadiness();
  const { data: composition, isLoading: isCompositionLoading } = useObservedComposition({
    topN: 5,
  });

  const [incomeSummary, setIncomeSummary] = useState<IncomePaymentsSummary | null>(null);
  const [isIncomeLoading, setIsIncomeLoading] = useState(true);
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
        if (!controller.signal.aborted) {
          setPatrimonial(payload);
        }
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

  useEffect(() => {
    if (!user || !token) {
      setIncomeSummary(null);
      setIsIncomeLoading(false);
      return;
    }
    const controller = new AbortController();
    setIsIncomeLoading(true);
    requestFromAPI<IncomePaymentsSummary>("/income/payments", { signal: controller.signal })
      .then((payload) => {
        if (!controller.signal.aborted) setIncomeSummary(payload);
      })
      .catch(() => {
        if (!controller.signal.aborted) setIncomeSummary(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsIncomeLoading(false);
      });
    return () => controller.abort();
  }, [user, token]);

  const ownedItems = useMemo(() => ownedAssets?.items ?? [], [ownedAssets]);
  const totalAssets = ownedItems.length;
  const classBreakdown = useMemo(() => {
    const counts = new Map<string, number>();
    for (const item of ownedItems) {
      const cls = item.identity.asset_class || "OTHER";
      counts.set(cls, (counts.get(cls) ?? 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [ownedItems]);

  const alphaIbov = alphaSummary?.alpha_vs_ibov ?? null;
  const ibovAcc = alphaSummary?.ibov_acumulado_pct ?? null;
  const accumulatedReturn = alphaSummary?.rentabilidade_acumulada ?? null;

  const eligibleIncomeSeries = incomeSummary?.recorded_myprofit?.totals_by_currency_and_type ?? [];
  const singleCurrencyTotal =
    eligibleIncomeSeries.length === 1 && eligibleIncomeSeries[0].observed_month_average !== null
      ? eligibleIncomeSeries[0]
      : null;
  const observedPaymentsCount = incomeSummary?.observed_event_count ?? 0;

  const hasComposition =
    composition !== null &&
    (composition.state === "AVAILABLE" || composition.state === "PARTIAL") &&
    (composition.by_class?.length ?? 0) > 0;
  const miniDonutData = useMemo(
    () =>
      hasComposition && composition?.by_class
        ? composition.by_class.map((item) => ({
            name: translateAssetClass(item.asset_class),
            value: Number(item.value),
            color: COMPOSITION_CLASS_COLORS[item.asset_class] ?? "#94a3b8",
            formattedValue: formatCurrencyAmount(item.value, composition.currency),
            shareLabel:
              item.share_percent !== null
                ? `${Number(item.share_percent).toFixed(1).replace(".", ",")}%`
                : undefined,
          }))
        : [],
    [hasComposition, composition],
  );

  return (
    <div className="space-y-5">
      <h1 className="sr-only">Resumo da carteira</h1>

      {/* Compact executive toolbar: readiness cue + period selector */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {readiness?.aggregate_observation && (
            <span className="text-xs text-muted-foreground">
              MyProfit · Competência {formatBrMonth(readiness.aggregate_observation.reference_month)}
            </span>
          )}
          {readiness && !readiness.certified_composition_available && (
            <StatusBadge tone="warning">
              {translateAvailability(readiness.state)}
            </StatusBadge>
          )}
          <ContextualHelp
            variant="popover"
            icon="info"
            label="Sobre a metodologia e prontidão da carteira"
            title="Prontidão e metodologia da carteira"
            technicalNote={
              readiness?.reasons.length ? readiness.reasons.join(" · ") : undefined
            }
          >
            <p>
              Os valores refletem a última competência registrada no MyProfit. A carteira
              registrada não equivale ao patrimônio líquido consolidado enquanto saldos, custódias
              e obrigações não forem conciliados.
            </p>
            {readiness?.positions && (
              <p>
                Posições registradas:{" "}
                <strong className="text-foreground">{readiness.positions.snapshot_count}</strong>
                {readiness.positions.declared_reference_date
                  ? ` (data declarada ${formatBrDate(readiness.positions.declared_reference_date)})`
                  : ""}
                . Pesos percentuais por classe só aparecem quando houver valoração elegível.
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

      {/* Executive Compact Patrimonial Strip */}
      <PatrimonialComposition
        variant="compact"
        data={patrimonial}
        detailLinkLabel="Ver Patrimônio"
        detailLinkHref="/wealth/patrimonio"
      />

      {/* 3 Complementary Executive KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <WealthKpiCard
          title="Proventos registrados"
          value={
            isIncomeLoading ? (
              "…"
            ) : singleCurrencyTotal ? (
              `${singleCurrencyTotal.currency} ${formatBrDecimal(singleCurrencyTotal.observed_month_average!)}/mês`
            ) : observedPaymentsCount > 0 ? (
              `${observedPaymentsCount} pagamentos`
            ) : (
              <span className="text-unavailable-foreground">Indisponível</span>
            )
          }
          icon={Coins}
          iconBgColor="bg-warning/12"
          iconColor="text-warning-foreground"
          sub={
            singleCurrencyTotal
              ? `Média em ${singleCurrencyTotal.observed_month_count} meses elegíveis`
              : observedPaymentsCount > 0
                ? "Agregado por moeda disponível em Proventos"
                : "Sem pagamentos elegíveis registrados"
          }
          subType="text"
        />

        <WealthKpiCard
          title="Rentabilidade acumulada (fonte)"
          value={
            <span
              className={
                accumulatedReturn === null
                  ? "text-unavailable-foreground"
                  : colorForValue(accumulatedReturn)
              }
            >
              {isAlphaLoading
                ? "…"
                : accumulatedReturn === null
                  ? "Indisponível"
                  : `${accumulatedReturn >= 0 ? "+" : ""}${accumulatedReturn.toFixed(2).replace(".", ",")}%`}
            </span>
          }
          icon={Activity}
          iconBgColor={
            accumulatedReturn !== null && accumulatedReturn < 0
              ? "bg-financial-negative/10"
              : "bg-financial-positive/10"
          }
          iconColor={
            accumulatedReturn !== null && accumulatedReturn < 0
              ? "text-financial-negative"
              : "text-financial-positive"
          }
          sub={
            <span className="text-info-foreground">
              IBOV:{" "}
              {ibovAcc === null
                ? "indisponível"
                : `${ibovAcc >= 0 ? "+" : ""}${ibovAcc.toFixed(2).replace(".", ",")}%`}
              {alphaIbov !== null
                ? ` · dif. ${alphaIbov >= 0 ? "+" : ""}${alphaIbov.toFixed(2).replace(".", ",")}%`
                : ""}
            </span>
          }
          subType="text"
        />

        <WealthKpiCard
          title="Ativos registrados"
          value={
            isOwnedLoading ? (
              "…"
            ) : totalAssets > 0 ? (
              String(totalAssets)
            ) : (
              <span className="text-unavailable-foreground">Indisponível</span>
            )
          }
          icon={Layers}
          iconBgColor="bg-info/12"
          iconColor="text-info-foreground"
          sub={
            totalAssets > 0
              ? `${classBreakdown.length} ${classBreakdown.length === 1 ? "classe registrada" : "classes registradas"}`
              : readiness?.positions?.snapshot_count
                ? `${readiness.positions.snapshot_count} registros na fonte`
                : "Sem posições registradas"
          }
          subType="text"
        />
      </div>

      {/* Secondary Row: Observed Composition Summary + Quick Navigation */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <SurfaceCard as="article" className="flex flex-col">
          <SurfaceCardHeader>
            <div className="flex flex-wrap items-center gap-2">
              <SurfaceCardEyebrow>
                {hasComposition
                  ? "Composição informada pelo MyProfit"
                  : "Meus investimentos por classe"}
              </SurfaceCardEyebrow>
              {composition?.state === "PARTIAL" && (
                <StatusBadge tone="warning">Dados parciais</StatusBadge>
              )}
              <ContextualHelp
                variant="tooltip"
                label="Ajuda sobre distribuição por classe"
              >
                <p>
                  {hasComposition
                    ? "Distribuição calculada sobre as posições com valor informado no MyProfit em moeda homogênea. Não equivale ao patrimônio líquido consolidado."
                    : "Contagem factual de ativos registrados por classe. Pesos percentuais só aparecem quando a composição informada estiver disponível."}
                </p>
              </ContextualHelp>
            </div>
            <Link
              href="/wealth/allocation"
              className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
            >
              <span>Alocação</span>
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </SurfaceCardHeader>

          <SurfaceCardContent className="flex flex-1 flex-col justify-center">
            {isCompositionLoading && isOwnedLoading ? (
              <div className="h-28 animate-pulse rounded-lg bg-muted motion-reduce:animate-none" />
            ) : hasComposition && composition ? (
              <div className="space-y-3">
                <div className="grid grid-cols-1 items-center gap-4 sm:grid-cols-5">
                  <div className="h-[156px] sm:col-span-2">
                    <AllocationDonut data={miniDonutData} />
                  </div>
                  <div className="space-y-2 sm:col-span-3">
                    {(composition.by_class ?? []).slice(0, 5).map((item) => (
                      <div
                        key={item.asset_class}
                        className="flex items-center justify-between gap-2 text-xs"
                      >
                        <div className="flex min-w-0 items-center gap-2">
                          <span
                            className="h-2 w-2 shrink-0 rounded-full"
                            style={{
                              backgroundColor:
                                COMPOSITION_CLASS_COLORS[item.asset_class] ?? "#94a3b8",
                            }}
                            aria-hidden="true"
                          />
                          <span className="truncate font-medium text-foreground">
                            {translateAssetClass(item.asset_class)}
                          </span>
                        </div>
                        <span className="financial-figure shrink-0 font-semibold text-foreground">
                          {item.share_percent !== null
                            ? `${Number(item.share_percent).toFixed(1).replace(".", ",")}%`
                            : "—"}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-2.5 text-[11px] text-muted-foreground">
                  <span>
                    {composition.state === "PARTIAL" ? "Subtotal parcial: " : "Subtotal informado: "}
                    <strong className="financial-figure text-foreground">
                      {formatCurrencyAmount(composition.observed_subtotal, composition.currency)}
                    </strong>
                    {composition.coverage
                      ? ` · ${composition.coverage.included}/${composition.coverage.source_rows} posições`
                      : ""}
                    {composition.top5_concentration_percent != null
                      ? ` · Top 5: ${Number(composition.top5_concentration_percent).toFixed(1).replace(".", ",")}%`
                      : ""}
                  </span>
                  {composition.reference_date && (
                    <span>Ref. {formatBrDate(composition.reference_date)}</span>
                  )}
                </div>
              </div>
            ) : classBreakdown.length === 0 ? (
              <div className="space-y-1.5 rounded-xl border border-border-subtle bg-surface/60 p-4">
                <h4 className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
                  <PieChart className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                  Composição detalhada indisponível
                </h4>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  {composition?.reason
                    ? translateObservedCompositionReason(composition.reason)
                    : "Ainda não há posições registradas neste escopo."}{" "}
                  Use{" "}
                  <Link
                    href="/wealth/allocation"
                    className="font-medium text-foreground underline underline-offset-4"
                  >
                    Alocação
                  </Link>{" "}
                  para definir sua alocação desejada e simular aportes manualmente.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                <ul className="divide-y divide-border-subtle">
                  {classBreakdown.map(([assetClass, count]) => (
                    <li
                      key={assetClass}
                      className="flex items-center justify-between gap-3 py-2 text-xs first:pt-0 last:pb-0"
                    >
                      <span className="font-medium text-foreground">
                        {translateAssetClass(assetClass)}
                      </span>
                      <StatusBadge tone="neutral">
                        {count} {count === 1 ? "ativo" : "ativos"}
                      </StatusBadge>
                    </li>
                  ))}
                </ul>
                <p className="border-t border-border-subtle pt-2.5 text-[11px] text-muted-foreground">
                  {composition?.reason
                    ? translateObservedCompositionReason(composition.reason)
                    : "Pesos percentuais por classe indisponíveis para esta referência."}
                </p>
              </div>
            )}
          </SurfaceCardContent>
        </SurfaceCard>

        <SurfaceCard as="article">
          <SurfaceCardHeader>
            <SurfaceCardEyebrow>Acesso rápido</SurfaceCardEyebrow>
          </SurfaceCardHeader>
          <SurfaceCardContent className="space-y-1.5">
            {QUICK_LINKS.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className="group flex items-center justify-between gap-3 rounded-lg border border-transparent px-2.5 py-2 transition-colors hover:border-border-subtle hover:bg-accent/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <div
                      className={cn(
                        "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border",
                        item.iconBoxClass,
                      )}
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </div>
                    <div className="min-w-0">
                      <span className="block text-sm font-medium text-foreground">
                        {item.title}
                      </span>
                      <div className="truncate text-xs text-muted-foreground">
                        {item.description}
                      </div>
                    </div>
                  </div>
                  <ArrowUpRight
                    className="h-3.5 w-3.5 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-foreground motion-reduce:transition-none"
                    aria-hidden="true"
                  />
                </Link>
              );
            })}
          </SurfaceCardContent>
        </SurfaceCard>
      </div>

      <IntegrationHealthSummary
        variant="compact"
        sourceIds={["BCB_SGS", "CVM_OPEN_DATA", "BRAPI"]}
      />
    </div>
  );
}
