"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  Building2,
  Calendar,
  ChevronLeft,
  Clock,
  FileText,
  Hash,
  Info,
  PieChart,
  RefreshCw,
  TrendingUp,
  Wallet,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";

import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { SlideOverDrawer } from "@/components/ui/SlideOverDrawer";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import {
  resolveAssetClassProfile,
  resolveQuoteFreshness,
  safeDecodeAssetIdentifier,
  sortIndicatorsForProfile,
} from "@/lib/assetClassProfile";
import {
  formatBrDate,
  formatBrDateTime,
  formatBrDecimal,
  formatSmartQuantity,
  translateEventType,
} from "@/lib/formatters";
import { buildOwnedAssetHref } from "@/lib/ownedAssets";
import { cn, formatCurrency } from "@/lib/utils";

interface MarketPoint {
  date: string;
  close: number | null;
  open: number | null;
  high: number | null;
  low: number | null;
  volume: number | null;
}

interface AssetDetails {
  position: {
    ticker: string;
    asset_id?: string | null;
    quantidade: number | null;
    quantity_decimal?: string | null;
    preco_medio: number | null;
    average_price_decimal?: string | null;
    valor_investido: number | null;
    preco_atual: number | null;
    valor_atual: number | null;
    reported_current_value?: string | null;
    ganho: number | null;
    position_date: string;
    valuation_source: "GOVERNANCE" | "YFINANCE" | null;
    price_date: string | null;
    price_freshness?: string | null;
    fetched_at?: string | null;
    fx_source_ticker: string | null;
    asset_class: string;
    asset_subclass: string | null;
    peso: number | null;
    value_status?: string | null;
  };
  market_data: {
    available: boolean;
    provider?: string | null;
    currency?: string | null;
    freshness?: string | null;
    history: MarketPoint[];
  };
  indicators: { available: boolean; indicators: Record<string, string> };
  dividends: {
    items: {
      data: string | null;
      valor: number | null;
      recorded_amount?: string | null;
      currency?: string | null;
      tipo: string;
    }[];
    kpis: {
      total: number | null;
      last_12m: number | null;
      yield_on_cost_12m_pct: number | null;
    };
    coverage?: string | null;
  };
  timeline: { date: string; title: string; description: string; type: string }[];
}

type AssetTab = "overview" | "dividends" | "history";
type ErrorKind = "not-found" | "blocked" | "unavailable";

const DIVIDEND_PAGE_SIZE = 8;
const CHART_PERIODS = ["1D", "1S", "1M", "6M", "1A"] as const;

