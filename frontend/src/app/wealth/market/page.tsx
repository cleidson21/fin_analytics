"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  CalendarClock,
  ExternalLink,
  FileText,
  Radar as RadarIcon,
  RefreshCw,
} from "lucide-react";
import { Line, LineChart, Tooltip, XAxis, YAxis } from "recharts";

import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";
import {
  formatBrDate,
  formatBrDateTime,
  formatBrDecimal,
  formatIndicatorValue,
  translateAvailability,
  translateFrequency,
  translateFreshness,
  translateReason,
  translateSyncState,
} from "@/lib/formatters";
import { cn } from "@/lib/utils";

type Indicator = { key: string; concept: string; frequency: string; unit: string; source: string };
type Observation = {
  observation_date: string;
  value: string;
  unit: string;
  published_at: string | null;
  retrieved_at: string;
  revision_count: number;
};
type Series = Indicator & {
  series_id: string;
  source_url: string;
  license_id: string;
  period_days: number;
  last_known: Observation | null;
  history: Observation[];
  value_status: string;
  freshness: string;
  availability: string;
  coverage_start: string | null;
  coverage_end: string | null;
  sync_state: string;
  last_success_at: string | null;
  reason: string | null;
  mode: string;
  as_of: string;
};
type RadarEntry = { market: string; symbol: string };
type Radar = {
  identity: RadarEntry;
  state: string;
  reason: string | null;
  last_observed: {
    date: string;
    value: string;
    currency: string;
    price_basis: string;
    source: string;
  } | null;
  history: { date: string; value: string }[];
  price_change: string | null;
  technical: {
    indicators: { indicator: string; parameter: number; value: string | null; state: string }[];
  };
};
type OfficialEvent = {
  id: string;
  version: string;
  category: string;
  title: string;
  reference_date: string | null;
  delivery_date: string;
  publication_date: string | null;
  url: string;
  source: string;
};
type OfficialNews = {
  state: string;
  events?: OfficialEvent[];
  eligible_count?: number;
  returned_count?: number;
  acquired_at?: string;
  coverage?: string;
  instrument_mapping?: string;
};
type DistributionReview = {
  issuer_cnpj: string;
  document_id: string;
  version: string;
  title: string | null;
  document_url: string;
  delivery_date: string | null;
  publication_date: string | null;
  terms_state: string;
  payment_state: string;
};
type AnnouncedAgenda = {
  state: string;
  reason: string;
  announced_events: unknown[];
  review_documents: DistributionReview[];
  coverage?: string;
  acquired_at?: string;
};

const LABELS: Record<string, string> = {
  BCB_SGS_SELIC_TARGET: "Meta Selic",
  BCB_SGS_SELIC_EFFECTIVE: "Selic efetiva",
  BCB_SGS_CDI: "CDI",
  BCB_SGS_IPCA_MONTHLY: "IPCA mensal",
  BCB_SGS_USD_SELL: "USD/BRL (venda)",
};

