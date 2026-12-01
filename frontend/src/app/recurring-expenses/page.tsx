"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Repeat2 } from "lucide-react";
import Link from "next/link";
import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError } from "@/lib/api";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";

type Occurrence = {
  source_key: string; occurred_on: string; description: string;
  original_amount: string; original_currency: string; amount_brl: string | null;
  money_source: string | null; provisional: boolean;
};
type Candidate = {
  candidate_id: string; evidence_fingerprint: string; display_name: string;
  category_provider: string; category_name: string; periodicity: string;
  category_display_name?: string;
  state: string; decision: string | null; decision_revision: number;
  occurrence_count: number; observed_months: string[]; first_occurrence_on: string | null;
  last_occurrence_on: string; window_start: string | null; window_end: string;
  current_month_partial: boolean | null; money_coverage: string;
  uncovered_count: number;
  observed_total_brl: string | null; last_amount_brl: string | null;
  estimated_monthly_brl: string | null; annual_equivalent_brl: string | null;
  estimate_reference_brl: string | null; estimate_reference_on: string | null;
  estimate_money_source: string | null; estimate_status: string; estimate_reason: string | null;
  duplicate_like: boolean; occurrences: Occurrence[];
};
type EstimateSummary = { confirmed_count: number; estimated_count: number; unavailable_count: number;
  coverage: string; available_monthly_brl: string | null; available_annual_brl: string | null;
  method: string; not_future_obligation: boolean };
type Collection = { as_of: string; source: string; candidates: Candidate[]; estimate_summary: EstimateSummary };
type History = { decision: string; revision: number; evidence_fingerprint: string;
  observed_count: number; last_occurrence_on: string; changed_at: string;
  periodicity: string; money_coverage: string; observed_total_brl: string | null;
  source_keys: string[] }[];

const labels: Record<string, string> = {
  CANDIDATE: "Candidato", CONFIRMED: "Confirmada pelo titular",
  REJECTED: "Rejeitada", REVIEW: "Em revisão",
  REVIEW_REQUIRED: "Evidência mudou: revisar", STALE: "Evidência desatualizada",
  WEEKLY: "Semanal observada", MONTHLY: "Mensal observada",
  BIMONTHLY: "Bimestral observada", QUARTERLY: "Trimestral observada",
  UNDETERMINED: "Periodicidade não determinada",
};
const field = "rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground";