function formatPercentPtBr(value: number, signed = false): string {
  const formatted = Math.abs(value).toLocaleString("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  if (!signed) return `${value < 0 ? "-" : ""}${formatted}%`;
  return `${value >= 0 ? "+" : "-"}${formatted}%`;
}

function formatValuationSourceLabel(source: "GOVERNANCE" | "YFINANCE" | null): string {
  if (source === "YFINANCE") return "Cotação Yahoo Finance";
  if (source === "GOVERNANCE") return "Posição observada (MyProfit)";
  return "Sem fonte de valoração";
}

export default function AssetDetailPage() {
  const params = useParams<{ ticker: string }>();
  const rawTicker = params?.ticker ?? "";
  return <AssetDetail key={rawTicker} rawTicker={rawTicker} />;
}

function AssetDetail({ rawTicker }: { rawTicker: string }) {
  const router = useRouter();
  const decodedIdentifier = useMemo(() => safeDecodeAssetIdentifier(rawTicker), [rawTicker]);

  const [data, setData] = useState<AssetDetails | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<ErrorKind | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);
  const [marketAttempt, setMarketAttempt] = useState(0);
  const [marketLoading, setMarketLoading] = useState(false);
  const [marketUnavailable, setMarketUnavailable] = useState(false);
  const [activeTab, setActiveTab] = useState<AssetTab>("overview");
  const [dividendPage, setDividendPage] = useState(1);
  const [chartPeriod, setChartPeriod] = useState<(typeof CHART_PERIODS)[number]>("1A");
  const [provenanceOpen, setProvenanceOpen] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const includeMarket = marketAttempt > 0;
    const fetchData = async () => {
      try {
        const json = await requestFromAPI<AssetDetails>(
          `/investments/asset/${encodeURIComponent(decodedIdentifier)}?include_market=${includeMarket}`,
          { signal: controller.signal },
        );
        if (controller.signal.aborted) return;
        setData(json);
        setError(null);
        if (includeMarket) {
          setMarketUnavailable(
            !json.market_data.available &&
              !json.indicators.available &&
              json.position.valuation_source !== "YFINANCE",
          );
        }
      } catch (caught) {
        if (
          controller.signal.aborted ||
          (caught instanceof DOMException && caught.name === "AbortError")
        ) {
          return;
        }
        if (includeMarket && data) {
          setMarketUnavailable(true);
        } else if (caught instanceof APIRequestError && caught.status === 404) {
          setError("not-found");
        } else if (
          caught instanceof APIRequestError &&
          (caught.status === 401 || caught.status === 403)
        ) {
          setError("blocked");
        } else {
          setError("unavailable");
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
          setMarketLoading(false);
        }
      }
    };
    void fetchData();
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [decodedIdentifier, marketAttempt, reloadNonce]);

  const position = data?.position;
  const dividends = data?.dividends;
  const timeline = data?.timeline;
  const history = data?.market_data.history;

  const profile = useMemo(
    () =>
      resolveAssetClassProfile(
        position?.asset_class,
        position?.ticker ?? decodedIdentifier,
        position?.asset_subclass,
      ),
    [position?.asset_class, position?.ticker, position?.asset_subclass, decodedIdentifier],
  );

  const filteredHistory = useMemo(() => {
    if (!history) return [];
    if (chartPeriod === "1D") return history.slice(-2);
    if (chartPeriod === "1S") return history.slice(-5);
    if (chartPeriod === "1M") return history.slice(-21);
    if (chartPeriod === "6M") return history.slice(-126);
    return history;
  }, [history, chartPeriod]);

  const latestMarketPoint = useMemo(
    () => (filteredHistory.length > 0 ? filteredHistory[filteredHistory.length - 1] : null),
    [filteredHistory],
  );

  const sortedIndicators = useMemo(
    () => (data?.indicators.available ? sortIndicatorsForProfile(data.indicators.indicators, profile) : []),
    [data, profile],
  );

  if (isLoading) {
    return (
      <div className="space-y-5 animate-pulse motion-reduce:animate-none" aria-label="Carregando detalhes do ativo">
        <div className="h-5 w-48 rounded bg-surface" />
        <div className="h-28 rounded-xl border border-border bg-card" />
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-24 rounded-xl border border-border bg-card" />
          ))}
        </div>
        <div className="h-72 rounded-xl border border-border bg-card" />
      </div>
    );
  }

  if (error || !data || !position) {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={() => router.back()}>
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            Voltar
          </Button>
          <Link
            href="/wealth/allocation"
            className="text-xs font-medium text-muted-foreground hover:text-foreground"
          >
            Ir para Alocação
          </Link>
        </div>
        <StatePanel
          kind={error === "not-found" ? "empty" : error === "blocked" ? "blocked" : "error"}
          title={
            error === "not-found"
              ? `${decodedIdentifier} — Ativo não encontrado`
              : error === "blocked"
                ? "Acesso não autorizado"
                : `${decodedIdentifier} — Dados indisponíveis`
          }
          description={
            error === "not-found"
              ? "Este instrumento não foi localizado na carteira observada. Ativos sem posição privada ainda não possuem página pública independente."
              : error === "blocked"
                ? "Sua sessão não tem permissão para consultar esta posição."
                : "Não foi possível carregar os detalhes deste investimento agora."
          }
          action={
            error === "unavailable" ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  setIsLoading(true);
                  setError(null);
                  setReloadNonce((n) => n + 1);
                }}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Tentar novamente
              </Button>
            ) : (
              <div className="flex flex-wrap gap-2">
                <Button asChild variant="outline" size="sm">
                  <Link href="/wealth/allocation">Ver posições</Link>
                </Button>
                <Button asChild variant="ghost" size="sm">
                  <Link href="/wealth/explore">Pesquisar no mercado</Link>
                </Button>
              </div>
            )
          }
        />
      </div>
    );
  }

  const displayName = position.ticker || decodedIdentifier;
  const quantityNum = position.quantidade ?? (position.quantity_decimal ? Number(position.quantity_decimal) : null);
  const avgPriceNum = position.preco_medio ?? (position.average_price_decimal ? Number(position.average_price_decimal) : null);
  const investedNum = position.valor_investido;
  const reportedCurrentValue = position.reported_current_value ?? null;
  const hasObservedPosition =
    (quantityNum !== null && quantityNum > 0) ||
    (investedNum !== null && investedNum > 0) ||
    reportedCurrentValue !== null;
  const pm =
    avgPriceNum !== null && avgPriceNum > 0
      ? avgPriceNum
      : quantityNum !== null && quantityNum > 0 && investedNum !== null && investedNum > 0
        ? investedNum / quantityNum
        : null;
  const gain = position.ganho;
  const isPositive = gain !== null && gain >= 0;
  const ganhoPct =
    gain !== null && investedNum !== null && investedNum > 0 ? (gain / investedNum) * 100 : null;
  const quoteFreshness = profile.supportsMarketQuotes
    ? resolveQuoteFreshness(
        position.price_date,
        position.price_freshness ?? data.market_data.freshness ?? null,
      )
    : null;
  const showDividendsTab = profile.supportsDividends || (dividends?.items.length ?? 0) > 0;
  const showFundamentalsPanel = profile.supportsFundamentals || data.indicators.available;
  const hasMarketQuote = position.preco_atual !== null;

  const yoc = dividends?.kpis.yield_on_cost_12m_pct ?? null;
  const dividendItems = dividends?.items ?? [];
  const dividendChartData = [...dividendItems]
    .reverse()
    .filter((d): d is typeof d & { valor: number } => d.valor !== null && d.currency !== null)
    .map((d) => ({ date: d.data ?? "", value: d.valor }));
  const dividendTotalPages = Math.max(1, Math.ceil(dividendItems.length / DIVIDEND_PAGE_SIZE));
  const paginatedDividends = dividendItems.slice(
    (dividendPage - 1) * DIVIDEND_PAGE_SIZE,
    dividendPage * DIVIDEND_PAGE_SIZE,
  );

  const tabs: { id: AssetTab; label: string; count?: number }[] = [
    { id: "overview", label: "Visão geral" },
    ...(showDividendsTab
      ? [{ id: "dividends" as const, label: "Proventos", count: dividendItems.length }]
      : []),
    { id: "history", label: "Histórico e fonte" },
  ];

  const effectiveTab: AssetTab =
    activeTab === "dividends" && !showDividendsTab ? "overview" : activeTab;

  const triggerMarketRefresh = () => {
    setMarketLoading(true);
    setMarketUnavailable(false);
    setMarketAttempt((value) => value + 1);
  };

  return (
    <div className="space-y-5">
      {/* Breadcrumb */}
      <nav aria-label="Navegação estrutural" className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
        <Link href="/wealth" className="transition-colors hover:text-foreground">
          Investimentos
        </Link>
        <span aria-hidden="true">/</span>
        <Link href="/wealth/allocation" className="transition-colors hover:text-foreground">
          Alocação
        </Link>
        <span aria-hidden="true">/</span>
        <span className="font-medium text-foreground">{displayName}</span>
      </nav>

      {/* Identity Header + Public Market Quote Strip */}
      <SurfaceCard as="section" aria-label="Identidade do investimento" className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3.5">
            <div
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border text-[11px] font-bold tracking-tight"
              style={{
                backgroundColor: profile.accentBg,
                borderColor: `${profile.accentColor}45`,
                color: profile.accentColor,
              }}
              aria-hidden="true"
            >
              {profile.shortTag}
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-semibold tracking-tight text-foreground">
                  {displayName}
                </h1>
                <StatusBadge tone="neutral">{profile.label}</StatusBadge>
                {position.asset_subclass &&
                  position.asset_subclass.toUpperCase() !== position.asset_class.toUpperCase() && (
                    <StatusBadge tone="info">{position.asset_subclass}</StatusBadge>
                  )}
                {hasObservedPosition ? (
                  <StatusBadge tone="positive" dot>
                    Na carteira
                  </StatusBadge>
                ) : (
                  <StatusBadge tone="neutral">Sem posição ativa</StatusBadge>
                )}
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                {formatValuationSourceLabel(position.valuation_source)}
                {position.position_date ? ` · Posição em ${formatBrDate(position.position_date)}` : ""}
                {!profile.isExchangeTraded ? " · Instrumento sem negociação em bolsa" : ""}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {position.asset_id && (
              <Button asChild variant="outline" size="sm">
                <Link href={buildOwnedAssetHref(position.asset_id)}>
                  Abrir visão por ID estável
                </Link>
              </Button>
            )}
            {profile.supportsMarketQuotes && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={marketLoading}
                onClick={triggerMarketRefresh}
              >
                <RefreshCw
                  aria-hidden="true"
                  className={cn("h-3.5 w-3.5", marketLoading && "animate-spin")}
                />
                {marketLoading ? "Atualizando…" : "Atualizar mercado"}
              </Button>
            )}
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setProvenanceOpen(true)}
            >
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
              Fonte e metadados
            </Button>
          </div>
        </div>

        {/* Separated Public Market Strip (only for exchange-traded classes) */}
        {profile.supportsMarketQuotes && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-border-subtle pt-3.5">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5">
              <span className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted-foreground">
                Mercado público
              </span>
              {hasMarketQuote ? (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="financial-figure text-base font-semibold text-foreground">
                    {formatCurrency(position.preco_atual!)}
                  </span>
                  {position.price_date && (
                    <span className="text-xs text-muted-foreground">
                      em {formatBrDate(position.price_date)}
                    </span>
                  )}
                  {quoteFreshness && (
                    <StatusBadge tone={quoteFreshness.tone}>{quoteFreshness.label}</StatusBadge>
                  )}
                  {position.fx_source_ticker && (
                    <span className="text-xs text-muted-foreground">
                      · câmbio {position.fx_source_ticker}
                    </span>
                  )}
                </div>
              ) : (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-medium text-unavailable-foreground">
                    Cotação indisponível
                  </span>
                  {data.indicators.available && (
                    <StatusBadge tone="info">Fundamentos disponíveis sem cotação</StatusBadge>
                  )}
                </div>
              )}
            </div>

            {marketUnavailable && (
              <p role="status" className="text-xs text-muted-foreground">
                Cobertura externa indisponível no momento. A posição observada permanece intacta.
              </p>
            )}
          </div>
        )}
      </SurfaceCard>

      {/* Private Observed Position Section */}
      <section aria-label="Posição observada" className="space-y-2.5">
        <div className="flex items-center gap-1.5">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
            Posição observada
          </h2>
          <ContextualHelp
            label="Sobre a posição observada"
            variant="popover"
            icon="info"
            title="Posição privada vs. mercado público"
          >
            <p>
              A quantidade, o custo aplicado e o peso refletem o último registro privado
              consolidado (MyProfit). Cotações e fundamentos são dados públicos separados e
              consultados sob demanda.
            </p>
          </ContextualHelp>
        </div>

        {hasObservedPosition ? (
          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            <FinancialKpiCard
              label={
                position.valor_atual !== null
                  ? "Valoração observada"
                  : reportedCurrentValue !== null
                    ? "Valor informado pela fonte"
                    : "Valoração observada"
              }
              value={
                position.valor_atual !== null
                  ? formatCurrency(position.valor_atual)
                  : reportedCurrentValue !== null
                    ? formatBrDecimal(reportedCurrentValue)
                    : "Indisponível"
              }
              note={
                position.valor_atual !== null
                  ? investedNum !== null
                    ? `Aplicado: ${formatCurrency(investedNum)}`
                    : `Ref. ${formatBrDate(position.position_date)}`
                  : reportedCurrentValue !== null
                    ? "Valor informado na importação (moeda/valoração não certificada)"
                    : investedNum !== null
                      ? `Aplicado: ${formatCurrency(investedNum)}`
                      : "Sem valoração disponível"
              }
              unavailable={position.valor_atual === null && reportedCurrentValue === null}
              icon={Wallet}
            />
            <FinancialKpiCard
              label="Resultado observado"
              value={
                gain === null
                  ? "Indisponível"
                  : `${isPositive ? "+" : ""}${formatCurrency(gain)}`
              }
              valueClassName={
                gain === null
                  ? undefined
                  : isPositive
                    ? "text-financial-positive"
                    : "text-financial-negative"
              }
              note={
                ganhoPct !== null
                  ? `${formatPercentPtBr(ganhoPct, true)} sobre aplicado`
                  : "Sem base comparável"
              }
              unavailable={gain === null}
              icon={TrendingUp}
            />
            {profile.isExchangeTraded ? (
              <FinancialKpiCard
                label={profile.quantityLabel}
                value={
                  position.quantity_decimal
                    ? formatSmartQuantity(position.quantity_decimal)
                    : quantityNum !== null
                      ? formatSmartQuantity(quantityNum)
                      : "Indisponível"
                }
                note={
                  position.average_price_decimal
                    ? `${profile.averagePriceLabel} (fonte): ${formatBrDecimal(position.average_price_decimal)}`
                    : pm !== null
                      ? `${profile.averagePriceLabel}: ${formatCurrency(pm)}`
                      : `${profile.averagePriceLabel}: —`
                }
                unavailable={quantityNum === null && !position.quantity_decimal}
                icon={Hash}
              />
            ) : (
              <FinancialKpiCard
                label="Valor aplicado"
                value={investedNum !== null ? formatCurrency(investedNum) : "Indisponível"}
                note={`Ref. ${formatBrDate(position.position_date)}`}
                unavailable={investedNum === null}
                icon={Building2}
              />
            )}
            <FinancialKpiCard
              label="Peso na carteira"
              value={position.peso !== null ? formatPercentPtBr(position.peso) : "Indisponível"}
              note={
                position.peso !== null
                  ? `Base em ${formatBrDate(position.position_date)}`
                  : "Aguardando composição elegível"
              }
              unavailable={position.peso === null}
              icon={PieChart}
            />
          </div>
        ) : (
          <StatePanel
            kind="empty"
            title="Sem posição privada ativa"
            description="Não há quantidade ou valor aplicado ativo registrado para este instrumento na carteira observada."
          />
        )}
      </section>

      {/* Internal Section Tabs */}
      <SegmentedTabs
        items={tabs}
        activeId={effectiveTab}
        onChange={(id) => setActiveTab(id as AssetTab)}
        ariaLabel="Seções do ativo"
      />

      {/* TAB 1: VISÃO GERAL (ADAPTIVE BY CLASS) */}
      {effectiveTab === "overview" && (
        <>
          {profile.supportsMarketQuotes ? (
            <div
              className={cn(
                "grid grid-cols-1 gap-5",
                showFundamentalsPanel && "lg:grid-cols-3",
              )}
            >
              {/* Price History */}
              <SurfaceCard
                as="section"
                aria-label="Histórico de preço"
                className={cn("p-5", showFundamentalsPanel && "lg:col-span-2")}
              >
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-semibold text-foreground">Histórico de preço</h2>
                    {data.market_data.available && (
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {data.market_data.provider ?? "Yahoo Finance"} · moeda{" "}
                        {data.market_data.currency ?? "BRL"}
                      </p>
                    )}
                  </div>
                  {data.market_data.available && (history?.length ?? 0) > 0 && (
                    <div className="flex flex-wrap gap-1" role="group" aria-label="Período do gráfico">
                      {CHART_PERIODS.map((p) => (
                        <button
                          key={p}
                          type="button"
                          onClick={() => setChartPeriod(p)}
                          aria-pressed={chartPeriod === p}
                          className={cn(
                            "rounded-md px-2.5 py-1 text-xs font-medium transition-colors",
                            chartPeriod === p
                              ? "bg-accent text-accent-foreground"
                              : "text-muted-foreground hover:bg-muted hover:text-foreground",
                          )}
                        >
                          {p}
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                {data.market_data.available && filteredHistory.length > 0 ? (
                  <>
                    <div className="h-[260px] w-full">
                      <MeasuredChart width="100%" height="100%">
                        <AreaChart
                          data={filteredHistory}
                          margin={{ top: 8, right: 12, left: 4, bottom: 0 }}
                        >
                          <defs>
                            <linearGradient id="assetCloseGradient" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="5%" stopColor={profile.accentColor} stopOpacity={0.26} />
                              <stop offset="95%" stopColor={profile.accentColor} stopOpacity={0} />
                            </linearGradient>
                          </defs>
                          <XAxis
                            dataKey="date"
                            tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                            tickLine={false}
                            axisLine={false}
                            minTickGap={28}
                            tickFormatter={(val: string) => formatBrDate(val)}
                          />
                          <YAxis
                            width={68}
                            domain={["auto", "auto"]}
                            tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                            tickLine={false}
                            axisLine={false}
                            tickFormatter={(val: number) =>
                              `R$ ${val.toLocaleString("pt-BR", {
                                minimumFractionDigits: 2,
                                maximumFractionDigits: 2,
                              })}`
                            }
                          />
                          <RechartsTooltip
                            contentStyle={{
                              backgroundColor: "var(--popover)",
                              borderColor: "var(--border)",
                              borderRadius: "8px",
                              color: "var(--popover-foreground)",
                              fontSize: "12px",
                            }}
                            labelFormatter={(label) => formatBrDate(String(label))}
                            formatter={(value) => [
                              typeof value === "number" ? formatCurrency(value) : "Indisponível",
                              "Fechamento",
                            ]}
                          />
                          <Area
                            type="monotone"
                            dataKey="close"
                            stroke={profile.accentColor}
                            strokeWidth={2}
                            fillOpacity={1}
                            fill="url(#assetCloseGradient)"
                            isAnimationActive={false}
                          />
                        </AreaChart>
                      </MeasuredChart>
                    </div>

                    {latestMarketPoint && (
                      <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                        {[
                          {
                            label: "Abertura",
                            value:
                              latestMarketPoint.open !== null
                                ? formatCurrency(latestMarketPoint.open)
                                : "—",
                          },
                          {
                            label: "Máxima",
                            value:
                              latestMarketPoint.high !== null
                                ? formatCurrency(latestMarketPoint.high)
                                : "—",
                          },
                          {
                            label: "Mínima",
                            value:
                              latestMarketPoint.low !== null
                                ? formatCurrency(latestMarketPoint.low)
                                : "—",
                          },
                          {
                            label: "Volume",
                            value:
                              latestMarketPoint.volume !== null
                                ? latestMarketPoint.volume >= 1e6
                                  ? `${(latestMarketPoint.volume / 1e6).toLocaleString("pt-BR", {
                                      maximumFractionDigits: 2,
                                    })}M`
                                  : latestMarketPoint.volume.toLocaleString("pt-BR")
                                : "—",
                          },
                        ].map((stat) => (
                          <div
                            key={stat.label}
                            className="rounded-lg border border-border-subtle bg-surface/60 px-3 py-2"
                          >
                            <p className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                              {stat.label}
                            </p>
                            <p className="financial-figure mt-0.5 text-sm font-semibold text-foreground">
                              {stat.value}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </>
                ) : (
                  <StatePanel
                    kind="unavailable"
                    title={
                      marketAttempt === 0
                        ? "Histórico de mercado sob demanda"
                        : "Histórico de preços indisponível"
                    }
                    description={
                      marketAttempt === 0
                        ? "As cotações externas são consultadas sob demanda para preservar velocidade e integridade da posição."
                        : "Não há cobertura de série histórica de preços para este instrumento."
                    }
                    action={
                      marketAttempt === 0 ? (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={marketLoading}
                          onClick={triggerMarketRefresh}
                        >
                          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                          Carregar cotações
                        </Button>
                      ) : undefined
                    }
                  />
                )}
              </SurfaceCard>

              {/* Class-Adaptive Indicators */}
              {showFundamentalsPanel && (
                <SurfaceCard as="section" aria-label="Indicadores" className="p-5">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold text-foreground">
                      Indicadores · {profile.label}
                    </h2>
                    <ContextualHelp
                      label="Sobre os indicadores do ativo"
                      variant="popover"
                      icon="help"
                      title="Origem dos indicadores"
                    >
                      <p>
                        Indicadores fundamentalistas vêm de fontes públicas de mercado; o Yield on
                        Cost é calculado sobre sua posição e proventos observados nos últimos 12
                        meses.
                      </p>
                    </ContextualHelp>
                  </div>

                  <div className="divide-y divide-border-subtle">
                    {profile.supportsDividends && (
                      <div className="flex items-center justify-between gap-3 py-2.5 text-xs">
                        <span className="inline-flex items-center gap-1.5 text-muted-foreground">
                          Yield on Cost (12M)
                          <StatusBadge tone="neutral">Posição</StatusBadge>
                        </span>
                        <span className="financial-figure font-semibold text-foreground">
                          {yoc === null ? "Indisponível" : formatPercentPtBr(yoc)}
                        </span>
                      </div>
                    )}

                    {sortedIndicators.length > 0 ? (
                      sortedIndicators.map(([key, value]) => (
                        <div
                          key={key}
                          className="flex items-center justify-between gap-3 py-2.5 text-xs"
                        >
                          <span className="text-muted-foreground">{key}</span>
                          <span className="financial-figure font-medium text-foreground">
                            {String(value)}
                          </span>
                        </div>
                      ))
                    ) : (
                      <p className="py-4 text-xs text-muted-foreground">
                        {marketAttempt === 0
                          ? "Atualize os dados de mercado para consultar indicadores públicos disponíveis."
                          : "Indicadores fundamentalistas indisponíveis para este ativo."}
                      </p>
                    )}
                  </div>
                </SurfaceCard>
              )}
            </div>
          ) : (
            /* Non-Exchange Registered Instruments: FIXED_INCOME, TREASURY, OTHER */
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              <SurfaceCard as="section" aria-label="Registro do instrumento" className="p-5">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-foreground">Registro do instrumento</h2>
                  <StatusBadge tone="neutral">{profile.label}</StatusBadge>
                </div>
                <dl className="divide-y divide-border-subtle text-xs">
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">Identificação registrada</dt>
                    <dd className="font-medium text-foreground">{displayName}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">Classe</dt>
                    <dd className="font-medium text-foreground">{profile.label}</dd>
                  </div>
                  {position.asset_subclass && (
                    <div className="flex items-center justify-between gap-3 py-2.5">
                      <dt className="text-muted-foreground">Subclasse</dt>
                      <dd className="font-medium text-foreground">{position.asset_subclass}</dd>
                    </div>
                  )}
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">Data de referência</dt>
                    <dd className="financial-figure font-medium text-foreground">
                      {formatBrDate(position.position_date)}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">Valor aplicado</dt>
                    <dd className="financial-figure font-medium text-foreground">
                      {investedNum !== null ? formatCurrency(investedNum) : "Indisponível"}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">
                      {position.valor_atual !== null ? "Valoração observada" : "Valor informado pela fonte"}
                    </dt>
                    <dd className="financial-figure font-semibold text-foreground">
                      {position.valor_atual !== null
                        ? formatCurrency(position.valor_atual)
                        : reportedCurrentValue !== null
                          ? formatBrDecimal(reportedCurrentValue)
                          : "Indisponível"}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">Fonte da valoração</dt>
                    <dd className="font-medium text-foreground">
                      {formatValuationSourceLabel(position.valuation_source)}
                    </dd>
                  </div>
                </dl>
              </SurfaceCard>

              <SurfaceCard as="section" aria-label="Características contratuais" className="p-5">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <h2 className="text-sm font-semibold text-foreground">
                      Características contratuais
                    </h2>
                    <ContextualHelp
                      label="Sobre as características contratuais"
                      variant="popover"
                      icon="info"
                      title="Dados contratuais de renda fixa"
                    >
                      <p>
                        Instituição, indexador, taxa, vencimento e liquidez só são exibidos quando
                        comprovados pelo contrato de dados. O FinAnalytics não infere termos
                        contratuais a partir do nome do ativo.
                      </p>
                    </ContextualHelp>
                  </div>
                  <StatusBadge tone="neutral">Aguardando metadados</StatusBadge>
                </div>

                <dl className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  {profile.contractualFields.map((field) => (
                    <div
                      key={field}
                      className="rounded-lg border border-border-subtle bg-surface/50 px-3 py-2.5"
                    >
                      <dt className="text-[11px] font-medium text-muted-foreground">{field}</dt>
                      <dd className="mt-1 text-xs font-medium text-unavailable-foreground">
                        Não informado na fonte
                      </dd>
                    </div>
                  ))}
                </dl>
              </SurfaceCard>
            </div>
          )}
        </>
      )}

      {/* TAB 2: PROVENTOS */}
      {effectiveTab === "dividends" && showDividendsTab && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
            <FinancialKpiCard
              label="Total recebido"
              value={
                dividends?.kpis.total !== null && dividends?.kpis.total !== undefined
                  ? formatCurrency(dividends.kpis.total)
                  : "Indisponível"
              }
              valueClassName={
                dividends?.kpis.total !== null && dividends?.kpis.total !== undefined
                  ? "text-financial-positive"
                  : undefined
              }
              unavailable={dividends?.kpis.total === null || dividends?.kpis.total === undefined}
              note={`${dividendItems.length} ${dividendItems.length === 1 ? "pagamento" : "pagamentos"} registrados`}
            />
            <FinancialKpiCard
              label="Últimos 12 meses"
              value={
                dividends?.kpis.last_12m !== null && dividends?.kpis.last_12m !== undefined
                  ? formatCurrency(dividends.kpis.last_12m)
                  : "Indisponível"
              }
              unavailable={
                dividends?.kpis.last_12m === null || dividends?.kpis.last_12m === undefined
              }
              note={
                dividends?.kpis.last_12m !== null &&
                dividends?.kpis.last_12m !== undefined &&
                dividends.kpis.last_12m > 0
                  ? `Média mensal: ${formatCurrency(dividends.kpis.last_12m / 12)}`
                  : "Agregado em moeda depende de cobertura verificada"
              }
            />
            <FinancialKpiCard
              label="Yield on Cost (12M)"
              value={yoc !== null ? formatPercentPtBr(yoc) : "Indisponível"}
              note="Sobre custo médio observado"
              unavailable={yoc === null}
            />
          </div>

          <SurfaceCard as="section" aria-label="Pagamentos de proventos" className="p-5">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-foreground">Proventos registrados</h2>
              <StatusBadge tone="neutral">Histórico MyProfit</StatusBadge>
            </div>

            {dividendChartData.length >= 2 && (
              <div className="mb-4 h-32 w-full">
                <MeasuredChart width="100%" height="100%" minWidth={1} minHeight={1}>
                  <BarChart data={dividendChartData} margin={{ top: 6, right: 10, left: 0, bottom: 0 }}>
                    <XAxis
                      dataKey="date"
                      tick={{ fill: "var(--muted-foreground)", fontSize: 10 }}
                      tickLine={false}
                      axisLine={false}
                      tickFormatter={(val: string) => formatBrDate(val)}
                    />
                    <YAxis
                      width={52}
                      tick={{ fill: "var(--muted-foreground)", fontSize: 10 }}
                      tickLine={false}
                      axisLine={false}
                      tickFormatter={(val: number) => `R$ ${val.toFixed(0)}`}
                    />
                    <RechartsTooltip
                      contentStyle={{
                        backgroundColor: "var(--popover)",
                        borderColor: "var(--border)",
                        borderRadius: "8px",
                        color: "var(--popover-foreground)",
                        fontSize: "12px",
                      }}
                      labelFormatter={(label) => formatBrDate(String(label))}
                      formatter={(value) => [
                        typeof value === "number" ? formatCurrency(value) : "Indisponível",
                        "Provento",
                      ]}
                    />
                    <Bar
                      dataKey="value"
                      fill="var(--chart-1)"
                      radius={[4, 4, 0, 0]}
                      maxBarSize={36}
                      isAnimationActive={false}
                    />
                  </BarChart>
                </MeasuredChart>
              </div>
            )}

            {dividendItems.length === 0 ? (
              <StatePanel
                kind="empty"
                title="Sem proventos registrados"
                description="Nenhum pagamento de provento consta na fonte observada para este ativo."
              />
            ) : (
              <div className="overflow-x-auto rounded-lg border border-border">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                    <tr>
                      <th className="px-3.5 py-2.5 font-semibold">Data</th>
                      <th className="px-3.5 py-2.5 font-semibold">Tipo</th>
                      <th className="px-3.5 py-2.5 text-right font-semibold">Valor recebido</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {paginatedDividends.map((item, idx) => (
                      <tr key={`${dividendPage}-${idx}`} className="hover:bg-surface/60">
                        <td className="financial-figure px-3.5 py-2.5 text-foreground">
                          {formatBrDate(item.data)}
                        </td>
                        <td className="px-3.5 py-2.5">
                          <StatusBadge tone="neutral">{translateEventType(item.tipo)}</StatusBadge>
                        </td>
                        <td className="financial-figure px-3.5 py-2.5 text-right font-semibold">
                          {item.valor !== null && item.currency !== null ? (
                            <span className="text-financial-positive">
                              {formatCurrency(item.valor)}
                            </span>
                          ) : item.recorded_amount ? (
                            <div className="flex flex-col items-end leading-tight">
                              <span className="text-foreground">
                                {formatBrDecimal(item.recorded_amount)}
                              </span>
                              <span className="text-[10px] font-normal text-muted-foreground">
                                Registrado na fonte (moeda não verificada)
                              </span>
                            </div>
                          ) : (
                            <span className="text-unavailable-foreground">Indisponível</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>

                {dividendItems.length > DIVIDEND_PAGE_SIZE && (
                  <div className="flex items-center justify-between border-t border-border bg-surface/40 px-3.5 py-2.5">
                    <span className="text-xs text-muted-foreground">
                      Página {dividendPage} de {dividendTotalPages}
                    </span>
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={dividendPage === 1}
                        onClick={() => setDividendPage((p) => Math.max(1, p - 1))}
                      >
                        Anterior
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={dividendPage >= dividendTotalPages}
                        onClick={() => setDividendPage((p) => Math.min(dividendTotalPages, p + 1))}
                      >
                        Próxima
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </SurfaceCard>
        </div>
      )}

      {/* TAB 3: HISTÓRICO E FONTE */}
      {effectiveTab === "history" && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <SurfaceCard as="section" aria-label="Marcos históricos" className="p-5">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
              <Calendar className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
              Marcos observados
            </h2>
            {timeline && timeline.length > 0 ? (
              <div className="relative pl-3">
                <div className="absolute bottom-2 left-3 top-2 w-px bg-border" />
                {timeline.map((event, idx) => (
                  <div key={`${event.date}-${idx}`} className="relative py-2.5 pl-6">
                    <div className="absolute left-[-5px] top-3.5 h-2.5 w-2.5 rounded-full bg-brand ring-4 ring-card" />
                    <p className="financial-figure text-[11px] font-medium text-muted-foreground">
                      {formatBrDate(event.date)}
                    </p>
                    <p className="text-sm font-medium text-foreground">{event.title}</p>
                    <p className="text-xs text-muted-foreground">{event.description}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="py-3 text-xs text-muted-foreground">
                Nenhum marco histórico registrado pela fonte para esta posição.
              </p>
            )}
          </SurfaceCard>

          <SurfaceCard as="section" aria-label="Proveniência dos dados" className="p-5">
            <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
              <FileText className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
              Proveniência e cobertura
            </h2>
            <dl className="divide-y divide-border-subtle text-xs">
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Identificador</dt>
                <dd className="font-mono font-medium text-foreground">{displayName}</dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Classe registrada</dt>
                <dd className="font-medium text-foreground">
                  {profile.label} ({position.asset_class})
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Fonte da valoração</dt>
                <dd className="font-medium text-foreground">
                  {formatValuationSourceLabel(position.valuation_source)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Data da posição</dt>
                <dd className="financial-figure font-medium text-foreground">
                  {formatBrDate(position.position_date)}
                </dd>
              </div>
              {profile.supportsMarketQuotes && (
                <>
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">Data da cotação</dt>
                    <dd className="financial-figure font-medium text-foreground">
                      {formatBrDate(position.price_date)}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">Provedor de mercado</dt>
                    <dd className="font-medium text-foreground">
                      {data.market_data.provider ?? (data.market_data.available ? "Yahoo Finance" : "Não consultado")}
                    </dd>
                  </div>
                </>
              )}
              {position.fetched_at && (
                <div className="flex items-center justify-between gap-3 py-2.5">
                  <dt className="text-muted-foreground">Última coleta</dt>
                  <dd className="financial-figure font-medium text-foreground">
                    {formatBrDateTime(position.fetched_at)}
                  </dd>
                </div>
              )}
              {position.fx_source_ticker && (
                <div className="flex items-center justify-between gap-3 py-2.5">
                  <dt className="text-muted-foreground">Câmbio de conversão</dt>
                  <dd className="font-mono font-medium text-foreground">
                    {position.fx_source_ticker}
                  </dd>
                </div>
              )}
            </dl>
          </SurfaceCard>
        </div>
      )}

      {/* Technical Provenance Drawer */}
      <SlideOverDrawer
        open={provenanceOpen}
        onOpenChange={setProvenanceOpen}
        title={`Fonte e metadados · ${displayName}`}
        subtitle="Separação técnica entre posição privada observada e dados públicos de mercado."
      >
        <div className="space-y-4 text-xs">
          <div className="rounded-lg border border-border bg-surface/50 p-3.5">
            <p className="mb-2 flex items-center gap-1.5 font-semibold text-foreground">
              <Clock className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
              Referências temporais
            </p>
            <dl className="space-y-1.5">
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Data da posição privada</dt>
                <dd className="financial-figure font-medium text-foreground">
                  {formatBrDate(position.position_date)}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Data da cotação pública</dt>
                <dd className="financial-figure font-medium text-foreground">
                  {formatBrDate(position.price_date)}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Última coleta registrada</dt>
                <dd className="financial-figure font-medium text-foreground">
                  {formatBrDateTime(position.fetched_at)}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-lg border border-border bg-surface/50 p-3.5">
            <p className="mb-2 font-semibold text-foreground">Códigos técnicos</p>
            <dl className="space-y-1.5">
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">asset_class</dt>
                <dd className="font-mono text-foreground">{position.asset_class}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">asset_subclass</dt>
                <dd className="font-mono text-foreground">{position.asset_subclass || "—"}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">valuation_source</dt>
                <dd className="font-mono text-foreground">{position.valuation_source ?? "null"}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">market_data.available</dt>
                <dd className="font-mono text-foreground">{String(data.market_data.available)}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">indicators.available</dt>
                <dd className="font-mono text-foreground">{String(data.indicators.available)}</dd>
              </div>
            </dl>
          </div>
        </div>
      </SlideOverDrawer>
    </div>
  );
}
