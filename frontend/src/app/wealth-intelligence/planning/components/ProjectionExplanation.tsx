"use client";

import { useEffect, useRef, useState } from "react";
import { APIRequestError, AuthError } from "@/lib/api";
import { explainPlanningProjection, type PlanningExplanationReference, type PlanningExplanationResponse } from "@/lib/planning";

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

export function ProjectionExplanation({ reference }: { reference: PlanningExplanationReference }) {
  return <ExplanationSession key={reference.reference} reference={reference} />;
}

function ExplanationSession({ reference }: { reference: PlanningExplanationReference }) {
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
      if (result.status !== "APPROVED" || result.demonstration !== true || result.provider_id !== "planning.fake" || result.validation.factual !== "VALIDATED" || result.validation.structure !== "VALID") {
        setError("A explicação foi rejeitada pela validação. Nenhuma apresentação foi publicada.");
        return;
      }
      if (!result.presentation || result.presentation.scenario.completeness !== "COMPLETE") {
        setError("Não há apresentação certificada disponível para este resultado.");
        return;
      }
      setExplanation(result);
    } catch (caught) {
      if (!abort.signal.aborted && sequence === current.current) setError(errorMessage(caught));
    } finally {
      if (!abort.signal.aborted && sequence === current.current) setLoading(false);
    }
  }

  const presentation = explanation?.presentation;
  return <section aria-label="Entenda sua projeção" className="mt-5 min-w-0 space-y-4 rounded-xl border border-border bg-card p-4 sm:p-5">
    <div className="space-y-1">
      <h2 className="text-lg font-semibold">Entenda sua projeção</h2>
      <p className="text-xs text-muted-foreground">Demonstração — explicação financeira com dados fictícios</p>
      <p className="text-xs text-muted-foreground">Provedor Fake · Apresentação do FinAnalytics</p>
    </div>
    <button type="button" disabled={loading} onClick={() => void requestExplanation()} className="min-h-11 rounded-lg border border-border bg-muted/30 px-4 text-sm font-medium text-foreground hover:bg-muted/60 focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-60">
      {loading ? "Validando explicação…" : "Explicar este resultado"}
    </button>
    {loading ? <p role="status" className="text-sm text-muted-foreground">Preparando e validando a explicação simulada…</p> : null}
    {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null}
    {presentation ? <div className="space-y-5 break-words text-sm leading-relaxed text-foreground">
      <p role="status" className="text-xs font-medium text-success-foreground">Explicação validada</p>
      <div className="space-y-1"><h3 className="text-xs font-medium text-muted-foreground">Resultado principal</h3><p className="text-lg font-semibold leading-relaxed sm:text-xl">{presentation.summary}</p></div>
      <div className="space-y-1"><h3 className="font-semibold">Composição</h3><p>{presentation.financial_meaning}</p></div>
      <div className="space-y-1"><h3 className="font-semibold">Premissas e referência temporal</h3><ul className="list-outside list-disc space-y-1 pl-4">
        {presentation.important_assumptions.map(line => <li key={line}>{line}</li>)}
      </ul></div>
      <div className="space-y-1 text-muted-foreground"><h3 className="font-semibold">Limitações</h3>{presentation.limitations.map(line => <p key={line}>{line}</p>)}</div>
      <div className="space-y-1 text-muted-foreground"><h3 className="font-semibold">Fontes</h3><ul className="space-y-1 text-xs">{presentation.source_reference_ids.map(source => <li key={source}>{source}</li>)}</ul></div>
    </div> : null}
  </section>;
}
