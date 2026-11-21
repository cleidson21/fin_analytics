import type { ProjectionRequest } from "@/lib/planning";
import { formatBRDate, formatBRLDecimalString, formatLocalISODate, formatRateDecimalString } from "@/lib/planningLocale";
import {
  createPlanningInput,
  PlanningInputError,
  toInitialWealthSelector,
  toProjectionAssumptions,
  type PlanningInputState,
} from "./planningForm";

export type AcceptedProjection = { request: ProjectionRequest; submittedAt: Date };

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

function equivalentDecimal(left: string, right: string) {
  function canonical(value: string) {
    const [integer, fraction = ""] = value.split(".");
    const whole = integer.replace(/^(-?)0+(?=\d)/, "$1");
    const decimals = fraction.replace(/0+$/, "");
    return decimals ? `${whole}.${decimals}` : whole === "-0" ? "0" : whole;
  }
  return canonical(left) === canonical(right);
}

function savedProjectionRoundTrips(input: PlanningInputState, { request, submittedAt }: AcceptedProjection) {
  if (request.initial_wealth.source !== "USER_PROVIDED_SCENARIO") return false;
  const original = request.initial_wealth;
  const fractionalSeconds = original.observed_at.match(/T\d{2}:\d{2}:\d{2}[.,](\d+)/)?.[1] ?? "";
  if (/[1-9]/.test(fractionalSeconds.slice(3))) return false;
  try {
    const wealth = toInitialWealthSelector(input, submittedAt);
    const restored = toProjectionAssumptions(input, submittedAt);
    const expected = request.assumptions;
    return wealth.source === "USER_PROVIDED_SCENARIO"
      && equivalentDecimal(wealth.amount, original.amount)
      && new Date(original.observed_at).toISOString() === wealth.observed_at
      && restored.as_of_date === expected.as_of_date
      && restored.horizon_months === expected.horizon_months
      && restored.target_date === expected.target_date
      && restored.rate_basis === expected.rate_basis
      && restored.contribution_timing === expected.contribution_timing
      && restored.return_type === expected.return_type
      && restored.output_mode === expected.output_mode
      && equivalentDecimal(restored.expected_return_rate, expected.expected_return_rate)
      && equivalentDecimal(restored.scenario_monthly_contribution, expected.scenario_monthly_contribution)
      && (restored.inflation_rate === null || expected.inflation_rate === null
        ? restored.inflation_rate === expected.inflation_rate
        : equivalentDecimal(restored.inflation_rate, expected.inflation_rate));
  } catch (error) {
    if (error instanceof PlanningInputError || error instanceof RangeError) return false;
    throw error;
  }
}

export function seedProjectionInput(accepted: AcceptedProjection, saved = false): PlanningInputState | null {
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
    asOfDate: formatBRDate(assumptions.as_of_date),
    horizonMonths: assumptions.horizon_months ?? undefined,
    outputMode: assumptions.output_mode,
  };
  // Verify representability with the form adapters, including ambiguous local timestamps.
  const compatible = saved
    ? savedProjectionRoundTrips(input, accepted)
    : projectionStillCurrent(input, accepted, accepted.submittedAt);
  return compatible ? input : null;
}
