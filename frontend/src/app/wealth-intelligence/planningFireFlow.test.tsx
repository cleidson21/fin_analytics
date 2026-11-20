// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const auth = vi.hoisted(() => ({ user: { id: "one" } as { id: string } | null, token: "one" as string | null, isLoading: false }));
const calculate = vi.hoisted(() => vi.fn());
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
      comparison: { scenarioId: "scenario-2", name: "Cenário B", observedAt: "2026-11-19T12:34:56.789Z" },
    })) setInFire(true);
  }}>Transferir cenário B</button>;
}

function ComparedFlow() {
  return <TransientAnalysisProvider><ComparisonJourney /></TransientAnalysisProvider>;
}

function enter(field: string, value: string) {
  fireEvent.change(screen.getByLabelText(field), { target: { value } });
}
beforeEach(() => { auth.user = { id: "one" }; auth.token = "one"; calculate.mockReset(); });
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
