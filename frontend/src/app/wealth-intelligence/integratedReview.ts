import type { FireAnalysisRequest, FireAnalysisResponse } from "@/lib/fire";
import type { InitialWealthSelector, ProjectionAssumptions, ScenarioComparisonResponse } from "@/lib/planning";
import { sameDecimal } from "@/lib/planningLocale";

export type ComparisonFireOrigin = Readonly<{
  comparison: ScenarioComparisonResponse;
  comparedAt: string;
  scenarioId: string;
  name: string;
  wealth: Extract<InitialWealthSelector, { source: "USER_PROVIDED_SCENARIO" }>;
  assumptions: ProjectionAssumptions;
}>;

export type IntegratedReview = Readonly<{
  origin: ComparisonFireOrigin;
  result: FireAnalysisResponse;
  executedAt: string;
}>;

function sameInstant(left: string | null | undefined, right: string): boolean {
  if (!left) return false;
  const fraction = /\.(\d+)/.exec(left)?.[1] ?? "";
  return !/[1-9]/.test(fraction.slice(3)) && Date.parse(left) === Date.parse(right);
}

export function verifyIntegratedReview(
  origin: ComparisonFireOrigin | null,
  request: FireAnalysisRequest,
  result: FireAnalysisResponse,
  executedAt: string,
): IntegratedReview | null {
  if (!origin || request.analysis_type !== "PROJECTED_DATE"
    || request.initial_wealth.source !== "USER_PROVIDED_SCENARIO"
    || result.analysis_type !== "PROJECTED_DATE" || result.basis !== "REAL" || !result.projection) return null;

  const { assumptions, wealth } = origin;
  if (request.as_of_date !== assumptions.as_of_date
    || !sameDecimal(request.initial_wealth.amount, wealth.amount)
    || request.initial_wealth.observed_at !== wealth.observed_at
    || !sameDecimal(request.scenario_monthly_contribution, assumptions.scenario_monthly_contribution)
    || !sameDecimal(request.expected_return_rate, assumptions.expected_return_rate)
    || request.return_type !== assumptions.return_type
    || request.horizon_months !== assumptions.horizon_months
    || (assumptions.inflation_rate !== null && !sameDecimal(request.inflation_rate, assumptions.inflation_rate))) return null;

  // The response must confirm both the transferred values and the FIRE-only inputs from this POST.
  const fact = result.provenance?.initial_wealth_fact;
  const actual = result.assumptions;
  if (result.as_of_date !== request.as_of_date
    || fact?.source !== wealth.source || fact.scope !== wealth.source
    || !sameDecimal(fact.amount, wealth.amount)
    || !sameInstant(fact.as_of?.observed_at, wealth.observed_at)
    || !actual
    || !sameDecimal(actual.scenario_monthly_contribution, request.scenario_monthly_contribution)
    || !sameDecimal(actual.expected_return_rate, request.expected_return_rate)
    || actual.return_type !== request.return_type
    || actual.horizon_months !== request.horizon_months
    || !sameDecimal(actual.monthly_retirement_spending, request.monthly_retirement_spending)
    || !sameDecimal(actual.assumed_annual_withdrawal_rate, request.assumed_annual_withdrawal_rate)
    || (request.return_type === "NOMINAL"
      ? !sameDecimal(actual.inflation_rate, request.inflation_rate)
      : actual.inflation_rate !== null || request.inflation_rate !== undefined)) return null;

  return { origin, result, executedAt };
}
