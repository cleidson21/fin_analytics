"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { Calculator, LoaderCircle } from "lucide-react";

import type { Goal } from "@/app/goals/types";
import { ShowOnWealthHomeButton } from "@/app/wealth-intelligence/components/ShowOnWealthHomeButton";
import { useAuth } from "@/contexts/AuthContext";
import {
  solveRequiredContribution,
  type RequiredContributionRequest,
  type TargetValueBasis,
} from "@/lib/planning";

import { CapabilityEmpty, CapabilityError, CapabilityPanel, CapabilityResultState } from "./CapabilityPanel";
import { PlanningInputs } from "./PlanningInputs";
import { RequiredContributionResult } from "./PlanningResults";
import { contributionStillCurrent, seedRequiredContribution, type AcceptedContribution } from "./requiredContributionTransfer";
import {
  createPlanningInput,
  PlanningInputError,
  portfolioSourceUnavailableMessage,
  toTargetAmount,
  toInitialWealthSelector,
  toProjectionAssumptions,
  type PlanningInputField,
  type PlanningInputState,
} from "./planningForm";

type Props = { goals: Goal[]; onSimulate: (input: PlanningInputState) => void };

export function RequiredContributionCapability(props: Props) {
  const { user, token, isLoading } = useAuth();
  if (isLoading || !user || !token) return <CapabilityEmpty>Entre na sua conta para calcular o aporte.</CapabilityEmpty>;
  return <RequiredContributionSession key={`${user.id}:${token}`} {...props} />;
}

function RequiredContributionSession({ goals, onSimulate }: Props) {
  const [input, setInput] = useState<PlanningInputState>(createPlanningInput);
  const [targetAmount, setTargetAmount] = useState("");
  const [targetBasis, setTargetBasis] = useState<TargetValueBasis | "">("");
  const [accepted, setAccepted] = useState<AcceptedContribution | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<PlanningInputField, string>>>({});
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);

  const result = accepted?.result ?? null;
  const current = accepted && contributionStillCurrent(input, targetAmount, targetBasis, accepted, new Date());
  const seed = current && !loading && !error ? seedRequiredContribution(accepted) : null;

  function cancelPending() {
    controller.current?.abort();
    setLoading(false);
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
    if (targetBasis === "") return;
    cancelPending();
    setAccepted(null);
    setError(null);

    const submittedAt = new Date();
    let request: RequiredContributionRequest;
    try {
      request = {
        initial_wealth: toInitialWealthSelector(input, submittedAt),
        assumptions: toProjectionAssumptions(input, submittedAt),
        target_amount: toTargetAmount(targetAmount),
        target_value_basis: targetBasis,
      };
    } catch (caught) {
      if (caught instanceof PlanningInputError) {
        setFieldErrors({ [caught.field]: caught.message });
        return;
      }
      throw caught;
    }

    const abort = new AbortController();
    controller.current = abort;
    setLoading(true);
    try {
      const response = await solveRequiredContribution(request, abort.signal);
      if (abort.signal.aborted) return;
      if (!response) throw new Error("Required contribution response is unavailable");
      setAccepted({ request, submittedAt, result: response });
    } catch {
      if (abort.signal.aborted) return;
      setError(portfolioSourceUnavailableMessage(input) ?? "Não foi possível calcular o aporte para estas premissas. Revise os dados e tente novamente.");
    } finally {
      if (!abort.signal.aborted) setLoading(false);
    }
  }

  function simulate() {
    if (seed && accepted && contributionStillCurrent(input, targetAmount, targetBasis, accepted, new Date())) {
      onSimulate(seed);
    } else {
      setAccepted(null);
    }
  }

  return (
    <CapabilityPanel title="Aporte necessário">
      <form className="space-y-5" onSubmit={handleSubmit}>
        <PlanningInputs value={input} onChange={(next) => { cancelPending(); setInput(next); }} goals={goals} idPrefix="required" fieldErrors={fieldErrors} onFieldChange={clearFieldError} />
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="flex flex-col gap-1.5 text-sm font-medium text-foreground/90">
            Patrimônio-alvo
            <input required value={targetAmount} onChange={(event) => { cancelPending(); setTargetAmount(event.target.value); clearFieldError("targetAmount"); }} placeholder="Ex.: R$ 10.000,00" inputMode="decimal" aria-describedby={fieldErrors.targetAmount ? "required-target-error" : undefined} className="min-h-10 rounded-xl border border-border bg-card px-3 text-sm text-foreground outline-none transition focus:border-amber-400/60 focus:ring-2 focus:ring-amber-400/10" />
            {fieldErrors.targetAmount ? <span id="required-target-error" className="text-xs font-normal text-destructive">{fieldErrors.targetAmount}</span> : null}
          </label>
          <label className="flex flex-col gap-1.5 text-sm font-medium text-foreground/90">
            Base do patrimônio-alvo
            <select required value={targetBasis} onChange={(event) => { cancelPending(); setTargetBasis(event.target.value as TargetValueBasis | ""); }} className="min-h-10 rounded-xl border border-border bg-card px-3 text-sm text-foreground outline-none transition focus:border-amber-400/60 focus:ring-2 focus:ring-amber-400/10">
              <option value="">Selecione</option>
              <option value="NOMINAL">Nominal</option>
              <option value="REAL">Real</option>
            </select>
          </label>
        </div>
        <div className="flex justify-end border-t border-border pt-4">
        <button type="submit" disabled={loading} className="inline-flex min-h-10 min-w-36 items-center justify-center gap-2 rounded-xl bg-violet-300 px-4 text-sm font-semibold text-zinc-950 transition-colors hover:bg-violet-200 disabled:cursor-not-allowed disabled:opacity-60">
          {loading ? <LoaderCircle aria-hidden="true" className="animate-spin" size={16} /> : <Calculator aria-hidden="true" size={16} />}
          {loading ? "Calculando..." : "Calcular aporte"}
        </button>
        </div>
      </form>
      {error ? <CapabilityError message={error} onDismiss={() => setError(null)} /> : null}
      <CapabilityResultState hasResult={result !== null} loading={loading} dirty={result !== null && !current} loadingLabel="Calculando aporte necessário" empty={<CapabilityEmpty>Informe as condições para calcular o aporte mensal necessário.</CapabilityEmpty>} action={result && error === null ? <ShowOnWealthHomeButton analysis={{ domain: "PLANNING", kind: "REQUIRED_CONTRIBUTION", result }} /> : null}>
        {result ? <RequiredContributionResult result={result} /> : null}
      </CapabilityResultState>
      {seed ? (
        <button type="button" onClick={simulate}
          className="min-h-11 rounded-xl border border-border px-4 text-sm font-semibold text-foreground hover:bg-muted/45 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
          Simular com este aporte
        </button>
      ) : result && !loading ? (
        <p role="status" className="text-sm text-muted-foreground">
          {current
            ? "A transferência exige patrimônio declarado e um aporte certificado compatível."
            : "Calcule o aporte com as premissas atuais para transferir à simulação."}
        </p>
      ) : null}
    </CapabilityPanel>
  );
}
