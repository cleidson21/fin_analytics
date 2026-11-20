// @vitest-environment jsdom

import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ScenarioComparisonResponse } from "@/lib/planning";
import { createPlanningInput } from "./planningForm";
import type { ProjectionComparisonSeed } from "./projectionComparison";

const compare = vi.hoisted(() => vi.fn());
vi.mock("@/lib/planning", () => ({ comparePlanningScenarios: compare }));
vi.mock("./PlanningResults", () => ({
  ScenarioComparisonResult: ({ result }: { result: ScenarioComparisonResponse }) => <p>Resultado {result.reference_scenario_id}</p>,
}));
vi.mock("@/app/wealth-intelligence/components/ShowOnWealthHomeButton", () => ({ ShowOnWealthHomeButton: () => null }));

import { ScenarioComparisonCapability } from "./ScenarioComparisonCapability";

const seed: ProjectionComparisonSeed = {
  input: { ...createPlanningInput(), initialWealth: "R$ 50.000,00", monthlyContribution: "R$ 1.000,00", expectedReturnRate: "6", observedAt: "2026-11-20T12:34:56.789" },
  sharedContext: { asOfDate: "20/11/2026", horizonMonths: 12, outputMode: "NOMINAL", includeTarget: false, targetAmount: "" },
};

beforeEach(() => compare.mockReset());
afterEach(cleanup);

function editContribution(scenario: number, value: string) {
  const card = screen.getByRole("article", { name: `Cenário ${scenario}` });
  fireEvent.change(within(card).getByLabelText("Aporte mensal"), { target: { value } });
}

function runComparison() {
  fireEvent.click(screen.getByRole("button", { name: "Comparar cenários" }));
}

describe("Seeded comparison", () => {
  it("takes independent copies and executes only after the user selects a reference and submits", async () => {
    compare.mockResolvedValueOnce({ reference_scenario_id: "scenario-1" });
    render(<ScenarioComparisonCapability goals={[]} seed={seed} />);
    expect(screen.getByText(/Cenários iniciados com as premissas da projeção/)).toBeTruthy();
    const contributions = screen.getAllByLabelText<HTMLInputElement>("Aporte mensal");
    expect(contributions.map(input => input.value)).toEqual(["R$ 1.000,00", "R$ 1.000,00"]);
    const reference = screen.getByLabelText<HTMLSelectElement>("Referência");
    expect(reference.value).toBe("");
    editContribution(2, "1.500,00");
    expect(contributions[0].value).toBe("R$ 1.000,00");
    expect(seed.input.monthlyContribution).toBe("R$ 1.000,00");
    expect(compare).not.toHaveBeenCalled();
    fireEvent.change(reference, { target: { value: "scenario-1" } });
    runComparison();
    await screen.findByText("Resultado scenario-1");
    const [request] = compare.mock.calls[0];
    expect(request.scenarios.map((scenario: { assumptions: unknown }) => scenario.assumptions)).toMatchObject([
      { as_of_date: "2026-11-20", horizon_months: 12, scenario_monthly_contribution: "1000.00" },
      { as_of_date: "2026-11-20", horizon_months: 12, scenario_monthly_contribution: "1500.00" },
    ]);
    editContribution(1, "1.200,00");
    expect(contributions[1].value).toBe("1.500,00");
    expect(screen.queryByText("Resultado scenario-1")).toBeNull();
  });

  it("discards an obsolete response after a newer result and clears a subsequent source failure", async () => {
    let resolveOld!: (value: unknown) => void;
    compare.mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve; }))
      .mockResolvedValueOnce({ reference_scenario_id: "scenario-2" })
      .mockRejectedValueOnce(new Error("source unavailable"));
    render(<ScenarioComparisonCapability goals={[]} seed={seed} />);
    fireEvent.change(screen.getByLabelText("Referência"), { target: { value: "scenario-1" } });
    runComparison();
    await waitFor(() => expect(compare).toHaveBeenCalledTimes(1));
    editContribution(2, "2.000,00");
    expect(compare.mock.calls[0][1].aborted).toBe(true);
    fireEvent.change(screen.getByLabelText("Referência"), { target: { value: "scenario-2" } });
    runComparison();
    await screen.findByText("Resultado scenario-2");
    await act(async () => resolveOld({ reference_scenario_id: "scenario-1" }));
    expect(screen.queryByText("Resultado scenario-1")).toBeNull();
    expect(screen.getByText("Resultado scenario-2")).toBeTruthy();
    fireEvent.change(screen.getAllByLabelText("Origem do patrimônio inicial")[1], {
      target: { value: "INVESTMENT_PORTFOLIO_SNAPSHOT" },
    });
    expect(screen.queryByText("Resultado scenario-2")).toBeNull();
    runComparison();
    await screen.findByText(/Não foi possível utilizar a carteira/);
    expect(compare.mock.calls[2][0].scenarios[1].initial_wealth).toEqual({ source: "INVESTMENT_PORTFOLIO_SNAPSHOT" });
    expect(screen.queryByText(/Resultado scenario/)).toBeNull();
  });

  it("requires a separate decision to change the shared output basis", () => {
    render(<ScenarioComparisonCapability goals={[]} seed={seed} />);
    const first = screen.getByRole("article", { name: "Cenário 1" });
    const second = screen.getByRole("article", { name: "Cenário 2" });
    fireEvent.click(within(second).getByRole("button", { name: /Opções do cenário/ }));
    fireEvent.change(within(second).getByLabelText("Tipo de retorno"), { target: { value: "REAL" } });
    expect(screen.getByRole<HTMLSelectElement>("combobox", { name: /^Base de saída/ }).value).toBe("NOMINAL");
    expect(within(first).queryByLabelText("Inflação esperada")).toBeNull();
    fireEvent.change(screen.getByLabelText("Referência"), { target: { value: "scenario-1" } });
    runComparison();
    expect(screen.getByText(/Para retorno real, use valores reais/)).toBeTruthy();
    expect(compare).not.toHaveBeenCalled();
  });
});
