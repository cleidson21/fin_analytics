// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ForwardProjectionResponse, PortfolioSourcePreview } from "@/lib/planning";
import fixture from "./planningExplanationFixture.json";

const api = vi.hoisted(() => ({ preview: vi.fn(), project: vi.fn() }));
const auth = vi.hoisted(() => ({ user: { id: "owner" } as { id: string } | null, token: "session", isLoading: false }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("../../TransientAnalysisContext", () => ({ useTransientAnalysis: () => ({ proposeFire: vi.fn() }) }));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => auth }));
vi.mock("@/lib/planning", () => ({ getPortfolioSourcePreview: api.preview, projectPlanning: api.project }));
vi.mock("./PlanningCharts", () => ({ ProjectionChart: () => null }));
vi.mock("@/app/wealth-intelligence/components/ShowOnWealthHomeButton", () => ({ ShowOnWealthHomeButton: () => null }));
vi.mock("@/lib/api", () => ({
  APIRequestError: class APIRequestError extends Error {
    constructor(public status: number, public endpoint: string, public code?: string) { super("safe"); }
  },
}));

import { APIRequestError } from "@/lib/api";
import { ProjectionCapability } from "./ProjectionCapability";
import { portfolioPreviewChanged } from "./PortfolioSourcePreview";

const preview: PortfolioSourcePreview = {
  availability: "AVAILABLE", source: "INVESTMENT_PORTFOLIO_SNAPSHOT", scope: "INVESTMENT_PORTFOLIO",
  amount: "87654.32", currency: "BRL", as_of_date: "2026-11-12", reference_month: "2026-10",
  source_type: "MYPROFIT_EVOLUCAO", snapshot_version_updated_at: "2026-11-01T00:00:00",
};

function result(amount = preview.amount): ForwardProjectionResponse {
  const projection = structuredClone(fixture.projection) as ForwardProjectionResponse;
  delete projection.explanation_reference;
  projection.as_of_date = preview.as_of_date;
  projection.initial_wealth = amount;
  projection.initial_wealth_fact = { ...projection.initial_wealth_fact, source: preview.source, scope: preview.scope, amount,
    as_of: { reference_month: preview.reference_month, observed_at: null },
    provenance: { ...projection.initial_wealth_fact.provenance, source_type: preview.source_type,
      reference_month: preview.reference_month, updated_at: preview.snapshot_version_updated_at } };
  return projection;
}

