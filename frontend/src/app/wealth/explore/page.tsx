"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Line, LineChart, Tooltip, XAxis, YAxis } from "recharts";
import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

type Asset = { market: string; symbol: string; source: string };
type Technical = { indicators: { indicator: string; parameter: number; value: string | null; state: string }[] };
type Compared = { market: string; symbol: string; currency: string; price_basis: string; source: string;
  base_price: string; last_price: string; change_percent: string; points: { date: string; index: string }[];
  technical: Technical; acquired_at: string; observed_sessions: number; observed_start: string; observed_end: string };
type Comparison = { state: string; reason: string | null; period: string; base_date?: string;
  effective_end?: string; common_observations?: number; mixed_currencies?: boolean;
  currency_note?: string; assets: Compared[] };
type CvmFact = { statement?: string; account_code?: string; description?: string;
  normalized_value?: string; currency?: string; period_kind?: string; field?: string;
  value?: string; unit?: string; kind?: string };
type CvmResult = { state: string; entity_kind?: string; entity_name?: string;
  cnpj?: string; cvm_code?: string; isin?: string; instrument_mapping?: string;
  reference_date?: string; publication_date?: string; version?: string;
  facts?: CvmFact[]; derived_net_margin_percent?: string | null;
  source_url?: string; archive_sha256?: string; acquired_at?: string;
  coverage?: string; license?: string };
type CvmMetric = { state: string; reason: string | null; percent?: string | null;
  previous?: string; current?: string; absolute_change?: string;
  initial?: string; final?: string; average?: string; annual_profit?: string };
type CvmAnnual = { state: string; reason: string | null; issuer_cnpj?: string;
  period_start?: string; period_end?: string; basis?: string; currency?: string;
  methodology?: string; metrics: Record<string, CvmMetric>; instrument_mapping?: string;
  sources?: { dataset: string; version: string; source_url?: string; license?: string;
    publication_date: string; acquired_at?: string; archive_sha256: string }[] };
type CvmFca = { state: string; links?: { market: string; symbol: string; state: string;
  as_of: string; issuer_cnpj: string | null; document_ids: string[]; versions: string[] }[];
  source_url?: string; acquired_at?: string; archive_sha256?: string; license?: string;
  coverage?: string };

const inputClass = "rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground";