export default function MarketPage() {
  const { user, token, isLoading } = useAuth();
  const [indicators, setIndicators] = useState<Indicator[]>([]);
  const [key, setKey] = useState("");
  const [days, setDays] = useState(90);
  const [series, setSeries] = useState<Series | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const [radarEntries, setRadarEntries] = useState<RadarEntry[]>([]);
  const [radarSearch, setRadarSearch] = useState("");
  const [radarSelected, setRadarSelected] = useState("");
  const [radar, setRadar] = useState<Radar | null>(null);
  const [radarError, setRadarError] = useState("");
  const [radarRevision, setRadarRevision] = useState(0);
  const [news, setNews] = useState<OfficialNews | null>(null);
  const [newsBusy, setNewsBusy] = useState(false);
  const [newsError, setNewsError] = useState("");
  const [agenda, setAgenda] = useState<AnnouncedAgenda | null>(null);
  const [agendaBusy, setAgendaBusy] = useState(false);
  const [agendaError, setAgendaError] = useState("");

  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    requestFromAPI<RadarEntry[]>("/watchlist", { signal: controller.signal })
      .then((items) => {
        if (controller.signal.aborted) return;
        setRadarEntries(items);
      })
      .catch(() => {
        if (!controller.signal.aborted) setRadarError("Lista de acompanhamento indisponível.");
      });
    return () => controller.abort();
  }, [user, token]);

  useEffect(() => {
    if (!user || !token || !radarSelected) {
      setRadar(null);
      return;
    }
    const entry = radarEntries.find((item) => `${item.market}:${item.symbol}` === radarSelected);
    if (!entry) {
      setRadar(null);
      return;
    }
    const controller = new AbortController();
    requestFromAPI<Radar>(
      `/market/radar/${entry.market}/${encodeURIComponent(entry.symbol)}${radarRevision ? "?refresh=true" : ""}`,
      { signal: controller.signal },
    )
      .then((item) => {
        if (!controller.signal.aborted) {
          setRadar(item);
          setRadarError("");
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setRadar(null);
          setRadarError("Radar indisponível para este ativo.");
        }
      });
    return () => controller.abort();
  }, [user, token, radarSelected, radarEntries, radarRevision]);

  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    requestFromAPI<Indicator[]>("/market/indicators", { signal: controller.signal })
      .then((items) => {
        if (controller.signal.aborted) return;
        setIndicators(items);
        setKey((old) => old || items[0]?.key || "");
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Catálogo de indicadores indisponível.");
      });
    return () => controller.abort();
  }, [user, token]);

  const load = useCallback(
    async (signal: AbortSignal) => {
      try {
        const item = await requestFromAPI<Series>(
          `/market/indicators/${encodeURIComponent(key)}?days=${days}`,
          { signal },
        );
        if (!signal.aborted) {
          setSeries(item);
          setError("");
        }
      } catch {
        if (!signal.aborted) {
          setSeries(null);
          setError("Série indisponível. Verifique a sessão e tente novamente.");
        }
      }
    },
    [key, days],
  );

  useEffect(() => {
    if (!user || !token || !key) return;
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [user, token, key, revision, load]);

  async function refresh() {
    if (!key || busy) return;
    setBusy(true);
    setError("");
    try {
      await requestFromAPI(`/market/indicators/${encodeURIComponent(key)}/refresh`, {
        method: "POST",
      });
      setRevision((value) => value + 1);
    } catch {
      setError("Atualização pública indisponível; observações anteriores foram preservadas.");
    } finally {
      setBusy(false);
    }
  }

  async function loadOfficialNews() {
    if (newsBusy) return;
    setNewsBusy(true);
    setNewsError("");
    try {
      setNews(await requestFromAPI<OfficialNews>("/market/news/cvm"));
    } catch {
      setNews(null);
      setNewsError("Índice de documentos CVM indisponível.");
    } finally {
      setNewsBusy(false);
    }
  }

  async function loadAnnouncedAgenda() {
    if (agendaBusy) return;
    setAgendaBusy(true);
    setAgendaError("");
    try {
      setAgenda(await requestFromAPI<AnnouncedAgenda>("/market/announced-distributions/cvm"));
    } catch {
      setAgenda(null);
      setAgendaError("Agenda oficial indisponível.");
    } finally {
      setAgendaBusy(false);
    }
  }

  if (!isLoading && (!user || !token)) {
    return (
      <div className="space-y-4">
        <h1 className="sr-only">Mercado</h1>
        <StatePanel
          kind="blocked"
          title="Sessão necessária"
          description="Entre na sua conta para consultar indicadores macroeconômicos, radar e documentos CVM."
          action={
            <Button asChild size="sm">
              <Link href="/login">Entrar para consultar Mercado</Link>
            </Button>
          }
        />
      </div>
    );
  }

  const points =
    series?.history.map((item) => ({
      date: formatBrDate(item.observation_date),
      value: Number(item.value),
    })) ?? [];

  return (
    <div className="space-y-5">
      <h1 className="sr-only">Mercado</h1>

      {/* SECTION 1: Macroeconomic Indicators (BCB/SGS) */}
      <SurfaceCard as="section" aria-label="Indicadores macroeconômicos BCB/SGS">
        <SurfaceCardHeader>
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-brand" aria-hidden="true" />
            <SurfaceCardEyebrow>Indicadores macroeconômicos</SurfaceCardEyebrow>
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre indicadores macroeconômicos do BCB"
              title="Indicadores públicos BCB/SGS"
              technicalNote={
                series
                  ? `${series.source} · SGS ${series.series_id} · ${series.availability} · ${series.freshness} · ${series.sync_state}`
                  : undefined
              }
            >
              <p>
                Séries públicas do Banco Central do Brasil (SGS), independentes da carteira.
                Lacunas entre datas não são interpoladas.
              </p>
              <p>
                <strong>Sincronização concluída</strong> indica sucesso na consulta técnica, mas não
                comprova automaticamente a atualidade econômica da série.
              </p>
            </ContextualHelp>
          </div>
          <Button
            variant="outline"
            size="sm"
            disabled={!key || busy}
            onClick={() => void refresh()}
          >
            <RefreshCw
              aria-hidden="true"
              className={cn("h-3.5 w-3.5", busy && "animate-spin")}
            />
            {busy ? "Atualizando…" : "Atualizar pelo BCB"}
          </Button>
        </SurfaceCardHeader>

        <SurfaceCardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-[1.5fr_1fr]">
            <div>
              <FieldLabel htmlFor="market-indicator">Indicador</FieldLabel>
              <Select
                id="market-indicator"
                value={key}
                onChange={(event) => setKey(event.target.value)}
                disabled={indicators.length === 0}
              >
                {indicators.length === 0 && <option value="">Nenhum indicador carregado</option>}
                {indicators.map((item) => (
                  <option key={item.key} value={item.key}>
                    {LABELS[item.key] ?? item.concept}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <FieldLabel htmlFor="market-days">Período</FieldLabel>
              <Select
                id="market-days"
                value={String(days)}
                onChange={(event) => setDays(Number(event.target.value))}
              >
                {[30, 90, 365, 730].map((value) => (
                  <option key={value} value={value}>
                    {value} dias
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {error && (
            <p role="alert" className="text-xs font-medium text-destructive">
              {error}
            </p>
          )}

          {series && (
            <div className="space-y-4">
              <div
                aria-label="Última observação conhecida"
                className="flex flex-col gap-3 rounded-xl border border-border-subtle bg-surface/60 p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-sm font-semibold text-foreground">
                      {LABELS[series.key] ?? series.concept}
                    </h2>
                    <StatusBadge
                      tone={series.availability === "AVAILABLE" ? "positive" : "warning"}
                    >
                      {translateAvailability(series.availability)}
                    </StatusBadge>
                    <StatusBadge tone="neutral">{translateFrequency(series.frequency)}</StatusBadge>
                  </div>
                  <p className="financial-figure text-2xl font-semibold tracking-tight text-foreground">
                    {series.last_known
                      ? formatIndicatorValue(series.last_known.value, series.unit)
                      : "Sem observação"}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Referente a{" "}
                    {series.last_known
                      ? formatBrDate(series.last_known.observation_date)
                      : "data indisponível"}
                    . Não representa cotação atual.
                  </p>
                </div>

                <div className="space-y-1 text-xs text-muted-foreground sm:text-right">
                  <p>
                    <strong className="text-foreground">{series.source}</strong> · SGS{" "}
                    {series.series_id}
                  </p>
                  <p>
                    {translateFreshness(series.freshness)} · {translateSyncState(series.sync_state)}
                  </p>
                  <p>
                    Cobertura: {formatBrDate(series.coverage_start)} a{" "}
                    {formatBrDate(series.coverage_end)}
                  </p>
                </div>
              </div>

              {points.length > 0 ? (
                <div aria-label="Histórico do indicador" className="pt-1">
                  <MeasuredChart width="100%" height={230}>
                    <LineChart data={points}>
                      <XAxis
                        dataKey="date"
                        minTickGap={28}
                        tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <YAxis
                        domain={["auto", "auto"]}
                        tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "var(--popover)",
                          borderColor: "var(--border)",
                          borderRadius: "8px",
                          color: "var(--popover-foreground)",
                        }}
                      />
                      <Line
                        type="monotone"
                        dataKey="value"
                        stroke="var(--chart-1)"
                        strokeWidth={2}
                        dot={false}
                        connectNulls={false}
                      />
                    </LineChart>
                  </MeasuredChart>
                </div>
              ) : (
                <p role="status" className="text-xs text-muted-foreground">
                  Nenhuma observação no período escolhido. Lacunas não são preenchidas.
                </p>
              )}

              <CollapsibleSection
                title="Proveniência e revisões"
                subtitle={`Licença ${series.license_id} · consultado em ${formatBrDateTime(series.as_of)}`}
              >
                <div className="space-y-2 text-xs text-muted-foreground">
                  <p>
                    Última aquisição bem-sucedida: {formatBrDateTime(series.last_success_at)}.
                    Datas de aquisição e publicação não são equivalentes à data econômica.
                  </p>
                  {series.history.length > 0 && (
                    <ul className="max-h-44 space-y-1 overflow-auto font-mono text-[11px]">
                      {series.history.map((item) => (
                        <li key={item.observation_date}>
                          {formatBrDate(item.observation_date)}:{" "}
                          {formatIndicatorValue(item.value, item.unit)} · adquirido{" "}
                          {formatBrDateTime(item.retrieved_at)} · revisões: {item.revision_count}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </CollapsibleSection>
            </div>
          )}
        </SurfaceCardContent>
      </SurfaceCard>

      {/* SECTION 2: Asset Radar (from Acompanhamento) */}
      <SurfaceCard as="section" aria-label="Radar de acompanhamento">
        <SurfaceCardHeader>
          <div className="flex items-center gap-2">
            <RadarIcon className="h-4 w-4 text-info-foreground" aria-hidden="true" />
            <SurfaceCardEyebrow>Radar da lista</SurfaceCardEyebrow>
            <ContextualHelp
              variant="tooltip"
              label="Sobre o radar de acompanhamento"
            >
              <p>
                A pesquisa filtra apenas sua lista de acompanhamento local. Nenhuma consulta
                externa é feita até selecionar um ativo. Sem sinais de compra ou venda.
              </p>
            </ContextualHelp>
          </div>
          <Button
            variant="outline"
            size="sm"
            disabled={!radarSelected}
            onClick={() => setRadarRevision((value) => value + 1)}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Atualizar ativo
          </Button>
        </SurfaceCardHeader>

        <SurfaceCardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <FieldLabel htmlFor="radar-search">Filtrar acompanhamento</FieldLabel>
              <Input
                id="radar-search"
                value={radarSearch}
                onChange={(event) => setRadarSearch(event.target.value)}
                placeholder="Ex.: B3:PETR4"
              />
            </div>
            <div>
              <FieldLabel htmlFor="radar-asset">Ativo</FieldLabel>
              <Select
                id="radar-asset"
                value={radarSelected}
                onChange={(event) => {
                  setRadarSelected(event.target.value);
                  setRadarRevision(0);
                }}
              >
                <option value="">Selecione um ativo</option>
                {radarEntries
                  .filter((item) =>
                    `${item.market}:${item.symbol}`.includes(radarSearch.trim().toUpperCase()),
                  )
                  .map((item) => (
                    <option
                      key={`${item.market}:${item.symbol}`}
                      value={`${item.market}:${item.symbol}`}
                    >
                      {item.market} · {item.symbol}
                    </option>
                  ))}
              </Select>
            </div>
          </div>

          {radarError && (
            <p role="alert" className="text-xs font-medium text-destructive">
              {radarError}
            </p>
          )}

          {radarSelected && !radar && !radarError && (
            <p role="status" className="text-xs text-muted-foreground">
              Carregando radar…
            </p>
          )}

          {radar && (
            <div className="space-y-3 rounded-xl border border-border-subtle bg-surface/60 p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold text-foreground">
                  {radar.identity.market} · {radar.identity.symbol}
                </span>
                <div className="flex items-center gap-1.5">
                  <StatusBadge tone={radar.last_observed ? "positive" : "unavailable"}>
                    {translateAvailability(radar.state)}
                  </StatusBadge>
                  {(radar.reason || radar.state) && (
                    <ContextualHelp
                      variant="popover"
                      icon="info"
                      label="Detalhes técnicos do radar"
                      title="Situação da fonte"
                      technicalNote={radar.reason ?? radar.state}
                    >
                      <p>{translateReason(radar.reason ?? radar.state)}</p>
                    </ContextualHelp>
                  )}
                </div>
              </div>

              {radar.last_observed ? (
                <div className="space-y-1">
                  <p className="financial-figure text-base font-semibold text-foreground">
                    {formatBrDecimal(radar.last_observed.value)} {radar.last_observed.currency}
                  </p>
                  <p className="text-muted-foreground">
                    Fechamento ajustado em {formatBrDate(radar.last_observed.date)} · Fonte:
                    brapi.dev
                  </p>
                </div>
              ) : (
                <p role="status" className="text-muted-foreground">
                  Preços e indicadores indisponíveis: {translateReason(radar.reason ?? radar.state)}
                  {radar.reason ? ` (${radar.reason})` : ""}
                </p>
              )}

              {radar.price_change !== null && (
                <p className="financial-figure text-foreground">
                  Variação entre as duas últimas observações: {formatBrDecimal(radar.price_change)}%
                </p>
              )}

              {radar.technical.indicators.length > 0 && (
                <div className="flex flex-wrap gap-2 pt-1">
                  {radar.technical.indicators.map((item) => (
                    <span
                      key={`${item.indicator}${item.parameter}`}
                      className="financial-figure rounded-lg border border-border bg-card px-2.5 py-1 text-xs text-foreground"
                    >
                      {item.indicator} {item.parameter}:{" "}
                      <strong>
                        {item.value ? formatBrDecimal(item.value) : translateAvailability(item.state)}
                      </strong>
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}
        </SurfaceCardContent>
      </SurfaceCard>

      {/* SECTION 3: Official CVM Documents & Announced Distributions */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <SurfaceCard as="section" aria-label="Documentos oficiais CVM">
          <SurfaceCardHeader>
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
              <SurfaceCardEyebrow>Documentos oficiais CVM</SurfaceCardEyebrow>
              <ContextualHelp
                variant="popover"
                icon="info"
                label="Sobre os documentos oficiais da CVM"
                title="Índice IPE CVM"
              >
                <p>
                  Fatos relevantes, comunicados e avisos do índice oficial da CVM. A identidade com
                  ticker ainda não está confirmada; nenhum documento é tratado como pagamento ou
                  recomendação.
                </p>
              </ContextualHelp>
            </div>
            <Button
              variant="outline"
              size="sm"
              disabled={newsBusy}
              onClick={() => void loadOfficialNews()}
            >
              {newsBusy ? "Consultando…" : "Consultar índice CVM"}
            </Button>
          </SurfaceCardHeader>

          <SurfaceCardContent className="space-y-3">
            {newsError && (
              <p role="alert" className="text-xs font-medium text-destructive">
                {newsError}
              </p>
            )}

            {!news && !newsError && (
              <p className="text-xs text-muted-foreground">
                Consulte sob demanda os comunicados e fatos relevantes publicados na CVM.
              </p>
            )}

            {news?.state === "UNAVAILABLE" && (
              <StatePanel
                kind="unavailable"
                compact
                title="Documentos indisponíveis na fonte."
                description="Não há índice oficial disponível nesta consulta."
              />
            )}

            {news?.state === "AVAILABLE" && (
              <div className="space-y-3">
                <p className="text-xs text-muted-foreground">
                  {news.returned_count} exibidos de {news.eligible_count} elegíveis · consultado em{" "}
                  {formatBrDateTime(news.acquired_at)}
                </p>
                <ul className="max-h-80 divide-y divide-border-subtle overflow-auto rounded-lg border border-border">
                  {news.events?.map((item) => (
                    <li key={item.id} className="space-y-1 p-3 text-xs">
                      <a
                        href={item.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-foreground underline underline-offset-4 hover:text-brand"
                      >
                        <span>{item.title}</span>
                        <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                      </a>
                      <p className="text-muted-foreground">
                        {item.category} · entrega {formatBrDate(item.delivery_date)} · publicação{" "}
                        {item.publication_date ? formatBrDate(item.publication_date) : "não comprovada"}{" "}
                        · v{item.version}
                      </p>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </SurfaceCardContent>
        </SurfaceCard>

        <SurfaceCard
          as="section"
          id="agenda-proventos"
          aria-label="Agenda de proventos anunciados"
        >
          <SurfaceCardHeader>
            <div className="flex items-center gap-2">
              <CalendarClock className="h-4 w-4 text-warning-foreground" aria-hidden="true" />
              <SurfaceCardEyebrow>Agenda de proventos anunciados</SurfaceCardEyebrow>
              <ContextualHelp
                variant="popover"
                icon="info"
                label="Sobre a agenda oficial de proventos"
                title="Anúncios oficiais vs. pagos"
              >
                <p>
                  Somente anúncios oficiais com valor, moeda e datas comprovados entram na agenda.
                  Documentos para revisão ficam separados dos pagamentos realizados em Proventos.
                </p>
              </ContextualHelp>
            </div>
            <Button
              variant="outline"
              size="sm"
              disabled={agendaBusy}
              onClick={() => void loadAnnouncedAgenda()}
            >
              {agendaBusy ? "Consultando…" : "Consultar avisos oficiais"}
            </Button>
          </SurfaceCardHeader>

          <SurfaceCardContent className="space-y-3">
            {agendaError && (
              <p role="alert" className="text-xs font-medium text-destructive">
                {agendaError}
              </p>
            )}

            {!agenda && !agendaError && (
              <p className="text-xs text-muted-foreground">
                Consulte sob demanda avisos aos acionistas separados dos pagamentos realizados em{" "}
                <Link href="/wealth/dividends" className="font-medium text-brand hover:underline">
                  Proventos
                </Link>
                .
              </p>
            )}

            {agenda && (
              <div className="space-y-3 text-xs">
                <div className="space-y-1 rounded-lg border border-border-subtle bg-surface/60 p-3">
                  <p role="status" className="font-medium text-foreground">
                    Eventos anunciados elegíveis: {agenda.announced_events.length}.{" "}
                    {agenda.state === "SOURCE_UNAVAILABLE"
                      ? "Fonte indisponível."
                      : "Termos financeiros ainda não comprovados nos metadados da CVM."}
                  </p>
                  <p className="text-muted-foreground">
                    Documentos para revisão: {agenda.review_documents.length}. Nenhum deles é
                    tratado como pagamento ou receita futura comprovada.
                  </p>
                </div>

                {agenda.review_documents.length > 0 && (
                  <ul className="max-h-72 divide-y divide-border-subtle overflow-auto rounded-lg border border-border">
                    {agenda.review_documents.map((item) => (
                      <li
                        key={`${item.issuer_cnpj}:${item.document_id}:${item.version}`}
                        className="space-y-1 p-3"
                      >
                        <a
                          href={item.document_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 font-medium text-foreground underline underline-offset-4 hover:text-brand"
                        >
                          <span>{item.title ?? "Aviso aos Acionistas"}</span>
                          <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                        </a>
                        <p className="text-muted-foreground">
                          Emissor {item.issuer_cnpj} · entrega{" "}
                          {item.delivery_date ? formatBrDate(item.delivery_date) : "não comprovada"}{" "}
                          · v{item.version}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </SurfaceCardContent>
        </SurfaceCard>
      </div>
    </div>
  );
}
