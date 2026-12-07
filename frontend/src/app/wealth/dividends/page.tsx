"use client";

import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, Tooltip, XAxis, YAxis } from "recharts";
import { Coins } from "lucide-react";
import { PageLayout } from "@/components/layout/PageLayout";
import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

type Payment = { id: string; payment_date: string; asset_id: string; ticker: string;
  asset_class: string; event_type: string; recorded_amount: string; currency: string | null;
  amount_basis: string; source: string; run_id: string };
type Month = { month: string; event_count: number; amount: string | null; currency: string | null;
  coverage: string; reason: string | null };
type Income = { state: string; methodology: string; as_of: string; monthly: Month[];
  observed_event_count: number; excluded_future_dated_count: number;
  coverage: string; limitations: string[]; events: Payment[];
  recorded_myprofit?: { state: string; included_count: number; excluded_unverified_count: number;
    excluded_conflict_count?: number; excluded_other_unverified_count?: number;
    auxiliary_limited_evidence_count?: number;
    excluded_future_count: number; amount_basis: string; coverage: string;
    totals_by_currency_and_type: { currency: string; event_type: string; current_month: string | null;
      current_year: string | null; trailing_12_months: string | null; observed_month_average: string | null;
      observed_month_count: number; by_asset: { ticker: string; amount: string; share_percent: string | null }[];
      by_class: { asset_class: string; amount: string; share_percent: string | null }[] }[] } };

const field = "rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground";