export default function RecurringExpensesPage() {
  const { user, token, isLoading } = useAuth();
  const [data, setData] = useState<Collection | null>(null);
  const [status, setStatus] = useState("Carregando recorrências…");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("ALL");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [history, setHistory] = useState<History | null>(null);
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);

  const load = useCallback(async (signal: AbortSignal) => {
    setStatus("Carregando recorrências…");
    try {
      const collection = await requestLedgerFromAPI<Collection>("/recurring-expenses", { signal });
      setData(collection);
      setStatus("");
    } catch (error) {
      if (signal.aborted) return;
      setData(null);
      setStatus(error instanceof APIRequestError && error.status === 503
        ? "Recorrências aguardam atualização do banco desta instalação."
        : error instanceof APIRequestError && error.status === 403
          ? "Autorização financeira indisponível."
          : "Não foi possível consultar as recorrências.");
    }
  }, []);

  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [user, token, load, revision]);

  const rows = useMemo(() => (data?.candidates ?? []).filter((item) => {
    const matches = `${item.display_name} ${item.category_display_name ?? item.category_name}`.toLocaleLowerCase("pt-BR")
      .includes(search.trim().toLocaleLowerCase("pt-BR"));
    return matches && (filter === "ALL" || item.state === filter ||
      (filter === "REVIEW" && ["REVIEW_REQUIRED", "STALE"].includes(item.state)));
  }), [data, search, filter]);
  const count = (state: string) => data?.candidates.filter((item) => item.state === state).length ?? 0;

  async function decide(item: Candidate, decision: "CONFIRMED" | "REJECTED" | "REVIEW") {
    if (busy || item.state === "STALE") return;
    setBusy(true);
    try {
      await requestLedgerFromAPI(`/recurring-expenses/${item.candidate_id}/decision`, {
        method: "PUT",
        body: JSON.stringify({ decision, evidence_fingerprint: item.evidence_fingerprint,
          expected_revision: item.decision_revision }),
      });
      setStatus("Decisão registrada.");
      setRevision((value) => value + 1);
    } catch (error) {
      setStatus(error instanceof APIRequestError && error.status === 409
        ? "A evidência ou decisão mudou. Recarregue e revise."
        : "Não foi possível registrar a decisão.");
    } finally {
      setBusy(false);
    }
  }

  async function toggle(item: Candidate) {
    if (expanded === item.candidate_id) { setExpanded(null); setHistory(null); return; }
    setExpanded(item.candidate_id);
    setHistory(null);
    try {
      setHistory(await requestLedgerFromAPI<History>(`/recurring-expenses/${item.candidate_id}/history`));
    } catch { setHistory(null); }
  }

  if (!isLoading && (!user || !token)) return <PageLayout title="Despesas recorrentes">
    <Button asChild><Link href="/login">Entrar para consultar recorrências</Link></Button>
  </PageLayout>;
  return <PageLayout title="Despesas recorrentes" subtitle="Evidências observadas no ledger governado; confirmação sempre humana">
    <div className="max-w-4xl space-y-5 pb-8">
      <div className="grid gap-3 sm:grid-cols-3">
        {[ ["Candidatos", count("CANDIDATE")], ["Confirmadas", count("CONFIRMED")],
          ["Precisam de revisão", count("REVIEW_REQUIRED") + count("STALE") + count("REVIEW")] ].map(([label, value]) =>
          <div key={label} className="rounded-xl border border-border bg-card p-4">
            <p className="text-sm text-muted-foreground">{label}</p><p className="text-xl font-semibold">{value}</p>
          </div>)}
      </div>
      <p className="text-xs text-muted-foreground"><Repeat2 className="mr-1 inline size-3" />
        Estimativas usam a última cobrança elegível de recorrências confirmadas e fatores de anualização. Não são obrigações futuras nem despesas realizadas adicionais.
      </p>
      {data && <div className="rounded-xl border border-border bg-card p-4 text-sm">
        <p className="font-medium">Estimativas disponíveis</p>
        <p>Equivalente mensal: {data.estimate_summary.available_monthly_brl ?? "indisponível"} BRL · anual: {data.estimate_summary.available_annual_brl ?? "indisponível"} BRL</p>
        <p className="text-muted-foreground">{data.estimate_summary.estimated_count} de {data.estimate_summary.confirmed_count} confirmadas avaliáveis.
          {data.estimate_summary.coverage === "PARTIAL" ? " Cobertura parcial; o total disponível não representa todas as recorrências confirmadas." : ""}</p>
      </div>}
      <div className="flex flex-wrap gap-3">
        <label className="flex flex-col gap-1 text-sm">Pesquisar descrição ou categoria
          <input value={search} onChange={(event) => setSearch(event.target.value)} className={field} /></label>
        <label className="flex flex-col gap-1 text-sm">Estado
          <select value={filter} onChange={(event) => setFilter(event.target.value)} className={field}>
            <option value="ALL">Todos</option><option value="CANDIDATE">Candidatos</option>
            <option value="CONFIRMED">Confirmadas</option><option value="REJECTED">Rejeitadas</option>
            <option value="REVIEW">Revisão</option>
          </select></label>
      </div>
      {status && <p role="status" className="text-sm text-muted-foreground">{status}</p>}
      {data && rows.length === 0 && <p className="text-sm text-muted-foreground">Nenhuma evidência recorrente neste filtro.</p>}
      <ul className="space-y-3">{rows.map((item) => <li key={item.candidate_id} className="rounded-xl border border-border bg-card p-4">
        <div className="flex flex-wrap justify-between gap-3">
          <div><h2 className="font-semibold">{item.display_name}</h2><p className="text-sm text-muted-foreground">
            {item.category_display_name ?? item.category_name} · {labels[item.periodicity] ?? item.periodicity} · {labels[item.state] ?? item.state}
          </p></div>
          <div className="text-right text-sm"><p>{item.occurrence_count} ocorrências · última {item.last_occurrence_on}</p>
            <p>Último valor BRL: {item.last_amount_brl ?? "indisponível"}</p>
            <p>Total observado na janela: {item.observed_total_brl ?? "indisponível"}</p></div>
        </div>
        {item.state === "CONFIRMED" && <p className="mt-2 text-sm">
          Estimativa mensal: {item.estimated_monthly_brl ?? "indisponível"} BRL · anual: {item.annual_equivalent_brl ?? "indisponível"} BRL.
          {item.estimate_reference_on && ` Referência: ${item.estimate_reference_brl} BRL em ${item.estimate_reference_on} (${item.estimate_money_source ?? "fonte monetária indisponível"}).`}
          {item.estimate_status === "AVAILABLE_WITH_PARTIAL_HISTORY" && " Histórico monetário parcial."}
          {item.estimate_reason && ` Motivo: ${item.estimate_reason}.`}
        </p>}
        {(item.current_month_partial || item.duplicate_like || item.money_coverage !== "COMPLETE") &&
          <p className="mt-2 text-xs text-muted-foreground">{item.current_month_partial ? "Mês atual parcial. " : ""}
            {item.duplicate_like ? "Cobranças semelhantes no mesmo dia: revisar. " : ""}
            {item.uncovered_count > 0 ? `${item.uncovered_count} ocorrência(s) sem BRL certificado. ` : ""}
            {item.money_coverage === "DUPLICATE_LIKE" ? "Total retido até revisar possível duplicata." : ""}</p>}
        <div className="mt-3 flex flex-wrap gap-2">
          <Button type="button" variant="outline" onClick={() => void toggle(item)}>
            {expanded === item.candidate_id ? "Ocultar ocorrências" : "Ver ocorrências"}</Button>
          {item.state !== "STALE" && <>
            <Button type="button" disabled={busy} onClick={() => void decide(item, "CONFIRMED")}>Confirmar</Button>
            <Button type="button" variant="outline" disabled={busy} onClick={() => void decide(item, "REJECTED")}>Rejeitar</Button>
            <Button type="button" variant="outline" disabled={busy} onClick={() => void decide(item, "REVIEW")}>Marcar revisão</Button>
          </>}
        </div>
        {expanded === item.candidate_id && <div className="mt-3 space-y-2 border-t border-border pt-3 text-sm">
          <p>Fonte: Pierre governado · janela até {item.window_end}. Provisório e moeda original por ocorrência.</p>
          {item.occurrences.map((occurrence) => <p key={occurrence.source_key}>
            {occurrence.occurred_on} · {occurrence.original_amount} {occurrence.original_currency} · BRL {occurrence.amount_brl ?? "indisponível"}
            {occurrence.provisional ? " · provisório" : ""} · {occurrence.description}
          </p>)}
          {history && history.length > 0 && <div><p className="font-medium">Revisões</p>{history.map((event) =>
            <p key={event.revision}>#{event.revision} · {labels[event.decision] ?? event.decision} · {event.changed_at}
              {` · ${event.observed_count} ocorrências · ${labels[event.periodicity] ?? event.periodicity}`}
              {` · total BRL ${event.observed_total_brl ?? "indisponível"} · cobertura ${event.money_coverage}`}
            </p>)}</div>}
        </div>}
      </li>)}</ul>
    </div>
  </PageLayout>;
}
