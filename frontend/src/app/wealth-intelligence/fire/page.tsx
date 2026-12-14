"use client";

import { useEffect, useRef, useState } from "react";
import { Flame } from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { analyzeFire, type FireAnalysisType } from "@/lib/fire";
import { ShowOnWealthHomeButton } from "../components/ShowOnWealthHomeButton";
import {
  verifyIntegratedReview,
  type ComparisonFireOrigin,
  type IntegratedReview,
} from "../integratedReview";
import { transferLabels } from "../planningFireTransfer";
import { useTransientAnalysis } from "../TransientAnalysisContext";
import { buildFireRequest, createFireForm, FireInputError, normalizeFireMode } from "./components/fireForm";
import { FireInputs } from "./components/FireInputs";
import {
  beginFireSubmission,
  completeFireSubmission,
  createFireResultState,
  failFireSubmission,
  FireResultRegion,
} from "./components/FireResults";
import { GoalFireContextPanel, useGoalFireReview } from "./components/GoalFireContextPanel";

export default function FirePage() {
  const { user, token, isLoading } = useAuth();
  const { fireSessionExpired } = useTransientAnalysis();
  if (isLoading || !user || !token || fireSessionExpired) {
    return (
      <PageLayout title="Independência Financeira" hideTitle>
        <AuthRequiredCard title="Independência Financeira" />
      </PageLayout>
    );
  }
  return <FireSession key={`${user.id}:${token}`} userId={user.id} />;
}

