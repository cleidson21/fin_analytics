"use client";

import { useEffect, useRef, useState } from "react";

import { useAuth } from "@/contexts/AuthContext";
import { useTransientAnalysis } from "../TransientAnalysisContext";
import { transferLabels } from "../planningFireTransfer";
import { verifyIntegratedReview, type ComparisonFireOrigin, type IntegratedReview } from "../integratedReview";

import { PageLayout } from "@/components/layout/PageLayout";
import { analyzeFire, type FireAnalysisType } from "@/lib/fire";

import { ShowOnWealthHomeButton } from "../components/ShowOnWealthHomeButton";
import { FireInputs } from "./components/FireInputs";
import { GoalFireContextPanel, useGoalFireReview } from "./components/GoalFireContextPanel";
import { buildFireRequest, createFireForm, FireInputError, normalizeFireMode } from "./components/fireForm";
import {
  beginFireSubmission,
  completeFireSubmission,
  createFireResultState,
  failFireSubmission,
  FireResultRegion,
} from "./components/FireResults";

export default function FirePage() {
  const { user, token, isLoading } = useAuth();
  const { fireSessionExpired } = useTransientAnalysis();
  if (isLoading || !user || !token || fireSessionExpired) return <p>Entre na sua conta para analisar FIRE.</p>;
  return <FireSession key={`${user.id}:${token}`} userId={user.id} />;
}

