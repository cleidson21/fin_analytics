// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { FireAnalysisRequest, FireAnalysisResponse } from "@/lib/fire";
import type { ScenarioComparisonResponse } from "@/lib/planning";
import { verifyIntegratedReview, type ComparisonFireOrigin } from "./integratedReview";
const auth = vi.hoisted(() => ({ user: { id: "one" } as { id: string } | null, token: "one" as string | null, isLoading: false }));
const calculate = vi.hoisted(() => vi.fn());
const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }), usePathname: () => "/wealth-intelligence/fire" }));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => auth }));
vi.mock("@/lib/fire", () => ({ analyzeFire: calculate }));
vi.mock("@/components/layout/PageLayout", () => ({ PageLayout: ({ children }: { children: React.ReactNode }) => <>{children}</> }));
import { TransientAnalysisProvider, useTransientAnalysis } from "./TransientAnalysisContext";
import FirePage from "./fire/page";
import { useState } from "react";
function Seed() {
  const { proposeFire } = useTransientAnalysis();
  return <button onClick={() => proposeFire({ wealth: "1.000,01", contribution: "10", expectedReturn: "0", returnType: "NOMINAL", inflation: "", horizon: "12", asOfDate: "12/11/2026" })}>Propor</button>;
}
function Flow() { return <TransientAnalysisProvider><Seed /><FirePage /></TransientAnalysisProvider>; }

const compared: ComparisonFireOrigin = {
  comparison: { reference_scenario_id: "scenario-1" } as ScenarioComparisonResponse,
  comparedAt: "2026-11-20T12:00:00.000Z",
  scenarioId: "scenario-2",
  name: "Cenário B",
  wealth: { source: "USER_PROVIDED_SCENARIO", amount: "50000.01", observed_at: "2026-11-19T12:34:56.789Z" },
  assumptions: {
    as_of_date: "2026-11-20", scenario_monthly_contribution: "1500.01", expected_return_rate: "0.061234567",
    return_type: "NOMINAL", output_mode: "NOMINAL", inflation_rate: null, horizon_months: 120,
    target_date: null, rate_basis: "EFFECTIVE_ANNUAL", contribution_timing: "END_OF_MONTH",
  },
};

const fireRequest = {
  analysis_type: "PROJECTED_DATE", as_of_date: "2026-11-20",
  initial_wealth: compared.wealth, scenario_monthly_contribution: "1500.01", expected_return_rate: "0.061234567",
  return_type: "NOMINAL", inflation_rate: "0.04", horizon_months: 120,
  monthly_retirement_spending: "800.00", assumed_annual_withdrawal_rate: "0.04",
} satisfies FireAnalysisRequest;

function certifiedFire(request: typeof fireRequest): FireAnalysisResponse {
  const { initial_wealth: wealth } = request;
  return {
    analysis_type: "PROJECTED_DATE", basis: "REAL", as_of_date: request.as_of_date,
    assumptions: {
      monthly_retirement_spending: request.monthly_retirement_spending,
      assumed_annual_withdrawal_rate: request.assumed_annual_withdrawal_rate,
      scenario_monthly_contribution: request.scenario_monthly_contribution,
      expected_return_rate: request.expected_return_rate, return_type: request.return_type,
      inflation_rate: request.inflation_rate, horizon_months: request.horizon_months, desired_fire_date: null,
    },
    summary: {
      fire_target: "240000.00", eligible_investment_wealth: wealth.amount, gap_to_fire: "189999.99",
      monthly_retirement_spending: request.monthly_retirement_spending, annual_required_spending: "9600.00",
      assumed_annual_withdrawal_rate: request.assumed_annual_withdrawal_rate, progress_ratio: "0.20",
      supported_annual_withdrawal: "2000.00", supported_monthly_withdrawal: "166.67", summary_status: "BELOW_FIRE_TARGET",
    },
    projection: { status: "ACHIEVED", achievement_date: "2036-02-29" } as FireAnalysisResponse["projection"],
    required_contribution: null,
    provenance: {
      initial_wealth_fact: {
        source: wealth.source, amount: wealth.amount, scope: wealth.source,
        as_of: { observed_at: wealth.observed_at, reference_month: null },
        provenance: { source_type: null, goal_id: null, account_id: null, reference_month: null, run_id: null, created_at: null, updated_at: null },
      },
    },
  };
}

