// @vitest-environment jsdom

import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ForwardProjectionResponse, PlanningExplanationResponse } from "@/lib/planning";
import fixture from "./planningExplanationFixture.json";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("../../TransientAnalysisContext", () => ({ useTransientAnalysis: () => ({ proposeFire: vi.fn() }) }));
const api = vi.hoisted(() => ({ project: vi.fn(), explain: vi.fn() }));
const auth = vi.hoisted(() => ({ user: { id: "owner" } as { id: string } | null, token: "session" as string | null, isLoading: false }));
const errors = vi.hoisted(() => {
  class AuthError extends Error {}
  class APIRequestError extends Error { constructor(public status: number, public endpoint: string, public code?: string) { super("safe error"); } }
  return { AuthError, APIRequestError };
});
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => auth }));
vi.mock("@/lib/planning", () => ({ projectPlanning: api.project, explainPlanningProjection: api.explain }));
vi.mock("@/lib/api", () => errors);
vi.mock("./PlanningCharts", () => ({ ProjectionChart: () => null, ScenarioComparisonChart: () => null }));
vi.mock("@/app/wealth-intelligence/components/ShowOnWealthHomeButton", () => ({ ShowOnWealthHomeButton: () => null }));

import { ProjectionCapability } from "./ProjectionCapability";
import { ProjectionExplanation } from "./ProjectionExplanation";

beforeEach(() => {
  auth.user = { id: "owner" }; auth.token = "session";
  const projection = structuredClone(fixture.projection);
  projection.explanation_reference.expires_at = new Date(Date.now() + 300000).toISOString();
  api.project.mockReset().mockResolvedValue(projection);
  api.explain.mockReset().mockResolvedValue(structuredClone(fixture.explanation));
});
afterEach(cleanup);

function change(label: string, value: string) { fireEvent.change(screen.getByLabelText(label), { target: { value } }); }
async function calculate() {
  change("Patrimônio inicial", "50.000,00");
  change("Aporte mensal", "1.000,00");
  change("Retorno esperado ao ano", "0");
  change("Horizonte (meses)", "12");
  fireEvent.click(screen.getByRole("button", { name: "Executar projeção" }));
  await waitFor(() => expect(api.project).toHaveBeenCalledOnce());
  await waitFor(() => expect(screen.queryByText("Calculando projeção")).toBeNull());
}
async function explain() {
  fireEvent.click(await screen.findByRole("button", { name: "Explicar este resultado" }));
  await screen.findByText("Explicação validada");
}

