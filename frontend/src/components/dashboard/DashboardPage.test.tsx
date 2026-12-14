// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

vi.stubEnv("NEXT_PUBLIC_API_URL", "https://example.test/api/v1");
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("@/components/layout/PageLayout", () => ({ PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));
vi.mock("recharts", () => ({
  CartesianGrid: () => null,
  Line: () => null,
  LineChart: () => null,
  Tooltip: () => null,
  XAxis: () => null,
  YAxis: () => null,
}));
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

it("differentiates CLASSIFICATION_PENDING from zero and shows pending classification banner", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const data = url.includes("/dashboard/wealth")
      ? { coverage: "UNAVAILABLE", investment_portfolio: null }
      : url.includes("summary-v2")
        ? {
            month: "2026-12",
            currency_status: "BRL",
            coverage: {
              current: { state: "CLASSIFICATION_PENDING", classified_count: 0, pending_count: 4 },
              previous: { state: "NO_CLASSIFIED_RECORDS", classified_count: 0, pending_count: 0 },
            },
            receitas: { current: null, previous: null, delta_pct: null, provisional: false },
            despesas: { current: null, previous: null, delta_pct: null, provisional: false },
            saldo_liquido: { current: null, previous: null, delta_pct: null, provisional: false },
          }
        : url.includes("pacing")
          ? {
              currency_status: "BRL",
              current_expenses: 0,
              previous_expenses: 0,
              delta_percentage: 0,
              daily_data: [],
            }
          : url.includes("governance/transactions")
            ? { items: [], total: 0 }
            : [];
    return new Response(JSON.stringify(data), { status: 200 });
  }));

  render(<DashboardPage />);
  expect(await screen.findByText(/aguardam classificação nesta competência/)).toBeTruthy();
  expect(screen.getAllByText("Classificação pendente").length).toBeGreaterThanOrEqual(3);
  expect(screen.queryByText(/^R\$\s*0,00$/)).toBeNull();
});

it("shows proven zero separately from unavailable variation when previous denominator is zero", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const data = url.includes("/dashboard/wealth")
      ? { coverage: "UNAVAILABLE", investment_portfolio: null }
      : url.includes("summary-v2")
        ? {
            month: "2026-12",
            currency_status: "BRL",
            coverage: {
              current: { state: "OBSERVED_PARTIAL", classified_count: 2, pending_count: 0 },
              previous: { state: "OBSERVED_PARTIAL", classified_count: 1, pending_count: 0 },
            },
            receitas: { current: 0, previous: 0, delta_pct: 0, provisional: false },
            despesas: { current: 120, previous: 0, delta_pct: null, provisional: false },
            saldo_liquido: { current: -120, previous: 0, delta_pct: null, provisional: false },
          }
        : url.includes("pacing")
          ? {
              currency_status: "INCOMPATIBLE_CURRENCY",
              current_expenses: 120,
              previous_expenses: 0,
              delta_percentage: null,
              daily_data: [],
            }
          : url.includes("governance/transactions")
            ? { items: [], total: 0 }
            : [];
    return new Response(JSON.stringify(data), { status: 200 });
  }));

  render(<DashboardPage />);
  const receitasCard = (await screen.findByText("Receitas")).closest("article");
  const despesasCard = screen.getByText("Despesas").closest("article");
  expect(receitasCard?.textContent).toMatch(/R\$\s*0,00/);
  expect(despesasCard?.textContent).toContain("Variação indisponível sem base anterior");
  // Pacing delta_percentage=null with non-null amounts must NOT falsely show incompatible currency banner
  expect(screen.queryByText(/sem valor confiável em BRL/)).toBeNull();
});
