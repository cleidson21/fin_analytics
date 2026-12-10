import { expect, it, vi } from "vitest";

vi.stubEnv("NEXT_PUBLIC_API_URL", "https://example.test/api/v1");
vi.mock("@/lib/api", () => ({ fetchFromAPI: vi.fn() }));

const { presentEvolutionSummary } = await import("./evolutionReadModel");
const { fetchPerformanceDataShared } = await import("./usePerformanceData");
const { fetchFromAPI } = await import("@/lib/api");

const source = {
  current_wealth: 100,
  reference_month: "2026-10",
  accumulated_return_pct: null,
  total_dividends: 0,
  total_invested: 80,
  yield_on_cost_pct: null,
  ibov_acumulado: 0,
  cdi_acumulado: null,
  alpha_vs_ibov: null,
  alpha_vs_cdi: null,
};

it("retains documented zero while missing returns and benchmarks stay unavailable", () => {
  const shown = presentEvolutionSummary(source);
  expect(shown.patrimonio_atual_value).toBe(100);
  expect(shown.ibov_acumulado_pct).toBe(0);
  expect(shown.cdi_acumulado_pct).toBeNull();
  expect(shown.rentabilidade_acumulada).toBeNull();
  expect(shown.alpha_vs_ibov).toBeNull();
  expect(shown.vendas_totais).toBeNull();
  expect(presentEvolutionSummary({ ...source, alpha_vs_ibov: 5 }).alpha_vs_ibov).toBeNull();
});

it("does not derive unrealized gain or certified performance from wealth minus purchases", async () => {
  vi.mocked(fetchFromAPI).mockResolvedValueOnce(source);
  const result = await fetchPerformanceDataShared();
  expect(result?.market_value).toBe(100);
  expect(result?.cost_basis).toBeNull();
  expect(result?.metrics.unrealized_gain).toBeNull();
  expect(result?.metrics.total_gain).toBeNull();
  expect(result?.metrics.total_return_pct).toBeNull();
});
