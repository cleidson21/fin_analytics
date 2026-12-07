// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

const request = vi.fn(async (path: string, options?: RequestInit) => {
  if (options?.method === "POST") return { status: "SUCCESS" };
  if (path === "/watchlist") return [{ market: "B3", symbol: "ABCD3" }];
  if (path === "/market/radar/B3/ABCD3") return {
    identity: { market: "B3", symbol: "ABCD3" }, state: "SOURCE_NOT_ADMITTED",
    reason: "R3_G_SOURCE_RIGHTS_AND_FIELD_CONTRACT_PENDING", last_observed: null,
    history: [], price_change: null, technical: { indicators: [] } };
  if (path === "/market/news/cvm") return { state: "AVAILABLE", eligible_count: 1, returned_count: 1,
    coverage: "SYNTHETIC", acquired_at: "2026-12-04T00:00:00Z", events: [{ id: "synthetic-1",
      version: "1", category: "Fato Relevante", title: "Documento sintético",
      reference_date: "2026-12-01", delivery_date: "2026-12-02", publication_date: null,
      url: "https://www.rad.cvm.gov.br/synthetic", source: "CVM_IPE" }] };
  if (path === "/market/announced-distributions/cvm") return { state: "EVIDENCE_REQUIRED",
    reason: "DOCUMENT_TERMS_NOT_ADMITTED", announced_events: [], review_documents: [{
      issuer_cnpj: "synthetic", document_id: "DOC1", version: "1", title: "Aviso sintético",
      document_url: "https://www.rad.cvm.gov.br/synthetic", delivery_date: "2026-12-02",
      publication_date: null, terms_state: "NOT_EXTRACTED", payment_state: "NOT_OBSERVED" }] };
  if (path === "/market/indicators") return [{ key: "BCB_SGS_SELIC_TARGET", concept: "Selic target",
    frequency: "DAILY", unit: "PERCENT_PER_YEAR", source: "BCB" }];
  return { key: "BCB_SGS_SELIC_TARGET", concept: "Selic target", frequency: "DAILY", unit: "PERCENT_PER_YEAR",
    series_id: "432", source: "BCB", source_url: "https://api.bcb.gov.br/", license_id: "ODbL",
    period_days: 90, last_known: { observation_date: "2026-12-02", value: "15.00", unit: "PERCENT_PER_YEAR",
      published_at: null, retrieved_at: "2026-12-02T10:00:00Z", revision_count: 0 },
    history: [], value_status: "LAST_KNOWN", freshness: "UNKNOWN", availability: "PARTIAL",
    coverage_start: null, coverage_end: null, sync_state: "SUCCESS", last_success_at: null,
    reason: "PARTIAL_COVERAGE", mode: "RECOMPUTED_R3_BITEMPORAL_HEADS", as_of: "2026-12-02T10:00:00Z" };
});
vi.mock("@/lib/api", () => ({ requestFromAPI: request }));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => ({ user: { id: "synthetic" }, token: "synthetic", isLoading: false }) }));
vi.mock("@/components/layout/PageLayout", () => ({ PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));
vi.mock("@/components/charts/MeasuredChart", () => ({ MeasuredChart: ({ children }: { children: React.ReactNode }) => <div>{children}</div> }));
vi.mock("recharts", () => ({ Line: () => null, LineChart: () => null, Tooltip: () => null,
  XAxis: () => null, YAxis: () => null }));

const { default: MarketPage } = await import("./page");
afterEach(() => { cleanup(); request.mockClear(); });

it("shows last-known source data and refreshes only after an explicit click", async () => {
  render(<MarketPage />);
  await waitFor(() => expect(screen.getByText("15.00 PERCENT_PER_YEAR")).toBeTruthy());
  expect(screen.getByText(/Não representa cotação atual/)).toBeTruthy();
  expect(request.mock.calls.some(([, options]) => options?.method === "POST")).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Atualizar pelo BCB" }));
  await waitFor(() => expect(request.mock.calls.some(([, options]) => options?.method === "POST")).toBe(true));
});

it("selects a Watchlist asset without claiming an unadmitted price", async () => {
  render(<MarketPage />);
  await waitFor(() => expect(screen.getByRole("option", { name: "B3 · ABCD3" })).toBeTruthy());
  fireEvent.change(screen.getByLabelText("Ativo"), { target: { value: "B3:ABCD3" } });
  await waitFor(() => expect(screen.getByText(/R3_G_SOURCE_RIGHTS_AND_FIELD_CONTRACT_PENDING/)).toBeTruthy());
  expect(request.mock.calls.some(([path]) => path === "/market/radar/B3/ABCD3")).toBe(true);
  expect(screen.queryByText(/Último preço observado:/)).toBeNull();
});

it("loads official document metadata only after an explicit click", async () => {
  render(<MarketPage />);
  expect(request.mock.calls.some(([path]) => path === "/market/news/cvm")).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Consultar índice CVM" }));
  await waitFor(() => expect(screen.getByText("Documento sintético")).toBeTruthy());
  expect(request.mock.calls.some(([path]) => path === "/market/news/cvm")).toBe(true);
});

it("keeps announcement review separate from realized Income", async () => {
  render(<MarketPage />);
  expect(request.mock.calls.some(([path]) => path === "/market/announced-distributions/cvm")).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Consultar avisos oficiais" }));
  await waitFor(() => expect(screen.getByText("Aviso sintético")).toBeTruthy());
  expect(screen.getByText(/Eventos anunciados elegíveis: 0/)).toBeTruthy();
  expect(screen.getByText(/Nenhum deles é tratado como pagamento/)).toBeTruthy();
});
