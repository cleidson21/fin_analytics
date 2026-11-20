import { describe, expect, it } from "vitest";

import { createPlanningInput, toInitialWealthSelector, toProjectionAssumptions, type PlanningInputState } from "./planningForm";
import { seedProjectionComparison } from "./projectionComparison";
import { projectionStillCurrent } from "./projectionTransfer";
import { buildScenarioComparisonRequest } from "./scenarioComparisonForm";

const submittedAt = new Date(2026, 10, 20, 12, 34, 56, 789);
const initialInput: PlanningInputState = {
  ...createPlanningInput(),
  initialWealth: "R$ 9.007.199.254.740.993,01",
  monthlyContribution: "1.000,05",
  expectedReturnRate: "6,123456789",
  inflationRate: "4,25",
  outputMode: "REAL",
  horizonMonths: 12,
};

function accepted(input = initialInput) {
  return {
    submittedAt,
    request: {
      initial_wealth: toInitialWealthSelector(input, submittedAt),
      assumptions: toProjectionAssumptions(input, submittedAt),
    },
  };
}

describe("Accepted projection comparison transfer", () => {
  it("keeps exact cent/rate strings, civil date and observation milliseconds through both forms", () => {
    const projection = accepted();
    const seed = seedProjectionComparison(projection)!;
    const request = buildScenarioComparisonRequest(
      ["A", "B"].map(scenarioId => ({ scenarioId, input: { ...seed.input }, label: "", archetype: "" })),
      seed.sharedContext, "A", new Date(2026, 10, 22),
    );
    expect(request.scenarios.map(scenario => ({
      initial_wealth: scenario.initial_wealth, assumptions: scenario.assumptions,
    }))).toEqual([projection.request, projection.request]);
    expect(request.scenarios[0].initial_wealth).toEqual({
      source: "USER_PROVIDED_SCENARIO", amount: "9007199254740993.01", observed_at: submittedAt.toISOString(),
    });
    expect(request.scenarios[0].assumptions.expected_return_rate).toBe("0.06123456789");
  });

  it("preserves the permitted MyProfit selector without introducing a wealth fact", () => {
    const projection = accepted({ ...initialInput, source: "INVESTMENT_PORTFOLIO_SNAPSHOT" });
    const seed = seedProjectionComparison(projection)!;
    expect(seed.input).toMatchObject({ initialWealth: "", observedAt: "", source: "INVESTMENT_PORTFOLIO_SNAPSHOT" });
    expect(toInitialWealthSelector(seed.input, submittedAt)).toEqual({ source: "INVESTMENT_PORTFOLIO_SNAPSHOT" });
  });

  it("refuses out-of-scope Goal source and assumptions with no comparison equivalent", () => {
    expect(seedProjectionComparison(accepted({ ...initialInput, source: "GOAL_CURRENT_AMOUNT", goalId: "owned-goal" }))).toBeNull();
    const projection = accepted();
    projection.request.assumptions.horizon_months = null;
    projection.request.assumptions.target_date = "2027-11-20";
    expect(seedProjectionComparison(projection)).toBeNull();
  });

  it.each([
    { initialWealth: "1.000,00" }, { monthlyContribution: "1.500,00" },
    { expectedReturnRate: "7" }, { horizonMonths: 18 }, { inflationRate: "5" },
    { asOfDate: "19/11/2026" }, { outputMode: "NOMINAL" }, { returnType: "REAL" },
    { source: "INVESTMENT_PORTFOLIO_SNAPSHOT" }, { observedAt: "2026-11-05T12:00" },
  ] satisfies Partial<PlanningInputState>[])("invalidates edited contractual values %j", patch => {
    expect(projectionStillCurrent({ ...initialInput, ...patch }, accepted(), submittedAt)).toBe(false);
  });

  it("compares normalized inputs and respects rollover of a blank data-base", () => {
    const equivalent = {
      ...initialInput, monthlyContribution: "1000,05", expectedReturnRate: "06.1234567890%",
      asOfDate: "20/11/2026",
    };
    expect(projectionStillCurrent(equivalent, accepted(), new Date(2026, 10, 21))).toBe(true);
    expect(projectionStillCurrent(initialInput, accepted(), new Date(2026, 10, 21))).toBe(false);
  });
});
