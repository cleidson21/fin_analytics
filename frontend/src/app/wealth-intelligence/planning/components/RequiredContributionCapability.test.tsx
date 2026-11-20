// @vitest-environment jsdom

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { RequiredContributionRequest, RequiredContributionStatus } from "@/lib/planning";
import { formatBRDate, formatLocalISODate } from "@/lib/planningLocale";
import { toInitialWealthSelector, toProjectionAssumptions } from "./planningForm";

const solve = vi.hoisted(() => vi.fn());
const auth = vi.hoisted(() => ({ user: { id: "owner" }, token: "token" }));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => auth }));
vi.mock("@/lib/planning", () => ({ solveRequiredContribution: solve }));
vi.mock("./PlanningResults", () => ({ RequiredContributionResult: () => <p>Resultado do solver</p> }));
vi.mock("@/app/wealth-intelligence/components/ShowOnWealthHomeButton", () => ({ ShowOnWealthHomeButton: () => null }));

import { RequiredContributionCapability } from "./RequiredContributionCapability";

const action = "Simular com este aporte";
function reply(request: RequiredContributionRequest, status: RequiredContributionStatus, amount: string) {
  const wealth = request.initial_wealth;
  if (wealth.source !== "USER_PROVIDED_SCENARIO") throw new Error("Fixture requires declared wealth");
  return {
    status,
    target_amount: request.target_amount,
    target_value_basis: request.target_value_basis,
    initial_wealth_fact: {
      source: wealth.source, scope: wealth.source, amount: wealth.amount,
      as_of: { observed_at: wealth.observed_at },
    },
    required_monthly_contribution: amount,
    assumptions_template: { ...request.assumptions },
    solved_assumptions: { ...request.assumptions, scenario_monthly_contribution: amount },
  };
}

function change(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

function enterInputs() {
  change("Patrimônio inicial", "50.000,00");
  change("Aporte mensal", "500,00");
  change("Retorno esperado ao ano", "6,1234567");
  change("Horizonte (meses)", "12");
  change("Patrimônio-alvo", "62.000,01");
  change("Base do patrimônio-alvo", "NOMINAL");
}

function submit() {
  fireEvent.click(screen.getByRole("button", { name: "Calcular aporte" }));
}

beforeEach(() => { auth.token = "token"; solve.mockReset(); });
afterEach(cleanup);

describe("Simular com este aporte", () => {
  it.each([
    ["SOLVED", "1000.01", "R$ 1.000,01"],
    ["ZERO_CONTRIBUTION_REQUIRED", "0.00", "R$ 0,00"],
  ] as const)("uses the exact certified contribution for %s after a separate click", async (status, amount, display) => {
    solve.mockImplementation(async request => reply(request, status, amount));
    const simulate = vi.fn();
    render(<RequiredContributionCapability goals={[]} onSimulate={simulate} />);
    expect(screen.queryByRole("button", { name: action })).toBeNull();
    enterInputs();
    if (status === "SOLVED") {
      fireEvent.click(screen.getByRole("button", { name: /Opções avançadas/ }));
      change("Base de saída", "REAL");
      fireEvent.change(screen.getByRole("textbox", { name: /^Inflação esperada/ }), { target: { value: "4,1234567" } });
      change("Base do patrimônio-alvo", "REAL");
    }
    submit();
    const button = await screen.findByRole("button", { name: action });
    expect(simulate).not.toHaveBeenCalled();
    change("Patrimônio-alvo", "62000,01");
    fireEvent.click(button);
    expect(simulate).toHaveBeenCalledTimes(1);
    const [request] = solve.mock.calls[0];
    const [input] = simulate.mock.calls[0];
    expect(input.monthlyContribution).toBe(display);
    expect(toInitialWealthSelector(input, new Date())).toEqual(request.initial_wealth);
    expect(toProjectionAssumptions(input)).toEqual({
      ...request.assumptions, scenario_monthly_contribution: amount,
    });
    expect(input).not.toHaveProperty("targetAmount");
    expect(screen.getByLabelText<HTMLInputElement>("Aporte mensal").value).toBe("500,00");
    expect(screen.getByText("Resultado do solver")).toBeTruthy();
  });

  it.each(["ALREADY_ACHIEVED", "incompatible", "failure"] as const)("blocks transfer for %s", async (outcome) => {
    solve.mockImplementation(async request => {
      if (outcome === "failure") throw new Error("Unavailable");
      const response = outcome === "ALREADY_ACHIEVED"
        ? reply(request, outcome, "0.00")
        : reply(request, "SOLVED", "1000.01");
      if (outcome === "incompatible") response.solved_assumptions.horizon_months = 24;
      return response;
    });
    const simulate = vi.fn();
    render(<RequiredContributionCapability goals={[]} onSimulate={simulate} />);
    enterInputs();
    submit();
    await screen.findByText(outcome === "failure" ? /Não foi possível calcular o aporte/ : /A transferência exige patrimônio declarado/);
    expect(screen.queryByRole("button", { name: action })).toBeNull();
    expect(simulate).not.toHaveBeenCalled();
  });

  it("invalidates transfer when date or source changes", async () => {
    solve.mockImplementation(async request => reply(request, "SOLVED", "1000.01"));
    render(<RequiredContributionCapability goals={[]} onSimulate={vi.fn()} />);
    enterInputs();
    submit();
    await screen.findByRole("button", { name: action });
    fireEvent.click(screen.getByRole("button", { name: /Opções avançadas/ }));
    const date = screen.getByRole("textbox", { name: /^Data-base personalizada/ });
    fireEvent.change(date, { target: { value: "10/11/2026" } });
    expect(screen.queryByRole("button", { name: action })).toBeNull();
    fireEvent.change(date, { target: { value: formatBRDate(formatLocalISODate(new Date())) } });
    expect(screen.getByRole("button", { name: action })).toBeTruthy();
    change("Origem do patrimônio inicial", "INVESTMENT_PORTFOLIO_SNAPSHOT");
    expect(screen.queryByRole("button", { name: action })).toBeNull();
  });

  it("aborts late responses after an edit and discards an accepted result on session change", async () => {
    let finish!: (value: unknown) => void;
    solve.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }))
      .mockImplementation(async request => reply(request, "SOLVED", "1200.01"));
    const simulate = vi.fn();
    const view = render(<RequiredContributionCapability goals={[]} onSimulate={simulate} />);
    enterInputs();
    submit();
    const [oldRequest, signal] = solve.mock.calls[0];
    change("Patrimônio-alvo", "64.000,00");
    expect(signal.aborted).toBe(true);
    submit();
    await screen.findByRole("button", { name: action });
    await act(async () => finish(reply(oldRequest, "SOLVED", "1000.01")));
    fireEvent.click(screen.getByRole("button", { name: action }));
    expect(simulate.mock.calls[0][0].monthlyContribution).toBe("R$ 1.200,01");
    auth.token = "replacement";
    view.rerender(<RequiredContributionCapability goals={[]} onSimulate={simulate} />);
    expect(screen.queryByRole("button", { name: action })).toBeNull();
    expect(screen.queryByText("Resultado do solver")).toBeNull();
  });
});
