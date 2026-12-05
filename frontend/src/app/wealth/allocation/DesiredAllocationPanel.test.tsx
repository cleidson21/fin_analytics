// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { DesiredAllocationPanel } from "./DesiredAllocationPanel";

const mock = vi.hoisted(() => ({ request: vi.fn(), user: { id: "synthetic" } }));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => ({ user: mock.user, token: "synthetic" }) }));
vi.mock("@/lib/api", () => ({ requestFromAPI: mock.request }));
afterEach(() => { cleanup(); mock.request.mockReset(); });

it("shows migration pending without offering an unsafe save action", async () => {
  mock.request.mockImplementation(async (path: string) => path.endsWith("/revisions")
    ? { state: "PENDING_MIGRATION", revisions: [] }
    : { state: "PENDING_MIGRATION", revision: 0, classes: [], recognized_classes: ["STOCK"] });
  render(<DesiredAllocationPanel />);
  expect(await screen.findByText(/aguardando ativação da migration/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Salvar distribuição/ })).toBeNull();
});

it("submits explicit class weights with revision and displays immutable history", async () => {
  mock.request.mockImplementation(async (path: string, options?: RequestInit) => {
    if (path.endsWith("/revisions")) return { state: "AVAILABLE", revisions: [{ revision: 1,
      changed_at: "2026-12-04T00:00:00Z", classes: [{ asset_class: "STOCK", percent: "100" }] }] };
    if (options?.method === "PUT") return { state: "ACTIVE", revision: 2, classes: [
      { asset_class: "STOCK", percent: "40" }, { asset_class: "FIXED_INCOME", percent: "60" }], updated_at: "now" };
    return { state: "ACTIVE", revision: 1, classes: [{ asset_class: "STOCK", percent: "100" }],
      recognized_classes: ["STOCK", "FIXED_INCOME"], updated_at: "before" };
  });
  render(<DesiredAllocationPanel />);
  fireEvent.change(await screen.findByRole("textbox", { name: "Ações (%)" }), { target: { value: "40" } });
  fireEvent.change(screen.getByRole("textbox", { name: "Renda Fixa (%)" }), { target: { value: "60" } });
  fireEvent.click(screen.getByRole("button", { name: "Salvar distribuição de 100%" }));
  await waitFor(() => expect(mock.request).toHaveBeenCalledWith("/investments/desired-allocation", {
    method: "PUT", body: JSON.stringify({ expected_revision: 1, classes: [
      { asset_class: "STOCK", percent: "40" }, { asset_class: "FIXED_INCOME", percent: "60" }] }),
  }));
  expect(await screen.findByText(/Revisão 2/)).toBeTruthy();
});
