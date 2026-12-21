"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { Calculator, LoaderCircle } from "lucide-react";

import { useRouter } from "next/navigation";
import { useTransientAnalysis } from "../../TransientAnalysisContext";
import { proposePlanningFire } from "../../planningFireTransfer";

import type { Goal } from "@/app/goals/types";
import { useAuth } from "@/contexts/AuthContext";
import { ShowOnWealthHomeButton } from "@/app/wealth-intelligence/components/ShowOnWealthHomeButton";
import { projectPlanning, type ForwardProjectionResponse, type PortfolioSourcePreview, type ProjectionRequest } from "@/lib/planning";
import { formatBRLDecimalString, formatReferenceMonth } from "@/lib/planningLocale";

import { CapabilityEmpty, CapabilityError, CapabilityPanel, CapabilityResultState } from "./CapabilityPanel";
import { PlanningInputs } from "./PlanningInputs";
import { ProjectionResult } from "./PlanningResults";
import { ProjectionExplanation } from "./ProjectionExplanation";
import { ProjectionExplainerCard } from "@/components/wealth-intelligence/ProjectionExplainerCard";
import { SavedScenarios } from "./SavedScenarios";
import { PortfolioPreview, portfolioPreviewChanged, usePortfolioSourcePreview } from "./PortfolioSourcePreview";
import { SelicReference } from "./SelicReference";
import { IpcaReference } from "./IpcaReference";
import { seedProjectionComparison, type ProjectionComparisonSeed } from "./projectionComparison";
import { projectionStillCurrent, type AcceptedProjection } from "./projectionTransfer";
import {
  createPlanningInput,
  PlanningInputError,
  portfolioSourceUnavailableMessage,
  resolveAsOfDate,
  toInitialWealthSelector,
  toProjectionAssumptions,
  type PlanningInputField,
  type PlanningInputState,
} from "./planningForm";

type ProjectionProps = { goals: Goal[]; onCompare?: (seed: ProjectionComparisonSeed) => void; initialInput?: PlanningInputState; inferenceAuthorized?: boolean };

export function ProjectionCapability(props: ProjectionProps) {
  const { user, token, isLoading } = useAuth();
  if (isLoading || !user || !token) return <CapabilityEmpty>Entre na sua conta para simular.</CapabilityEmpty>;
  return <ProjectionSession key={`${user.id}:${token}`} {...props} />;
}

