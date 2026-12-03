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
        <p className="text-sm text-muted-foreground">Pesquisa local no catálogo reconhecido e na Watchlist. Apenas ativos de demonstração B3 possuem consulta pública admitida nesta versão.</p>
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
            {key} · {asset.source === "WATCHLIST" ? "Watchlist" : "catálogo demonstrativo"}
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
    </div>
  </PageLayout>;
}
