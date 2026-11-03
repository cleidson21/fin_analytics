"use client";

import { useEffect, useRef, useState } from "react";
import { APIRequestError, AuthError } from "@/lib/api";
import { explainPlanningProjection, type PlanningExplanationReference, type PlanningExplanationResponse } from "@/lib/planning";
import { formatAnnualRateDecimalString, formatBRDate, formatBRLDecimalString } from "@/lib/planningLocale";

function errorMessage(error: unknown): string {
  if (error instanceof AuthError) return "Autorização negada. Entre novamente para solicitar a explicação.";
  if (error instanceof APIRequestError) {
    if (error.code === "DEMO_DISABLED") return "O serviço demonstrativo está desabilitado.";
    if (error.code === "AUDIT_UNAVAILABLE") return "A auditoria está indisponível. Nenhuma explicação foi publicada.";
    if (error.code === "REFERENCE_OWNER_MISMATCH") return "Esta referência pertence a outro usuário. Calcule novamente nesta sessão.";
    if (error.status === 410) return "A referência expirou. Calcule a projeção novamente.";
    if (error.status === 403 || error.status === 401) return "Autorização negada para explicar este resultado.";
    if (error.status === 422) return "A resposta foi rejeitada pela validação. Nenhuma explicação foi publicada.";
    if (error.status === 404 || error.status === 409) return "A referência não está disponível. Calcule a projeção novamente.";
  }
  return "Não foi possível obter a explicação. Tente novamente ou recalcule o cenário.";
}

function displayText(text: string, scenario: PlanningExplanationResponse["content"]["scenario"]) {
  let formatted = text;
  const amounts = [...Object.values(scenario.values), scenario.assumptions.scenario_monthly_contribution];
  for (const amount of [...new Set(amounts)].sort((a, b) => b.length - a.length)) {
    formatted = formatted.replaceAll(`${amount} BRL`, formatBRLDecimalString(amount));
  }
  for (const date of [scenario.as_of_date, scenario.period_end]) formatted = formatted.replaceAll(date, formatBRDate(date));
  return formatted;
}

export function ProjectionExplanation({ reference }: { reference: PlanningExplanationReference }) {
  const [explanation, setExplanation] = useState<PlanningExplanationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const current = useRef(0);
  useEffect(() => () => { current.current += 1; controller.current?.abort(); }, []);

  async function requestExplanation() {
    if (loading) return;
    setExplanation(null); setError(null);
    if (Date.now() >= Date.parse(reference.expires_at)) {
      setError("A referência expirou. Calcule a projeção novamente."); return;
    }
    const sequence = ++current.current;
    const abort = new AbortController(); controller.current = abort;
    setLoading(true);
    try {
      const result = await explainPlanningProjection(reference.reference, abort.signal);
      if (abort.signal.aborted || sequence !== current.current) return;
      if (result.status !== "APPROVED" || result.demonstration !== true || result.provider_id !== "planning.fake" || result.validation.factual !== "VALIDATED" || result.validation.structure !== "VALID") throw new Error("Unapproved response");
      setExplanation(result);
    } catch (caught) {
      if (!abort.signal.aborted && sequence === current.current) setError(errorMessage(caught));
    } finally {
      if (!abort.signal.aborted && sequence === current.current) setLoading(false);
    }
  }

  const scenario = explanation?.content.scenario;
  return <section aria-label="Explicação do resultado" className="mt-5 space-y-4 rounded-xl border border-border bg-card p-4 sm:p-5">
    <p className="text-xs font-medium text-muted-foreground">Demonstração — explicação simulada e validada</p>
    <p className="text-xs text-muted-foreground">Use apenas valores fictícios. Esta demonstração não executa um modelo de IA real.</p>
    <button type="button" disabled={loading} onClick={() => void requestExplanation()} className="min-h-11 rounded-lg border border-border bg-muted/30 px-4 text-sm font-medium text-foreground hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-60">
      {loading ? "Validando explicação…" : "Explicar este resultado"}
    </button>
    {loading ? <p role="status" className="text-sm text-muted-foreground">Preparando e validando a explicação simulada…</p> : null}
    {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null}
    {explanation && scenario ? <div role="status" className="space-y-4 text-sm leading-relaxed text-foreground">
      <p className="font-medium text-success-foreground">Explicação validada</p>
      <div><h3 className="font-semibold">Resumo</h3><p>{displayText(explanation.content.summary, scenario)}</p><p className="mt-2">{displayText(explanation.content.financial_meaning, scenario)}</p></div>
      <dl className="grid gap-3 sm:grid-cols-2">
        {[["Patrimônio inicial", scenario.values.initial_wealth], ["Patrimônio projetado", scenario.values.final_wealth], ["Aportes totais", scenario.values.total_contributions], ["Crescimento projetado", scenario.values.total_projected_growth]].map(([label, amount]) => <div key={label}><dt className="text-xs text-muted-foreground">{label}</dt><dd className="font-medium tabular-nums">{formatBRLDecimalString(amount)}</dd></div>)}
      </dl>
      <div><h3 className="font-semibold">Premissas</h3><ul className="list-inside list-disc space-y-1">
        <li>Horizonte: {scenario.horizon_months} meses · Data-base: {formatBRDate(scenario.as_of_date)}</li>
        <li>Aporte mensal: {formatBRLDecimalString(scenario.assumptions.scenario_monthly_contribution)}</li>
        <li>Taxa anual assumida: {formatAnnualRateDecimalString(scenario.assumptions.expected_return_rate)}</li>
        <li>{scenario.assumptions.output_mode === "REAL" ? "Valores reais" : "Valores nominais"} · Aportes ao final do mês</li>
        {scenario.assumptions.inflation_rate !== null ? <li>Inflação assumida: {formatAnnualRateDecimalString(scenario.assumptions.inflation_rate)}</li> : null}
      </ul></div>
      <div><h3 className="font-semibold">Fontes</h3><p>Premissas manuais informadas · Resultado calculado pelo Planning</p><ul className="text-xs text-muted-foreground">{explanation.content.source_reference_ids.map(source => <li key={source}>{source}</li>)}</ul></div>
      <div><h3 className="font-semibold">Limitações</h3>{explanation.content.limitations.map(line => <p key={line}>{line}</p>)}</div>
    </div> : null}
  </section>;
}