describe("Planning guarded fake explanation", () => {
  it("offers the action only after an eligible manual server result", async () => {
    render(<ProjectionCapability goals={[]} />);
    expect(screen.queryByText("Explicar este resultado")).toBeNull();
    await calculate();
    expect(await screen.findByRole("button", { name: "Explicar este resultado" })).toBeTruthy();
    expect(api.explain).not.toHaveBeenCalled();
  });

  it("requests only the reference and shows validated Portuguese facts, sources and limitations", async () => {
    render(<ProjectionCapability goals={[]} />); await calculate(); await explain();
    expect(api.explain).toHaveBeenCalledWith("x".repeat(43), expect.any(AbortSignal));
    expect(screen.getByRole("heading", { name: "Resultado principal" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Premissas e referência temporal" })).toBeTruthy();
    expect(screen.getByText(/12 meses completos/)).toBeTruthy();
    expect(screen.getByText(/Aporte mensal previsto de R\$\s1\.000,00/)).toBeTruthy();
    expect(screen.getByText(/Rentabilidade nominal considerada de 0%/)).toBeTruthy();
    expect(screen.getByText(/Data-base de 02\/11\/2026.*competência 11\/2027/)).toBeTruthy();
    expect(screen.getAllByText(/R\$\s62\.000,00/).length).toBeGreaterThan(0);
    expect(screen.getByText("planning.forward-projection")).toBeTruthy();
    expect(screen.getByText("Demonstração — explicação financeira com dados fictícios")).toBeTruthy();
    expect(screen.getByText("Provedor Fake · Apresentação do FinAnalytics")).toBeTruthy();
    expect(screen.getByText(/O resultado futuro pode ser diferente/)).toBeTruthy();
    expect(screen.queryByText(fixture.explanation.content.summary)).toBeNull();
  });

  it("shows loading and suppresses duplicate explanation clicks", async () => {
    let resolve!: (v: PlanningExplanationResponse) => void;
    api.explain.mockReturnValue(new Promise(r => { resolve = r; }));
    render(<ProjectionCapability goals={[]} />); await calculate();
    fireEvent.click(await screen.findByText("Explicar este resultado"));
    expect(screen.getByRole("button", { name: "Validando explicação…" }).hasAttribute("disabled")).toBe(true);
    expect(screen.getByText("Preparando e validando a explicação simulada…")).toBeTruthy();
    await act(async () => resolve(fixture.explanation as PlanningExplanationResponse));
    expect(api.explain).toHaveBeenCalledOnce();
  });

  it("invalidates the explanation on edit and does not resurrect it when values are reverted", async () => {
    render(<ProjectionCapability goals={[]} />); await calculate(); await explain();
    change("Horizonte (meses)", "24");
    expect(screen.queryByText("Explicação validada")).toBeNull();
    expect(screen.queryByText("Explicar este resultado")).toBeNull();
    expect(screen.getByText(/Resultado alterado/)).toBeTruthy();
    change("Horizonte (meses)", "12");
    expect(screen.queryByText("Explicação validada")).toBeNull();
  });

  it("ignores a late explanation after input changes", async () => {
    let resolve!: (v: PlanningExplanationResponse) => void;
    api.explain.mockReturnValue(new Promise(r => { resolve = r; }));
    render(<ProjectionCapability goals={[]} />); await calculate();
    fireEvent.click(await screen.findByText("Explicar este resultado"));
    const signal = api.explain.mock.calls[0][1] as AbortSignal;
    change("Aporte mensal", "2.000,00");
    expect(signal.aborted).toBe(true);
    await act(async () => resolve(fixture.explanation as PlanningExplanationResponse));
    expect(screen.queryByText("Explicação validada")).toBeNull();
  });

  it("clears result and aborts work when the authenticated identity changes", async () => {
    const view = render(<ProjectionCapability goals={[]} />); await calculate(); await explain();
    auth.user = { id: "other" }; auth.token = "replacement";
    view.rerender(<ProjectionCapability goals={[]} />);
    expect(screen.queryByText("Explicação validada")).toBeNull();
    expect(screen.queryByText("Explicar este resultado")).toBeNull();
  });

  it("shows disabled availability without a reference", async () => {
    const projection = structuredClone(fixture.projection) as ForwardProjectionResponse;
    delete projection.explanation_reference;
    api.project.mockResolvedValue(projection);
    render(<ProjectionCapability goals={[]} />); await calculate();
    expect(await screen.findByText(/explicação demonstrativa está desabilitada/)).toBeTruthy();
    expect(screen.queryByText("Explicar este resultado")).toBeNull();
  });

  it("does not expose the action for a non-manual source even if a reference is present", async () => {
    const projection = structuredClone(fixture.projection) as ForwardProjectionResponse;
    projection.initial_wealth_fact.source = "GOAL_CURRENT_AMOUNT";
    api.project.mockResolvedValue(projection);
    render(<ProjectionCapability goals={[]} />); await calculate();
    expect(screen.queryByText("Explicar este resultado")).toBeNull();
  });

  it.each([
    [410, undefined, "A referência expirou"],
    [403, "REFERENCE_OWNER_MISMATCH", "pertence a outro usuário"],
    [403, "AUTHORIZATION_DENIED", "Autorização negada"],
    [503, "AUDIT_UNAVAILABLE", "auditoria está indisponível"],
    [422, "EXPLANATION_REJECTED", "rejeitada pela validação"],
    [503, "DEMO_DISABLED", "serviço demonstrativo está desabilitado"],
    [404, "REFERENCE_NOT_FOUND", "referência não está disponível"],
    [500, undefined, "Não foi possível obter"],
  ])("handles safe HTTP %s / %s without publishing rejected text", async (status, code, message) => {
    api.explain.mockRejectedValue(new errors.APIRequestError(status as number, "/planning/projection/explanation", code));
    render(<ProjectionCapability goals={[]} />); await calculate();
    fireEvent.click(await screen.findByText("Explicar este resultado"));
    expect((await screen.findByRole("alert")).textContent).toContain(message);
    expect(screen.queryByText("Explicação validada")).toBeNull();
  });

  it("rejects an unapproved response and never shows its text", async () => {
    api.explain.mockResolvedValue({ ...fixture.explanation, status: "REJECTED", content: { summary: "INCORRECT PRIVATE TEXT" } });
    render(<ProjectionCapability goals={[]} />); await calculate();
    fireEvent.click(await screen.findByText("Explicar este resultado"));
    await screen.findByRole("alert");
    expect(screen.queryByText("INCORRECT PRIVATE TEXT")).toBeNull();
  });

  it("handles a reference already expired without dispatching", async () => {
    const projection = structuredClone(fixture.projection);
    projection.explanation_reference.expires_at = "2000-01-01T00:00:00Z";
    api.project.mockResolvedValue(projection);
    render(<ProjectionCapability goals={[]} />); await calculate();
    fireEvent.click(await screen.findByText("Explicar este resultado"));
    expect((await screen.findByRole("alert")).textContent).toContain("referência expirou");
    expect(api.explain).not.toHaveBeenCalled();
  });

  it("keeps an absent presentation unavailable without falling back to content", async () => {
    api.explain.mockResolvedValue({ ...fixture.explanation, presentation: null });
    render(<ProjectionCapability goals={[]} />); await calculate();
    fireEvent.click(await screen.findByText("Explicar este resultado"));
    expect((await screen.findByRole("alert")).textContent).toContain("Não há apresentação certificada");
    expect(screen.queryByText(fixture.explanation.content.summary)).toBeNull();
    expect(screen.queryByText("Explicação validada")).toBeNull();
  });

  it.each(["provider", "factual", "status"])("withholds presentation with incompatible %s", async field => {
    const result = structuredClone(fixture.explanation);
    if (field === "provider") result.provider_id = "gemini";
    if (field === "factual") result.validation.factual = "NOT_PERFORMED";
    if (field === "status") result.status = "REJECTED";
    api.explain.mockResolvedValue(result);
    render(<ProjectionCapability goals={[]} />); await calculate();
    fireEvent.click(await screen.findByText("Explicar este resultado"));
    expect((await screen.findByRole("alert")).textContent).toContain("rejeitada pela validação");
    expect(screen.queryByText(fixture.explanation.presentation.summary)).toBeNull();
  });

  it("cancels an obsolete reference even when the caller reuses the component", async () => {
    let finish!: (value: PlanningExplanationResponse) => void;
    api.explain.mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
    const reference = { ...fixture.projection.explanation_reference, expires_at: new Date(Date.now() + 300000).toISOString() };
    const view = render(<ProjectionExplanation reference={reference} />);
    fireEvent.click(screen.getByText("Explicar este resultado"));
    const signal = api.explain.mock.calls[0][1] as AbortSignal;
    view.rerender(<ProjectionExplanation reference={{ ...reference, reference: "y".repeat(43) }} />);
    expect(signal.aborted).toBe(true);
    await act(async () => finish(fixture.explanation as PlanningExplanationResponse));
    expect(screen.queryByText("Explicação validada")).toBeNull();
    fireEvent.click(screen.getByText("Explicar este resultado"));
    await screen.findByText("Explicação validada");
    expect(api.explain).toHaveBeenLastCalledWith("y".repeat(43), expect.any(AbortSignal));
  });
});
