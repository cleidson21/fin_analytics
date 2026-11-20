import { formatBRLDecimalString, parseIsoDate } from "@/lib/planningLocale";
import type { PlanningGoalContext } from "@/lib/planning";

import { PlanningInputError, resolveAsOfDate, type PlanningInputState } from "./planningForm";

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

export function getGoalHorizon(targetDate: string | null, dateInput: string, now: Date) {
  const target = typeof targetDate === "string" ? parseIsoDate(targetDate) : null;
  if (!target || target.year === "0000" || targetDate === null) {
    return {
      targetDate: null, preset: null,
      message: targetDate === null ? "A meta está sem prazo cadastrado." : "O prazo cadastrado da meta é inválido.",
    };
  }

  let asOfDate: string;
  try {
    asOfDate = resolveAsOfDate(dateInput, now);
  } catch (error) {
    if (!(error instanceof PlanningInputError)) throw error;
    return { targetDate, preset: null, message: "Informe uma data-base válida para usar o prazo da meta." };
  }
  const base = parseIsoDate(asOfDate);
  if (!base || base.year === "0000") {
    return { targetDate, preset: null, message: "Informe uma data-base válida para usar o prazo da meta." };
  }

  // ADR-020 treats the base month as period zero and projects from the following month.
  const months = (Number(target.year) - Number(base.year)) * 12 + Number(target.month) - Number(base.month);
  if (months < 1) {
    return { targetDate, preset: null, message: "O mês-alvo precisa ser posterior ao mês da data-base." };
  }
  if (months > 1200) {
    return { targetDate, preset: null, message: "O prazo ultrapassa o limite de 1.200 meses da projeção." };
  }
  return { targetDate, preset: { asOfDate, months }, message: null };
}
