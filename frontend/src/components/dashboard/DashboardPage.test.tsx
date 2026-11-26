// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

vi.stubEnv("NEXT_PUBLIC_API_URL", "https://example.test/api/v1");
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/components/layout/PageLayout", () => ({ PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));
vi.mock("recharts", () => ({ Line: () => null, LineChart: () => null }));
const { DashboardPage } = await import("./DashboardPage");

beforeEach(() => {
  localStorage.clear();
  localStorage.setItem("fin_token", "synthetic-token");
  localStorage.setItem("pierre_last_sync", "previous successful synchronization");
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function responses(importResponse: Response, deniedReads = false) {
  const fetchMock = vi.fn(async (url: string, options: RequestInit) => {
    if (options.method === "POST") return importResponse;
    if (deniedReads) return new Response("{}", { status: 403 });
    const body = url.includes("/dashboard/wealth") ? {
      coverage: "PARTIAL", investment_portfolio: { amount: "1214.26", currency: "BRL", reference_month: "2025-12", source: "MYPROFIT_EVOLUCAO" },
      bank_availability: null, recognized_liabilities: null, gross_wealth: null, net_wealth: null,
    } : url.includes("summary-v2") ? {
      receitas: { current: 12, previous: 10, delta_pct: 20 }, despesas: { current: 5, previous: 5, delta_pct: 0 },
      saldo_liquido: { current: 7, previous: 5, delta_pct: 40 }, patrimonio: { current: null, previous: null, delta_pct: null },
    } : url.includes("pacing") ? {
      current_expenses: 5, previous_expenses: 5, delta_percentage: 0, daily_data: [],
    } : url.includes("governance/transactions") ? { items: [], total: 0 } : [];
    return new Response(JSON.stringify(body), { status: 200 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

it("uses the existing Importar Dados button and updates synchronization only after committed success", async () => {
  const fetchMock = responses(new Response(JSON.stringify({ success: true, transactions: 2, skipped: 1 }), { status: 200 }));
  render(<DashboardPage />);
  await waitFor(() => expect(screen.getByText("Última sync: previous successful synchronization")).toBeTruthy());
  fireEvent.click(screen.getByRole("button", { name: "Importar Dados" }));
  await waitFor(() => expect(screen.getByText(/2 importadas, 1 ignoradas/)).toBeTruthy());
  expect(localStorage.getItem("pierre_last_sync")).not.toBe("previous successful synchronization");
  expect(fetchMock.mock.calls.some(([url, options]) => url.endsWith("/pierre/import") && options.method === "POST")).toBe(true);
});

it("shows authorization pending, hides financial results and preserves the session and last successful sync on 403", async () => {
  responses(new Response("{}", { status: 403 }), true);
  render(<DashboardPage />);
  await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("Autorização financeira pendente"));
  fireEvent.click(screen.getByRole("button", { name: "Importar Dados" }));
  await waitFor(() => expect(screen.getAllByText(/Autorização financeira pendente/).length).toBeGreaterThan(0));
  expect(localStorage.getItem("fin_token")).toBe("synthetic-token");
  expect(localStorage.getItem("pierre_last_sync")).toBe("previous successful synchronization");
  expect(screen.queryByLabelText("Composição patrimonial")).toBeNull();
});

it("keeps a positive monthly result separate from unavailable consolidated wealth", async () => {
  responses(new Response("{}"));
  render(<DashboardPage />);
  expect(await screen.findByText(/R\$\s*1\.214,26/)).toBeTruthy();
  const wealth = screen.getByLabelText("Composição patrimonial");
  const result = (await screen.findByText("Resultado do Período")).closest("article");
  expect(wealth.textContent).toContain("Cobertura parcial");
  expect(screen.getByText("Patrimônio líquido consolidado").nextElementSibling?.textContent).toBe("Indisponível");
  expect(wealth.textContent).not.toMatch(/R\$\s*7,00/);
  expect(result?.textContent).toMatch(/R\$\s*7,00/);
});

it.each([
  new Response("{}", { status: 502 }),
  new Response(JSON.stringify({ success: false, error_message: "Synthetic failure" }), { status: 200 }),
  new Response(JSON.stringify({ success: true, status: "partial", errors: 1 }), { status: 200 }),
])("does not announce success or advance synchronization after failure or partial output", async (response) => {
  responses(response);
  render(<DashboardPage />);
  fireEvent.click(screen.getByRole("button", { name: "Importar Dados" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Importar Dados" })).not.toHaveProperty("disabled", true));
  expect(localStorage.getItem("pierre_last_sync")).toBe("previous successful synchronization");
  expect(screen.queryByText(/importadas,/)).toBeNull();
});

it("FIN-01 keeps independent cards and native transactions when expense charts are unavailable", async () => {
  const available = { current: 20.50, previous: null, delta_pct: null };
  const unavailable = { current: null, previous: 10, delta_pct: null };
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url.includes("categories") || url.includes("heatmap")) {
      return new Response(JSON.stringify({ detail: { code: "INCOMPATIBLE_CURRENCY" } }), { status: 422 });
    }
    const data = url.includes("/dashboard/wealth") ? { coverage: "UNAVAILABLE", investment_portfolio: null } : url.includes("summary-v2") ? {
      receitas: available, despesas: unavailable, saldo_liquido: unavailable, patrimonio: unavailable,
      currency_status: "INCOMPATIBLE_CURRENCY",
    } : url.includes("pacing") ? {
      current_expenses: null, previous_expenses: 10, delta_percentage: null, daily_data: [],
      currency_status: "INCOMPATIBLE_CURRENCY",
    } : { items: [{ raw: { provider: "pierre", external_id: "sample", amount: 10.25, currency: "USD",
      date: "2026-01-10", description: "Despesa sintética" }, governance: { economic_classification: "SAIDA" } }], total: 1 };
    return new Response(JSON.stringify(data));
  }));
  render(<DashboardPage />);
  expect(await screen.findByText(/sem valor confiável em BRL/)).toBeTruthy();
  expect(screen.getByText("Receitas", { exact: true }).closest("article")?.textContent).toMatch(/R\$\s*20,50/);
  expect(screen.getByText("Patrimônio líquido consolidado").nextElementSibling?.textContent).toBe("Indisponível");
  expect(screen.getByText(/US\$\s*10,25/)).toBeTruthy();
  expect(screen.queryByText(/^R\$\s*0,00$/)).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});