function change(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

function selectPortfolio() {
  fireEvent.click(screen.getByRole("button", { name: /Opções avançadas/ }));
  change("Data-base personalizada", "12/11/2026");
  change("Origem do patrimônio inicial", preview.source);
}

beforeEach(() => {
  auth.user = { id: "owner" }; auth.token = "session";
  api.preview.mockReset().mockResolvedValue(preview);
  api.project.mockReset().mockResolvedValue(result());
});
afterEach(cleanup);

describe("MyProfit preview in Projection", () => {
  it("keeps manual source silent and shows loading, amount, provenance and reference on selection", async () => {
    let resolve!: (value: PortfolioSourcePreview) => void;
    api.preview.mockReturnValue(new Promise(done => { resolve = done; }));
    render(<ProjectionCapability goals={[]} />);
    expect(api.preview).not.toHaveBeenCalled();
    selectPortfolio();
    expect(screen.getByText("Consultando patrimônio MyProfit…")).toBeTruthy();
    expect(screen.queryByText(/87\.654,32/)).toBeNull();
    await act(async () => resolve(preview));
    expect(await screen.findByText(/87\.654,32/)).toBeTruthy();
    expect(screen.getByText(/Competência 10\/2026/)).toBeTruthy();
    expect(screen.getByText(/Data-base consultada 12\/11\/2026/)).toBeTruthy();
    expect(api.preview).toHaveBeenCalledWith("2026-11-12", expect.any(AbortSignal));
    expect(api.project).not.toHaveBeenCalled();
  });

  it("keeps genuine zero available", async () => {
    api.preview.mockResolvedValue({ ...preview, amount: "0.00" });
    render(<ProjectionCapability goals={[]} />); selectPortfolio();
    expect(await screen.findByText(/R\$\s0,00/)).toBeTruthy();
    expect(screen.getByText(/MyProfit · Disponível/)).toBeTruthy();
  });

  it("refuses unsupported display precision without rounding the received value", async () => {
    api.preview.mockResolvedValue({ ...preview, amount: "-0.0001" });
    render(<ProjectionCapability goals={[]} />); selectPortfolio();
    expect(await screen.findByText(/A precisão recebida não atende/)).toBeTruthy();
    expect(screen.queryByText(/R\$\s0,00/)).toBeNull();
    expect(api.project).not.toHaveBeenCalled();
  });

  it.each([
    [422, "PORTFOLIO_PREVIEW_NO_DATA", "Não há dados patrimoniais elegíveis"],
    [422, "PORTFOLIO_PREVIEW_NO_ELIGIBLE_AS_OF", "Não há patrimônio elegível para esta data-base"],
    [422, "PORTFOLIO_PREVIEW_UNAVAILABLE", "fonte patrimonial está indisponível"],
    [503, "PORTFOLIO_PREVIEW_READ_FAILED", "Não foi possível consultar"],
    [403, "PORTFOLIO_PREVIEW_FORBIDDEN", "não autorizado"],
  ])("represents safe failure %s %s without zero", async (status, code, message) => {
    api.preview.mockRejectedValue(new APIRequestError(status, "/preview", code));
    render(<ProjectionCapability goals={[]} />); selectPortfolio();
    expect(await screen.findByText(new RegExp(message))).toBeTruthy();
    expect(screen.queryByText(/R\$\s0,00/)).toBeNull();
    expect(api.project).not.toHaveBeenCalled();
  });

  it("discards obsolete replies and clears the old value across source/date changes", async () => {
    let resolve!: (value: PortfolioSourcePreview) => void;
    api.preview.mockReturnValueOnce(new Promise(done => { resolve = done; }));
    render(<ProjectionCapability goals={[]} />); selectPortfolio();
    const signal = api.preview.mock.calls[0][1] as AbortSignal;
    change("Origem do patrimônio inicial", "USER_PROVIDED_SCENARIO");
    expect(signal.aborted).toBe(true);
    await act(async () => resolve(preview));
    expect(screen.queryByRole("region", { name: "Prévia patrimonial MyProfit" })).toBeNull();
    change("Origem do patrimônio inicial", preview.source);
    await screen.findByText(/87\.654,32/);
    api.preview.mockReturnValue(new Promise(() => {}));
    change("Data-base personalizada", "13/11/2026");
    expect(screen.queryByText(/87\.654,32/)).toBeNull();
    expect(screen.getByText("Consultando patrimônio MyProfit…")).toBeTruthy();
    expect(api.project).not.toHaveBeenCalled();
  });

  it("clears financial data on identity/token changes and logout", async () => {
    const view = render(<ProjectionCapability goals={[]} />); selectPortfolio();
    await screen.findByText(/87\.654,32/);
    auth.user = { id: "another-owner" }; auth.token = "replacement";
    view.rerender(<ProjectionCapability goals={[]} />);
    expect(screen.queryByText(/87\.654,32/)).toBeNull();
    expect(screen.getByLabelText("Origem do patrimônio inicial")).toHaveProperty("value", "USER_PROVIDED_SCENARIO");
    auth.user = null;
    view.rerender(<ProjectionCapability goals={[]} />);
    expect(screen.queryByRole("region", { name: "Prévia patrimonial MyProfit" })).toBeNull();
  });

  it("refreshes only the preview and preserves financial inputs", async () => {
    render(<ProjectionCapability goals={[]} />);
    change("Patrimônio inicial", "15,25");
    change("Aporte mensal", "10,25");
    selectPortfolio(); await screen.findByText(/87\.654,32/);
    fireEvent.click(screen.getByRole("button", { name: "Atualizar prévia" }));
    await waitFor(() => expect(api.preview).toHaveBeenCalledTimes(2));
    expect(screen.getByLabelText("Aporte mensal")).toHaveProperty("value", "10,25");
    change("Origem do patrimônio inicial", "USER_PROVIDED_SCENARIO");
    expect(screen.getByLabelText("Patrimônio inicial", { exact: true })).toHaveProperty("value", "15,25");
    expect(api.project).not.toHaveBeenCalled();
  });

  it("calculates only on submit, sends a source-only selector and warns about changed origin", async () => {
    api.project.mockResolvedValue(result("98765.43"));
    render(<ProjectionCapability goals={[]} />); selectPortfolio();
    await screen.findByText(/87\.654,32/);
    change("Aporte mensal", "100"); change("Retorno esperado ao ano", "0"); change("Horizonte (meses)", "12");
    expect(api.project).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Executar projeção" }));
    await screen.findByText(/A origem patrimonial mudou desde a prévia/);
    expect(api.project).toHaveBeenCalledTimes(1);
    expect(api.project.mock.calls[0][0].initial_wealth).toEqual({ source: preview.source });
    expect(api.preview).toHaveBeenCalledTimes(1);
  });

  it("compares exact decimal values and version provenance without monetary arithmetic", () => {
    const fact = result().initial_wealth_fact;
    expect(portfolioPreviewChanged({ ...preview, amount: "087654.3200" }, fact, preview.as_of_date)).toBe(false);
    expect(portfolioPreviewChanged({ ...preview, amount: "87654.3201" }, fact, preview.as_of_date)).toBe(true);
    expect(portfolioPreviewChanged(preview, { ...fact, provenance: { ...fact.provenance, updated_at: "2026-11-02T00:00:00" } }, preview.as_of_date)).toBe(true);
  });

  it("invalidates the displayed origin if calculation cannot revalidate it, without another GET", async () => {
    api.project.mockRejectedValue(new Error("source unavailable"));
    render(<ProjectionCapability goals={[]} />); selectPortfolio();
    await screen.findByText(/87\.654,32/);
    change("Aporte mensal", "100"); change("Retorno esperado ao ano", "0"); change("Horizonte (meses)", "12");
    fireEvent.click(screen.getByRole("button", { name: "Executar projeção" }));
    await screen.findByText(/Consulte novamente a prévia após a falha/);
    expect(screen.queryByText(/87\.654,32/)).toBeNull();
    expect(api.preview).toHaveBeenCalledTimes(1);
    expect(api.project).toHaveBeenCalledTimes(1);
  });
});