function FireSession({ userId }: { userId: string }) {
  const {
    fireProposal, comparisonFireDraft, rememberFireForm, clearFireProposal,
    comparisonOrigin, invalidateComparisonOrigin, clearIntegratedReview,
    goalFire, clearGoalFire, getGoalFireDraft,
  } = useTransientAnalysis();
  const [form, setForm] = useState(() => comparisonFireDraft ?? (goalFire && getGoalFireDraft()) ?? createFireForm());
  const goalReview = useGoalFireReview(goalFire ?? null, userId, clearGoalFire);
  const [errors, setErrors] = useState<Partial<Record<string, string>>>({});
  const [resultState, setResultState] = useState(createFireResultState);
  const [appliedOrigin, setAppliedOrigin] = useState<ComparisonFireOrigin | null>(null);
  const [integratedReview, setIntegratedReview] = useState<IntegratedReview | null>(null);
  const submissionVersion = useRef(0);
  const formRevision = useRef(0);
  useEffect(() => { rememberFireForm(form); }, [form, rememberFireForm]);
  const currentSnapshot = JSON.stringify(form);
  const needsTransferredInflation = form.mode === "PROJECTED_DATE" && form.observedAt
    && form.returnType === "NOMINAL" && !form.inflation.trim();
  const submitLabel = form.mode === "SUMMARY"
    ? "Analisar independência"
    : form.mode === "PROJECTED_DATE"
      ? "Projetar data"
      : "Calcular aporte";

  const activeOrigin = !fireProposal && appliedOrigin === comparisonOrigin ? appliedOrigin : null;
  const review = integratedReview?.origin === activeOrigin ? integratedReview : null;

  function invalidateReview() {
    formRevision.current += 1;
    setIntegratedReview(null);
    clearIntegratedReview();
  }

  const patch = (value: Partial<typeof form>) => {
    invalidateReview();
    setForm((current) => ({
      ...current,
      ...value,
      observedAt: (value.wealth !== undefined && value.wealth !== current.wealth)
        || (value.source !== undefined && value.source !== current.source) ? undefined : current.observedAt,
    }));
  };
  const changeMode = (mode: FireAnalysisType) => {
    if (mode !== form.mode) invalidateReview();
    setForm((current) => normalizeFireMode(current, mode));
    setErrors({});
  };

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (fireProposal || !goalReview.canSubmit || resultState.pending) return;
    setErrors({});

    let request;
    try {
      request = buildFireRequest(form, new Date());
    } catch (error) {
      if (error instanceof FireInputError) setErrors({ [error.field]: error.message });
      return;
    }

    const submittedSnapshot = currentSnapshot;
    const beforeValidation = formRevision.current;
    if (goalFire && (!await goalReview.revalidate() || beforeValidation !== formRevision.current)) return;
    invalidateReview();
    const revision = formRevision.current;
    const executedAt = new Date().toISOString();
    const submission = ++submissionVersion.current;
    setResultState((current) => beginFireSubmission(current));
    try {
      const response = await analyzeFire(request);
      if (submission !== submissionVersion.current) return;
      if (!response) throw new Error("Não foi possível concluir a análise agora.");
      setResultState((current) => completeFireSubmission(current, response, submittedSnapshot));
      if (revision === formRevision.current) {
        setIntegratedReview(verifyIntegratedReview(activeOrigin, request, response, executedAt));
      }
    } catch (error) {
      if (submission !== submissionVersion.current) return;
      setResultState((current) => failFireSubmission(
        current,
        error instanceof Error ? error.message : "Não foi possível concluir a análise agora.",
      ));
    }
  }

  return (
    <PageLayout title="Independência Financeira" subtitle="" hideTitle>
      <main className="mx-auto w-full max-w-5xl py-2">
        <h1 className="sr-only">Independência Financeira</h1>
        <GoalFireContextPanel review={goalReview} />
        {fireProposal && <section aria-label="Revisar premissas do Planning" className="mb-4 rounded-2xl border border-border p-4 space-y-3">
          <h2 className="font-semibold">Revisar premissas do Planning</h2>
          {fireProposal.comparison && (
            <div className="space-y-1 text-sm">
              <p className="break-words">Origem: Planning → Comparar · {fireProposal.comparison.name}</p>
              <p>Patrimônio declarado em <time dateTime={fireProposal.comparison.observedAt}>{new Date(fireProposal.comparison.observedAt).toLocaleString("pt-BR")}</time>.</p>
            </div>
          )}
          <p>{fireProposal.comparison ? "Patrimônio declarado · Previsão de alcance" : "Cenário declarado · USER_PROVIDED_SCENARIO. Aplicação na modalidade Previsão de alcance."}</p>
          <dl className="grid gap-2 sm:grid-cols-2">
            {(Object.keys(transferLabels) as Array<keyof typeof transferLabels>).map(field => <div key={field}>
              <dt className="text-sm text-muted-foreground">{transferLabels[field]}</dt>
              <dd className="break-words">{fireProposal[field] || (
                field === "inflation" && fireProposal.comparison && fireProposal.returnType === "REAL"
                  ? "Dispensada para retorno real"
                  : "Preenchimento manual pendente"
              )}</dd>
              {form[field] !== "" && form[field] !== fireProposal[field] && <p className="text-sm">Substituirá a entrada atual {form[field]}.</p>}
            </div>)}
          </dl>
          <p>Informe gastos de aposentadoria e taxa de retirada. Inflação é obrigatória para retorno nominal. O horizonte representa meses de projeção.</p>
          <button type="button" className="min-h-11 rounded-xl border border-border px-4" onClick={() => {
            const { comparison, ...fields } = fireProposal;
            submissionVersion.current += 1;
            invalidateReview();
            setAppliedOrigin(comparison?.origin ?? null);
            setForm(current => ({ ...current, ...fields, observedAt: comparison?.observedAt, source: "USER_PROVIDED_SCENARIO", mode: "PROJECTED_DATE" }));
            setErrors({}); setResultState(createFireResultState()); clearFireProposal();
          }}>Confirmar e aplicar premissas</button>
          <button type="button" className="ml-2 min-h-11 px-4" onClick={fireProposal.comparison?.origin ? invalidateComparisonOrigin : clearFireProposal}>Cancelar transferência</button>
        </section>}
        <form onSubmit={submit} className="rounded-2xl border border-border bg-muted/30 p-4 sm:p-5">
          <FireInputs value={form} errors={errors} onChange={patch} onMode={changeMode} />
          {needsTransferredInflation ? <p className="mt-3 text-sm text-muted-foreground">Informe a inflação anual em Premissas avançadas para projetar com retorno nominal.</p> : null}
          <div className="mt-5 flex justify-end border-t border-border pt-4">
            <button
              type="submit"
              disabled={resultState.pending || Boolean(fireProposal) || !goalReview.canSubmit}
              className="w-full rounded-xl bg-violet-300 px-5 py-2.5 text-sm font-semibold text-zinc-950 transition-colors hover:bg-violet-200 focus-visible:outline focus-visible:outline-2 focus-visible:outline-violet-300 disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto"
            >
              {resultState.pending ? "Calculando…" : submitLabel}
            </button>
          </div>
        </form>
        <FireResultRegion
          state={resultState}
          currentSnapshot={currentSnapshot}
          action={resultState.result ? (
            <div className="flex flex-wrap items-center justify-end gap-2">
              {review ? <ShowOnWealthHomeButton analysis={{ domain: "FIRE", kind: "INTEGRATED_REVIEW", ...review }} /> : null}
              {activeOrigin && !review ? <p className="text-sm text-muted-foreground">Esta execução FIRE está disponível para revisão avulsa.</p> : null}
              <ShowOnWealthHomeButton analysis={{ domain: "FIRE", kind: "FIRE_ANALYSIS", result: resultState.result }} />
            </div>
          ) : null}
        />
      </main>
    </PageLayout>
  );
}
