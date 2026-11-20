import type { ProjectionAssumptions, RequiredContributionRequest, RequiredContributionResponse } from "@/lib/planning";
import { FinancialDisplayFormatError } from "@/lib/planningLocale";
import { PlanningInputError, toTargetAmount, type PlanningInputState } from "./planningForm";
import { projectionStillCurrent, seedProjectionInput } from "./projectionTransfer";

export type AcceptedContribution = {
  request: RequiredContributionRequest;
  submittedAt: Date;
  result: RequiredContributionResponse;
};

export function contributionStillCurrent(
  input: PlanningInputState,
  targetAmount: string,
  targetBasis: string,
  accepted: AcceptedContribution,
  now: Date,
) {
  try {
    return targetBasis === accepted.request.target_value_basis
      && toTargetAmount(targetAmount) === accepted.request.target_amount
      && projectionStillCurrent(input, accepted, now);
  } catch (error) {
    if (error instanceof PlanningInputError) return false;
    throw error;
  }
}

function sameAssumptions(actual: ProjectionAssumptions | undefined, expected: ProjectionAssumptions) {
  return actual && (Object.keys(expected) as (keyof ProjectionAssumptions)[])
    .every(key => actual[key] === expected[key]);
}

export function seedRequiredContribution(accepted: AcceptedContribution): PlanningInputState | null {
  const { request, result, submittedAt } = accepted;
  const wealth = request.initial_wealth;
  const contribution = result.required_monthly_contribution;
  if (wealth.source !== "USER_PROVIDED_SCENARIO"
    || (result.status !== "SOLVED" && result.status !== "ZERO_CONTRIBUTION_REQUIRED")
    || typeof contribution !== "string" || !/^\d+\.\d{2}$/.test(contribution)
    || (/^0+\.00$/.test(contribution) !== (result.status === "ZERO_CONTRIBUTION_REQUIRED"))
    || result.initial_wealth_fact?.source !== wealth.source
    || result.initial_wealth_fact.scope !== wealth.source
    || result.initial_wealth_fact.amount !== wealth.amount
    || Date.parse(result.initial_wealth_fact.as_of?.observed_at ?? "") !== Date.parse(wealth.observed_at)
    || result.target_amount !== request.target_amount
    || result.target_value_basis !== request.target_value_basis
    || !sameAssumptions(result.assumptions_template, request.assumptions)) return null;

  const assumptions = { ...request.assumptions, scenario_monthly_contribution: contribution };
  if (!sameAssumptions(result.solved_assumptions, assumptions)) return null;
  try {
    return seedProjectionInput({ request: { initial_wealth: wealth, assumptions }, submittedAt });
  } catch (error) {
    if (error instanceof FinancialDisplayFormatError) return null;
    throw error;
  }
}
