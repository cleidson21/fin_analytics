"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";

type State = "VALID" | "ATTENTION" | "INCONSISTENT" | "INDETERMINATE" | "NOT_APPLICABLE";
type Rule = { state: State; evidence: string };
type Metric = { rule_id: string; eligible: number; evaluable: number; valid: number;
  attention: number; inconsistent: number; indeterminate: number; not_applicable: number;
  issue_occurrences: number; affected_transactions: number; quality_percent: string | null;
  coverage_percent: string | null; numerator: number; denominator: number; eligibility: string };
type Row = { provider: string; external_id: string; date: string | null; type: string;
  description: string; category: string | null; rules: Record<string, Rule> };
type Quality = { month: string; source: string | null; mode: string; transactions_analyzed: number;
  issue_occurrences: number; affected_transactions: number; current_month_partial: boolean;
  available_sources: string[]; available_types: string[]; rules: Metric[]; filtered_transactions: number;
  rows: Row[]; offset: number; limit: number };

const field = "rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground";
const states: State[] = ["VALID", "ATTENTION", "INCONSISTENT", "INDETERMINATE", "NOT_APPLICABLE"];
const label: Record<State, string> = { VALID: "Válido", ATTENTION: "Atenção",
  INCONSISTENT: "Inconsistente", INDETERMINATE: "Indeterminado", NOT_APPLICABLE: "Não aplicável" };

