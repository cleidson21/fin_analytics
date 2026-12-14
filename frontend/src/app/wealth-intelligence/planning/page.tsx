"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  CalendarClock,
  CircleDollarSign,
  Flag,
  GitCompareArrows,
  Target,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";

import type { Goal } from "@/app/goals/types";
import { PageLayout } from "@/components/layout/PageLayout";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useAuth } from "@/contexts/AuthContext";
import { AuthError, requestFromAPI } from "@/lib/api";

import { GoalPlanningCapability } from "./components/GoalPlanningCapability";
import { GoalBudgetCapability } from "./components/GoalBudgetCapability";
import { ProjectionCapability } from "./components/ProjectionCapability";
import type { ProjectionComparisonSeed } from "./components/projectionComparison";
import type { PlanningInputState } from "./components/planningForm";
import { PlanningLabAvailability } from "./components/PlanningLabAvailability";
import { RequiredContributionCapability } from "./components/RequiredContributionCapability";
import { ScenarioComparisonCapability } from "./components/ScenarioComparisonCapability";
import { TargetCapability } from "./components/TargetCapability";
import {
  buildPlanningHref,
  resolvePlanningRoute,
  type PlanningIntention,
  type PlanningObjectiveMode,
} from "./planningNavigation";

type PlanningIntentionOption = {
  value: PlanningIntention;
  label: string;
  icon: LucideIcon;
};

const intentionOptions: PlanningIntentionOption[] = [
  {
    value: "simulate",
    label: "Simular",
    icon: TrendingUp,
  },
  {
    value: "objective",
    label: "Objetivo",
    icon: Target,
  },
  {
    value: "compare",
    label: "Comparar",
    icon: GitCompareArrows,
  },
];

const objectiveOptions: Array<{
  value: PlanningObjectiveMode;
  label: string;
  icon: LucideIcon;
}> = [
  { value: "target", label: "Quando alcanço?", icon: CalendarClock },
  { value: "required", label: "Quanto aportar?", icon: CircleDollarSign },
  { value: "goals", label: "Meta cadastrada", icon: Flag },
];