function ComparisonJourney() {
  const [inFire, setInFire] = useState(true);
  const { proposeFire } = useTransientAnalysis();
  return inFire ? <>
    <FirePage />
    <button onClick={() => setInFire(false)}>Ir ao comparador</button>
  </> : <button onClick={() => {
    if (proposeFire({
      wealth: "R$ 50.000,01", contribution: "R$ 1.500,01", expectedReturn: "6,1234567", returnType: "NOMINAL",
      inflation: "", horizon: "120", asOfDate: "20/11/2026",
      comparison: { scenarioId: "scenario-2", name: "Cenário B", observedAt: "2026-11-19T12:34:56.789Z", origin: compared },
    })) setInFire(true);
  }}>Transferir cenário B</button>;
}

function SelectedAnalysis() {
  const { selection, invalidateComparisonOrigin } = useTransientAnalysis();
  return <>
    {selection?.kind === "INTEGRATED_REVIEW" ? <p>Vínculo selecionado: {selection.origin.scenarioId}</p> : null}
    <button onClick={invalidateComparisonOrigin}>Invalidar comparação de origem</button>
  </>;
}

function ComparedFlow() {
  return <TransientAnalysisProvider><ComparisonJourney /><SelectedAnalysis /></TransientAnalysisProvider>;
}

function enter(field: string, value: string) {
  fireEvent.change(screen.getByLabelText(field), { target: { value } });
}
beforeEach(() => { auth.user = { id: "one" }; auth.token = "one"; calculate.mockReset(); push.mockClear(); });
afterEach(() => { cleanup(); vi.useRealTimers(); });
it("reviews, cancels, confirms, preserves edits and never calculates implicitly", () => {
  render(<Flow />);
  fireEvent.click(screen.getByText("Propor"));
  expect(screen.getByRole("region", { name: "Revisar premissas do Planning" })).toBeTruthy();
  fireEvent.click(screen.getByText("Cancelar transferência"));
  expect(screen.queryByText("Confirmar e aplicar premissas")).toBeNull();
  fireEvent.click(screen.getByText("Propor"));
  fireEvent.click(screen.getByText("Confirmar e aplicar premissas"));
  const wealth = screen.getByLabelText("Patrimônio inicial (BRL)") as HTMLInputElement;
  expect(wealth.value).toBe("1.000,01");
  expect((screen.getByLabelText("Inflação anual esperada (% a.a.)") as HTMLInputElement).value).toBe("");
  fireEvent.change(wealth, { target: { value: "2.000,02" } });
  fireEvent.click(screen.getByText("Propor"));
  expect(screen.getByText("Substituirá a entrada atual 2.000,02.")).toBeTruthy();
  fireEvent.click(screen.getByText("Cancelar transferência"));
  expect(wealth.value).toBe("2.000,02");
  expect(calculate).not.toHaveBeenCalled();
});
it("discards pending and applied context on identity change and logout", () => {
  const view = render(<Flow />);
  fireEvent.click(screen.getByText("Propor"));
  auth.user = { id: "two" }; auth.token = "two"; view.rerender(<Flow />);
  expect(screen.queryByText("Confirmar e aplicar premissas")).toBeNull();
  fireEvent.click(screen.getByText("Propor"));
  fireEvent.click(screen.getByText("Confirmar e aplicar premissas"));
  auth.user = null; auth.token = null; view.rerender(<Flow />);
  expect(screen.queryByLabelText("Patrimônio inicial (BRL)")).toBeNull();
  auth.user = { id: "one" }; auth.token = "one"; view.rerender(<Flow />);
  expect(screen.queryByText("Confirmar e aplicar premissas")).toBeNull();
});
it("starts empty on remount and direct navigation", () => {
  const view = render(<Flow />); fireEvent.click(screen.getByText("Propor")); view.unmount();
  render(<Flow />); expect(screen.queryByText("Confirmar e aplicar premissas")).toBeNull();
});
it("discards a pending proposal when the authenticated token expires", () => {
  vi.useFakeTimers();
  auth.token = `header.${btoa(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 2 }))}.signature`;
  render(<Flow />);
  fireEvent.click(screen.getByText("Propor"));
  expect(screen.getByText("Confirmar e aplicar premissas")).toBeTruthy();
  act(() => { vi.advanceTimersByTime(3000); });
  expect(screen.queryByText("Confirmar e aplicar premissas")).toBeNull();
  fireEvent.click(screen.getByText("Propor"));
  expect(screen.queryByText("Confirmar e aplicar premissas")).toBeNull();
});

