// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

const requestLedger = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "https://example.test/api/v1");
  return vi.fn();
});

import { APIRequestError } from "@/lib/api";

vi.mock("@/lib/ledgerApi", () => ({
  requestLedgerFromAPI: requestLedger,
}));
vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main>,
}));
vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => ({
    user: { id: "u1", name: "Titular", email: "t@example.test", role: "OWNER" },
    token: "synthetic-token",
    isLoading: false,
  }),
}));

import RecurringExpensesPage from "./page";

beforeEach(() => {
  requestLedger.mockReset();
});

afterEach(() => {
  cleanup();
});

describe("RecurringExpensesPage redesigned UX and lazy occurrences contract", () => {
  it("never renders fabricated zero KPI cards when the API fails", async () => {
    requestLedger.mockRejectedValue(new APIRequestError(503, "/recurring-expenses"));
    render(<RecurringExpensesPage />);

    expect(
      await screen.findByText(/Recorrências aguardam atualização do banco desta instalação/),
    ).toBeTruthy();
    expect(screen.queryByText("Equivalente mensal")).toBeNull();
    expect(screen.queryByText("Aguardando triagem")).toBeNull();
  });

  it("uses include_occurrences=false on list and fetches occurrences on demand when drawer opens", async () => {
    requestLedger.mockImplementation(async (path: string) => {
      if (path === "/recurring-expenses?include_occurrences=false") {
        return {
          as_of: "2026-12-09",
          source: "GOVERNED_PIERRE_EXPENSES",
          estimate_summary: {
            confirmed_count: 1,
            estimated_count: 1,
            unavailable_count: 0,
            coverage: "COMPLETE",
            available_monthly_brl: "129.90",
            available_annual_brl: "1558.80",
            method: "LAST_CONFIRMED",
            not_future_obligation: true,
          },
          candidates: [
            {
              candidate_id: "rec-1",
              evidence_fingerprint: "sha256:" + "a".repeat(64),
              display_name: "Internet Fibra Sintética",
              category_provider: "pierre",
              category_name: "MORADIA",
              periodicity: "MONTHLY",
              state: "CONFIRMED",
              decision: "CONFIRMED",
              decision_revision: 1,
              occurrence_count: 4,
              observed_months: ["2026-09", "2026-10", "2026-11", "2026-12"],
              first_occurrence_on: "2026-09-10",
              last_occurrence_on: "2026-12-10",
              window_start: "2026-06-10",
              window_end: "2026-12-10",
              current_month_partial: false,
              money_coverage: "COMPLETE",
              uncovered_count: 0,
              observed_total_brl: "519.60",
              last_amount_brl: "129.90",
              estimated_monthly_brl: "129.90",
              annual_equivalent_brl: "1558.80",
              estimate_reference_brl: "129.90",
              estimate_reference_on: "2026-12-10",
              estimate_money_source: "ORIGINAL_BRL",
              estimate_status: "AVAILABLE",
              estimate_reason: null,
              duplicate_like: false,
            },
          ],
        };
      }
      if (path === "/recurring-expenses/rec-1/occurrences?as_of=2026-12-09") {
        return {
          candidate_id: "rec-1",
          as_of: "2026-12-09",
          evidence_fingerprint: "sha256:" + "a".repeat(64),
          state: "CONFIRMED",
          occurrence_count: 1,
          money_coverage: "COMPLETE",
          occurrences: [
            {
              source_key: "occ-1",
              occurred_on: "2026-12-10",
              description: "Fatura Internet Fibra",
              original_amount: "129.90",
              original_currency: "BRL",
              amount_brl: "129.90",
              money_source: "ORIGINAL_BRL",
              provisional: false,
            },
          ],
        };
      }
      if (path === "/recurring-expenses/rec-1/history") {
        return [
          {
            decision: "CONFIRMED",
            revision: 1,
            evidence_fingerprint: "sha256:" + "a".repeat(64),
            observed_count: 4,
            last_occurrence_on: "2026-12-10",
            changed_at: "2026-12-10T10:00:00Z",
            periodicity: "MONTHLY",
            money_coverage: "COMPLETE",
            observed_total_brl: "519.60",
            source_keys: ["occ-1"],
          },
        ];
      }
      if (path === "/recurring-expenses/rec-1/decision?as_of=2026-12-09") {
        return { candidate_id: "rec-1", decision: "REVIEW", revision: 2 };
      }
      return {};
    });

    render(<RecurringExpensesPage />);

    expect(await screen.findByText("Internet Fibra Sintética")).toBeTruthy();
    expect(requestLedger).toHaveBeenCalledWith(
      "/recurring-expenses?include_occurrences=false",
      expect.any(Object),
    );
    expect(
      requestLedger.mock.calls.some(([p]) => String(p).includes("/occurrences")),
    ).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "Ver detalhes de Internet Fibra Sintética" }));

    expect(await screen.findByText("Fatura Internet Fibra")).toBeTruthy();
    expect(requestLedger).toHaveBeenCalledWith(
      "/recurring-expenses/rec-1/occurrences?as_of=2026-12-09",
      expect.any(Object),
    );

    expect(screen.queryByText("#1")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Histórico de decisões/i }));
    await waitFor(() => expect(screen.getByText("#1")).toBeTruthy());

    // Decision mutation must align as_of with the loaded collection
    fireEvent.click(screen.getByRole("button", { name: "Marcar revisão" }));
    await waitFor(() =>
      expect(requestLedger).toHaveBeenCalledWith(
        "/recurring-expenses/rec-1/decision?as_of=2026-12-09",
        expect.objectContaining({ method: "PUT" }),
      ),
    );
  });
});