export default function ExplorePage() {
  const { user, token } = useAuth();
  const [catalog, setCatalog] = useState<Asset[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const [period, setPeriod] = useState("3mo");
  const [result, setResult] = useState<Comparison | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [cvm, setCvm] = useState<CvmResult | null>(null);
  const [cvmBusy, setCvmBusy] = useState(false);
  const [annual, setAnnual] = useState<CvmAnnual | null>(null);
  const [annualBusy, setAnnualBusy] = useState(false);
  const [fca, setFca] = useState<CvmFca | null>(null);
  const [fcaBusy, setFcaBusy] = useState(false);
  const [fcaYear, setFcaYear] = useState(2026);

  useEffect(() => {
    if (!user || !token) { setCatalog([]); setSelected([]); setResult(null); return; }
    const controller = new AbortController();
    requestFromAPI<Asset[]>("/market/catalog", { signal: controller.signal })
      .then((items) => { if (!controller.signal.aborted) setCatalog(items); })
      .catch(() => { if (!controller.signal.aborted) setError("Catálogo local indisponível."); });
    return () => controller.abort();
  }, [user, token]);

  function toggle(key: string) {
    setResult(null);
    setSelected((items) => items.includes(key) ? items.filter((item) => item !== key) :
      items.length < 5 ? [...items, key] : items);
  }

  async function compare() {
    if (selected.length < 2 || busy) return;
    setBusy(true); setError(""); setResult(null);
    try {
      const assets = selected.map((key) => { const [market, symbol] = key.split(":"); return { market, symbol }; });
      setResult(await requestFromAPI<Comparison>("/market/explore/compare", {
        method: "POST", body: JSON.stringify({ assets, period }),
      }));
    } catch { setError("Comparação indisponível. Confira a sessão e tente novamente."); }
    finally { setBusy(false); }
  }

  async function loadCvm(dataset: string) {
    if (cvmBusy) return;
    setCvmBusy(true); setCvm(null);
    try { setCvm(await requestFromAPI<CvmResult>(`/market/fundamentals/cvm/${dataset}`)); }
    catch { setCvm({ state: "UNAVAILABLE" }); }
    finally { setCvmBusy(false); }
  }

  async function loadAnnual() {
    if (annualBusy) return;
    setAnnualBusy(true); setAnnual(null);
    try { setAnnual(await requestFromAPI<CvmAnnual>("/market/fundamentals/cvm-annual-comparison")); }
    catch { setAnnual({ state: "UNAVAILABLE", reason: "SOURCE_UNAVAILABLE", metrics: {} }); }
    finally { setAnnualBusy(false); }
  }

  async function loadFca() {
    if (fcaBusy) return;
    setFcaBusy(true); setFca(null);
    try { setFca(await requestFromAPI<CvmFca>(`/market/instruments/cvm-fca?year=${fcaYear}`)); }
    catch { setFca({ state: "UNAVAILABLE" }); }
    finally { setFcaBusy(false); }
  }

  const dates = result?.assets[0]?.points.map((point, index) => ({
    date: point.date, ...Object.fromEntries(result.assets.map((asset) =>
      [`${asset.market}:${asset.symbol}`, Number(asset.points[index]?.index)])),
  })) ?? [];

  return <PageLayout title="Explore" subtitle="Comparação factual de ativos do catálogo local, sem recomendação ou valoração patrimonial.">
    <div className="space-y-6">
      <div className="flex flex-wrap gap-3">
        <Button asChild variant="outline"><Link href="/wealth/market">Market</Link></Button>
        <Button asChild variant="outline"><Link href="/wealth/watchlist">Watchlist</Link></Button>
      </div>
      <section className="rounded-xl border border-border bg-card p-4" aria-label="Selecionar ativos">
        <h2 className="text-lg font-semibold">Selecionar 2 a 5 ativos</h2>
        <p className="text-sm text-muted-foreground">Pesquisa local no catálogo reconhecido e na Watchlist. Consultas públicas disponíveis apenas para os instrumentos B3 admitidos; alguns exigem a credencial brapi configurada no servidor.</p>
        <div className="mt-3 flex flex-wrap gap-3">
          <label className="flex flex-col gap-1 text-sm">Pesquisar<input className={inputClass} value={search} onChange={(event) => setSearch(event.target.value)} /></label>
          <label className="flex flex-col gap-1 text-sm">Período<select className={inputClass} value={period} onChange={(event) => { setPeriod(event.target.value); setResult(null); }}>
            <option value="1mo">1 mês</option><option value="3mo">3 meses</option>
          </select></label>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">{catalog.filter((asset) => `${asset.market}:${asset.symbol}`.includes(search.trim().toUpperCase()))
          .map((asset) => { const key = `${asset.market}:${asset.symbol}`; return <button key={key} type="button"
            aria-pressed={selected.includes(key)} onClick={() => toggle(key)}
            className={`${inputClass} ${selected.includes(key) ? "border-primary" : ""}`}>
            {key} · {asset.source === "WATCHLIST" ? "Watchlist" : asset.source === "BRAPI_AUTHENTICATED" ? "brapi autenticada" : "catálogo demonstrativo"}
          </button>; })}</div>
        <Button className="mt-4" disabled={selected.length < 2 || busy} onClick={() => void compare()}>{busy ? "Consultando…" : "Comparar ativos"}</Button>
      </section>
      {error && <p role="alert">{error}</p>}
      {result && <section className="rounded-xl border border-border bg-card p-4" aria-label="Comparação de ativos">
        <h2 className="text-lg font-semibold">Comparação em base 100</h2>
        {result.assets.length === 0 ? <p role="status">Indisponível: {result.reason}. Não há período comparável certificado.</p> : <>
          <p className="text-sm text-muted-foreground">Estado: {result.state} · Base comum: {result.base_date} · Fim: {result.effective_end} · {result.common_observations} sessões observadas em comum.</p>
          <p className="text-sm text-muted-foreground">{result.currency_note} Calendário de negociação e cobertura integral não certificados.</p>
          <MeasuredChart width="100%" height={280}><LineChart data={dates}><XAxis dataKey="date" minTickGap={30} /><YAxis domain={["auto", "auto"]} /><Tooltip />
            {result.assets.map((asset, index) => <Line key={`${asset.market}:${asset.symbol}`} type="monotone"
              dataKey={`${asset.market}:${asset.symbol}`} name={`${asset.market}:${asset.symbol}`}
              stroke={`var(--chart-${index + 1})`} dot={false} connectNulls={false} />)}
          </LineChart></MeasuredChart>
          <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th>Ativo</th><th>Moeda</th><th>Preço base</th><th>Preço no fim comum</th><th>Variação de preço</th><th>Fonte e base</th><th>Cobertura observada</th></tr></thead><tbody>
            {result.assets.map((asset) => <tr key={`${asset.market}:${asset.symbol}`}><td>{asset.market}:{asset.symbol}</td><td>{asset.currency}</td><td>{asset.base_price}</td><td>{asset.last_price}</td><td>{asset.change_percent}%</td><td>brapi.dev · {asset.price_basis}</td><td>{asset.observed_sessions} sessões · {asset.observed_start} a {asset.observed_end}</td></tr>)}
          </tbody></table></div>
          {result.assets.map((asset) => <details key={`${asset.market}:${asset.symbol}`} className="text-sm"><summary className="cursor-pointer">{asset.symbol}: SMA, EMA e RSI</summary>
            <p>Aquisição: {asset.acquired_at}. Indicadores usam o histórico individual observado.</p><ul>{asset.technical.indicators.map((indicator) => <li key={`${indicator.indicator}${indicator.parameter}`}>
              {indicator.indicator} {indicator.parameter}: {indicator.value ?? indicator.state}</li>)}</ul></details>)}
        </>}
      </section>}
      <section className="rounded-xl border border-border bg-card p-4" aria-label="Fundamentos públicos CVM">
        <h2 className="text-lg font-semibold">Histórico contábil da entidade emissora</h2>
        <p className="text-sm text-muted-foreground">Consulte demonstrações da entidade selecionada por código CVM, CNPJ ou ISIN. Esta consulta não atribui o histórico ao instrumento negociado. A análise instrumental point-in-time exige vínculo documental elegível na data de cada fato; as referências FCA de 01/01 não comprovam vínculo no balanço de 31/12.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="outline" disabled={cvmBusy || !user} onClick={() => void loadCvm("PETROBRAS_DFP_2025")}>Petrobras DFP 2025</Button>
          <Button variant="outline" disabled={cvmBusy || !user} onClick={() => void loadCvm("PETROBRAS_ITR_2026")}>Petrobras ITR 2026</Button>
          <Button variant="outline" disabled={cvmBusy || !user} onClick={() => void loadCvm("VIA_PARQUE_FII_2026")}>Via Parque FII 2026</Button>
          <Button variant="outline" disabled={annualBusy || !user} onClick={() => void loadAnnual()}>{annualBusy ? "Calculando…" : "Comparar DFP 2024–2025"}</Button>
          <label className="flex items-center gap-2 text-sm">FCA referência
            <select value={fcaYear} onChange={event => { setFcaYear(Number(event.target.value)); setFca(null); }} className="rounded-md border border-border bg-background px-2 py-1">
              {[2024, 2025, 2026].map(year => <option key={year} value={year}>{year}</option>)}
            </select>
          </label>
          <Button variant="outline" disabled={fcaBusy || !user} onClick={() => void loadFca()}>{fcaBusy ? "Consultando…" : "Vínculos documentais FCA"}</Button>
        </div>
        {fca?.state === "UNAVAILABLE" && <p role="status" className="mt-2 text-sm">Evidência FCA indisponível; nenhum vínculo foi presumido.</p>}
        {fca?.state === "AVAILABLE" && <div className="mt-3 space-y-1 text-sm" aria-label="Vínculos documentais FCA">
          <p>Vínculos exatos na data de referência do documento. Validade atual e histórico anterior não certificados.</p>
          {fca.links?.map((link) => <p key={link.symbol}>{link.market}:{link.symbol} · {link.state} em {link.as_of} · emissor {link.issuer_cnpj ?? "indeterminado"} · documento {link.document_ids.join(", ") || "indisponível"} · versão {link.versions.join(", ") || "indisponível"}</p>)}
          <p className="text-xs text-muted-foreground">Fonte: {fca.source_url ? <a className="underline" href={fca.source_url} target="_blank" rel="noopener noreferrer">FCA CVM</a> : "CVM"} · {fca.license} · adquirido em {fca.acquired_at} · SHA-256 {fca.archive_sha256} · {fca.coverage}</p>
        </div>}
        {cvmBusy && <p role="status" className="mt-2">Consultando arquivo público delimitado…</p>}
        {cvm?.state === "UNAVAILABLE" && <p role="status" className="mt-2">Fonte CVM indisponível. Nenhum valor foi presumido.</p>}
        {cvm?.state === "AVAILABLE" && <div className="mt-4 space-y-2 text-sm">
          <p className="font-medium">{cvm.entity_name} · {cvm.entity_kind} · CNPJ {cvm.cnpj}{cvm.cvm_code ? ` · CVM ${cvm.cvm_code}` : ""}{cvm.isin ? ` · ISIN ${cvm.isin}` : ""}</p>
          <p>Referência {cvm.reference_date} · entrega {cvm.publication_date} · versão {cvm.version} · vínculo com ticker: {cvm.instrument_mapping}</p>
          <div className="overflow-x-auto"><table className="w-full text-left"><thead><tr><th>Fato</th><th>Valor original ou normalizado</th><th>Base</th></tr></thead><tbody>
            {cvm.facts?.map((fact, index) => <tr key={`${fact.statement ?? fact.field}-${fact.account_code ?? index}`} className="border-t border-border">
              <td>{fact.statement ? `${fact.statement} ${fact.account_code} · ${fact.description}` : fact.field}</td>
              <td>{fact.normalized_value ?? fact.value ?? "Indisponível"} {fact.currency ?? fact.unit ?? "moeda não comprovada"}</td>
              <td>{fact.period_kind ?? fact.kind}</td>
            </tr>)}</tbody></table></div>
          {cvm.derived_net_margin_percent && <p>Margem líquida derivada no mesmo período: {cvm.derived_net_margin_percent}%.</p>}
          <p className="text-xs text-muted-foreground">Fonte: <a className="underline" href={cvm.source_url} target="_blank" rel="noreferrer">Dados Abertos CVM</a> · {cvm.license} · adquirido em {cvm.acquired_at} · SHA-256 {cvm.archive_sha256} · {cvm.coverage}</p>
        </div>}
        {annual && <div className="mt-4 space-y-2 text-sm" aria-label="Fundamentos anuais comparáveis">
          <h3 className="font-semibold">Crescimento, ROE e ROA anuais</h3>
          <p>Estado: {annual.state} · {annual.period_start ?? "—"} a {annual.period_end ?? "—"} · {annual.basis ?? "base indisponível"} · {annual.currency ?? "moeda indisponível"}. Entidade CVM separada do ticker.</p>
          {annual.reason && <p role="status">Indisponível: {annual.reason}</p>}
          <ul>{Object.entries(annual.metrics).map(([name, metric]) => <li key={name}>
            {name}: {metric.percent !== null && metric.percent !== undefined ? `${metric.percent}%` : metric.reason ?? metric.state}
            {metric.absolute_change !== undefined ? ` · variação absoluta ${metric.absolute_change}` : ""}
            {metric.average !== undefined ? ` · base média ${metric.average}` : ""}
          </li>)}</ul>
          {annual.methodology && <p className="text-xs text-muted-foreground">{annual.methodology}. Lucro consolidado anual sobre patrimônio ou ativo médio positivo; crescimento percentual exige base anterior positiva. Não inclui múltiplos dependentes de preço.</p>}
          {annual.sources?.map((source) => <p key={source.dataset} className="text-xs text-muted-foreground">
            {source.source_url ? <a href={source.source_url} target="_blank" rel="noopener noreferrer" className="underline">{source.dataset}</a> : source.dataset}
            {` · versão ${source.version} · entrega ${source.publication_date} · aquisição ${source.acquired_at ?? "não informada"} · ${source.license ?? "licença não informada"} · SHA-256 ${source.archive_sha256}`}
          </p>)}
        </div>}
      </section>
    </div>
  </PageLayout>;
}
