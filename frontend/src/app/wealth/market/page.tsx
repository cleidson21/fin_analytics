"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Line, LineChart, Tooltip, XAxis, YAxis } from "recharts";
import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

type Indicator = { key: string; concept: string; frequency: string; unit: string; source: string };
type Observation = { observation_date: string; value: string; unit: string; published_at: string | null;
  retrieved_at: string; revision_count: number };
type Series = Indicator & { series_id: string; source_url: string; license_id: string; period_days: number;
  last_known: Observation | null; history: Observation[]; value_status: string; freshness: string;
  availability: string; coverage_start: string | null; coverage_end: string | null;
  sync_state: string; last_success_at: string | null; reason: string | null; mode: string; as_of: string };
type RadarEntry = { market: string; symbol: string };
type Radar = { identity: RadarEntry; state: string; reason: string | null;
  last_observed: { date: string; value: string; currency: string; price_basis: string; source: string } | null;
  history: { date: string; value: string }[]; price_change: string | null;
  technical: { indicators: { indicator: string; parameter: number; value: string | null; state: string }[] } };
type OfficialEvent = { id: string; version: string; category: string; title: string;
  reference_date: string | null; delivery_date: string; publication_date: string | null;
  url: string; source: string };
type OfficialNews = { state: string; events?: OfficialEvent[]; eligible_count?: number;
  returned_count?: number; acquired_at?: string; coverage?: string; instrument_mapping?: string };
type DistributionReview = { issuer_cnpj: string; document_id: string; version: string;
  title: string | null; document_url: string; delivery_date: string | null;
  publication_date: string | null; terms_state: string; payment_state: string };
type AnnouncedAgenda = { state: string; reason: string; announced_events: unknown[];
  review_documents: DistributionReview[]; coverage?: string; acquired_at?: string };