export default function DividendsPage() {
  const { user, token } = useAuth();
  const [income, setIncome] = useState<Income | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [month, setMonth] = useState("");
  const [ticker, setTicker] = useState("");
  const [kind, setKind] = useState("");
  const [assetClass, setAssetClass] = useState("");
  const [currency, setCurrency] = useState("");

  useEffect(() => {
    if (!user || !token) { setIncome(null); return; }
    const controller = new AbortController();
    setLoading(true);
    requestFromAPI<Income>("/income/payments", { signal: controller.signal })
      .then((value) => { if (!controller.signal.aborted) { setIncome(value); setError(""); } })
      .catch(() => { if (!controller.signal.aborted) { setIncome(null); setError("Histórico indisponível: escopo ou semântica da fonte não certificados."); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [user, token]);

  const events = useMemo(() => income?.events.filter((item) =>
    (!month || item.payment_date.startsWith(month)) &&
    (!ticker || item.ticker.toUpperCase().includes(ticker.trim().toUpperCase())) &&
    (!kind || item.event_type === kind) && (!assetClass || item.asset_class === assetClass) &&
    (!currency || (item.currency ?? "UNVERIFIED") === currency)) ?? [],
  [income, month, ticker, kind, assetClass, currency]);
  const kinds = [...new Set(income?.events.map((item) => item.event_type) ?? [])].sort();
  const classes = [...new Set(income?.events.map((item) => item.asset_class) ?? [])].sort();
  const currencies = [...new Set(income?.events.map((item) => item.currency ?? "UNVERIFIED") ?? [])].sort();

  return <PageLayout title="Income · Proventos" subtitle="Pagamentos observados no MyProfit, sem projeção de renda futura.">
    <div className="space-y-5">
      {!user && <p role="status">Entre na sua conta para consultar o histórico.</p>}
      {loading && <p role="status">Carregando pagamentos…</p>}
      {error && <p role="alert">{error}</p>}
      {income && <>
        <section className="rounded-xl border border-border bg-card p-4">
          <div className="flex items-center gap-2"><Coins className="h-5 w-5" /><h2 className="text-lg font-semibold">Histórico de pagamentos</h2></div>
          <p className="mt-2 text-sm">{income.observed_event_count} eventos registrados até {income.as_of}. {income.excluded_future_dated_count} registros com data futura não entram no histórico.</p>
          <p className="mt-1 text-sm text-muted-foreground">A medida separada abaixo só soma linhas com moeda de apresentação explícita no arquivo e vínculo único à execução. R$ no CSV não comprova a moeda do pagamento nem a moeda nativa do ativo. Não há conversão cambial. Natureza bruta/líquida continua indeterminada; meses sem evento não viram zero.</p>
          <p className="mt-1 text-xs text-muted-foreground">Fonte: MyProfit Proventos · {income.methodology} · {income.coverage}. O mercado e a classe de cada instrumento não são certificados pelo código isolado.</p>
        </section>
        <section className="rounded-xl border border-border bg-card p-4">
          <h2 className="text-lg font-semibold">Proventos registrados pelo MyProfit</h2>
          <p className="mt-1 text-sm text-muted-foreground">Medida da fonte, não renda líquida certificada para Planning ou FIRE.</p>
          {income.recorded_myprofit ? <>
            <p className="mt-2 text-sm">{income.recorded_myprofit.included_count} eventos incluídos; {income.recorded_myprofit.excluded_conflict_count ?? 0} excluídos por conflito individual; {income.recorded_myprofit.excluded_other_unverified_count ?? income.recorded_myprofit.excluded_unverified_count} excluídos por outras evidências insuficientes; {income.recorded_myprofit.auxiliary_limited_evidence_count ?? 0} com limitações auxiliares; {income.recorded_myprofit.excluded_future_count} futuros excluídos.</p>
            {income.recorded_myprofit.totals_by_currency_and_type.length ?
              <div className="mt-3 overflow-auto"><table className="w-full text-left text-sm"><thead><tr><th>Moeda de apresentação</th><th>Tipo</th><th>Mês atual</th><th>Ano atual</th><th>Últimos 12 meses</th><th>Média dos meses observados</th></tr></thead><tbody>
                {income.recorded_myprofit.totals_by_currency_and_type.map(item => <tr key={`${item.currency}-${item.event_type}`} className="border-t border-border"><td>{item.currency}</td><td>{item.event_type}</td><td>{item.current_month ?? "Sem evidência"}</td><td>{item.current_year ?? "Sem evidência"}</td><td>{item.trailing_12_months ?? "Sem evidência"}</td><td>{item.observed_month_average ?? "Indisponível"} ({item.observed_month_count} meses)</td></tr>)}
              </tbody></table></div> : <p role="status" className="mt-2 text-sm">Agregado indisponível: os eventos atuais ainda não têm moeda comprovada e correspondência única persistida com a origem.</p>}
            {income.recorded_myprofit.totals_by_currency_and_type.map(item => <details key={`${item.currency}-${item.event_type}-distribution`} className="mt-2 text-sm">
              <summary>Distribuição observada · {item.event_type} · {item.currency}</summary>
              <p className="mt-1">Por ativo: {item.by_asset.map(row => `${row.ticker} ${row.amount}${row.share_percent === null ? "" : ` (${row.share_percent}%)`}`).join(" · ")}</p>
              <p>Por classe: {item.by_class.map(row => `${row.asset_class} ${row.amount}${row.share_percent === null ? "" : ` (${row.share_percent}%)`}`).join(" · ")}</p>
            </details>)}
            <p className="mt-2 text-xs text-muted-foreground">Cobertura: {income.recorded_myprofit.coverage}. A média considera somente meses com eventos elegíveis.</p>
          </> : <p role="status">Medida ainda não disponível nesta versão da API.</p>}
        </section>
        <section className="rounded-xl border border-border bg-card p-4">
          <h2 className="text-lg font-semibold">Ocorrências por competência</h2>
          <p className="text-sm text-muted-foreground">Contagem de registros, sem certificação de cobertura integral da competência.</p>
          {income.monthly.length ? <MeasuredChart width="100%" height={220}><BarChart data={income.monthly}>
            <XAxis dataKey="month" minTickGap={20} /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="event_count" fill="var(--chart-1)" name="Eventos" />
          </BarChart></MeasuredChart> : <p>Não há pagamentos registrados.</p>}
        </section>
        <section className="rounded-xl border border-border bg-card p-4">
          <h2 className="text-lg font-semibold">Filtrar histórico</h2>
          <div className="mt-3 flex flex-wrap gap-3">
            <label className="flex flex-col text-sm">Competência<input className={field} type="month" value={month} onChange={(event) => setMonth(event.target.value)} /></label>
            <label className="flex flex-col text-sm">Ativo<input className={field} value={ticker} onChange={(event) => setTicker(event.target.value)} /></label>
            <label className="flex flex-col text-sm">Tipo<select className={field} value={kind} onChange={(event) => setKind(event.target.value)}><option value="">Todos</option>{kinds.map((item) => <option key={item}>{item}</option>)}</select></label>
            <label className="flex flex-col text-sm">Classe<select className={field} value={assetClass} onChange={(event) => setAssetClass(event.target.value)}><option value="">Todas</option>{classes.map((item) => <option key={item}>{item}</option>)}</select></label>
            <label className="flex flex-col text-sm">Moeda apresentada<select className={field} value={currency} onChange={(event) => setCurrency(event.target.value)}><option value="">Todas</option>{currencies.map((item) => <option key={item} value={item}>{item === "UNVERIFIED" ? "Não comprovada" : item}</option>)}</select></label>
          </div>
          <p className="mt-3 text-sm">{events.length} eventos no filtro.</p>
          <div className="mt-2 max-h-[520px] overflow-auto"><table className="w-full text-left text-sm"><thead><tr><th>Pagamento</th><th>Ativo</th><th>Classe</th><th>Tipo</th><th>Valor registrado</th><th>Fonte</th></tr></thead><tbody>
            {events.map((item) => <tr key={item.id} className="border-t border-border"><td>{item.payment_date}</td><td>{item.ticker}</td><td>{item.asset_class}</td><td>{item.event_type}</td><td>{item.recorded_amount} · {item.currency ?? "moeda de apresentação não comprovada"}</td><td><details><summary>MyProfit</summary>Run {item.run_id} · {item.amount_basis} · moeda do pagamento indeterminada</details></td></tr>)}
          </tbody></table></div>
        </section>
      </>}
    </div>
  </PageLayout>;
}
