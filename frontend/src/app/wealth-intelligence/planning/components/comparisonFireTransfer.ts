import type { ProjectionAssumptions, ScenarioComparisonRequest, ScenarioComparisonResponse } from "@/lib/planning";
import { FinancialDisplayFormatError } from "@/lib/planningLocale";
import { proposePlanningFire, type PlanningFireProposal } from "../../planningFireTransfer";
import { seedProjectionInput } from "./projectionTransfer";

export type AcceptedComparison = {
  request: ScenarioComparisonRequest;
  result: ScenarioComparisonResponse;
  submittedAt: Date;
};

export function proposeComparedScenario(
  { request, result, submittedAt }: AcceptedComparison,
  scenarioId: string,
  name: string,
): PlanningFireProposal {
  const scenario = request.scenarios.find(item => item.scenario_id === scenarioId);
  const entries = result.entries.filter(entry => entry.scenario_id === scenarioId);
  const entry = entries.length === 1 ? entries[0] : undefined;
  const incompatible = "As premissas da comparação não são compatíveis com o FIRE.";
  if (!scenario || !entry || result.reference_scenario_id !== request.reference_scenario_id) {
    throw new Error(incompatible);
  }

  const { initial_wealth: wealth, assumptions } = scenario;
  if (wealth.source !== "USER_PROVIDED_SCENARIO") {
    throw new Error("Para continuar no FIRE, use um cenário com patrimônio inicial declarado.");
  }
  const fact = entry.initial_wealth_fact;
  if (fact.source !== wealth.source || fact.scope !== wealth.source || fact.amount !== wealth.amount
    || Date.parse(fact.as_of.observed_at ?? "") !== Date.parse(wealth.observed_at)
    || entry.label !== scenario.label
    || result.as_of_date !== assumptions.as_of_date
    || result.horizon_months !== assumptions.horizon_months
    || result.output_mode !== assumptions.output_mode
    || result.contribution_timing !== assumptions.contribution_timing
    || !(Object.keys(assumptions) as (keyof ProjectionAssumptions)[]).every(key => entry.assumptions[key] === assumptions[key])) {
    throw new Error(incompatible);
  }

  let input;
  try {
    input = seedProjectionInput({ request: scenario, submittedAt });
  } catch (error) {
    if (!(error instanceof FinancialDisplayFormatError)) throw error;
  }
  if (!input) throw new Error(incompatible);
  return {
    ...proposePlanningFire(input, submittedAt),
    comparison: {
      scenarioId,
      name,
      observedAt: wealth.observed_at,
      origin: { comparison: result, comparedAt: submittedAt.toISOString(), scenarioId, name, wealth, assumptions },
    },
  };
}
