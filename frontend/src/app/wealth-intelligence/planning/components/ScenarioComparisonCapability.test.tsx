// @vitest-environment jsdom

import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import type { ScenarioComparisonRequest, ScenarioComparisonResponse } from "@/lib/planning";
import { createPlanningInput } from "./planningForm";
import type { ProjectionComparisonSeed } from "./projectionComparison";

const compare = vi.hoisted(() => vi.fn());
const push = vi.hoisted(() => vi.fn());
const proposeFire = vi.hoisted(() => vi.fn());
const invalidateComparisonOrigin = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("../../TransientAnalysisContext", () => ({ useTransientAnalysis: () => ({ proposeFire, invalidateComparisonOrigin }) }));
vi.mock("@/lib/planning", () => ({ comparePlanningScenarios: compare }));
vi.mock("./PlanningResults", () => ({
  ScenarioComparisonResult: ({ result, scenarioAction }: { result: ScenarioComparisonResponse; scenarioAction: (id: string, name: string) => ReactNode }) => (
    <><p>Resultado {result.reference_scenario_id}</p>{result.entries?.map(entry => (
      <div key={entry.scenario_id}>{scenarioAction(entry.scenario_id, entry.scenario_id)}</div>
    ))}</>
  ),
}));
vi.mock("@/app/wealth-intelligence/components/ShowOnWealthHomeButton", () => ({ ShowOnWealthHomeButton: () => null }));

import { ScenarioComparisonCapability } from "./ScenarioComparisonCapability";

const seed: ProjectionComparisonSeed = {
  input: { ...createPlanningInput(), initialWealth: "R$ 50.000,00", monthlyContribution: "R$ 1.000,00", expectedReturnRate: "6", observedAt: "2026-11-20T12:34:56.789" },
  sharedContext: { asOfDate: "20/11/2026", horizonMonths: 12, outputMode: "NOMINAL", includeTarget: false, targetAmount: "" },
};

beforeEach(() => {
  compare.mockReset();
  push.mockClear();
  invalidateComparisonOrigin.mockClear();
  proposeFire.mockReset().mockReturnValue(true);
});
afterEach(cleanup);

function editContribution(scenario: number, value: string) {
  const card = screen.getByRole("article", { name: `Cenário ${scenario}` });
  fireEvent.change(within(card).getByLabelText("Aporte mensal"), { target: { value } });
}

function runComparison() {
  fireEvent.click(screen.getByRole("button", { name: "Comparar cenários" }));
}

function comparisonResponse(request: ScenarioComparisonRequest) {
  const assumptions = request.scenarios[0].assumptions;
  return {
    ...request,
    as_of_date: assumptions.as_of_date,
    horizon_months: assumptions.horizon_months,
    output_mode: assumptions.output_mode,
    contribution_timing: assumptions.contribution_timing,
    entries: request.scenarios.map(scenario => ({
      ...scenario,
      initial_wealth_fact: {
        source: scenario.initial_wealth.source,
        scope: scenario.initial_wealth.source,
        amount: scenario.initial_wealth.source === "USER_PROVIDED_SCENARIO" ? scenario.initial_wealth.amount : "35000.00",
        as_of: { observed_at: scenario.initial_wealth.source === "USER_PROVIDED_SCENARIO" ? scenario.initial_wealth.observed_at : null },
      },
      projection_result: { final_wealth: "79999.99" },
      final_wealth_delta: "10000.00",
    })),
  };
}

const transfer = /Continuar no FIRE com este cenário/;

describe("FIRE handoff from a certified comparison", () => {
  it.each(["scenario-1", "scenario-2"])("uses %s independently of the reference", async scenarioId => {
    compare.mockImplementation(async request => comparisonResponse(request));
    render(<ScenarioComparisonCapability goals={[]} seed={seed} />);
    expect(screen.queryByRole("button", { name: transfer })).toBeNull();
    editContribution(2, "1.500,01");
    fireEvent.change(screen.getByLabelText("Referência"), { target: { value: "scenario-1" } });
    runComparison();
    const actions = await screen.findAllByRole("button", { name: transfer });
    expect(actions).toHaveLength(2);
    expect(proposeFire).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: `Continuar no FIRE com este cenário — ${scenarioId}` }));
    const request = compare.mock.calls[0][0] as ScenarioComparisonRequest;
    const wealth = request.scenarios.find(scenario => scenario.scenario_id === scenarioId)?.initial_wealth;
    expect(wealth?.source).toBe("USER_PROVIDED_SCENARIO");
    expect(proposeFire).toHaveBeenCalledExactlyOnceWith({
      wealth: "R$ 50.000,00", contribution: scenarioId === "scenario-1" ? "R$ 1.000,00" : "R$ 1.500,01",
      expectedReturn: "6", returnType: "NOMINAL", inflation: "", horizon: "12", asOfDate: "20/11/2026",
      comparison: {
        scenarioId, name: scenarioId, observedAt: wealth?.source === "USER_PROVIDED_SCENARIO" ? wealth.observed_at : null,
        origin: expect.objectContaining({
          scenarioId, wealth, comparison: expect.objectContaining({ reference_scenario_id: "scenario-1" }),
        }),
      },
    });
    expect(push).toHaveBeenCalledExactlyOnceWith("/wealth-intelligence/fire");
    invalidateComparisonOrigin.mockClear();
    editContribution(1, "1.200,00");
    expect(invalidateComparisonOrigin).toHaveBeenCalledOnce();
    expect(screen.queryByRole("button", { name: transfer })).toBeNull();
  });

  it("offers only the declared scenario in a mixed comparison and invalidates on reference change", async () => {
    compare.mockImplementation(async request => comparisonResponse(request));
    render(<ScenarioComparisonCapability goals={[]} seed={seed} />);
    fireEvent.change(screen.getAllByLabelText("Origem do patrimônio inicial")[1], {
      target: { value: "INVESTMENT_PORTFOLIO_SNAPSHOT" },
    });
    fireEvent.change(screen.getByLabelText("Referência"), { target: { value: "scenario-2" } });
    runComparison();
    expect(await screen.findByRole("button", { name: transfer })).toHaveProperty("textContent", "Continuar no FIRE com este cenário");
    expect(screen.getByText(/use um cenário com patrimônio inicial declarado/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Referência"), { target: { value: "scenario-1" } });
    expect(screen.queryByRole("button", { name: transfer })).toBeNull();
  });

  it("rejects inconsistently echoed assumptions and preserves explicit inflation on the other scenario", async () => {
    compare.mockImplementation(async request => {
      const response = comparisonResponse(request);
      response.entries[0].assumptions = { ...response.entries[0].assumptions, scenario_monthly_contribution: "123.45" };
      return response;
    });
    const realSeed: ProjectionComparisonSeed = {
      input: { ...seed.input, expectedReturnRate: "6,1234567", inflationRate: "4,1234567" },
      sharedContext: { ...seed.sharedContext, outputMode: "REAL" },
    };
    render(<ScenarioComparisonCapability goals={[]} seed={realSeed} />);
    fireEvent.change(screen.getByLabelText("Referência"), { target: { value: "scenario-1" } });
    runComparison();
    fireEvent.click(await screen.findByRole("button", { name: transfer }));
    expect(screen.getByText(/premissas da comparação não são compatíveis/)).toBeTruthy();
    expect(proposeFire.mock.calls[0][0]).toMatchObject({
      expectedReturn: "6,1234567", inflation: "4,1234567", comparison: { scenarioId: "scenario-2" },
    });
  });
});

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