export default function GovernanceQualityPage() {
  const { user, token, isLoading } = useAuth();
  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const [source, setSource] = useState("");
  const [kind, setKind] = useState("");
  const [result, setResult] = useState("");
  const [rule, setRule] = useState("");
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<Quality | null>(null);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState<string | null>(null);

  const load = useCallback(async (signal: AbortSignal) => {
    const params = new URLSearchParams({ offset: String(offset), limit: "100" });
    if (source) params.set("source", source);
    if (kind) params.set("transaction_type", kind);
    if (result) params.set("result", result);
    if (rule) params.set("rule_id", rule);
    try {
      const next = await requestLedgerFromAPI<Quality>(`/governance/data-quality/monthly/${month}?${params}`, { signal });
      if (!signal.aborted) { setData(next); setError(""); }
    } catch {
      if (!signal.aborted) { setData(null); setError("Qualidade indisponível. Verifique a sessão e o certificado financeiro."); }
    }
  }, [month, source, kind, result, rule, offset]);

  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [user, token, load]);

  if (!isLoading && (!user || !token)) return <PageLayout title="Qualidade dos dados">
    <Button asChild><Link href="/login">Entrar para consultar qualidade</Link></Button>
  </PageLayout>;
  return <PageLayout title="Qualidade dos dados" subtitle="Diagnóstico determinístico sobre o estado atual do ledger governado">
    <div className="space-y-5 pb-8">
      <p className="text-sm text-muted-foreground"><ShieldCheck className="mr-1 inline size-4" />
        Competências anteriores são recalculadas com a classificação atual. Nenhum resultado é uma fotografia histórica imutável ou score global.</p>
      <div className="flex flex-wrap gap-3">
        <label className="flex flex-col gap-1 text-sm">Competência
          <input type="month" value={month} onChange={(event) => { setMonth(event.target.value); setOffset(0); }} className={field} /></label>
        <label className="flex flex-col gap-1 text-sm">Origem
          <select value={source} onChange={(event) => { setSource(event.target.value); setOffset(0); }} className={field}>
            <option value="">Todas certificadas</option>{[...new Set([source, ...(data?.available_sources ?? [])])].filter(Boolean).map((value) =>
              <option key={value} value={value}>{value}</option>)}</select></label>
        <label className="flex flex-col gap-1 text-sm">Tipo explícito
          <select value={kind} onChange={(event) => { setKind(event.target.value); setOffset(0); }} className={field}>
            <option value="">Todos</option>{[...new Set([kind, ...(data?.available_types ?? [])])].filter(Boolean).map((value) =>
              <option key={value} value={value}>{value}</option>)}</select></label>
        <label className="flex flex-col gap-1 text-sm">Regra
          <select value={rule} onChange={(event) => { setRule(event.target.value); setOffset(0); }} className={field}>
            <option value="">Todas</option>{data?.rules.map((item) => <option key={item.rule_id}>{item.rule_id}</option>)}</select></label>
        <label className="flex flex-col gap-1 text-sm">Resultado
          <select value={result} onChange={(event) => { setResult(event.target.value); setOffset(0); }} className={field}>
            <option value="">Todos</option>{states.map((state) => <option key={state} value={state}>{label[state]}</option>)}</select></label>
      </div>
      {error && <p role="alert">{error}</p>}
      {data && <>
        <div className="grid gap-3 sm:grid-cols-3">
          {[ ["Transações analisadas", data.transactions_analyzed], ["Ocorrências de atenção/inconsistência", data.issue_occurrences],
            ["Transações distintas afetadas", data.affected_transactions] ].map(([name, value]) =>
            <div key={name} className="rounded-xl border border-border bg-card p-4"><p className="text-sm text-muted-foreground">{name}</p>
              <p className="text-xl font-semibold">{value}</p></div>)}</div>
        {data.current_month_partial && <p role="status" className="text-sm text-muted-foreground">Competência atual ainda parcial.</p>}
        {data.transactions_analyzed === 0 && <p role="status">Nenhuma transação governada nesta competência e origem. Percentuais indisponíveis.</p>}
        <div className="overflow-x-auto rounded-xl border border-border bg-card">
          <table className="min-w-[700px] w-full text-left text-sm"><thead><tr className="border-b border-border">
            <th className="p-3">Regra</th><th className="p-3">Elegíveis / avaliáveis</th><th className="p-3">Válidas</th>
            <th className="p-3">Atenção</th><th className="p-3">Inconsistentes</th><th className="p-3">Indeterminadas</th>
            <th className="p-3">Qualidade / cobertura</th></tr></thead><tbody>{data.rules.map((item) =>
            <tr key={item.rule_id} className="border-b border-border/60"><td className="p-3">{item.rule_id}</td>
              <td className="p-3">{item.eligible} / {item.evaluable}</td><td className="p-3">{item.valid}</td>
              <td className="p-3">{item.attention}</td><td className="p-3">{item.inconsistent}</td><td className="p-3">{item.indeterminate}</td>
              <td className="p-3">{item.quality_percent === null ? "—" : `${item.quality_percent}%`}
                {" / "}{item.coverage_percent === null ? "—" : `${item.coverage_percent}%`}
                <span className="block text-xs text-muted-foreground">{item.numerator}/{item.denominator} avaliáveis</span></td></tr>)}</tbody></table>
        </div>
        <div className="space-y-3"><h2 className="text-lg font-semibold">Transações e evidência</h2>
          {data.rows.map((row) => { const key = `${row.provider}/${row.external_id}`; return <div key={key} className="rounded-xl border border-border bg-card p-4">
            <div className="flex flex-wrap items-center justify-between gap-2"><div><p className="font-medium">{row.description}</p>
              <p className="text-sm text-muted-foreground">{row.date} · {row.provider} · {row.type} · {row.category ?? "Sem categoria"}</p></div>
              <div className="flex gap-2"><Button variant="outline" onClick={() => setExpanded(expanded === key ? null : key)}>Evidência</Button>
                <Button asChild variant="outline"><Link href={`/governance/classify?provider=${encodeURIComponent(row.provider)}&external_id=${encodeURIComponent(row.external_id)}`}>Abrir transação</Link></Button></div></div>
            {expanded === key && <ul className="mt-3 space-y-1 border-t border-border pt-3 text-sm">
              {Object.entries(row.rules).map(([id, value]) => <li key={id}>{id}: {label[value.state]} · {value.evidence}</li>)}</ul>}
          </div>; })}
          {data.filtered_transactions === 0 && <p>Nenhuma transação corresponde aos filtros.</p>}
          <div className="flex items-center gap-3"><Button variant="outline" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 100))}>Anterior</Button>
            <span className="text-sm">{offset + 1}–{Math.min(offset + 100, data.filtered_transactions)} de {data.filtered_transactions}</span>
            <Button variant="outline" disabled={offset + 100 >= data.filtered_transactions} onClick={() => setOffset(offset + 100)}>Próxima</Button></div>
        </div>
      </>}
    </div>
  </PageLayout>;
}
