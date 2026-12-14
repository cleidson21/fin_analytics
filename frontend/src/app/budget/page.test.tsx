// @vitest-environment jsdom
import React from "react";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const requestLedger = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "https://example.test/api/v1");
  return vi.fn();
});

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  usePathname: () => "/budget",
  useSearchParams: () => new URLSearchParams("month=2026-12"),
}));

vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main>,
}));

vi.mock("@/lib/ledgerApi", () => ({
  requestLedgerFromAPI: requestLedger,
}));

import MonthlyBudgetPage from "./page";

beforeEach(() => {
  requestLedger.mockReset();
});

afterEach(cleanup);

describe("MonthlyBudgetPage absence vs unavailable currency vs proven zero", () => {
  it("differentiates absence (realized_brl=null, uncovered_count=0), unavailable currency (uncovered_count>0), and proven zero (0.00)", async () => {
    requestLedger.mockImplementation(async (endpoint: string) => {
      if (endpoint === "/budget/monthly/categories") {
        return [
          { provider: "pierre", name: "LAZER", display_name: "Lazer" },
          { provider: "pierre", name: "VIAGEM", display_name: "Viagem" },
          { provider: "finanalytics", name: "own_1", display_name: "Educação" },
        ];
      }
      return {
        month: "2026-12",
        partial_month: true,
        planned_brl: "2500.00",
        realized_brl: null,
        provisional: false,
        categories: [
          {
            category_provider: "pierre",
            category_name: "LAZER",
            category_display_name: "Lazer",
            limit_brl: "1000.00",
            revision: 1,
            realized_brl: null,
            remaining_brl: null,
            exceeded_brl: null,
            used_percent: null,
            uncovered_count: 0,
            provisional: false,
          },
          {
            category_provider: "pierre",
            category_name: "VIAGEM",
            category_display_name: "Viagem",
            limit_brl: "1000.00",
            revision: 1,
            realized_brl: null,
            remaining_brl: null,
            exceeded_brl: null,
            used_percent: null,
            uncovered_count: 2,
            provisional: false,
          },
          {
            category_provider: "finanalytics",
            category_name: "own_1",
            category_display_name: "Educação",
            limit_brl: "500.00",
            revision: 1,
            realized_brl: "0.00",
            remaining_brl: "500.00",
            exceeded_brl: "0.00",
            used_percent: "0.00",
            uncovered_count: 0,
            provisional: false,
          },
        ],
      };
    });

    render(<MonthlyBudgetPage />);

    expect(await screen.findByText("Lazer")).toBeTruthy();
    // Absence must NOT become R$ 0,00 or "Restam Indisponível"
    expect(screen.getByText("Sem despesas")).toBeTruthy();
    expect(screen.getByText("Sem gastos no mês")).toBeTruthy();
    expect(screen.queryByText(/Restam Indisponível/)).toBeNull();
    // Currency unavailable explicitly distinguished
    expect(screen.getAllByText("Moeda indisponível").length).toBeGreaterThanOrEqual(2);
    // Proven zero still displays R$ 0,00
    expect(screen.getByText(/R\$\s*0,00/)).toBeTruthy();
  });
});