it("preserves the previous FIRE draft on cancel and submits only explicit compatible inputs", async () => {
  calculate.mockRejectedValue(new Error("Resultado sintético indisponível"));
  render(<ComparedFlow />);
  fireEvent.click(screen.getByRole("button", { name: /Valor informado por mim/ }));
  enter("Patrimônio inicial (BRL)", "31.234,56");
  enter("Gasto mensal desejado (BRL)", "900,00");
  enter("Taxa anual de retirada (% a.a.)", "4");

  function arriveFromComparison() {
    fireEvent.click(screen.getByText("Ir ao comparador"));
    fireEvent.click(screen.getByText("Transferir cenário B"));
    expect(screen.getByText(/Origem: Planning → Comparar · Cenário B/)).toBeTruthy();
    expect(screen.getByText("Preenchimento manual pendente")).toBeTruthy();
  }
  arriveFromComparison();
  expect(screen.getByText("Substituirá a entrada atual 31.234,56.")).toBeTruthy();
  fireEvent.click(screen.getByText("Cancelar transferência"));
  expect(screen.getByLabelText("Patrimônio inicial (BRL)")).toHaveProperty("value", "31.234,56");
  expect(screen.getByLabelText("Gasto mensal desejado (BRL)")).toHaveProperty("value", "900,00");
  expect(screen.getByLabelText("Taxa anual de retirada (% a.a.)")).toHaveProperty("value", "4");
  expect(calculate).not.toHaveBeenCalled();

  arriveFromComparison();
  fireEvent.click(screen.getByText("Confirmar e aplicar premissas"));
  expect(screen.getByLabelText("Patrimônio inicial (BRL)")).toHaveProperty("value", "R$ 50.000,01");
  expect(screen.getByLabelText("Aporte mensal do cenário (BRL)")).toHaveProperty("value", "R$ 1.500,01");
  expect(screen.getByLabelText("Gasto mensal desejado (BRL)")).toHaveProperty("value", "900,00");
  expect(screen.getByLabelText("Taxa anual de retirada (% a.a.)")).toHaveProperty("value", "4");
  expect(calculate).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Projetar data"));
  expect(calculate).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Premissas avançadas"));
  fireEvent.change(screen.getByRole("textbox", { name: /^Inflação anual esperada/ }), { target: { value: "4,1250001" } });
  await act(async () => fireEvent.click(screen.getByText("Projetar data")));
  expect(calculate).toHaveBeenCalledExactlyOnceWith({
    analysis_type: "PROJECTED_DATE", as_of_date: "2026-11-20",
    initial_wealth: { source: "USER_PROVIDED_SCENARIO", amount: "50000.01", observed_at: "2026-11-19T12:34:56.789Z" },
    scenario_monthly_contribution: "1500.01", expected_return_rate: "0.061234567", return_type: "NOMINAL",
    inflation_rate: "0.041250001", horizon_months: 120,
    monthly_retirement_spending: "900.00", assumed_annual_withdrawal_rate: "0.04",
  });

  enter("Patrimônio inicial (BRL)", "51.000,01");
  await act(async () => fireEvent.click(screen.getByText("Projetar data")));
  expect(calculate.mock.calls[1][0].initial_wealth).toMatchObject({ amount: "51000.01" });
  expect(calculate.mock.calls[1][0].initial_wealth.observed_at).not.toBe("2026-11-19T12:34:56.789Z");
});

const reviewAction = "Revisar comparação e FIRE na Visão Geral";

function transferAndCompleteFireInputs() {
  fireEvent.click(screen.getByText("Ir ao comparador"));
  fireEvent.click(screen.getByText("Transferir cenário B"));
  fireEvent.click(screen.getByText("Confirmar e aplicar premissas"));
  enter("Gasto mensal desejado (BRL)", "800,00");
  enter("Taxa anual de retirada (% a.a.)", "4");
  fireEvent.click(screen.getByText("Premissas avançadas"));
  enter("Inflação anual esperada (% a.a.)", "4");
}

