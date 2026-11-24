import { describe, expect, it, vi } from "vitest";

vi.stubEnv("NEXT_PUBLIC_API_URL", "http://127.0.0.1:8097/api/v1");
const { formatBrlTotal, formatLedgerTransaction, formatNativeTransaction, isIncompatibleCurrency } = await import("./ledgerMoney");
const { APIRequestError } = await import("./api");

describe("FIN-01 monetary presentation", () => {
  it.each([
    ["10.25", "USD", /^US\$\s*10,25$/],
    ["20.50", "BRL", /^R\$\s*20,50$/],
    ["-10.25", "USD", /^-US\$\s*10,25$/],
    ["9988991122.01", "BRL", /^R\$\s*9\.988\.991\.122,01$/],
    ["0.00", "BRL", /^R\$\s*0,00$/],
    ["10.25", "EUR", /^€\s*10,25$/],
    ["10.25", null, /^10,25 · moeda indeterminada$/],
    ["10.25", "XXX", /^10,25 · moeda indeterminada$/],
  ])("preserves %s in %s", (amount, currency, expected) => {
    expect(formatNativeTransaction(amount, currency)).toMatch(expected);
  });

  it("distinguishes zero, unknown currency, missing amount and typed unavailability", () => {
    expect(formatBrlTotal(0)).toMatch(/^R\$\s*0,00$/);
    expect(formatBrlTotal(null)).toBe("Indisponível");
    expect(formatNativeTransaction(null, "BRL")).toBe("Indisponível");
    expect(isIncompatibleCurrency(new APIRequestError(422, "/dashboard/heatmap", "INCOMPATIBLE_CURRENCY"))).toBe(true);
    expect(isIncompatibleCurrency(new APIRequestError(500, "/dashboard/heatmap"))).toBe(false);
    expect(isIncompatibleCurrency(new APIRequestError(422, "/dashboard/heatmap"))).toBe(false);
  });

  it("uses server-supplied BRL, preserves explicit zero and marks provisional amounts", () => {
    const original = { original_amount: "4.94", original_currency: "USD" } as const;
    const resolved = { ...original, brl_amount: "26.11", source: "PIERRE_ACCOUNT_AMOUNT" } as const;
    expect(formatLedgerTransaction("4.94", "USD", { ...resolved, status: "REPORTED" })).toMatch(/^R\$\s*26,11$/);
    expect(formatLedgerTransaction("4.94", "USD", { ...resolved, brl_amount: "0.00", status: "PROVISIONAL" })).toMatch(/^R\$\s*0,00 · Provisório$/);
    expect(formatLedgerTransaction("4.94", "USD", { ...original, brl_amount: null, source: null, status: "UNAVAILABLE" })).toMatch(/^US\$\s*4,94$/);
  });
});
