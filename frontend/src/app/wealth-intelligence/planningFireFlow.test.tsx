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
function Seed() {
  const { proposeFire } = useTransientAnalysis();
  return <button onClick={() => proposeFire({ wealth: "1.000,01", contribution: "10", expectedReturn: "0", returnType: "NOMINAL", inflation: "", horizon: "12", asOfDate: "12/11/2026" })}>Propor</button>;
}
function Flow() { return <TransientAnalysisProvider><Seed /><FirePage /></TransientAnalysisProvider>; }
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