const labels: Record<string, string> = {
  BCB_SGS_SELIC_TARGET: "Meta Selic", BCB_SGS_SELIC_EFFECTIVE: "Selic efetiva",
  BCB_SGS_CDI: "CDI", BCB_SGS_IPCA_MONTHLY: "IPCA mensal", BCB_SGS_USD_SELL: "USD/BRL (venda)",
};
const input = "rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground";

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
    requestFromAPI<RadarEntry[]>("/watchlist", { signal: controller.signal }).then((items) => {
      if (controller.signal.aborted) return;
      setRadarEntries(items);
    }).catch(() => { if (!controller.signal.aborted) setRadarError("Watchlist indisponível."); });
    return () => controller.abort();
  }, [user, token]);

  useEffect(() => {
    if (!user || !token || !radarSelected) { setRadar(null); return; }
    const entry = radarEntries.find((item) => `${item.market}:${item.symbol}` === radarSelected);
    if (!entry) { setRadar(null); return; }
    const controller = new AbortController();
    requestFromAPI<Radar>(`/market/radar/${entry.market}/${encodeURIComponent(entry.symbol)}${radarRevision ? "?refresh=true" : ""}`,
      { signal: controller.signal }).then((item) => {
        if (!controller.signal.aborted) { setRadar(item); setRadarError(""); }
      }).catch(() => {
        if (!controller.signal.aborted) { setRadar(null); setRadarError("Radar indisponível para este ativo."); }
      });
    return () => controller.abort();
  }, [user, token, radarSelected, radarEntries, radarRevision]);

  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    requestFromAPI<Indicator[]>("/market/indicators", { signal: controller.signal }).then((items) => {
      if (controller.signal.aborted) return;
      setIndicators(items);
      setKey((old) => old || items[0]?.key || "");
    }).catch(() => { if (!controller.signal.aborted) setError("Catálogo Market indisponível."); });
    return () => controller.abort();
  }, [user, token]);

  const load = useCallback(async (signal: AbortSignal) => {
    try {
      const item = await requestFromAPI<Series>(`/market/indicators/${encodeURIComponent(key)}?days=${days}`, { signal });
      if (!signal.aborted) { setSeries(item); setError(""); }
    } catch {
      if (!signal.aborted) { setSeries(null); setError("Série indisponível. Verifique a sessão e tente novamente."); }
    }
  }, [key, days]);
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
      await requestFromAPI(`/market/indicators/${encodeURIComponent(key)}/refresh`, { method: "POST" });
      setRevision((value) => value + 1);
    } catch {
      setError("Atualização pública indisponível; observações anteriores foram preservadas.");
    } finally { setBusy(false); }
  }

  async function loadOfficialNews() {
    if (newsBusy) return;
    setNewsBusy(true); setNewsError("");
    try { setNews(await requestFromAPI<OfficialNews>("/market/news/cvm")); }
    catch { setNews(null); setNewsError("Índice de documentos CVM indisponível."); }
    finally { setNewsBusy(false); }
  }

  async function loadAnnouncedAgenda() {
    if (agendaBusy) return;
    setAgendaBusy(true); setAgendaError("");
    try { setAgenda(await requestFromAPI<AnnouncedAgenda>("/market/announced-distributions/cvm")); }
    catch { setAgenda(null); setAgendaError("Agenda oficial indisponível."); }
    finally { setAgendaBusy(false); }
  }

  if (!isLoading && (!user || !token)) return <PageLayout title="Market"><Button asChild><Link href="/login">Entrar para consultar Market</Link></Button></PageLayout>;
  const points = series?.history.map((item) => ({ date: item.observation_date, value: Number(item.value) })) ?? [];
  return <PageLayout title="Market" subtitle="Indicadores macroeconômicos do BCB/SGS, independentes da carteira e da IA">
    <div className="space-y-5 pb-8">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-sm">Indicador
          <select className={input} value={key} onChange={(event) => setKey(event.target.value)}>
            {indicators.map((item) => <option key={item.key} value={item.key}>{labels[item.key] ?? item.concept}</option>)}
          </select></label>
        <label className="flex flex-col gap-1 text-sm">Período
          <select className={input} value={days} onChange={(event) => setDays(Number(event.target.value))}>
            {[30, 90, 365, 730].map((value) => <option key={value} value={value}>{value} dias</option>)}
          </select></label>
        <Button variant="outline" disabled={!key || busy} onClick={() => void refresh()}>{busy ? "Atualizando…" : "Atualizar pelo BCB"}</Button>
      </div>
      {error && <p role="alert">{error}</p>}
      {series && <>
        <section className="rounded-xl border border-border bg-card p-4" aria-label="Última observação conhecida">
          <h2 className="text-lg font-semibold">{labels[series.key] ?? series.concept}</h2>
          <p className="mt-2 text-2xl font-semibold">{series.last_known ? `${series.last_known.value} ${series.unit}` : "Sem observação"}</p>
          <p className="text-sm text-muted-foreground">Última observação conhecida, referente a {series.last_known?.observation_date ?? "data indisponível"}. Não representa cotação atual.</p>
          <p className="text-sm text-muted-foreground">Periodicidade: {series.frequency} · Estado: {series.availability} · Freshness: {series.freshness} · Sincronização: {series.sync_state}</p>
          <p className="text-sm text-muted-foreground">Cobertura: {series.coverage_start ?? "—"} a {series.coverage_end ?? "—"} · Última aquisição bem-sucedida: {series.last_success_at ?? "—"}</p>
          <p className="text-sm text-muted-foreground">Fonte: {series.source} · Série SGS {series.series_id} · Licença {series.license_id}</p>
        </section>
        {points.length > 0 ? <section className="rounded-xl border border-border bg-card p-4" aria-label="Histórico do indicador">
          <h2 className="mb-3 text-lg font-semibold">Histórico observado</h2>
          <MeasuredChart width="100%" height={260}><LineChart data={points}>
            <XAxis dataKey="date" minTickGap={28} /><YAxis domain={["auto", "auto"]} />
            <Tooltip /><Line type="monotone" dataKey="value" stroke="var(--chart-1)" dot={false} connectNulls={false} />
          </LineChart></MeasuredChart>
        </section> : <p role="status">Nenhuma observação no período escolhido. Lacunas não são preenchidas.</p>}
        <details className="rounded-xl border border-border bg-card p-4 text-sm"><summary className="cursor-pointer font-semibold">Proveniência e revisões</summary>
          <p>Dados consultados em {series.as_of}. Observações históricas são exibidas conforme o estado conhecido agora; datas de aquisição e publicação não são equivalentes à data econômica.</p>
          <ul className="mt-2 max-h-48 overflow-auto">{series.history.map((item) => <li key={item.observation_date}>{item.observation_date}: {item.value} {item.unit} · adquirido em {item.retrieved_at} · publicado em {item.published_at ?? "data não comprovada"} · revisões: {item.revision_count}</li>)}</ul>
        </details>
      </>}
      <section className="rounded-xl border border-border bg-card p-4" aria-label="Market Radar">
        <h2 className="text-lg font-semibold">Market Radar</h2>
        <p className="text-sm text-muted-foreground">Selecione um ativo da sua Watchlist. A pesquisa é local à lista e não consulta fornecedores.</p>
        <div className="mt-3 flex flex-wrap gap-3">
          <label className="flex flex-col gap-1 text-sm">Pesquisar na Watchlist
            <input className={input} value={radarSearch} onChange={(event) => setRadarSearch(event.target.value)} />
          </label>
          <label className="flex flex-col gap-1 text-sm">Ativo
            <select className={input} value={radarSelected} onChange={(event) => { setRadarSelected(event.target.value); setRadarRevision(0); }}>
              <option value="">Selecione</option>
              {radarEntries.filter((item) => `${item.market}:${item.symbol}`.includes(radarSearch.trim().toUpperCase()))
                .map((item) => <option key={`${item.market}:${item.symbol}`} value={`${item.market}:${item.symbol}`}>{item.market} · {item.symbol}</option>)}
            </select>
          </label>
          <Button asChild variant="outline"><Link href="/wealth/watchlist">Gerenciar Watchlist</Link></Button>
          <Button asChild variant="outline"><Link href="/wealth/explore">Comparar no Explore</Link></Button>
          <Button variant="outline" disabled={!radarSelected} onClick={() => setRadarRevision((value) => value + 1)}>Atualizar ativo selecionado</Button>
        </div>
        {radarError && <p role="alert" className="mt-3">{radarError}</p>}
        {radarSelected && !radar && !radarError && <p role="status" className="mt-3">Carregando Radar…</p>}
        {radar && <div className="mt-3 space-y-2 text-sm">
          <p>{radar.identity.market} · {radar.identity.symbol} · Estado: {radar.state}</p>
          {radar.last_observed ? <p>Último fechamento ajustado observado: {radar.last_observed.value} {radar.last_observed.currency} em {radar.last_observed.date} · {radar.last_observed.price_basis} · Fonte: brapi.dev</p>
            : <p role="status">Preços, histórico e indicadores indisponíveis: {radar.reason ?? radar.state}.</p>}
          {radar.price_change !== null && <p>Variação entre as duas últimas observações comparáveis: {radar.price_change}%</p>}
          {radar.technical.indicators.length > 0 && <ul>{radar.technical.indicators.map((item) =>
            <li key={`${item.indicator}${item.parameter}`}>{item.indicator} {item.parameter}: {item.value ?? item.state}</li>)}</ul>}
        </div>}
      </section>
      <section className="rounded-xl border border-border bg-card p-4" aria-label="Documentos oficiais CVM">
        <h2 className="text-lg font-semibold">Documentos oficiais CVM</h2>
        <p className="text-sm text-muted-foreground">Fatos relevantes, comunicados e avisos de uma companhia pública demonstrativa. Identidade com ticker ainda não confirmada. Metadados do IPE de 2026; nenhum documento é tratado como pagamento realizado ou recomendação.</p>
        <Button className="mt-3" variant="outline" disabled={newsBusy} onClick={() => void loadOfficialNews()}>{newsBusy ? "Consultando…" : "Consultar índice CVM"}</Button>
        {newsError && <p role="alert">{newsError}</p>}
        {news?.state === "UNAVAILABLE" && <p role="status">Documentos indisponíveis na fonte.</p>}
        {news?.state === "AVAILABLE" && <>
          <p className="mt-2 text-sm">{news.returned_count} documentos exibidos de {news.eligible_count} elegíveis · {news.coverage} · aquisição {news.acquired_at}</p>
          <ul className="mt-3 max-h-96 space-y-3 overflow-auto text-sm">{news.events?.map((item) => <li key={item.id} className="border-t border-border pt-2">
            <a href={item.url} target="_blank" rel="noopener noreferrer" className="font-medium underline">{item.title}</a>
            <p>{item.category} · entrega CVM {item.delivery_date} · publicação {item.publication_date ?? "não comprovada"} · referência {item.reference_date ?? "não informada"} · versão {item.version} · {item.source}</p>
          </li>)}</ul>
        </>}
      </section>
      <section className="rounded-xl border border-border bg-card p-4" aria-label="Agenda de proventos anunciados">
        <h2 className="text-lg font-semibold">Agenda de proventos anunciados</h2>
        <p className="text-sm text-muted-foreground">Somente anúncios oficiais com valor, moeda e datas comprovados entram na agenda. Documentos para revisão permanecem separados de pagamentos realizados.</p>
        <Button className="mt-3" variant="outline" disabled={agendaBusy} onClick={() => void loadAnnouncedAgenda()}>{agendaBusy ? "Consultando…" : "Consultar avisos oficiais"}</Button>
        {agendaError && <p role="alert">{agendaError}</p>}
        {agenda && <div className="mt-3 space-y-2 text-sm">
          <p role="status">Eventos anunciados elegíveis: {agenda.announced_events.length}. {agenda.state === "SOURCE_UNAVAILABLE" ? "Fonte indisponível." : "Termos financeiros ainda não comprovados nos metadados do índice CVM."}</p>
          <p>Documentos oficiais para revisão: {agenda.review_documents.length}. Nenhum deles é tratado como pagamento ou receita futura comprovada.</p>
          <ul className="max-h-64 space-y-2 overflow-auto">{agenda.review_documents.map((item) => <li key={`${item.issuer_cnpj}:${item.document_id}:${item.version}`} className="border-t border-border pt-2">
            <a href={item.document_url} target="_blank" rel="noopener noreferrer" className="underline">{item.title ?? "Aviso aos Acionistas"}</a>
            <p>Emissor {item.issuer_cnpj} · entrega {item.delivery_date ?? "não comprovada"} · publicação {item.publication_date ?? "não comprovada"} · versão {item.version} · {item.terms_state}</p>
          </li>)}</ul>
        </div>}
      </section>
    </div>
  </PageLayout>;
}
