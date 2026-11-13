import { describe, expect, it } from "vitest";
import { proposePlanningFire } from "./planningFireTransfer";
import { createPlanningInput } from "./planning/components/planningForm";
import { buildFireRequest, createFireForm } from "./fire/components/fireForm";

const input = () => ({ ...createPlanningInput(), initialWealth: "12.345,67", monthlyContribution: "100,01", expectedReturnRate: "5,125", horizonMonths: 12, asOfDate: "12/11/2026" });
describe("declared Planning → FIRE contract", () => {
  it("preserves exact money, effective annual nominal return and monthly end-of-month contribution", () => {
    const proposal = proposePlanningFire(input());
    expect(proposal.wealth).toBe("12.345,67");
    expect(proposal.inflation).toBe("");
    const request = buildFireRequest({ ...createFireForm(), ...proposal, mode: "PROJECTED_DATE", source: "USER_PROVIDED_SCENARIO", spending: "100", withdrawalRate: "4", inflation: "3" }, new Date());
    expect(request.initial_wealth).toMatchObject({ source: "USER_PROVIDED_SCENARIO", amount: "12345.67" });
    expect(request).toMatchObject({ expected_return_rate: "0.05125", scenario_monthly_contribution: "100.01", as_of_date: "2026-11-12", horizon_months: 12 });
    expect(proposal).not.toHaveProperty("final_wealth");
  });
  it("preserves real return without inflation", () => expect(proposePlanningFire({ ...input(), returnType: "REAL" }).returnType).toBe("REAL"));
  it("preserves explicitly compatible inflation", () => expect(proposePlanningFire({ ...input(), outputMode: "REAL", inflationRate: "3,5" }).inflation).toBe("3,5"));
  it.each(["GOAL_CURRENT_AMOUNT", "INVESTMENT_PORTFOLIO_SNAPSHOT"] as const)("refuses %s", source => expect(() => proposePlanningFire({ ...input(), source })).toThrow());
  it.each([0, 1201, 1.5, undefined])("refuses horizon %s", horizonMonths => expect(() => proposePlanningFire({ ...input(), horizonMonths })).toThrow());
  it.each(["", "-1", "inválido"])("refuses wealth %s", initialWealth => expect(() => proposePlanningFire({ ...input(), initialWealth })).toThrow());
  it.each(["-100", "-101"])("refuses annual rate %s", expectedReturnRate => expect(() => proposePlanningFire({ ...input(), expectedReturnRate })).toThrow());
  it("does not infer retirement spending or withdrawal rate", () => {
    const proposal = proposePlanningFire(input());
    expect(proposal).not.toHaveProperty("spending");
    expect(proposal).not.toHaveProperty("withdrawalRate");
  });
});
