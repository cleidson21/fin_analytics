import { expect, it, vi } from "vitest";

vi.stubEnv("NEXT_PUBLIC_API_URL", "https://example.test/api/v1");
const { portfolioMonths } = await import("./useGrowthData");

it("shows unobserved calendar months without imputation or hiding genuine zeroes", () => {
  const january = {
    month: "2026-01", patrimonio_value: 100, compras_value: 0, vendas_value: null,
    proventos_value: null, rentabilidade_mensal_pct: 0,
  };
  const may = { ...january, month: "2026-05", patrimonio_value: 130 };
  const history = portfolioMonths([january, may], "3M");
  expect(history.map(({ month, patrimonio_value }) => [month, patrimonio_value])).toEqual([
    ["2026-03", null], ["2026-04", null], ["2026-05", 130],
  ]);
  expect(portfolioMonths([january, may], "ALL")[0].compras_value).toBe(0);
  expect(portfolioMonths([january, may], "ALL")[1].compras_value).toBeNull();
  expect(portfolioMonths([], "ALL")).toEqual([]);
});

it.each([["3M", 3], ["6M", 6], ["1A", 12], ["2A", 24], ["ALL", 25]])(
  "uses calendar-month boundaries for %s",
  (period, length) => {
    const january = { month: "2024-01", patrimonio_value: 100, compras_value: null, vendas_value: null,
      proventos_value: null, rentabilidade_mensal_pct: null };
    const january2026 = { ...january, month: "2026-01" };
    const months = portfolioMonths([january, january2026], period);
    expect(months).toHaveLength(length);
    expect(months.at(-1)).toEqual(january2026);
    expect(months.at(-2)?.patrimonio_value).toBeNull();
  },
);
