"use client";

import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import { BarChart3, Bookmark, ChevronDown, LoaderCircle, Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";

import type { Goal } from "@/app/goals/types";
import { useTransientAnalysis } from "../../TransientAnalysisContext";
import { ShowOnWealthHomeButton } from "@/app/wealth-intelligence/components/ShowOnWealthHomeButton";
import {
  comparePlanningScenarios,
  type OutputMode,
  type ScenarioArchetype,
} from "@/lib/planning";
import type { SavedScenarioSummary } from "@/lib/savedPlanningScenarios";
import { formatLocalISODate } from "@/lib/planningLocale";
import { proposeComparedScenario, type AcceptedComparison } from "./comparisonFireTransfer";

import { CapabilityEmpty, CapabilityError, CapabilityPanel, CapabilityResultState } from "./CapabilityPanel";
import { PlanningInputs } from "./PlanningInputs";
import { ScenarioComparisonResult } from "./PlanningResults";
import type { ProjectionComparisonSeed } from "./projectionComparison";
import { seedProjectionInput } from "./projectionTransfer";
import { createPlanningInput, portfolioSourceUnavailableMessage, type PlanningInputField, type PlanningInputState } from "./planningForm";
import {
  buildScenarioComparisonRequest,
  createScenarioComparisonSharedContext,
  referenceAfterScenarioRemoval,
  ScenarioComparisonBuildError,
  type ScenarioComparisonDraftInput,
  type ScenarioComparisonSharedContext,
} from "./scenarioComparisonForm";

type ScenarioDraft = ScenarioComparisonDraftInput;
type SharedFieldErrors = Partial<Record<PlanningInputField, string>>;

function createScenario(scenarioId: string): ScenarioDraft {
  return {
    scenarioId,
    label: "",
    archetype: "",
    input: createPlanningInput(),
  };
}

function scenarioName(scenario: ScenarioDraft, index: number) {
  return scenario.label.trim() || `Cenário ${index + 1}`;
}

export function ScenarioComparisonCapability({ goals, seed }: { goals: Goal[]; seed?: ProjectionComparisonSeed }) {
  const router = useRouter();
  const { proposeFire, invalidateComparisonOrigin } = useTransientAnalysis();
  const scenarioCounter = useRef(3);
  const advancedId = useId();
  const [scenarios, setScenarios] = useState<ScenarioDraft[]>(() =>
    ["scenario-1", "scenario-2"].map((id) => seed
      ? { ...createScenario(id), input: { ...seed.input } }
      : createScenario(id)),
  );
  const [sharedContext, setSharedContext] = useState<ScenarioComparisonSharedContext>(
    () => seed ? { ...seed.sharedContext } : createScenarioComparisonSharedContext(),
  );
  const [referenceScenarioId, setReferenceScenarioId] = useState("");
  const [sharedAdvancedOpen, setSharedAdvancedOpen] = useState(false);
  const [accepted, setAccepted] = useState<AcceptedComparison | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [transferError, setTransferError] = useState<string | null>(null);
  const [scenarioFieldErrors, setScenarioFieldErrors] = useState<Record<string, Partial<Record<PlanningInputField, string>>>>({});
  const [sharedFieldErrors, setSharedFieldErrors] = useState<SharedFieldErrors>({});
  const [savedPickerOpen, setSavedPickerOpen] = useState(false);
  const [savedScenarios, setSavedScenarios] = useState<SavedScenarioSummary[] | null>(null);
  const [savedBusy, setSavedBusy] = useState(false);
  const [savedFeedback, setSavedFeedback] = useState<string | null>(null);
  const [savedTargetSlot, setSavedTargetSlot] = useState("scenario-1");
  const [pendingSavedMismatch, setPendingSavedMismatch] = useState<{
    name: string;
    targetScenarioId: string;
    restored: PlanningInputState;
    savedHorizon: number | null;
    savedOutputMode: OutputMode;
  } | null>(null);
  const controller = useRef<AbortController | null>(null);
  const savedController = useRef<AbortController | null>(null);
  useEffect(() => () => {
    controller.current?.abort();
    savedController.current?.abort();
  }, []);
  const result = accepted?.result ?? null;

  async function toggleSavedPicker() {
    if (savedPickerOpen) {
      setSavedPickerOpen(false);
      return;
    }
    setSavedPickerOpen(true);
    setSavedTargetSlot(scenarios[0]?.scenarioId ?? "scenario-1");
    setSavedFeedback(null);
    savedController.current?.abort();
    const abort = new AbortController();
    savedController.current = abort;
    setSavedBusy(true);
    try {
      const { listSavedScenarios } = await import("@/lib/savedPlanningScenarios");
      const items = await listSavedScenarios(abort.signal);
      if (!abort.signal.aborted) setSavedScenarios(items);
    } catch {
      if (!abort.signal.aborted) {
        setSavedScenarios([]);
        setSavedFeedback("Não foi possível consultar os cenários salvos.");
      }
    } finally {
      if (!abort.signal.aborted) setSavedBusy(false);
    }
  }

  function commitLoadedScenario(
    name: string,
    targetScenarioId: string,
    restored: PlanningInputState,
    updateShared: { horizonMonths: number | null; outputMode: OutputMode } | null,
  ) {
    invalidateResult();
    setScenarios((current) =>
      current.map((s) =>
        s.scenarioId === targetScenarioId ? { ...s, label: name, input: restored } : s,
      ),
    );
    if (updateShared) {
      setSharedContext((current) => ({
        ...current,
        horizonMonths: updateShared.horizonMonths ?? current.horizonMonths,
        outputMode: updateShared.outputMode,
      }));
    }
    setPendingSavedMismatch(null);
    setSavedFeedback(
      updateShared
        ? `Cenário "${name}" carregado com atualização explícita do horizonte/base da comparação.`
        : `Cenário "${name}" carregado preservando o horizonte e a base atuais da comparação.`,
    );
  }

  async function applySavedScenario(item: SavedScenarioSummary, targetScenarioId: string) {
    savedController.current?.abort();
    const abort = new AbortController();
    savedController.current = abort;
    setSavedBusy(true);
    setSavedFeedback(null);
    setPendingSavedMismatch(null);
    try {
      const { getSavedScenario } = await import("@/lib/savedPlanningScenarios");
      const detail = await getSavedScenario(item.id, abort.signal);
      if (abort.signal.aborted) return;
      const restored = seedProjectionInput({ request: detail.projection, submittedAt: new Date() }, true);
      if (!restored || detail.projection.initial_wealth.source !== "USER_PROVIDED_SCENARIO") {
        setSavedFeedback("As premissas salvas não puderam ser restauradas com precisão.");
        return;
      }
      const savedHorizon = detail.projection.assumptions.horizon_months ?? null;
      const savedOutputMode = detail.projection.assumptions.output_mode ?? "NOMINAL";
      const horizonDiffers =
        savedHorizon !== null &&
        sharedContext.horizonMonths !== undefined &&
        savedHorizon !== sharedContext.horizonMonths;
      const basisDiffers = savedOutputMode !== sharedContext.outputMode;
      if (horizonDiffers || basisDiffers) {
        setPendingSavedMismatch({
          name: detail.name,
          targetScenarioId,
          restored,
          savedHorizon,
          savedOutputMode,
        });
        return;
      }
      commitLoadedScenario(detail.name, targetScenarioId, restored, null);
    } catch {
      if (!abort.signal.aborted) {
        setSavedFeedback("Não foi possível carregar o cenário selecionado.");
      }
    } finally {
      if (!abort.signal.aborted) setSavedBusy(false);
    }
  }

  function invalidateResult() {
    invalidateComparisonOrigin();
    controller.current?.abort();
    setLoading(false);
    setError(null);
    setAccepted(null);
    setTransferError(null);
  }

  function dateStillCurrent(comparison: AcceptedComparison) {
    return Boolean(sharedContext.asOfDate.trim())
      || formatLocalISODate(comparison.submittedAt) === formatLocalISODate(new Date());
  }

  function scenarioFireAction(scenarioId: string, name: string) {
    if (!accepted) return null;
    if (!dateStillCurrent(accepted)) {
      return <p className="text-sm text-muted-foreground">Execute novamente a comparação para usar a data-base atual.</p>;
    }

    try {
      const proposal = proposeComparedScenario(accepted, scenarioId, name);
      return (
        <button type="button" aria-label={`Continuar no FIRE com este cenário — ${name}`}
          className="min-h-11 rounded-xl border border-border px-4 text-left text-sm font-semibold text-foreground hover:bg-muted/45 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          onClick={() => {
            if (!dateStillCurrent(accepted)) {
              setTransferError("Execute novamente a comparação para usar a data-base atual.");
            } else if (proposeFire(proposal)) {
              router.push("/wealth-intelligence/fire");
            } else {
              setTransferError("Sua sessão não permite iniciar a revisão no FIRE. Entre novamente.");
            }
          }}>
          Continuar no FIRE com este cenário
        </button>
      );
    } catch (error) {
      return <p className="text-sm text-muted-foreground">{error instanceof Error ? error.message : "Cenário indisponível para o FIRE."}</p>;
    }
  }

  const containsRealReturn = scenarios.some((scenario) => scenario.input.returnType === "REAL");
  const hasNonDefaultSharedContext =
    sharedContext.outputMode !== "NOMINAL" ||
    sharedContext.asOfDate !== "" ||
    sharedContext.includeTarget;

  function updateScenario(scenarioId: string, next: Partial<ScenarioDraft>) {
    invalidateResult();
    setScenarios((current) => current.map((scenario) => (
      scenario.scenarioId === scenarioId ? { ...scenario, ...next } : scenario
    )));
  }

  function updateScenarioInput(scenarioId: string, input: PlanningInputState) {
    updateScenario(scenarioId, { input });
    if (input.returnType === "REAL" && sharedContext.outputMode === "NOMINAL") {
      setSharedAdvancedOpen(true);
    }
  }

  function addScenario() {
    invalidateResult();
    const nextId = `scenario-${scenarioCounter.current}`;
    scenarioCounter.current += 1;
    setScenarios((current) => [...current, createScenario(nextId)]);
  }

  function removeScenario(scenarioId: string) {
    if (scenarios.length <= 2) return;
    invalidateResult();
    setScenarios((current) => current.filter((scenario) => scenario.scenarioId !== scenarioId));
    setReferenceScenarioId((current) => referenceAfterScenarioRemoval(current, scenarioId));
    setScenarioFieldErrors((current) => {
      const next = { ...current };
      delete next[scenarioId];
      return next;
    });
  }

  function updateSharedContext(next: Partial<ScenarioComparisonSharedContext>, field?: PlanningInputField) {
    invalidateResult();
    setSharedContext((current) => ({ ...current, ...next }));
    if (field) clearSharedFieldError(field);
  }

  function clearScenarioFieldError(scenarioId: string, field: PlanningInputField) {
    setScenarioFieldErrors((current) => {
      const scenarioErrors = current[scenarioId];
      if (!scenarioErrors?.[field]) return current;
      const nextScenarioErrors = { ...scenarioErrors };
      delete nextScenarioErrors[field];
      return { ...current, [scenarioId]: nextScenarioErrors };
    });
  }

  function clearSharedFieldError(field: PlanningInputField) {
    setSharedFieldErrors((current) => {
      if (!current[field]) return current;
      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  function updateSharedOutputMode(outputMode: OutputMode) {
    updateSharedContext({ outputMode }, "outputMode");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!referenceScenarioId) return;
    invalidateResult();

    const submittedAt = new Date();
    let request;
    try {
      request = buildScenarioComparisonRequest(scenarios, sharedContext, referenceScenarioId, submittedAt);
    } catch (caught) {
      if (caught instanceof ScenarioComparisonBuildError) {
        if (caught.scope === "shared") {
          setSharedFieldErrors((current) => ({ ...current, [caught.field]: caught.message }));
        } else if (caught.scenarioId) {
          const scenarioId = caught.scenarioId;
          const field = caught.field;
          const message = caught.message;
          setScenarioFieldErrors((current) => ({
            ...current,
            [scenarioId]: { ...current[scenarioId], [field]: message },
          }));
        }
        return;
      }
      throw caught;
    }

    const abort = new AbortController();
    controller.current = abort;
    setLoading(true);
    try {
      const response = await comparePlanningScenarios(request, abort.signal);
      if (abort.signal.aborted) return;
      if (!response) throw new Error("Scenario comparison response is unavailable");
      setAccepted({ request, result: response, submittedAt });
    } catch {
      if (abort.signal.aborted) return;
      setError(
        scenarios.some((scenario) => portfolioSourceUnavailableMessage(scenario.input))
          ? "Não foi possível utilizar a carteira de investimentos para esta data-base."
          : "Não foi possível comparar os cenários. Revise os dados informados e tente novamente.",
      );
    } finally {
      if (!abort.signal.aborted) setLoading(false);
    }
  }

  return (
    <CapabilityPanel title="Comparar cenários">
      {seed ? <p role="status" className="text-sm text-muted-foreground">Cenários iniciados com as premissas da projeção. Revise os valores e escolha a referência.</p> : null}
      <form className="space-y-5" onSubmit={handleSubmit}>
        <section aria-labelledby="comparison-context-title" className="space-y-4 rounded-2xl border border-border bg-muted/25 p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 id="comparison-context-title" className="text-sm font-semibold text-foreground">Contexto da comparação</h3>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                aria-expanded={savedPickerOpen}
                onClick={() => void toggleSavedPicker()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-card px-2.5 py-1.5 text-xs font-medium text-foreground transition hover:bg-muted/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Bookmark aria-hidden="true" size={13} className="text-brand" />
                Carregar cenário salvo
              </button>
              <button
                type="button"
                aria-expanded={sharedAdvancedOpen}
                aria-controls={advancedId}
                onClick={() => setSharedAdvancedOpen((current) => !current)}
                className={`inline-flex flex-wrap items-center justify-end gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-medium text-violet-700 transition hover:bg-violet-300/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-300/50 dark:text-violet-300 ${
                  hasNonDefaultSharedContext
                    ? "border-violet-300/35 bg-violet-300/[0.08]"
                    : "border-border bg-transparent"
                }`}
              >
                Opções da comparação
                <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] text-muted-foreground">
                  {sharedContext.outputMode === "REAL" ? "Valores reais" : "Valores nominais"}
                </span>
                {sharedContext.asOfDate ? <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] text-muted-foreground">Data personalizada</span> : null}
                {sharedContext.includeTarget ? <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] text-muted-foreground">Com alvo</span> : null}
                <ChevronDown aria-hidden="true" size={14} className={sharedAdvancedOpen ? "rotate-180 transition-transform" : "transition-transform"} />
              </button>
            </div>
          </div>
          {savedPickerOpen ? (
            <div className="space-y-3 rounded-xl border border-border bg-background p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-foreground">
                  Aplicar cenário salvo à comparação
                </span>
                <label className="flex items-center gap-2 text-muted-foreground">
                  <span>Destino:</span>
                  <select
                    aria-label="Cenário de destino na comparação"
                    value={savedTargetSlot}
                    onChange={(e) => setSavedTargetSlot(e.target.value)}
                    className="rounded-lg border border-border bg-card px-2 py-1 text-xs text-foreground"
                  >
                    {scenarios.map((s, idx) => (
                      <option key={s.scenarioId} value={s.scenarioId}>
                        {scenarioName(s, idx)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {savedBusy && !savedScenarios ? (
                <p className="text-muted-foreground">Carregando cenários salvos…</p>
              ) : savedScenarios && savedScenarios.length === 0 ? (
                <p className="text-muted-foreground">
                  Nenhum cenário salvo ainda. Salve uma simulação na aba Simular para reutilizá-la aqui.
                </p>
              ) : (
                <ul className="divide-y divide-border-subtle">
                  {(savedScenarios ?? []).map((item) => (
                    <li key={item.id} className="flex items-center justify-between gap-2 py-2 first:pt-0 last:pb-0">
                      <span className="truncate font-medium text-foreground">{item.name}</span>
                      <button
                        type="button"
                        disabled={savedBusy}
                        onClick={() => void applySavedScenario(item, savedTargetSlot)}
                        className="shrink-0 rounded-lg border border-border px-2.5 py-1 text-xs font-medium text-brand hover:bg-brand-subtle/40 disabled:opacity-50"
                      >
                        Aplicar
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              {pendingSavedMismatch ? (
                <div
                  role="alert"
                  className="space-y-2.5 rounded-lg border border-warning/40 bg-warning/10 p-3 text-xs text-foreground"
                >
                  <p className="font-semibold">
                    Premissas diferentes no cenário &ldquo;{pendingSavedMismatch.name}&rdquo;
                  </p>
                  <p className="text-muted-foreground">
                    O cenário salvo usa{" "}
                    <strong className="text-foreground">
                      {pendingSavedMismatch.savedHorizon ?? "—"} meses ·{" "}
                      {pendingSavedMismatch.savedOutputMode === "REAL" ? "Valores reais" : "Valores nominais"}
                    </strong>
                    , enquanto a comparação atual está em{" "}
                    <strong className="text-foreground">
                      {sharedContext.horizonMonths ?? "—"} meses ·{" "}
                      {sharedContext.outputMode === "REAL" ? "Valores reais" : "Valores nominais"}
                    </strong>
                    . Escolha explicitamente como aplicar sem alterar premissas silenciosamente:
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        commitLoadedScenario(
                          pendingSavedMismatch.name,
                          pendingSavedMismatch.targetScenarioId,
                          pendingSavedMismatch.restored,
                          null,
                        )
                      }
                      className="rounded-lg border border-border bg-card px-2.5 py-1.5 font-medium text-foreground hover:bg-muted/60"
                    >
                      Manter contexto atual
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        commitLoadedScenario(
                          pendingSavedMismatch.name,
                          pendingSavedMismatch.targetScenarioId,
                          pendingSavedMismatch.restored,
                          {
                            horizonMonths: pendingSavedMismatch.savedHorizon,
                            outputMode: pendingSavedMismatch.savedOutputMode,
                          },
                        )
                      }
                      className="rounded-lg border border-brand/40 bg-brand-subtle/60 px-2.5 py-1.5 font-medium text-brand hover:bg-brand-subtle"
                    >
                      Adotar horizonte e base do cenário salvo
                    </button>
                    <button
                      type="button"
                      onClick={() => setPendingSavedMismatch(null)}
                      className="rounded-lg px-2 py-1.5 text-muted-foreground hover:text-foreground"
                    >
                      Cancelar
                    </button>
                  </div>
                </div>
              ) : null}
              {savedFeedback ? (
                <p role="status" className="text-muted-foreground">{savedFeedback}</p>
              ) : null}
            </div>
          ) : null}
          <label className="flex max-w-xs flex-col gap-1.5 text-sm font-medium text-foreground/90">
            Horizonte (meses)
            <input
              required
              type="number"
              value={sharedContext.horizonMonths ?? ""}
              onChange={(event) => updateSharedContext({ horizonMonths: event.currentTarget.valueAsNumber || undefined }, "horizonMonths")}
              aria-describedby={sharedFieldErrors.horizonMonths ? "comparison-horizon-error" : undefined}
              className="min-h-10 rounded-xl border border-border bg-card px-3 text-sm text-foreground outline-none transition focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/10"
            />
            {sharedFieldErrors.horizonMonths ? <span id="comparison-horizon-error" className="text-xs font-normal text-destructive">{sharedFieldErrors.horizonMonths}</span> : null}
          </label>
          {sharedAdvancedOpen ? (
            <div id={advancedId} className="grid gap-4 rounded-xl border border-border bg-background p-4 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5 text-sm font-medium text-foreground/90">
                Base de saída
                <select value={sharedContext.outputMode} onChange={(event) => updateSharedOutputMode(event.target.value as OutputMode)} aria-describedby={sharedFieldErrors.outputMode ? "comparison-output-error" : undefined} className="min-h-10 rounded-xl border border-border bg-card px-3 text-sm text-foreground outline-none transition focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/10">
                  <option value="NOMINAL" disabled={containsRealReturn}>Nominal</option>
                  <option value="REAL">Real</option>
                </select>
                {containsRealReturn && sharedContext.outputMode === "NOMINAL" && !sharedFieldErrors.outputMode ? (
                  <span className="text-xs font-normal text-muted-foreground">Para usar retorno real, escolha a base de saída real para a comparação.</span>
                ) : null}
                {sharedFieldErrors.outputMode ? <span id="comparison-output-error" className="text-xs font-normal text-destructive">{sharedFieldErrors.outputMode}</span> : null}
              </label>
              <label className="flex flex-col gap-1.5 text-sm font-medium text-foreground/90">
                Data-base personalizada
                <input value={sharedContext.asOfDate} onChange={(event) => updateSharedContext({ asOfDate: event.target.value }, "asOfDate")} placeholder="DD/MM/AAAA" inputMode="numeric" aria-describedby={sharedFieldErrors.asOfDate ? "comparison-as-of-error" : undefined} className="min-h-10 rounded-xl border border-border bg-card px-3 text-sm text-foreground outline-none transition focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/10" />
                {sharedFieldErrors.asOfDate ? <span id="comparison-as-of-error" className="text-xs font-normal text-destructive">{sharedFieldErrors.asOfDate}</span> : null}
                <button type="button" onClick={() => updateSharedContext({ asOfDate: "" }, "asOfDate")} className="self-start text-xs font-medium text-cyan-200 hover:text-cyan-100">Usar hoje</button>
              </label>
              <div className="space-y-4 sm:col-span-2">
                <label className="flex items-center gap-2 text-sm font-medium text-foreground/90">
                  <input type="checkbox" checked={sharedContext.includeTarget} onChange={(event) => updateSharedContext({ includeTarget: event.target.checked, targetAmount: event.target.checked ? sharedContext.targetAmount : "" }, "targetAmount")} className="h-4 w-4 accent-cyan-300" />
                  Comparar também um patrimônio-alvo
                </label>
                {sharedContext.includeTarget ? (
                  <label className="flex max-w-sm flex-col gap-1.5 text-sm font-medium text-foreground/90">
                    Patrimônio-alvo compartilhado
                    <input required value={sharedContext.targetAmount} onChange={(event) => updateSharedContext({ targetAmount: event.target.value }, "targetAmount")} placeholder="Ex.: R$ 10.000,00" inputMode="decimal" aria-describedby={sharedFieldErrors.targetAmount ? "comparison-target-error" : undefined} className="min-h-10 rounded-xl border border-border bg-card px-3 text-sm text-foreground outline-none transition focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/10" />
                    {sharedFieldErrors.targetAmount ? <span id="comparison-target-error" className="text-xs font-normal text-destructive">{sharedFieldErrors.targetAmount}</span> : null}
                    <span className="text-xs font-normal text-muted-foreground">Base do alvo: {sharedContext.outputMode === "REAL" ? "real" : "nominal"}.</span>
                  </label>
                ) : null}
              </div>
              <p className="text-xs leading-5 text-muted-foreground sm:col-span-2">Taxa efetiva anual · Aporte no fim do mês</p>
            </div>
          ) : null}
        </section>

        <div className="grid gap-4 lg:grid-cols-2">
          {scenarios.map((scenario, index) => (
            <article key={scenario.scenarioId} aria-labelledby={`${scenario.scenarioId}-title`} className="space-y-4 rounded-2xl border border-border bg-background p-4 sm:p-5">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div className="min-w-0 flex-1 space-y-3">
                  <h3 id={`${scenario.scenarioId}-title`} className="text-sm font-semibold text-foreground">{scenarioName(scenario, index)}</h3>
                  <label className="flex flex-col gap-1.5 text-sm font-medium text-foreground/90">
                    Nome do cenário (opcional)
                    <input value={scenario.label} onChange={(event) => updateScenario(scenario.scenarioId, { label: event.target.value })} placeholder="Ex.: Aporte maior" className="min-h-10 rounded-xl border border-border bg-card px-3 text-sm text-foreground outline-none transition focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/10" />
                  </label>
                </div>
                {scenarios.length > 2 ? (
                  <button type="button" onClick={() => removeScenario(scenario.scenarioId)} className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-rose-300/20 px-3 text-sm font-semibold text-destructive hover:bg-rose-300/10">
                    <Trash2 aria-hidden="true" size={16} /> Remover
                  </button>
                ) : null}
              </div>
              <PlanningInputs
                value={scenario.input}
                onChange={(input) => updateScenarioInput(scenario.scenarioId, input)}
                goals={goals}
                idPrefix={scenario.scenarioId}
                comparisonScenario
                comparisonOutputMode={sharedContext.outputMode}
                fieldErrors={scenarioFieldErrors[scenario.scenarioId]}
                onFieldChange={(field) => clearScenarioFieldError(scenario.scenarioId, field)}
                advancedSlot={(
                  <label className="flex flex-col gap-1.5 text-sm font-medium text-foreground/90">
                    Arquétipo (opcional)
                    <select value={scenario.archetype} onChange={(event) => updateScenario(scenario.scenarioId, { archetype: event.target.value as ScenarioArchetype | "" })} className="min-h-10 rounded-xl border border-border bg-card px-3 text-sm text-foreground outline-none transition focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/10">
                      <option value="">Sem arquétipo</option>
                      <option value="CONSERVATIVE">Conservador</option>
                      <option value="BASE">Base</option>
                      <option value="OPTIMISTIC">Otimista</option>
                    </select>
                  </label>
                )}
              />
            </article>
          ))}
        </div>

        <div className="flex flex-col gap-4 rounded-xl border border-border bg-muted/25 p-4 sm:flex-row sm:items-end sm:justify-between">
          <label className="flex min-w-0 flex-1 flex-col gap-1.5 text-sm font-medium text-foreground/90">
            Referência
            <select required value={referenceScenarioId} onChange={(event) => { invalidateResult(); setReferenceScenarioId(event.target.value); }} className="min-h-10 rounded-xl border border-border bg-card px-3 text-sm text-foreground outline-none transition focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/10">
              <option value="">Selecione a referência</option>
              {scenarios.map((scenario, index) => (
                <option key={scenario.scenarioId} value={scenario.scenarioId}>{scenarioName(scenario, index)}</option>
              ))}
            </select>
          </label>
          <button type="button" onClick={addScenario} className="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-cyan-300/20 bg-cyan-300/10 px-4 text-sm font-semibold text-cyan-100 hover:bg-cyan-300/15">
            <Plus aria-hidden="true" size={16} /> Adicionar cenário
          </button>
        </div>

        <div className="flex justify-end border-t border-border pt-4">
        <button type="submit" disabled={loading} className="inline-flex min-h-10 min-w-44 items-center justify-center gap-2 rounded-xl bg-violet-300 px-4 text-sm font-semibold text-zinc-950 transition-colors hover:bg-violet-200 disabled:cursor-not-allowed disabled:opacity-60">
          {loading ? <LoaderCircle aria-hidden="true" className="animate-spin" size={16} /> : <BarChart3 aria-hidden="true" size={16} />}
          {loading ? "Comparando..." : "Comparar cenários"}
        </button>
        </div>
      </form>
      {error ? <CapabilityError message={error} onDismiss={() => setError(null)} /> : null}
      {transferError ? <CapabilityError message={transferError} onDismiss={() => setTransferError(null)} /> : null}
      <CapabilityResultState hasResult={result !== null} loading={loading} dirty={false} loadingLabel="Comparando cenários" empty={<CapabilityEmpty>Revise os cenários e escolha uma referência antes de comparar.</CapabilityEmpty>} action={result && error === null ? <ShowOnWealthHomeButton analysis={{ domain: "PLANNING", kind: "COMPARISON", result }} /> : null}>
        {result ? <ScenarioComparisonResult result={result} scenarioAction={scenarioFireAction} /> : null}
      </CapabilityResultState>
    </CapabilityPanel>
  );
}
