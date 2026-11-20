import type { FireFormState } from "./fire/components/fireForm";
import type { ISODatetimeString } from "@/lib/planning";
import type { ComparisonFireOrigin } from "./integratedReview";
import { toInitialWealthSelector, toProjectionAssumptions, type PlanningInputState } from "./planning/components/planningForm";

type FireProposalFields = Pick<FireFormState, "wealth" | "contribution" | "expectedReturn" | "returnType" | "inflation" | "horizon" | "asOfDate">;

export type PlanningFireProposal = FireProposalFields & {
  comparison?: Readonly<{ scenarioId: string; name: string; observedAt: ISODatetimeString; origin?: ComparisonFireOrigin }>;
};

/** Transfer declared inputs only. No result, derived rate or projected wealth is accepted. */
export function proposePlanningFire(input: PlanningInputState, now = new Date()): PlanningFireProposal {
  if (input.source !== "USER_PROVIDED_SCENARIO") throw new Error("Use um cenário declarado para continuar no FIRE.");
  const wealth = toInitialWealthSelector(input, now);
  const assumptions = toProjectionAssumptions(input, now);
  if (wealth.source !== "USER_PROVIDED_SCENARIO" || !/^\d+(?:\.\d{1,2})?$/.test(wealth.amount)
      || !/^\d+(?:\.\d{1,2})?$/.test(assumptions.scenario_monthly_contribution)
      || assumptions.horizon_months === null || !Number.isInteger(assumptions.horizon_months) || assumptions.horizon_months < 1 || assumptions.horizon_months > 1200
      || !["REAL", "NOMINAL"].includes(input.returnType)
      || (assumptions.expected_return_rate.startsWith("-") && !/^-0(?:\.\d+)?$/.test(assumptions.expected_return_rate))
      || (assumptions.inflation_rate !== null && assumptions.inflation_rate.startsWith("-") && !/^-0(?:\.\d+)?$/.test(assumptions.inflation_rate))) {
    throw new Error("Revise patrimônio, aporte, taxa e horizonte antes de continuar no FIRE.");
  }
  const [year, month, day] = assumptions.as_of_date.split("-");
  return { wealth: input.initialWealth, contribution: input.monthlyContribution,
    expectedReturn: input.expectedReturnRate, returnType: input.returnType,
    inflation: input.returnType === "NOMINAL" && input.outputMode === "REAL" ? input.inflationRate : "",
    horizon: String(assumptions.horizon_months), asOfDate: `${day}/${month}/${year}` };
}

export const transferLabels: Record<keyof FireProposalFields, string> = {
  wealth: "Patrimônio inicial declarado (R$)", contribution: "Aporte mensal no fim do mês (R$)",
  expectedReturn: "Retorno efetivo anual (%)", returnType: "Natureza do retorno",
  inflation: "Inflação efetiva anual (%)", horizon: "Horizonte da projeção (meses)", asOfDate: "Data-base",
};
