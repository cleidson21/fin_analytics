import { formatBRLDecimalString } from "@/lib/planningLocale";
import type { PlanningGoalContext } from "@/lib/planning";

import type { PlanningInputState } from "./planningForm";

/** Change the initial wealth selector while preserving the scenario's assumptions. */
export function applyGoalContextPreset(
  input: PlanningInputState,
  context: PlanningGoalContext,
): PlanningInputState {
  return {
    ...input,
    source: context.current_amount === null
      ? "USER_PROVIDED_SCENARIO"
      : "GOAL_CURRENT_AMOUNT",
    initialWealth: "",
    observedAt: "",
    goalId: "",
  };
}

export function getGoalContribution(context: PlanningGoalContext) {
  const amount = context.planned_monthly_contribution;
  if (amount === null) return { value: null, message: "A meta não tem aporte planejado cadastrado." };

  const basis = context.planned_contribution_basis;
  if (basis?.currency !== "BRL" || basis.periodicity !== "MONTHLY" || basis.source !== "GOAL_PLANNED_CONTRIBUTION") {
    return { value: null, message: "A cópia exige um aporte planejado da meta, mensal e em reais." };
  }
  if (typeof amount !== "string" || !/^\d+(?:\.\d{1,2})?$/.test(amount)) {
    return { value: null, message: "O valor cadastrado não pode ser usado como aporte mensal." };
  }

  return { value: formatBRLDecimalString(amount), message: null };
}
