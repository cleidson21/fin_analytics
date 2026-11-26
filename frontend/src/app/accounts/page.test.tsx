// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import AccountsPage from "./page";

const accounts = vi.hoisted(() => ({
  data: [] as Array<{ provider: string; external_id: string; name: string; bank: string; type: string }>,
}));
vi.mock("@/hooks/useAccounts", () => ({ useAccounts: () => ({ data: accounts.data, isLoading: false, error: null }) }));
vi.mock("@/components/layout/PageLayout", () => ({ PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("keeps homonymous cards across reordering and filtering using the exact provider identity", () => {
  const a = { provider: "pierre", external_id: "same", name: "Conta homônima", bank: "Conta A", type: "BANK" };
  const b = { ...a, provider: "PIERRE", bank: "Conta B", type: "CREDIT" };
  accounts.data = [a, b];
  const errors = vi.spyOn(console, "error");
  const view = render(<AccountsPage />);
  expect(screen.getAllByText("Conta homônima")).toHaveLength(2);
  expect(screen.getByText("Cartão de Crédito")).toBeTruthy();
  expect(screen.getByText("Sem saldo conciliado")).toBeTruthy();
  const originalA = screen.getByText("Conta A");
  accounts.data = [b, a];
  view.rerender(<AccountsPage />);
  expect(screen.getByText("Conta A")).toBe(originalA);
  accounts.data = [a];
  view.rerender(<AccountsPage />);
  expect(screen.getByText("Conta A")).toBe(originalA);
  expect(screen.queryByText("Conta B")).toBeNull();
  expect(errors).not.toHaveBeenCalled();
});