function PlanningPageContent() {
  const intentionRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const objectiveRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user, token, isLoading: authLoading } = useAuth();
  const identityKey = user !== null && token !== null ? `${user.id}:${token}` : null;
  const searchParamsString = searchParams.toString();
  const routeState = resolvePlanningRoute(new URLSearchParams(searchParamsString));
  const activeIntention = routeState.intention;
  const objectiveMode = routeState.objectiveMode;
  const [goals, setGoals] = useState<Goal[]>([]);
  const [loadingGoals, setLoadingGoals] = useState(true);
  const [goalsError, setGoalsError] = useState<string | null>(null);
  const [goalsIdentity, setGoalsIdentity] = useState<string | null>(null);
  const [goalsReload, setGoalsReload] = useState(0);
  const [goalsExpiredIdentity, setGoalsExpiredIdentity] = useState<string | null>(null);
  const [comparisonTransfer, setComparisonTransfer] = useState<{ owner: string; seed: ProjectionComparisonSeed } | null>(null);
  const comparisonSeed = !authLoading && comparisonTransfer?.owner === identityKey ? comparisonTransfer.seed : undefined;
  const [contributionTransfer, setContributionTransfer] = useState<{ owner: string; version: number; input: PlanningInputState } | null>(null);
  const contributionVersion = useRef(0);
  const contributionDraft = !authLoading && contributionTransfer?.owner === identityKey ? contributionTransfer : null;
  const viewingContribution = activeIntention === "objective" && objectiveMode === "required";
  const inContributionJourney = viewingContribution || activeIntention === "simulate" || Boolean(comparisonSeed && activeIntention === "compare");
  const activeGoals = goalsIdentity === identityKey && !authLoading ? goals : [];

  useEffect(() => { setComparisonTransfer(null); setContributionTransfer(null); }, [identityKey, authLoading]);
  useEffect(() => {
    if (activeIntention !== "compare") setComparisonTransfer(null);
  }, [activeIntention]);
  useEffect(() => {
    if (!inContributionJourney) setContributionTransfer(null);
  }, [inContributionJourney]);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    setGoals([]);
    setGoalsIdentity(null);
    setGoalsError(null);

    if (authLoading) {
      setLoadingGoals(true);
      return () => {
        active = false;
      };
    }
    if (identityKey === null) {
      setLoadingGoals(false);
      return () => {
        active = false;
      };
    }

    setLoadingGoals(true);

    async function loadGoals() {
      try {
        const response = await requestFromAPI<Goal[]>("/goals", { signal: controller.signal });
        if (!Array.isArray(response)) throw new Error("Goals response is unavailable");
        if (active) {
          setGoals(response);
          setGoalsIdentity(identityKey);
        }
      } catch (caught) {
        if (active && !(caught instanceof DOMException && caught.name === "AbortError")) {
          if (caught instanceof AuthError) setGoalsExpiredIdentity(identityKey);
          else setGoalsError("As metas não puderam ser carregadas. As análises com valor informado continuam disponíveis.");
        }
      } finally {
        if (active) setLoadingGoals(false);
      }
    }

    void loadGoals();
    return () => {
      active = false;
      controller.abort();
    };
  }, [authLoading, identityKey, goalsReload]);

  useEffect(() => {
    if (!routeState.needsNormalization) return;
    router.replace(
      buildPlanningHref(
        pathname,
        new URLSearchParams(searchParamsString),
        activeIntention,
        objectiveMode,
        routeState.goalId,
      ),
      { scroll: false },
    );
  }, [
    activeIntention,
    objectiveMode,
    pathname,
    routeState.goalId,
    routeState.needsNormalization,
    router,
    searchParamsString,
  ]);

  function selectIntention(intention: PlanningIntention, preserveLocalState = Boolean(comparisonSeed || contributionDraft)) {
    const href = buildPlanningHref(
      pathname,
      new URLSearchParams(searchParamsString),
      intention,
      intention === "objective" ? (contributionDraft ? "required" : objectiveMode) : "target",
    );
    // A query-only history change keeps the in-memory draft and projection mounted.
    if (preserveLocalState) window.history.pushState(null, "", href);
    else router.push(href, { scroll: false });
  }

  function selectObjectiveMode(nextObjectiveMode: PlanningObjectiveMode) {
    router.push(
      buildPlanningHref(
        pathname,
        new URLSearchParams(searchParamsString),
        "objective",
        nextObjectiveMode,
      ),
      { scroll: false },
    );
  }

  function compareProjection(seed: ProjectionComparisonSeed) {
    if (identityKey === null || authLoading) return;
    setComparisonTransfer({ owner: identityKey, seed });
    selectIntention("compare", true);
    intentionRefs.current[intentionOptions.findIndex(option => option.value === "compare")]?.focus();
  }

  function simulateContribution(input: PlanningInputState) {
    if (identityKey === null || authLoading) return;
    contributionVersion.current += 1;
    setContributionTransfer({ owner: identityKey, version: contributionVersion.current, input });
    selectIntention("simulate", true);
    intentionRefs.current[intentionOptions.findIndex(option => option.value === "simulate")]?.focus();
  }

  function moveTabFocus<T>(
    event: React.KeyboardEvent<HTMLButtonElement>,
    index: number,
    options: readonly T[],
    refs: React.RefObject<Array<HTMLButtonElement | null>>,
    select: (option: T) => void,
  ) {
    const lastIndex = options.length - 1;
    let nextIndex: number | null = null;
    if (event.key === "ArrowRight" || event.key === "ArrowDown") nextIndex = index === lastIndex ? 0 : index + 1;
    if (event.key === "ArrowLeft" || event.key === "ArrowUp") nextIndex = index === 0 ? lastIndex : index - 1;
    if (event.key === "Home") nextIndex = 0;
    if (event.key === "End") nextIndex = lastIndex;
    if (nextIndex === null) return;

    event.preventDefault();
    select(options[nextIndex]);
    refs.current[nextIndex]?.focus();
  }

  return (
    <PageLayout hideTitle>
      <div className="space-y-4">
        <h1 className="sr-only">Planejamento Financeiro</h1>

        <section aria-label="Modo de planejamento" className="space-y-3 border-b border-border-subtle pb-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-muted-foreground">
                Simulações determinísticas sobre premissas declaradas ou carteira elegível
              </span>
              <ContextualHelp
                variant="popover"
                icon="info"
                label="Sobre o simulador de planejamento"
                title="Cenários declarados vs. carteira real"
              >
                <p>
                  Todas as projeções são calculadas pelo motor backend sob demanda. Alterar
                  premissas aqui nunca modifica saldos, posições ou metas cadastradas.
                </p>
              </ContextualHelp>
            </div>
            <StatusBadge tone="info" dot>
              Simulação sob demanda
            </StatusBadge>
          </div>

          <div role="tablist" aria-label="Intenções de planejamento" className="grid grid-cols-3 gap-1 rounded-xl border border-border bg-surface p-1">
          {intentionOptions.map((option, index) => {
            const isActive = activeIntention === option.value;
            const Icon = option.icon;
            return (
              <button
                key={option.value}
                ref={(node) => { intentionRefs.current[index] = node; }}
                id={`planning-intention-${option.value}`}
                type="button"
                role="tab"
                aria-selected={isActive}
                aria-controls="planning-result-panel"
                tabIndex={isActive ? 0 : -1}
                onClick={() => selectIntention(option.value)}
                onKeyDown={(event) => moveTabFocus(event, index, intentionOptions, intentionRefs, (next) => selectIntention(next.value))}
                className={`group flex min-h-10 min-w-0 items-center justify-center gap-2 rounded-lg border px-2 py-2 text-center text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none ${
                  isActive
                    ? "border-brand/30 bg-card text-foreground shadow-sm"
                    : "border-transparent text-muted-foreground hover:bg-accent hover:text-accent-foreground"
                }`}
              >
                <Icon aria-hidden="true" className={`size-4 shrink-0 ${isActive ? "text-brand" : "text-muted-foreground"}`} />
                <span className="truncate">{option.label}</span>
              </button>
            );
          })}
          </div>

          {activeIntention === "objective" ? (
            <div className="mx-auto flex w-full max-w-3xl gap-1 overflow-x-auto rounded-xl border border-border bg-surface p-1" role="tablist" aria-label="Tipo de objetivo">
              {objectiveOptions.map((option, index) => {
                const isActive = objectiveMode === option.value;
                const Icon = option.icon;
                return (
                  <button
                    key={option.value}
                    ref={(node) => { objectiveRefs.current[index] = node; }}
                    id={`planning-objective-${option.value}`}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    aria-controls="planning-result-panel"
                    tabIndex={isActive ? 0 : -1}
                    onClick={() => selectObjectiveMode(option.value)}
                    onKeyDown={(event) => moveTabFocus(event, index, objectiveOptions, objectiveRefs, (next) => selectObjectiveMode(next.value))}
                    className={`inline-flex min-h-10 min-w-40 flex-1 items-center justify-center gap-2 rounded-lg border px-3 py-2 text-center text-xs font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none sm:text-sm ${
                      isActive
                        ? "border-brand/35 bg-brand-subtle text-brand shadow-sm"
                        : "border-transparent text-muted-foreground hover:border-border hover:bg-accent hover:text-foreground"
                    }`}
                  >
                    <Icon aria-hidden="true" className="size-3.5" />
                    {option.label}
                  </button>
                );
              })}
            </div>
          ) : null}
        </section>

        {goalsError ? <p role="status" className="rounded-xl border border-amber-300/20 bg-amber-300/[0.06] p-3 text-sm text-warning-foreground">{goalsError}</p> : null}

        <div
          id="planning-result-panel"
          role="tabpanel"
          aria-labelledby={activeIntention === "objective" ? `planning-objective-${objectiveMode}` : `planning-intention-${activeIntention}`}
          aria-live="polite"
        >
          {activeIntention === "simulate" || (activeIntention === "compare" && comparisonSeed) || (viewingContribution && contributionDraft) ? (
            <div hidden={activeIntention !== "simulate"}>
              <ProjectionCapability key={contributionDraft?.version ?? "manual"} goals={activeGoals} onCompare={compareProjection} initialInput={contributionDraft?.input} />
            </div>
          ) : null}
          {activeIntention === "objective" && objectiveMode === "target" ? <TargetCapability goals={goals} /> : null}
          {viewingContribution || (contributionDraft && inContributionJourney) ? (
            <div hidden={!viewingContribution}>
              <RequiredContributionCapability goals={activeGoals} onSimulate={simulateContribution} />
            </div>
          ) : null}
          {activeIntention === "objective" && objectiveMode === "goals" ? (
            <GoalObjectiveEntry
              key={identityKey ?? "signed-out"}
              goals={goalsIdentity === identityKey && !authLoading ? goals : []}
              loadingGoals={loadingGoals || (identityKey !== null && goalsIdentity !== identityKey && !goalsError)}
              goalsError={goalsError}
              sessionExpired={identityKey !== null && goalsExpiredIdentity === identityKey}
              onRefreshGoals={() => setGoalsReload((version) => version + 1)}
              initialGoalId={routeState.goalId}
            />
          ) : null}
          {activeIntention === "compare" ? (
            <ScenarioComparisonCapability key={authLoading ? "loading" : identityKey ?? "signed-out"} goals={activeGoals} seed={comparisonSeed} />
          ) : null}
        </div>
        {identityKey ? <PlanningLabAvailability key={identityKey} /> : null}
      </div>
    </PageLayout>
  );
}