function ProjectionSession({ goals, onCompare, initialInput, inferenceAuthorized }: ProjectionProps) {
  const router = useRouter();
  const { proposeFire } = useTransientAnalysis();
  const [input, setInput] = useState<PlanningInputState>(() => initialInput ? { ...initialInput } : createPlanningInput());
  const [result, setResult] = useState<ForwardProjectionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<PlanningInputField, string>>>({});
  const [submittedSnapshot, setSubmittedSnapshot] = useState<string | null>(null);
  const [acceptedProjection, setAcceptedProjection] = useState<AcceptedProjection | null>(null);
  const [resultPreview, setResultPreview] = useState<PortfolioSourcePreview | null>(null);
  const [resumed, setResumed] = useState(false);
  const portfolioPreview = usePortfolioSourcePreview(input.source === "INVESTMENT_PORTFOLIO_SNAPSHOT", input.asOfDate);
  const currentSnapshot = JSON.stringify(input);
  let referenceDate: string | null = null;
  try { referenceDate = resolveAsOfDate(input.asOfDate, new Date()); } catch { /* The existing form reports invalid dates. */ }
  const sequence = useRef(0);
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => { sequence.current += 1; controller.current?.abort(); }, []);

  function updateInput(next: PlanningInputState) {
    if (next.source !== input.source || next.asOfDate !== input.asOfDate) portfolioPreview.refresh();
    sequence.current += 1; controller.current?.abort(); setLoading(false); setInput(next);
  }

  function resumeSavedInput(next: PlanningInputState) {
    updateInput(next);
    setResult(null);
    setAcceptedProjection(null);
    setSubmittedSnapshot(null);
    setResultPreview(null);
    setError(null);
    setFieldErrors({});
    setResumed(true);
  }

  function clearFieldError(field: PlanningInputField) {
    setFieldErrors((current) => {
      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setAcceptedProjection(null);

    const submittedAt = new Date();
    const previewAtSubmit = portfolioPreview.state.status === "ready" ? portfolioPreview.state.preview : null;
    let request: ProjectionRequest;
    try {
      request = {
        initial_wealth: toInitialWealthSelector(input, submittedAt),
        assumptions: toProjectionAssumptions(input, submittedAt),
      };
    } catch (caught) {
      if (caught instanceof PlanningInputError) {
        setFieldErrors({ [caught.field]: caught.message });
        return;
      }
      throw caught;
    }

    setLoading(true);
    const submittedSequence = ++sequence.current;
    controller.current?.abort();
    const abort = new AbortController(); controller.current = abort;
    try {
      const response = await projectPlanning(request, abort.signal);
      if (abort.signal.aborted || submittedSequence !== sequence.current) return;
      if (!response) throw new Error("Planning response is unavailable");
      setResult(response);
      setAcceptedProjection({ request, submittedAt });
      setResultPreview(previewAtSubmit);
      setSubmittedSnapshot(currentSnapshot);
    } catch {
      if (abort.signal.aborted || submittedSequence !== sequence.current) return;
      if (input.source === "INVESTMENT_PORTFOLIO_SNAPSHOT") portfolioPreview.invalidate();
      setError(portfolioSourceUnavailableMessage(input) ?? "Não foi possível executar a projeção. Revise os dados informados e tente novamente.");
    } finally {
      if (!abort.signal.aborted && submittedSequence === sequence.current) setLoading(false);
    }
  }

  const eligibleProjection = onCompare && acceptedProjection && !loading && !error
    && projectionStillCurrent(input, acceptedProjection, new Date());
  const comparisonSeed = eligibleProjection ? seedProjectionComparison(acceptedProjection) : null;

  function compareProjection() {
    if (!comparisonSeed || !acceptedProjection || !onCompare) return;
    if (projectionStillCurrent(input, acceptedProjection, new Date())) onCompare(comparisonSeed);
    else setAcceptedProjection(null);
  }

  return (
    <CapabilityPanel title="Projeção">
      {initialInput ? <p role="status" className="text-sm text-muted-foreground">Premissas iniciadas a partir do aporte calculado. Revise os valores antes de executar a projeção.</p> : null}
      <form className="space-y-5" onSubmit={handleSubmit}>
        <PlanningInputs value={input} onChange={updateInput} goals={goals} idPrefix="projection" fieldErrors={fieldErrors} onFieldChange={clearFieldError}
          preciseObservation={Boolean(initialInput) || resumed}
          returnReference={input.returnType === "NOMINAL" && input.outputMode === "NOMINAL" ? (
            <SelicReference
              key={JSON.stringify([referenceDate, input.asOfDate, input.source, input.goalId])}
              asOfDate={referenceDate}
              currentReturn={input.expectedReturnRate}
              onAdopt={expectedReturnRate => {
                updateInput({ ...input, expectedReturnRate });
                clearFieldError("expectedReturnRate");
              }}
            />
          ) : null}
          inflationReference={
            <IpcaReference
              key={JSON.stringify([referenceDate, input.asOfDate, input.source, input.goalId])}
              asOfDate={referenceDate}
            />
          }
        />
        <PortfolioPreview state={portfolioPreview.state} onRefresh={portfolioPreview.refresh} />
        <div className="flex justify-end border-t border-border pt-4">
        <button type="submit" disabled={loading} className="inline-flex min-h-10 min-w-40 items-center justify-center gap-2 rounded-xl bg-violet-300 px-4 text-sm font-semibold text-zinc-950 transition-colors hover:bg-violet-200 disabled:cursor-not-allowed disabled:opacity-60">
          {loading ? <LoaderCircle aria-hidden="true" className="animate-spin" size={16} /> : <Calculator aria-hidden="true" size={16} />}
          {loading ? "Calculando..." : "Executar projeção"}
        </button>
        </div>
      </form>
      <SavedScenarios input={input} onResume={resumeSavedInput} />
      <button type="button" disabled={input.source !== "USER_PROVIDED_SCENARIO" || loading}
        className="my-3 min-h-11 rounded-xl border border-border px-4 text-sm disabled:opacity-50"
        onClick={() => {
          try {
            if (proposeFire(proposePlanningFire(input))) router.push("/wealth-intelligence/fire");
          } catch (caught) { setError(caught instanceof Error ? caught.message : "Revise as premissas."); }
        }}>Continuar análise no FIRE</button>
      {error ? <CapabilityError message={error} onDismiss={() => setError(null)} /> : null}
      {result && resultPreview && result.initial_wealth_fact.source === "INVESTMENT_PORTFOLIO_SNAPSHOT"
        && portfolioPreviewChanged(resultPreview, result.initial_wealth_fact, result.as_of_date) ? (
          <p role="alert" className="rounded-xl border border-border p-3 text-sm">
            A origem patrimonial mudou desde a prévia. O cálculo utilizou {formatBRLDecimalString(result.initial_wealth_fact.amount)}
            {result.initial_wealth_fact.as_of.reference_month ? `, competência ${formatReferenceMonth(result.initial_wealth_fact.as_of.reference_month)}` : ""}, conforme nova leitura. Confira a origem utilizada no resultado.
          </p>
        ) : null}
      <CapabilityResultState hasResult={result !== null} loading={loading} dirty={result !== null && submittedSnapshot !== currentSnapshot} loadingLabel="Calculando projeção" empty={<CapabilityEmpty>Informe as premissas para visualizar a trajetória.</CapabilityEmpty>} action={result && error === null ? <ShowOnWealthHomeButton analysis={{ domain: "PLANNING", kind: "PROJECTION", result: { ...result, explanation_reference: undefined } }} /> : null}>
        {result ? <ProjectionResult result={result} /> : null}
      </CapabilityResultState>
      {onCompare && result && !loading ? (
        <div className="space-y-2">
          {comparisonSeed ? (
            <button type="button" onClick={compareProjection}
              className="min-h-11 rounded-xl border border-border px-4 text-sm font-semibold text-foreground hover:bg-muted/45 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              Comparar a partir desta projeção
            </button>
          ) : (
            <p role="status" className="text-sm text-muted-foreground">
              {eligibleProjection
                ? "As premissas ou a fonte desta projeção não são compatíveis com a transferência."
                : "Execute a projeção com as premissas atuais antes de transferi-las para Comparar."}
            </p>
          )}
        </div>
      ) : null}
      {result && submittedSnapshot !== currentSnapshot ? <p role="status" className="text-sm text-muted-foreground">Resultado alterado. Calcule novamente antes de solicitar uma explicação.</p> : null}
      {result && !loading && !error && submittedSnapshot === currentSnapshot && result.initial_wealth_fact.source === "USER_PROVIDED_SCENARIO" ? (
        <div className="space-y-3">
          {result.explanation_reference ? (
            <ProjectionExplanation key={result.explanation_reference.reference} reference={result.explanation_reference} />
          ) : (
            <p className="text-xs text-muted-foreground">A explicação demonstrativa está desabilitada para este resultado.</p>
          )}
          {acceptedProjection && acceptedProjection.request.initial_wealth.source === "USER_PROVIDED_SCENARIO" ? (
            <ProjectionExplainerCard
              key={`local-explainer:${submittedSnapshot}`}
              scenarioId="planning-declared-projection"
              initialWealth={acceptedProjection.request.initial_wealth}
              assumptions={acceptedProjection.request.assumptions}
              contextLabel="projeção"
              inferenceAuthorized={inferenceAuthorized}
            />
          ) : null}
        </div>
      ) : null}
    </CapabilityPanel>
  );
}
