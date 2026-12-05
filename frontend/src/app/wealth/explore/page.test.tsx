// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import ExplorePage from "./page";

const mock = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => ({ user: { id: "synthetic" }, token: "synthetic" }) }));
vi.mock("@/lib/api", () => ({ requestFromAPI: mock.request }));
vi.mock("@/components/layout/PageLayout", () => ({ PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));
vi.mock("@/components/charts/MeasuredChart", () => ({ MeasuredChart: ({ children }: { children: React.ReactNode }) => <div>{children}</div> }));

afterEach(() => { cleanup(); mock.request.mockReset(); });

it("requires two selected assets and presents a common base without declaring total return", async () => {
  mock.request.mockImplementation(async (path: string) => path === "/market/catalog" ? [
    { market: "B3", symbol: "PETR4", source: "BRAPI_DEMO" },
    { market: "B3", symbol: "VALE3", source: "BRAPI_DEMO" },
  ] : { state: "PARTIAL_COVERAGE", reason: "TRADING_CALENDAR_NOT_CERTIFIED", period: "3mo",
    base_date: "2026-12-01", effective_end: "2026-12-03", common_observations: 3,
    currency_note: "Base 100 em moeda nativa", assets: [] });
  render(<ExplorePage />);
  const compare = screen.getByRole("button", { name: "Comparar ativos" });
  expect((compare as HTMLButtonElement).disabled).toBe(true);
  await waitFor(() => expect(screen.getByRole("button", { name: /B3:PETR4/ })).toBeTruthy());
  fireEvent.click(screen.getByRole("button", { name: /B3:PETR4/ }));
  fireEvent.click(screen.getByRole("button", { name: /B3:VALE3/ }));
  expect((compare as HTMLButtonElement).disabled).toBe(false);
  fireEvent.click(compare);
  await waitFor(() => expect(mock.request).toHaveBeenCalledWith("/market/explore/compare", expect.objectContaining({
    method: "POST", body: JSON.stringify({ assets: [
      { market: "B3", symbol: "PETR4" }, { market: "B3", symbol: "VALE3" }], period: "3mo" }),
  })));
  await waitFor(() => expect(screen.getByRole("status").textContent).toContain("TRADING_CALENDAR_NOT_CERTIFIED"));
});

it("shows FCA instrument evidence only at its document reference date", async () => {
  mock.request.mockImplementation(async (path: string) => path === "/market/catalog" ? [] : {
    state: "AVAILABLE", source_url: "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FCA/DADOS/fca_cia_aberta_2026.zip",
    license: "ODbL", archive_sha256: "synthetic", acquired_at: "2026-12-04T12:00:00Z",
    coverage: "FCA_REFERENCE_DATE_ONLY; CURRENT_AND_PRIOR_HISTORY_UNVERIFIED",
    links: [{ market: "B3", symbol: "PETR4", state: "CONFIRMED", as_of: "2026-01-01",
      issuer_cnpj: "33.000.167/0001-01", document_ids: ["156276"], versions: ["1"] }],
  });
  render(<ExplorePage />);
  fireEvent.click(screen.getByRole("button", { name: "Vínculos documentais FCA" }));
  await waitFor(() => expect(mock.request).toHaveBeenCalledWith("/market/instruments/cvm-fca?year=2026"));
  expect(screen.getByText(/B3:PETR4 · CONFIRMED em 2026-01-01/)).toBeTruthy();
  expect(screen.getByText(/Validade atual e histórico anterior não certificados/)).toBeTruthy();
  fireEvent.change(screen.getByRole("combobox", { name: "FCA referência" }), { target: { value: "2024" } });
  expect(screen.queryByText(/B3:PETR4 · CONFIRMED em 2026-01-01/)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Vínculos documentais FCA" }));
  await waitFor(() => expect(mock.request).toHaveBeenCalledWith("/market/instruments/cvm-fca?year=2024"));
});
