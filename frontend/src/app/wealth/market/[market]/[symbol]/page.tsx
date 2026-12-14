"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  Activity,
  ChevronLeft,
  Info,
  LineChart as LineChartIcon,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import {
  Area,
  AreaChart,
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
import { APIRequestError } from "@/lib/api";
import {
  formatBrDate,
  formatBrDateTime,
  formatBrDecimal,
  translateAvailability,
  translateFreshness,
  translateReason,
} from "@/lib/formatters";
import { fetchPublicAsset, type PublicAssetResponse } from "@/lib/publicAsset";
import { cn, formatCurrency } from "@/lib/utils";

type ErrorKind = "unauthenticated" | "not-admitted" | "invalid" | "unavailable";

export default function PublicAssetPage() {
  const params = useParams<{ market: string; symbol: string }>();
  const market = (params?.market ?? "").toUpperCase();
  const symbol = (params?.symbol ?? "").toUpperCase();
  return <PublicAssetView key={`${market}:${symbol}`} market={market} symbol={symbol} />;
}

function PublicAssetView({ market, symbol }: { market: string; symbol: string }) {
  const router = useRouter();
  const [period, setPeriod] = useState<"1mo" | "3mo">("3mo");
  const [refreshNonce, setRefreshNonce] = useState(0);
  const [data, setData] = useState<PublicAssetResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [errorKind, setErrorKind] = useState<ErrorKind | null>(null);
  const [provenanceOpen, setProvenanceOpen] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const forceRefresh = refreshNonce > 0;
    if (!forceRefresh) setLoading(true);
    setErrorKind(null);

    fetchPublicAsset(market, symbol, {
      period,
      refresh: forceRefresh,
      signal: controller.signal,
    })
      .then((payload) => {
        if (!controller.signal.aborted) {
          setData(payload);
        }
      })
      .catch((caught: unknown) => {
        if (
          controller.signal.aborted ||
          (caught instanceof DOMException && caught.name === "AbortError")
        ) {
          return;
        }
        setData(null);
        if (caught instanceof APIRequestError) {
          if (caught.status === 401 || caught.status === 403) setErrorKind("unauthenticated");
          else if (caught.status === 404) setErrorKind("not-admitted");
          else if (caught.status === 422) setErrorKind("invalid");
          else setErrorKind("unavailable");
        } else {
          setErrorKind("unavailable");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
          setRefreshing(false);
        }
      });

    return () => controller.abort();
  }, [market, symbol, period, refreshNonce]);

  const chartPoints = useMemo(() => {
    if (!data?.history.points) return [];
    return data.history.points
      .map((pt) => {
        const numeric = Number(pt.adjusted_close);
        return Number.isFinite(numeric)
          ? { date: pt.date, close: numeric, raw: pt.adjusted_close }
          : null;
      })
      .filter((pt): pt is { date: string; close: number; raw: string } => pt !== null);
  }, [data]);

  if (loading && !data) {
    return (
      <div className="space-y-5 animate-pulse motion-reduce:animate-none" aria-label="Carregando instrumento público">
        <div className="h-5 w-48 rounded bg-surface" />
        <div className="h-28 rounded-xl border border-border bg-card" />
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((slot) => (
            <div key={slot} className="h-24 rounded-xl border border-border bg-card" />
          ))}
        </div>
        <div className="h-64 rounded-xl border border-border bg-card" />
      </div>
    );
  }

  if (errorKind || !data) {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={() => router.back()}>
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            Voltar
          </Button>
          <Link
            href="/wealth/watchlist"
            className="text-xs font-medium text-muted-foreground hover:text-foreground"
          >
            Ir para Acompanhamento
          </Link>
        </div>

        <StatePanel
          kind={
            errorKind === "not-admitted"
              ? "empty"
              : errorKind === "unauthenticated" || errorKind === "invalid"
                ? "blocked"
                : "error"
          }
          title={
            errorKind === "not-admitted"
              ? `${market}:${symbol} — Instrumento não admitido nesta fonte`
              : errorKind === "unauthenticated"
                ? "Sessão necessária"
                : errorKind === "invalid"
                  ? "Parâmetros de consulta inválidos"
                  : "Consulta pública indisponível"
          }
          description={
            errorKind === "not-admitted"
              ? "A consulta pública está restrita aos ativos da B3 admitidos pelo catálogo atual. Nenhum vínculo externo alternativo foi presumido."
              : errorKind === "unauthenticated"
                ? "Entre na sua conta para consultar instrumentos públicos."
                : "Não foi possível carregar os dados públicos deste ativo agora."
          }
          action={
            errorKind === "unauthenticated" ? (
              <Button asChild variant="outline" size="sm">
                <Link href="/login">Entrar</Link>
              </Button>
            ) : (
              <div className="flex flex-wrap gap-2">
                <Button asChild variant="outline" size="sm">
                  <Link href="/wealth/explore">Voltar para Explorar</Link>
                </Button>
                <Button asChild variant="ghost" size="sm">
                  <Link href="/wealth/watchlist">Acompanhamento</Link>
                </Button>
              </div>
            )
          }
        />
      </div>
    );
  }

  const last = data.history.last_observed;
  const currencyPrefix = data.history.currency === "BRL" ? "R$ " : data.history.currency ? `${data.history.currency} ` : "";

  return (
    <div className="space-y-5">
      {/* Breadcrumb */}
      <nav aria-label="Navegação estrutural" className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
        <Link href="/wealth/market" className="transition-colors hover:text-foreground">
          Mercado
        </Link>
        <span aria-hidden="true">/</span>
        <Link href="/wealth/explore" className="transition-colors hover:text-foreground">
          Explorar
        </Link>
        <span aria-hidden="true">/</span>
        <span className="font-medium text-foreground">
          {data.identity.market}:{data.identity.symbol}
        </span>
      </nav>

      {/* Public Identity Header */}
      <SurfaceCard as="section" aria-label="Identidade do instrumento público" className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-semibold tracking-tight text-foreground">
                {data.identity.symbol}
              </h1>
              <StatusBadge tone="neutral">{data.identity.market}</StatusBadge>
              <StatusBadge tone="info">Consulta pública</StatusBadge>
              <StatusBadge tone="neutral">
                {translateFreshness(data.history.freshness)}
              </StatusBadge>
            </div>
            <p className="text-xs text-muted-foreground">
              Série histórica de fechamento ajustado ({data.provenance.attribution}) · independente
              da sua carteira privada.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <SegmentedTabs
              activeId={period}
              onChange={(id) => setPeriod(id as "1mo" | "3mo")}
              ariaLabel="Período do histórico ajustado"
              items={[
                { id: "1mo", label: "1 mês" },
                { id: "3mo", label: "3 meses" },
              ]}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={refreshing}
              onClick={() => {
                setRefreshing(true);
                setRefreshNonce((n) => n + 1);
              }}
            >
              <RefreshCw
                aria-hidden="true"
                className={cn("h-3.5 w-3.5", refreshing && "animate-spin")}
              />
              {refreshing ? "Atualizando…" : "Atualizar"}
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setProvenanceOpen(true)}
            >
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
              Fonte
            </Button>
          </div>
        </div>
      </SurfaceCard>

      {/* Strict 4-way Separation KPI Strip: Adjusted Close vs Current Quote vs Fundamentals vs Private Position */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <FinancialKpiCard
          label="Último fechamento ajustado"
          value={last ? `${currencyPrefix}${formatBrDecimal(last.adjusted_close)}` : "Indisponível"}
          note={
            last
              ? `Sessão de ${formatBrDate(last.date)} · ${data.history.observed_sessions} pregões`
              : "Sem observação no período"
          }
          unavailable={!last}
          icon={LineChartIcon}
        />
        <FinancialKpiCard
          label="Cotação corrente"
          value="Não disponível"
          note="Fonte restrita a fechamento ajustado histórico"
          unavailable
          icon={Activity}
        />
        <FinancialKpiCard
          label="Fundamentos"
          value="Não vinculados"
          note="Vínculo com emissor não confirmado nesta consulta"
          unavailable
        />
        <FinancialKpiCard
          label="Posição na carteira"
          value="Não incluída"
          note="Consulta pública separada dos seus investimentos"
          unavailable
        />
      </div>

      {/* Adjusted Historical Chart + Technical Indicators */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <SurfaceCard
          as="section"
          aria-label="Histórico de fechamento ajustado"
          className="p-5 lg:col-span-2"
        >
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <h2 className="text-sm font-semibold text-foreground">
                Fechamento ajustado ({period === "1mo" ? "1 mês" : "3 meses"})
              </h2>
              <ContextualHelp
                label="Sobre fechamento ajustado histórico"
                variant="popover"
                icon="info"
                title="Fechamento ajustado vs. cotação em tempo real"
              >
                <p>
                  Os valores exibidos correspondem ao fechamento ajustado por proventos/eventos nas
                  sessões registradas pelo provedor ({data.provenance.attribution}). Eles não
                  substituem cotação em tempo real nem servem para valorar a carteira privada.
                </p>
              </ContextualHelp>
            </div>
            {data.history.known_gaps > 0 && (
              <StatusBadge tone="warning">
                {data.history.known_gaps} lacuna{data.history.known_gaps !== 1 ? "s" : ""} de sessão
              </StatusBadge>
            )}
          </div>

          {data.history.state === "OBSERVED" && chartPoints.length > 0 ? (
            <div className="h-[260px] w-full">
              <MeasuredChart width="100%" height="100%">
                <AreaChart data={chartPoints} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
                  <defs>
                    <linearGradient id="publicAssetGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="var(--brand)" stopOpacity={0.26} />
                      <stop offset="95%" stopColor="var(--brand)" stopOpacity={0} />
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
                      "Fechamento ajustado",
                    ]}
                  />
                  <Area
                    type="monotone"
                    dataKey="close"
                    stroke="var(--brand)"
                    strokeWidth={2}
                    fillOpacity={1}
                    fill="url(#publicAssetGrad)"
                    isAnimationActive={false}
                  />
                </AreaChart>
              </MeasuredChart>
            </div>
          ) : (
            <StatePanel
              kind="unavailable"
              compact
              title="Histórico indisponível no período"
              description={
                data.history.reason
                  ? translateReason(data.history.reason)
                  : "Nenhuma sessão disponível para este instrumento."
              }
            />
          )}
        </SurfaceCard>

        <SurfaceCard as="section" aria-label="Indicadores técnicos" className="p-5">
          <h2 className="mb-3 text-sm font-semibold text-foreground">Indicadores técnicos</h2>
          {data.technical.indicators.length === 0 ? (
            <p className="py-4 text-xs text-muted-foreground">
              Nenhum indicador técnico disponível para as sessões carregadas.
            </p>
          ) : (
            <dl className="divide-y divide-border-subtle text-xs">
              {data.technical.indicators.map((ind) => (
                <div key={ind.key} className="flex items-center justify-between gap-2 py-2.5">
                  <dt className="text-muted-foreground">{ind.label ?? ind.key}</dt>
                  <dd className="financial-figure font-medium text-foreground">
                    {ind.value !== null && ind.value !== undefined
                      ? `${formatBrDecimal(ind.value)}${ind.unit ? ` ${ind.unit}` : ""}`
                      : translateAvailability(ind.state)}
                  </dd>
                </div>
              ))}
            </dl>
          )}
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-border-subtle bg-surface/50 p-3 text-[11px] text-muted-foreground">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
            <span>
              Indicadores meramente informativos. Não constituem recomendação de compra ou venda.
            </span>
          </div>
        </SurfaceCard>
      </div>

      {/* Provenance Drawer */}
      <SlideOverDrawer
        open={provenanceOpen}
        onOpenChange={setProvenanceOpen}
        title={`Fonte pública · ${data.identity.market}:${data.identity.symbol}`}
        subtitle="Metadados técnicos da leitura pública."
      >
        <dl className="divide-y divide-border-subtle text-xs">
          <div className="flex justify-between gap-2 py-2">
            <dt className="text-muted-foreground">Provedor</dt>
            <dd className="font-mono text-foreground">{data.provenance.provider}</dd>
          </div>
          <div className="flex justify-between gap-2 py-2">
            <dt className="text-muted-foreground">Atribuição</dt>
            <dd className="text-foreground">{data.provenance.attribution}</dd>
          </div>
          <div className="flex justify-between gap-2 py-2">
            <dt className="text-muted-foreground">Coletado em</dt>
            <dd className="financial-figure text-foreground">
              {formatBrDateTime(data.provenance.acquired_at)}
            </dd>
          </div>
          <div className="flex justify-between gap-2 py-2">
            <dt className="text-muted-foreground">Base de preço</dt>
            <dd className="font-mono text-foreground">{data.history.price_basis}</dd>
          </div>
          <div className="flex justify-between gap-2 py-2">
            <dt className="text-muted-foreground">Autoridade de valoração</dt>
            <dd className="font-mono text-foreground">
              {data.portfolio_valuation_authority ? "true" : "false"}
            </dd>
          </div>
          <div className="flex justify-between gap-2 py-2">
            <dt className="text-muted-foreground">Contrato</dt>
            <dd className="font-mono text-foreground">{data.contract}</dd>
          </div>
        </dl>
      </SlideOverDrawer>
    </div>
  );
}