function FireSession({ userId }: { userId: string }) {
  const {
    fireProposal,
    comparisonFireDraft,
    rememberFireForm,
    clearFireProposal,
    comparisonOrigin,
    invalidateComparisonOrigin,
    clearIntegratedReview,
    goalFire,
    clearGoalFire,
    getGoalFireDraft,
  } = useTransientAnalysis();
  const [form, setForm] = useState(
    () => comparisonFireDraft ?? (goalFire && getGoalFireDraft()) ?? createFireForm(),
  );
  const goalReview = useGoalFireReview(goalFire ?? null, userId, clearGoalFire);
  const [errors, setErrors] = useState<Partial<Record<string, string>>>({});
  const [resultState, setResultState] = useState(createFireResultState);
  const [appliedOrigin, setAppliedOrigin] = useState<ComparisonFireOrigin | null>(null);
  const [integratedReview, setIntegratedReview] = useState<IntegratedReview | null>(null);
  const submissionVersion = useRef(0);
  const formRevision = useRef(0);

  useEffect(() => {
    rememberFireForm(form);
  }, [form, rememberFireForm]);

  const currentSnapshot = JSON.stringify(form);
  const needsTransferredInflation =
    form.mode === "PROJECTED_DATE" &&
    form.observedAt &&
    form.returnType === "NOMINAL" &&
    !form.inflation.trim();
  const submitLabel =
    form.mode === "SUMMARY"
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
      observedAt:
        (value.wealth !== undefined && value.wealth !== current.wealth) ||
        (value.source !== undefined && value.source !== current.source)
          ? undefined
          : current.observedAt,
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
    if (goalFire && (!(await goalReview.revalidate()) || beforeValidation !== formRevision.current)) {
      return;
    }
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
      setResultState((current) =>
        failFireSubmission(
          current,
          error instanceof Error ? error.message : "Não foi possível concluir a análise agora.",
        ),
      );
    }
  }

  return (
    <PageLayout title="Independência Financeira" subtitle="" hideTitle>
      <main className="mx-auto w-full max-w-5xl space-y-5 py-1">
        <h1 className="sr-only">Independência Financeira</h1>

        {/* Compact executive toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted-foreground">
              Estime capital necessário, prazo de alcance ou aporte mensal sob suas premissas
            </span>
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre a análise FIRE"
              title="Como funciona a análise FIRE"
            >
              <p>
                Todos os cálculos são executados pelo motor backend sob demanda, em termos reais,
                separando explicitamente carteira elegível de simulações hipotéticas informadas por
                você.
              </p>
            </ContextualHelp>
          </div>
          <StatusBadge tone={form.source === "USER_PROVIDED_SCENARIO" ? "info" : "positive"} dot>
            {form.source === "USER_PROVIDED_SCENARIO" ? "Cenário hipotético" : "Carteira elegível"}
          </StatusBadge>
        </div>

        <GoalFireContextPanel review={goalReview} />

        {fireProposal && (
          <SurfaceCard
            as="section"
            aria-label="Revisar premissas do Planning"
            className="space-y-3 border-brand/30 p-5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-foreground">
                Revisar premissas do Planning
              </h2>
              <StatusBadge tone="info">Transferência pendente</StatusBadge>
            </div>
            {fireProposal.comparison && (
              <div className="space-y-1 text-xs text-muted-foreground">
                <p className="break-words text-foreground">
                  Origem: Planning → Comparar · {fireProposal.comparison.name}
                </p>
                <p>
                  Patrimônio declarado em{" "}
                  <time dateTime={fireProposal.comparison.observedAt}>
                    {new Date(fireProposal.comparison.observedAt).toLocaleString("pt-BR")}
                  </time>
                  .
                </p>
              </div>
            )}
            <p className="text-xs text-muted-foreground">
              {fireProposal.comparison
                ? "Patrimônio declarado · Previsão de alcance"
                : "Cenário declarado · USER_PROVIDED_SCENARIO. Aplicação na modalidade Previsão de alcance."}
            </p>
            <dl className="grid gap-2.5 sm:grid-cols-2">
              {(Object.keys(transferLabels) as Array<keyof typeof transferLabels>).map((field) => (
                <div
                  key={field}
                  className="rounded-lg border border-border-subtle bg-surface/60 px-3 py-2 text-xs"
                >
                  <dt className="text-muted-foreground">{transferLabels[field]}</dt>
                  <dd className="mt-0.5 break-words font-medium text-foreground">
                    {fireProposal[field] ||
                      (field === "inflation" &&
                      fireProposal.comparison &&
                      fireProposal.returnType === "REAL"
                        ? "Dispensada para retorno real"
                        : "Preenchimento manual pendente")}
                  </dd>
                  {form[field] !== "" && form[field] !== fireProposal[field] && (
                    <p className="mt-1 text-[11px] text-warning-foreground">
                      Substituirá a entrada atual {form[field]}.
                    </p>
                  )}
                </div>
              ))}
            </dl>
            <p className="text-xs text-muted-foreground">
              Informe gastos de aposentadoria e taxa de retirada. Inflação é obrigatória para
              retorno nominal. O horizonte representa meses de projeção.
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              <Button
                type="button"
                size="sm"
                onClick={() => {
                  const { comparison, ...fields } = fireProposal;
                  submissionVersion.current += 1;
                  invalidateReview();
                  setAppliedOrigin(comparison?.origin ?? null);
                  setForm((current) => ({
                    ...current,
                    ...fields,
                    observedAt: comparison?.observedAt,
                    source: "USER_PROVIDED_SCENARIO",
                    mode: "PROJECTED_DATE",
                  }));
                  setErrors({});
                  setResultState(createFireResultState());
                  clearFireProposal();
                }}
              >
                Confirmar e aplicar premissas
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={
                  fireProposal.comparison?.origin ? invalidateComparisonOrigin : clearFireProposal
                }
              >
                Cancelar transferência
              </Button>
            </div>
          </SurfaceCard>
        )}

        <SurfaceCard className="p-5 sm:p-6">
          <form onSubmit={submit}>
            <FireInputs value={form} errors={errors} onChange={patch} onMode={changeMode} />
            {needsTransferredInflation ? (
              <p className="mt-3 text-xs text-warning-foreground">
                Informe a inflação anual em Premissas avançadas para projetar com retorno nominal.
              </p>
            ) : null}
            <div className="mt-5 flex justify-end border-t border-border-subtle pt-4">
              <Button
                type="submit"
                disabled={resultState.pending || Boolean(fireProposal) || !goalReview.canSubmit}
                className="w-full sm:w-auto"
              >
                <Flame className="h-4 w-4" aria-hidden="true" />
                {resultState.pending ? "Calculando…" : submitLabel}
              </Button>
            </div>
          </form>
        </SurfaceCard>

        <FireResultRegion
          state={resultState}
          currentSnapshot={currentSnapshot}
          action={
            resultState.result ? (
              <div className="flex flex-wrap items-center justify-end gap-2">
                {review ? (
                  <ShowOnWealthHomeButton
                    analysis={{ domain: "FIRE", kind: "INTEGRATED_REVIEW", ...review }}
                  />
                ) : null}
                {activeOrigin && !review ? (
                  <p className="text-xs text-muted-foreground">
                    Esta execução FIRE está disponível para revisão avulsa.
                  </p>
                ) : null}
                <ShowOnWealthHomeButton
                  analysis={{ domain: "FIRE", kind: "FIRE_ANALYSIS", result: resultState.result }}
                />
              </div>
            ) : null
          }
        />
      </main>
    </PageLayout>
  );
}