function GoalObjectiveEntry(props: {
  goals: Goal[];
  loadingGoals: boolean;
  goalsError: string | null;
  sessionExpired: boolean;
  onRefreshGoals: () => void;
  initialGoalId: string | null;
}) {
  const [budgetOpen, setBudgetOpen] = useState(false);
  useEffect(() => { setBudgetOpen(false); }, [props.initialGoalId]);
  return <div className="space-y-3">
    <div className="flex justify-end">
      <button type="button" aria-expanded={budgetOpen} aria-controls="goal-objective-content" onClick={() => setBudgetOpen((open) => !open)} className="min-h-11 rounded-lg px-3 text-sm font-medium text-primary underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
        {budgetOpen ? "Voltar à meta individual" : "Distribuir orçamento"}
      </button>
    </div>
    <div id="goal-objective-content">
      {budgetOpen ? <GoalBudgetCapability {...props} /> : <GoalPlanningCapability goals={props.goals} loadingGoals={props.loadingGoals} initialGoalId={props.initialGoalId} />}
    </div>
  </div>;
}

function PlanningPageFallback() {
  return (
    <PageLayout hideTitle>
      <div aria-label="Carregando Planejamento" className="space-y-4 py-4">
        <div className="h-12 animate-pulse rounded-xl bg-muted motion-reduce:animate-none" />
        <div className="h-80 animate-pulse rounded-xl bg-muted/60 motion-reduce:animate-none" />
      </div>
    </PageLayout>
  );
}

export default function PlanningPage() {
  return (
    <Suspense fallback={<PlanningPageFallback />}>
      <PlanningPageContent />
    </Suspense>
  );
}