it("publishes only the proved scenario by explicit action and discards it after session change", async () => {
  calculate.mockImplementation(async request => certifiedFire(request));
  const view = render(<ComparedFlow />);
  transferAndCompleteFireInputs();
  expect(screen.queryByText(reviewAction)).toBeNull();
  expect(calculate).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Projetar data"));
  fireEvent.click(await screen.findByText(reviewAction));
  expect(calculate).toHaveBeenCalledExactlyOnceWith(fireRequest);
  expect(push).toHaveBeenCalledExactlyOnceWith("/wealth-intelligence");
  expect(screen.getByText("Vínculo selecionado: scenario-2")).toBeTruthy();
  auth.token = "new-token";
  view.rerender(<ComparedFlow />);
  expect(screen.queryByText("Vínculo selecionado: scenario-2")).toBeNull();
});

it("keeps altered and obsolete executions eligible only for the existing individual view", async () => {
  calculate.mockImplementation(async request => certifiedFire(request));
  render(<ComparedFlow />);
  transferAndCompleteFireInputs();
  enter("Aporte mensal do cenário (BRL)", "2.000,00");
  fireEvent.click(screen.getByText("Projetar data"));
  expect(await screen.findByText("Mostrar na Visão Geral")).toBeTruthy();
  expect(screen.queryByText(reviewAction)).toBeNull();

  enter("Aporte mensal do cenário (BRL)", "1.500,01");
  let resolveFire!: (result: FireAnalysisResponse) => void;
  calculate.mockImplementationOnce(() => new Promise(resolve => { resolveFire = resolve; }));
  fireEvent.click(screen.getByText("Projetar data"));
  fireEvent.click(screen.getByText("Invalidar comparação de origem"));
  await act(async () => resolveFire(certifiedFire(fireRequest)));
  expect(screen.queryByText(reviewAction)).toBeNull();
});

it("does not restore the link when an in-flight form edit is reverted", async () => {
  let resolveFire!: (result: FireAnalysisResponse) => void;
  calculate.mockImplementation(() => new Promise(resolve => { resolveFire = resolve; }));
  render(<ComparedFlow />);
  transferAndCompleteFireInputs();
  fireEvent.click(screen.getByText("Projetar data"));
  enter("Gasto mensal desejado (BRL)", "850,00");
  enter("Gasto mensal desejado (BRL)", "800,00");
  await act(async () => resolveFire(certifiedFire(fireRequest)));
  expect(screen.getByText("Mostrar na Visão Geral")).toBeTruthy();
  expect(screen.queryByText(reviewAction)).toBeNull();
});

it("checks exact canonical inputs, certified response and the inflation rule", () => {
  const at = "2026-11-20T13:00:00.000Z";
  const result = certifiedFire(fireRequest);
  const accepted = verifyIntegratedReview(compared, fireRequest, result, at);
  expect(accepted).toEqual({ origin: compared, result, executedAt: at });
  expect(verifyIntegratedReview(null, fireRequest, result, at)).toBeNull();
  expect(verifyIntegratedReview(compared, fireRequest, { ...result, projection: null }, at)).toBeNull();

  for (const changes of [
    { as_of_date: "2026-11-21" }, { horizon_months: 121 }, { scenario_monthly_contribution: "1500.02" },
    { expected_return_rate: "0.061234568" }, { initial_wealth: { ...compared.wealth, observed_at: "2026-11-19T12:34:56.788Z" } },
  ]) {
    const request = { ...fireRequest, ...changes };
    expect(verifyIntegratedReview(compared, request, certifiedFire(request), at)).toBeNull();
  }
  expect(verifyIntegratedReview(compared, fireRequest, {
    ...result, assumptions: { ...result.assumptions, scenario_monthly_contribution: "2000.00" },
  }, at)).toBeNull();
  const realComparison = { ...compared, assumptions: { ...compared.assumptions, output_mode: "REAL" as const, inflation_rate: "0.045" } };
  expect(verifyIntegratedReview(realComparison, fireRequest, result, at)).toBeNull();
  const sharedInflation = { ...fireRequest, inflation_rate: "0.0450", monthly_retirement_spending: "850.00" };
  expect(verifyIntegratedReview(realComparison, sharedInflation, certifiedFire(sharedInflation), at)).not.toBeNull();
});
