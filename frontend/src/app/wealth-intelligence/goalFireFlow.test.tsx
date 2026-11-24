// @vitest-environment jsdom

import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GoalCard } from "@/app/goals/GoalCard";
import type { Goal } from "@/app/goals/types";
import type { FireAnalysisResponse } from "@/lib/fire";
import FirePage from "./fire/page";
import { TransientAnalysisProvider, useTransientAnalysis } from "./TransientAnalysisContext";

const fixtures = vi.hoisted(() => ({
  analyze: vi.fn(),
  read: vi.fn(),
  auth: { user: { id: "owner" }, token: "session", isLoading: false },
  pathname: "/wealth-intelligence/fire",
}));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => fixtures.auth }));
vi.mock("next/navigation", () => ({ usePathname: () => fixtures.pathname, useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/api", () => ({ requestFromAPI: fixtures.read }));
vi.mock("@/lib/fire", () => ({ analyzeFire: fixtures.analyze }));
vi.mock("@/components/layout/PageLayout", () => ({ PageLayout: ({ children }: { children: React.ReactNode }) => <>{children}</> }));

const retirement: Goal = {
  id: "retirement", user_id: "owner", name: "Meta sintética de aposentadoria", goal_type: "RETIREMENT",
  status: "ACTIVE", current_amount: 23456.78, target_amount: 876543.21, monthly_contribution: 4567.89,
  target_date: "2041-11-23", linked_account_id: "synthetic-account", created_at: "", updated_at: "",
};
const independence: Goal = {
  ...retirement, id: "independence", name: "Meta sintética de independência", goal_type: "FINANCIAL_INDEPENDENCE",
};
const result: FireAnalysisResponse = {
  analysis_type: "SUMMARY", as_of_date: "2026-11-23", basis: "REAL",
  summary: {
    monthly_retirement_spending: "4200.75", annual_required_spending: "50409.00",
    assumed_annual_withdrawal_rate: "0.04", fire_target: "1260225.00",
    eligible_investment_wealth: "200000.00", gap_to_fire: "1060225.00", progress_ratio: "0.1587",
    supported_annual_withdrawal: "8000.00", supported_monthly_withdrawal: "666.67", summary_status: "BELOW_FIRE_TARGET",
  },
  projection: null, required_contribution: null,
  assumptions: {
    monthly_retirement_spending: "4200.75", assumed_annual_withdrawal_rate: "0.04", expected_return_rate: null,
    return_type: null, inflation_rate: null, scenario_monthly_contribution: null, horizon_months: null, desired_fire_date: null,
  },
  provenance: {
    initial_wealth_fact: {
      source: "INVESTMENT_PORTFOLIO_SNAPSHOT", amount: "200000.00", scope: "INVESTMENT_PORTFOLIO",
      as_of: { reference_month: "2026-11", observed_at: null },
      provenance: { source_type: "MYPROFIT", goal_id: null, account_id: null, reference_month: "2026-11", run_id: null, created_at: null, updated_at: null },
    },
  },
};

function Fixture({ showFire = true }: { showFire?: boolean }) {
  return <TransientAnalysisProvider><Entries />{showFire && <FirePage />}</TransientAnalysisProvider>;
}

function Entries() {
  const { startGoalFire, goalFire } = useTransientAnalysis();
  return <>
    <button onClick={() => startGoalFire(retirement)}>Selecionar aposentadoria</button>
    <button onClick={() => startGoalFire(independence)}>Selecionar independência</button>
    <output aria-label="Contexto transitório">{JSON.stringify(goalFire)}</output>
  </>;
}

const button = (name: string) => screen.getByRole<HTMLButtonElement>("button", { name });
const click = (name: string) => fireEvent.click(button(name));
const field = (name: string) => screen.getByLabelText<HTMLInputElement>(name, { exact: true });
const fill = (name: string, value: string) => fireEvent.change(field(name), { target: { value } });
const submit = "Analisar independência";
const spending = "Gasto mensal desejado (BRL)";

function fillSummary() {
  fill(spending, "4.200,75");
  fill("Taxa anual de retirada (% a.a.)", "4");
}

async function confirmRetirement() {
  click("Selecionar aposentadoria");
  fireEvent.click(await screen.findByRole("button", { name: "Confirmar contexto" }));
}

function delayedRead() {
  let resolve!: (goal: Goal) => void;
  const pending = new Promise<Goal>(complete => { resolve = complete; });
  fixtures.read.mockReturnValueOnce(pending);
  return resolve;
}

beforeEach(() => {
  fixtures.auth = { user: { id: "owner" }, token: "session", isLoading: false };
  fixtures.pathname = "/wealth-intelligence/fire";
  fixtures.read.mockReset().mockResolvedValue(retirement);
  fixtures.analyze.mockReset().mockResolvedValue(result);
});
afterEach(cleanup);

describe("Goal → FIRE · Alternative A", () => {
  it("offers contextual navigation for both eligible categories of the current owner", () => {
    fixtures.pathname = "/wealth-intelligence/goals";
    const goals: Goal[] = [
      retirement, independence,
      { ...retirement, id: "travel", goal_type: "TRAVEL" },
      { ...retirement, id: "paused", status: "PAUSED" },
      { ...retirement, id: "achieved", status: "ACHIEVED" },
      { ...retirement, id: "cancelled", status: "CANCELLED" },
      { ...retirement, id: "foreign", user_id: "another-owner" },
    ];
    render(<TransientAnalysisProvider>{goals.map(goal =>
      <GoalCard key={goal.id} goal={goal} onEdit={vi.fn()} onDelete={vi.fn()} />,
    )}</TransientAnalysisProvider>);
    const cards = screen.getAllByRole("article");
    expect(cards.map(card => within(card).queryByRole("link", { name: "Continuar no FIRE" })?.getAttribute("href")))
      .toEqual(["/wealth-intelligence/fire", "/wealth-intelligence/fire", undefined, undefined, undefined, undefined, undefined]);
    expect(fixtures.read).not.toHaveBeenCalled();
  });

  it("keeps only allowed metadata and waits for authenticated rereading and confirmation", async () => {
    const finish = delayedRead();
    render(<Fixture />);
    click("Selecionar aposentadoria");
    expect(screen.getByLabelText("Contexto transitório").textContent).toBe(JSON.stringify({
      goal_id: retirement.id, name: retirement.name, goal_type: "RETIREMENT", status: "ACTIVE",
    }));
    await waitFor(() => expect(fixtures.read).toHaveBeenCalledWith("/goals/retirement", { signal: expect.any(AbortSignal) }));
    expect(screen.getByText(/Verificando a meta/)).toBeTruthy();
    expect(screen.queryByText(retirement.name)).toBeNull();
    expect(button(submit).disabled).toBe(true);
    await act(async () => finish(retirement));
    expect(screen.getByText(retirement.name)).toBeTruthy();
    expect(screen.getByText("Goals · Aposentadoria")).toBeTruthy();
    expect(button(submit).disabled).toBe(true);
    click("Confirmar contexto");
    expect(screen.getByText("Contexto confirmado")).toBeTruthy();
    expect(button(submit).disabled).toBe(false);
    expect(fixtures.analyze).not.toHaveBeenCalled();
  });

  it.each([
    ["404 inexistente, removida ou inacessível", null],
    ["titularidade trocada", { ...retirement, user_id: "other", name: "Meta alheia" }],
    ["nome alterado", { ...retirement, name: "Meta alterada" }],
    ["categoria alterada", { ...retirement, goal_type: "FINANCIAL_INDEPENDENCE" }],
    ["estado inelegível", { ...retirement, status: "PAUSED" }],
  ])("discards failed authenticated verification (%s) without changing the FIRE form", async (_label, fresh) => {
    fixtures.read.mockResolvedValue(fresh);
    render(<Fixture />);
    fillSummary();
    click("Selecionar aposentadoria");
    expect(await screen.findByText(/O contexto da meta está indisponível/)).toBeTruthy();
    expect(screen.queryByText(retirement.name)).toBeNull();
    if (fresh && fresh.name !== retirement.name) expect(screen.queryByText(fresh.name)).toBeNull();
    expect(screen.getByLabelText("Contexto transitório").textContent).toBe("null");
    expect(field(spending).value).toBe("4.200,75");
    expect(button(submit).disabled).toBe(false);
    expect(fixtures.analyze).not.toHaveBeenCalled();
  });

  it("ignores an older response after selection replacement and clears on session change", async () => {
    const finish = delayedRead();
    fixtures.read.mockResolvedValue(independence);
    const { rerender } = render(<Fixture />);
    click("Selecionar aposentadoria");
    await waitFor(() => expect(fixtures.read).toHaveBeenCalledTimes(1));
    const firstSignal: AbortSignal = fixtures.read.mock.calls[0][1].signal;
    click("Selecionar independência");
    expect(await screen.findByText(independence.name)).toBeTruthy();
    expect(screen.getByText("Goals · Independência Financeira")).toBeTruthy();
    expect(firstSignal.aborted).toBe(true);
    await act(async () => finish(retirement));
    expect(screen.queryByText(retirement.name)).toBeNull();
    fixtures.auth = { ...fixtures.auth, token: "another-session" };
    rerender(<Fixture />);
    expect(screen.getByLabelText("Contexto transitório").textContent).toBe("null");
    expect(screen.queryByText(independence.name)).toBeNull();
    expect(fixtures.analyze).not.toHaveBeenCalled();
  });

  it("discards context on reload and cancels a pending verification", async () => {
    const finish = delayedRead();
    const { unmount } = render(<Fixture />);
    click("Selecionar aposentadoria");
    await waitFor(() => expect(fixtures.read).toHaveBeenCalledTimes(1));
    const signal: AbortSignal = fixtures.read.mock.calls[0][1].signal;
    unmount();
    expect(signal.aborted).toBe(true);
    await act(async () => finish(retirement));
    render(<Fixture />);
    expect(screen.getByLabelText("Contexto transitório").textContent).toBe("null");
    expect(screen.queryByRole("region", { name: "Meta de origem" })).toBeNull();
    expect(fixtures.analyze).not.toHaveBeenCalled();
  });

  it("preserves both current and obsolete FIRE results when discarding a context, with an identical explicit request", async () => {
    render(<Fixture />);
    fillSummary();
    click(submit);
    const resultRegion = await screen.findByRole("region", { name: "Resultado da análise" });
    const standalone = fixtures.analyze.mock.calls[0][0];
    await confirmRetirement();
    expect(resultRegion.textContent).not.toContain("Premissas alteradas");
    click(submit);
    await waitFor(() => expect(fixtures.analyze).toHaveBeenCalledTimes(2));
    expect(fixtures.analyze.mock.calls[1][0]).toEqual(standalone);
    expect(standalone).toEqual({
      analysis_type: "SUMMARY", as_of_date: expect.any(String),
      initial_wealth: { source: "INVESTMENT_PORTFOLIO_SNAPSHOT" },
      monthly_retirement_spending: "4200.75", assumed_annual_withdrawal_rate: "0.04",
    });
    click("Descartar contexto");
    expect(screen.queryByRole("region", { name: "Meta de origem" })).toBeNull();
    expect(resultRegion.textContent).not.toContain("Premissas alteradas");
    expect(field(spending).value).toBe("4.200,75");

    await confirmRetirement();
    fill(spending, "4.500,00");
    expect(within(resultRegion).getByText(/Premissas alteradas/)).toBeTruthy();
    click("Descartar contexto");
    expect(within(resultRegion).getByText(/Premissas alteradas/)).toBeTruthy();
    expect(fixtures.analyze).toHaveBeenCalledTimes(2);
  });

  it("revalidates before a contextual submission and resumes independent use after network failure", async () => {
    render(<Fixture />);
    fillSummary();
    await confirmRetirement();
    fixtures.read.mockRejectedValueOnce(new Error("Rede indisponível"));
    click(submit);
    expect(await screen.findByText(/O contexto da meta está indisponível/)).toBeTruthy();
    expect(fixtures.analyze).not.toHaveBeenCalled();
    expect(field(spending).value).toBe("4.200,75");
    click(submit);
    await waitFor(() => expect(fixtures.analyze).toHaveBeenCalledTimes(1));
  });

  it("ignores an explicit submission whose FIRE inputs change during its reread", async () => {
    render(<Fixture />);
    fillSummary();
    await confirmRetirement();
    const finish = delayedRead();
    click(submit);
    fill(spending, "4.500,00");
    await act(async () => finish(retirement));
    expect(fixtures.analyze).not.toHaveBeenCalled();
    expect(button(submit).disabled).toBe(false);
  });
});
