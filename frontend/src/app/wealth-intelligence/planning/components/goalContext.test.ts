import { describe, expect, it } from "vitest";

import type { PlanningGoalContext } from "@/lib/planning";

import { applyGoalContextPreset, getGoalContribution, getGoalHorizon } from "./goalContext";
import { createPlanningInput, toProjectionAssumptions } from "./planningForm";

const context: PlanningGoalContext = {
  goal_id: "abcdefab-1234-5678-90ab-abcdefabcdef",
  name: "Reserva de emergência",
  goal_type: "EMERGENCY_RESERVE",
  status: "ACTIVE",
  target_amount: "50000.00",
  current_amount: "12500.00",
  planned_monthly_contribution: "750.00",
  planned_contribution_basis: { currency: "BRL", periodicity: "MONTHLY", source: "GOAL_PLANNED_CONTRIBUTION" },
  target_date: "2028-12-31",
};

describe("Goal Planning presets", () => {
  it("selects the Goal origin without copying its current amount into manual wealth", () => {
    const result = applyGoalContextPreset(
      { ...createPlanningInput(), initialWealth: "R$ 9.999,00" },
      context,
    );

    expect(result.source).toBe("GOAL_CURRENT_AMOUNT");
    expect(result.initialWealth).toBe("");
    expect(result.monthlyContribution).toBe("");
    expect(JSON.stringify(result)).not.toContain("12500.00");
  });

  it("preserves explicit zero while keeping absence distinct", () => {
    const zero = applyGoalContextPreset(createPlanningInput(), {
      ...context,
      current_amount: "0.00",
      planned_monthly_contribution: "0",
    });
    const absent = applyGoalContextPreset(createPlanningInput(), {
      ...context,
      current_amount: null,
      planned_monthly_contribution: null,
    });

    expect(zero.source).toBe("GOAL_CURRENT_AMOUNT");
    expect(zero.monthlyContribution).toBe("");
    expect(absent.source).toBe("USER_PROVIDED_SCENARIO");
    expect(absent.initialWealth).toBe("");
    expect(absent.monthlyContribution).toBe("");
  });

  it("does not derive a horizon or expected return from the Goal target date", () => {
    const input = {
      ...createPlanningInput(),
      expectedReturnRate: "8,5",
      horizonMonths: 36,
      monthlyContribution: "900,12",
    };

    expect(applyGoalContextPreset(input, context)).toMatchObject({
      expectedReturnRate: "8,5",
      horizonMonths: 36,
      monthlyContribution: "900,12",
    });
  });
});

describe("Goal contribution eligibility", () => {
  it.each([
    ["0", "R$ 0,00"],
    ["90071992547409.93", "R$ 90.071.992.547.409,93"],
  ])("preserves %s exactly when preparing the copy", (amount, expected) => {
    expect(getGoalContribution({ ...context, planned_monthly_contribution: amount }).value).toBe(expected);
  });

  it.each([null, "-1.00", "8.001", "8e2", "800,00", "", 800])("refuses ineligible amount %s", (amount) => {
    expect(getGoalContribution({ ...context, planned_monthly_contribution: amount } as PlanningGoalContext).value).toBeNull();
  });

  it.each([
    { currency: "USD" }, { periodicity: "ANNUAL" }, { source: "ACCUMULATED_BALANCE" }, undefined,
  ])("refuses incompatible or unconfirmed basis %j", (basis) => {
    const planned_contribution_basis = basis ? { ...context.planned_contribution_basis, ...basis } : undefined;
    expect(getGoalContribution({ ...context, planned_contribution_basis } as PlanningGoalContext).value).toBeNull();
  });
});

describe("Goal horizon by civil month", () => {
  const localNow = new Date(2026, 10, 20, 23, 45);

  it.each([
    ["2026-11-20", "2026-12-01", 1],
    ["2026-12-31", "2027-01-01", 1],
    ["2026-11-20", "2027-02-10", 3],
    ["2024-01-31", "2024-02-29", 1],
    ["1999-12-31", "2000-01-01", 1],
    ["2026-11-20", "2126-11-30", 1200],
  ])("counts from %s to %s as %i monthly cycles", (asOfDate, targetDate, months) => {
    expect(getGoalHorizon(targetDate, asOfDate.split("-").reverse().join("/"), localNow)).toEqual({
      targetDate, preset: { asOfDate, months }, message: null,
    });
  });

  it.each([
    ["2026-11-30", "20/11/2026", /posterior/],
    ["2026-10-01", "20/11/2026", /posterior/],
    ["2126-12-01", "20/11/2026", /1\.200/],
    ["2027-02-01", "31/11/2026", /data-base válida/],
    [null, "20/11/2026", /sem prazo/],
    ["2027-02-29", "20/11/2026", /prazo cadastrado da meta é inválido/],
    ["2027-02", "20/11/2026", /prazo cadastrado da meta é inválido/],
    ["0000-02-01", "20/11/2026", /prazo cadastrado da meta é inválido/],
  ])("refuses target %s with base %s", (target, base, message) => {
    const result = getGoalHorizon(target, base, localNow);
    expect(result.preset).toBeNull();
    expect(result.message).toMatch(message);
  });

  it("uses the same local civil date as the submitted assumptions when the base is blank", () => {
    const preset = getGoalHorizon("2027-02-10", "", localNow).preset;
    const request = toProjectionAssumptions({
      ...createPlanningInput(), horizonMonths: preset?.months, expectedReturnRate: "0", monthlyContribution: "0",
    }, localNow);
    expect(request).toMatchObject({ as_of_date: "2026-11-20", horizon_months: 3, target_date: null });
    expect(request.as_of_date).toBe(preset?.asOfDate);
  });
});
