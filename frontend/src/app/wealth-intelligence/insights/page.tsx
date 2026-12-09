"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

type Insight = { id: string; code: string; severity: "INFORMATION" | "ATTENTION" | "OCCURRENCE";
  title: string; detail: string; source: string; reference: string; href: string };
type Fact = { code: string; label: string; value: string; source: string;
  reference: string; coverage: string; href: string };
type Snapshot = { contract: string; month: string; generated_at: string; state: string;
  insights: Insight[]; facts: Fact[]; limitations: string[]; historical_mode: string };
type Briefing = { kind: string; reference_date: string; month: string; state: string;
  content: string; sources: string[]; limitations: string[]; llm_used: boolean };
type Answer = { intent: string; answer: string; state: string; model_id: string;
  sources: string[]; limitations: string[]; llm_used: boolean };
const kinds = ["DAILY", "WEEKLY", "MONTHLY", "PORTFOLIO", "BUDGET", "GOALS", "MARKET"] as const;

export default function IntelligencePage() {
  const { user, token } = useAuth();
  const [month, setMonth] = useState("");
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [filter, setFilter] = useState("ALL");
  const [sourceFilter, setSourceFilter] = useState("ALL");
  const [kind, setKind] = useState<string>("MONTHLY");
  const [briefing, setBriefing] = useState<Briefing | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [intent, setIntent] = useState("BUDGET");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const requestEpoch = useRef(0);

  useEffect(() => {
    requestEpoch.current += 1;
    setSnapshot(null); setBriefing(null); setAnswer(null);
    if (!user || !token) return;
    const controller = new AbortController();
    requestFromAPI<Snapshot>(`/intelligence/insights${month ? `?month=${month}` : ""}`,
      { signal: controller.signal }).then(data => {
        if (controller.signal.aborted) return;
        setSnapshot(data); setMonth(data.month); setError("");
      }).catch(() => { if (!controller.signal.aborted) { setSnapshot(null); setError("Central indisponível neste escopo ou certificado."); } });
    return () => controller.abort();
  }, [user, token, month]);

  async function generate() {
    if (!user || busy) return;
    const epoch = ++requestEpoch.current;
    setBusy(true); setError(""); setBriefing(null);
    try {
      const result = await requestFromAPI<Briefing>(`/intelligence/briefings/${kind}?month=${month}`);
      if (requestEpoch.current === epoch) setBriefing(result);
    } catch { if (requestEpoch.current === epoch) setError("Briefing indisponível. Nenhum conteúdo foi presumido."); }
    finally { if (requestEpoch.current === epoch) setBusy(false); }
  }

  async function ask() {
    if (!snapshot) return;
    const epoch = ++requestEpoch.current;
    setBusy(true); setAnswer(null); setError("");
    try {
      const result = await requestFromAPI<Answer>(`/intelligence/ask?intent=${intent}&month=${month}`);
      if (requestEpoch.current === epoch) setAnswer(result);
    } catch { if (requestEpoch.current === epoch) setError("Consulta determinística indisponível."); }
    finally { if (requestEpoch.current === epoch) setBusy(false); }
  }

  const sources = snapshot ? [...new Set([...snapshot.facts.map(item => item.source),
    ...snapshot.insights.map(item => item.source)])].sort() : [];
  const visibleFacts = snapshot?.facts.filter(item => sourceFilter === "ALL" || item.source === sourceFilter) ?? [];
  const visibleInsights = snapshot?.insights.filter(item =>
    (sourceFilter === "ALL" || item.source === sourceFilter) &&
    (filter === "ALL" || item.severity === filter)) ?? [];

  return <PageLayout title="Central de inteligência" subtitle="Fatos governados, insights objetivos e briefings sob demanda, sem IA">
    <div className="space-y-5 pb-8">
      {!user && <Button asChild><Link href="/login">Entrar para consultar</Link></Button>}
      {user && <>
        <div className="flex flex-wrap gap-3 text-sm">
          <label>Competência <input type="month" value={month} onChange={e => { requestEpoch.current += 1; setBusy(false); setMonth(e.target.value); setSnapshot(null); setBriefing(null); setAnswer(null); }}
            className="ml-2 rounded border border-input bg-background p-2" /></label>
          <label>Tipo <select value={filter} onChange={e => setFilter(e.target.value)}
            className="ml-2 rounded border border-input bg-background p-2">
            <option value="ALL">Todos</option><option value="INFORMATION">Informação</option>
            <option value="ATTENTION">Atenção</option><option value="OCCURRENCE">Ocorrência</option>
          </select></label>
          <label>Fonte <select aria-label="Filtrar fonte" value={sourceFilter} onChange={e => setSourceFilter(e.target.value)}
            className="ml-2 rounded border border-input bg-background p-2">
            <option value="ALL">Todas</option>{sources.map(source => <option key={source} value={source}>{source}</option>)}
          </select></label>
        </div>
        {error && <p role="alert">{error}</p>}
        {!snapshot && !error && <p role="status">Carregando fatos autorizados…</p>}
        {snapshot && <section className="rounded-xl border border-border bg-card p-4" aria-label="Insights determinísticos">
          <h2 className="text-lg font-semibold">Insights determinísticos</h2>
          <p className="text-sm text-muted-foreground">Referência {snapshot.month}; estado {snapshot.state}; avaliado em {snapshot.generated_at}. Competências anteriores são recalculadas sobre as evidências atuais.</p>
          {visibleFacts.length > 0 && <div className="mt-3 border-t border-border pt-3"><h3 className="font-medium">Fatos disponíveis</h3>
            <ul className="mt-2 space-y-2">{visibleFacts.map((fact, index) => <li key={`${fact.code}:${fact.reference}:${index}`} className="text-sm">
              <span className="font-medium">{fact.label}: {fact.value}</span> · {fact.source} · referência {fact.reference} · cobertura {fact.coverage}. <Link className="underline" href={fact.href}>Abrir origem</Link>
            </li>)}</ul></div>}
          {snapshot.limitations.length > 0 && <p role="status" className="mt-2 text-sm">Fontes indisponíveis: {snapshot.limitations.join(", ")}.</p>}
          <ul className="mt-3 space-y-3">{visibleInsights.map(item => <li key={item.id} className="border-t border-border pt-2 text-sm">
              <p className="font-medium">{item.title} · {item.severity}</p><p>{item.detail}</p>
              <p className="text-muted-foreground">{item.source} · referência {item.reference}</p>
              <Link className="underline" href={item.href}>Ver fato relacionado</Link>
            </li>)}</ul>
          {visibleInsights.length === 0 &&
            <p role="status" className="mt-3 text-sm">Nenhum insight neste filtro. Isso não comprova ausência de dados ou risco.</p>}
        </section>}
        <section className="rounded-xl border border-border bg-card p-4" aria-label="Briefings sob demanda">
          <h2 className="text-lg font-semibold">Briefing sob demanda</h2>
          <div className="mt-3 flex flex-wrap gap-3 text-sm">
            <label>Recorte <select value={kind} onChange={e => { requestEpoch.current += 1; setBusy(false); setKind(e.target.value); setBriefing(null); }}
              className="ml-2 rounded border border-input bg-background p-2">
              {kinds.map(value => <option key={value} value={value}>{value}</option>)}</select></label>
            <Button variant="outline" disabled={busy || !snapshot} onClick={() => void generate()}>{busy ? "Gerando…" : "Gerar briefing"}</Button>
            {briefing && <Button variant="outline" onClick={() => void navigator.clipboard.writeText(briefing.content)}>Copiar conteúdo</Button>}
          </div>
          {briefing && <div className="mt-3 space-y-2 text-sm"><p>Estado {briefing.state} · fontes {briefing.sources.join(", ") || "nenhuma elegível"} · limitações {briefing.limitations.join(", ") || "nenhuma identificada"}</p>
            <pre className="whitespace-pre-wrap rounded border border-border bg-muted/30 p-3 font-sans">{briefing.content}</pre></div>}
        </section>
        <section className="rounded-xl border border-border bg-card p-4" aria-label="Consulta determinística">
          <h2 className="text-lg font-semibold">Consulta por intenção reconhecida</h2>
          <p className="text-sm text-muted-foreground">Resposta factual sobre os Read Models governados. Mecanismo determinístico, sem LLM ou envio a provedores.</p>
          <div className="mt-3 flex flex-wrap gap-3 text-sm"><label>Assunto <select value={intent} onChange={e => { requestEpoch.current += 1; setBusy(false); setIntent(e.target.value); setAnswer(null); }}
            className="ml-2 rounded border border-input bg-background p-2">
            {(["BUDGET", "MONITOR", "COVERAGE", "MARKET", "INCOME"] as const).map(value => <option key={value} value={value}>{value}</option>)}</select></label>
            <Button variant="outline" disabled={busy || !snapshot} onClick={() => void ask()}>Consultar</Button></div>
          {answer && <div className="mt-3 text-sm"><p>{answer.state} · {answer.model_id} · fontes {answer.sources.join(", ") || "nenhuma elegível"}</p>
            <pre className="whitespace-pre-wrap font-sans">{answer.answer}</pre></div>}
        </section>
      </>}
    </div>
  </PageLayout>;
}
