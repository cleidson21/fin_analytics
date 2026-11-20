import type { ProjectionRequest } from "@/lib/planning";
import { formatBRDate, formatBRLDecimalString, formatLocalISODate, formatRateDecimalString } from "@/lib/planningLocale";
import {
  createPlanningInput,
  PlanningInputError,
  toInitialWealthSelector,
  toProjectionAssumptions,
  type PlanningInputState,
} from "./planningForm";
import { createScenarioComparisonSharedContext, type ScenarioComparisonSharedContext } from "./scenarioComparisonForm";

export type AcceptedProjection = { request: ProjectionRequest; submittedAt: Date };
export type ProjectionComparisonSeed = { input: PlanningInputState; sharedContext: ScenarioComparisonSharedContext };

export function projectionStillCurrent(input: PlanningInputState, accepted: AcceptedProjection, now: Date) {
  try {
    // A blank observation time was fixed at submission. A blank data-base still means today.
    return JSON.stringify(toInitialWealthSelector(input, accepted.submittedAt)) === JSON.stringify(accepted.request.initial_wealth)
      && JSON.stringify(toProjectionAssumptions(input, now)) === JSON.stringify(accepted.request.assumptions);
  } catch (error) {
    if (error instanceof PlanningInputError) return false;
    throw error;
  }
}

function exactPercentage(fraction: string) {
  const precision = fraction.split(".")[1]?.length ?? 0;
  return formatRateDecimalString(fraction, Math.max(0, precision - 2), "").slice(0, -1);
}

function localObservation(instant: string) {
  const date = new Date(instant);
  const time = [date.getHours(), date.getMinutes(), date.getSeconds()].map(part => String(part).padStart(2, "0")).join(":");
  return `${formatLocalISODate(date)}T${time}.${String(date.getMilliseconds()).padStart(3, "0")}`;
}

export function seedProjectionComparison(accepted: AcceptedProjection): ProjectionComparisonSeed | null {
  const { initial_wealth: wealth, assumptions } = accepted.request;
  if (wealth.source === "GOAL_CURRENT_AMOUNT") return null;

  const input: PlanningInputState = {
    ...createPlanningInput(),
    source: wealth.source,
    initialWealth: wealth.source === "USER_PROVIDED_SCENARIO" ? formatBRLDecimalString(wealth.amount) : "",
    observedAt: wealth.source === "USER_PROVIDED_SCENARIO" ? localObservation(wealth.observed_at) : "",
    monthlyContribution: formatBRLDecimalString(assumptions.scenario_monthly_contribution),
    expectedReturnRate: exactPercentage(assumptions.expected_return_rate),
    returnType: assumptions.return_type,
    inflationRate: assumptions.inflation_rate === null ? "" : exactPercentage(assumptions.inflation_rate),
  };
  const sharedContext = {
    ...createScenarioComparisonSharedContext(),
    asOfDate: formatBRDate(assumptions.as_of_date),
    horizonMonths: assumptions.horizon_months ?? undefined,
    outputMode: assumptions.output_mode,
  };
  // Round-trip through the same form adapters used by Compare, including ambiguous local timestamps.
  if (!projectionStillCurrent({ ...input, ...sharedContext }, accepted, accepted.submittedAt)) return null;
  return { input, sharedContext };
}
