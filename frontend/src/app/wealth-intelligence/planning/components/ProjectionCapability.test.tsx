// @vitest-environment jsdom

import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ForwardProjectionResponse, PlanningExplanationResponse, PlanningIpcaReference, PlanningSelicReference } from "@/lib/planning";
import { formatBRDate, formatLocalISODate } from "@/lib/planningLocale";
import fixture from "./planningExplanationFixture.json";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("../../TransientAnalysisContext", () => ({ useTransientAnalysis: () => ({ proposeFire: vi.fn() }) }));
const api = vi.hoisted(() => ({ project: vi.fn(), explain: vi.fn(), selic: vi.fn(), ipca: vi.fn() }));
const saved = vi.hoisted(() => ({ list: vi.fn(), create: vi.fn(), detail: vi.fn(), put: vi.fn(), remove: vi.fn() }));
const auth = vi.hoisted(() => ({ user: { id: "owner" } as { id: string } | null, token: "session" as string | null, isLoading: false }));
const errors = vi.hoisted(() => {
  class AuthError extends Error {}
  class APIRequestError extends Error { constructor(public status: number, public endpoint: string, public code?: string) { super("safe error"); } }
  return { AuthError, APIRequestError };
});
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => auth }));
vi.mock("@/lib/planning", () => ({
  projectPlanning: api.project, explainPlanningProjection: api.explain, getPlanningSelicReference: api.selic,
  getPlanningIpcaReference: api.ipca,
}));
vi.mock("@/lib/api", () => errors);
vi.mock("@/lib/savedPlanningScenarios", () => ({
  listSavedScenarios: saved.list, createSavedScenario: saved.create, getSavedScenario: saved.detail,
  updateSavedScenario: saved.put, deleteSavedScenario: saved.remove,
}));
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
  api.selic.mockReset().mockResolvedValue(selicReference());
  api.ipca.mockReset().mockResolvedValue(ipcaReference());
  saved.list.mockReset().mockResolvedValue([]);
  saved.create.mockReset();
  saved.detail.mockReset();
  saved.put.mockReset();
  saved.remove.mockReset();
});
afterEach(cleanup);

function change(label: string | RegExp, value: string) { fireEvent.change(screen.getByLabelText(label), { target: { value } }); }

function savedItem() {
  return { id: "synthetic", revision: 1, name: "Cenário sintético", contract_version: 1,
    created_at: "2026-11-21T10:00:00Z", updated_at: "2026-11-21T10:00:00Z" };
}

async function openSaved() {
  fireEvent.click(screen.getByRole("button", { name: "Meus cenários" }));
  await waitFor(() => expect(screen.queryByText("Carregando cenários…")).toBeNull());
}

it("validates the name and retries the same creation with its original key and temporal payload", async () => {
  render(<ProjectionCapability goals={[]} />);
  await openSaved();
  expect(screen.getByText("Nenhum cenário salvo.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Salvar cenário" }));
  expect(await screen.findByText("Informe um nome de 1 a 120 caracteres.")).toBeTruthy();
  change("Nome do cenário", "Cenário sintético");
  change("Patrimônio inicial", "150,25");
  change("Aporte mensal", "5");
  change("Retorno esperado ao ano", "6");
  change("Horizonte (meses)", "12");
  saved.create.mockRejectedValueOnce(new Error("offline")).mockResolvedValueOnce(savedItem());
  fireEvent.click(screen.getByRole("button", { name: "Salvar cenário" }));
  await screen.findByText(/Confira a conexão/);
  fireEvent.click(screen.getByRole("button", { name: "Salvar cenário" }));
  await screen.findByText("Cenário salvo.");
  expect(saved.create.mock.calls[0].slice(0, 2)).toEqual(saved.create.mock.calls[1].slice(0, 2));
  expect(api.project).not.toHaveBeenCalled();
});

it("resumes fixed premises, reports a stale revision and requires confirmation for deletion", async () => {
  const item = savedItem();
  saved.list.mockResolvedValue([item]);
  saved.detail.mockResolvedValue({ ...item, provenance: "ASSUMPTION", projection: {
    initial_wealth: { source: "USER_PROVIDED_SCENARIO", amount: "10.50", observed_at: "2026-11-20T08:30:00-03:00" },
    assumptions: { as_of_date: "2026-11-20", scenario_monthly_contribution: "42", expected_return_rate: "0.0600",
      return_type: "NOMINAL", output_mode: "NOMINAL", inflation_rate: null, horizon_months: 12, target_date: null,
      rate_basis: "EFFECTIVE_ANNUAL", contribution_timing: "END_OF_MONTH" },
  } });
  saved.detail.mockRejectedValueOnce(new errors.APIRequestError(404, "synthetic"));
  render(<ProjectionCapability goals={[]} />);
  await openSaved();
  fireEvent.click(screen.getByRole("button", { name: "Retomar" }));
  await screen.findByText("Cenário indisponível. Atualize a lista.");
  fireEvent.click(screen.getByRole("button", { name: "Retomar" }));
  await screen.findByText(/Cenário retomado/);
  expect((screen.getByLabelText("Aporte mensal") as HTMLInputElement).value).toBe("R$ 42,00");
  expect(api.project).not.toHaveBeenCalled();
  change("Nome do cenário", "Edição local");
  saved.put.mockRejectedValueOnce(new errors.APIRequestError(409, "synthetic"));
  fireEvent.click(screen.getByRole("button", { name: "Atualizar cenário" }));
  await screen.findByText(/O cenário mudou/);
  expect((screen.getByLabelText("Nome do cenário") as HTMLInputElement).value).toBe("Edição local");
  fireEvent.click(screen.getByRole("button", { name: "Executar projeção" }));
  await waitFor(() => expect(api.project).toHaveBeenCalledTimes(1));
  expect(api.project.mock.calls[0][0].assumptions.as_of_date).toBe("2026-11-20");
  await screen.findByText(/Patrimônio projetado em/);
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
  fireEvent.click(screen.getByRole("button", { name: "Retomar" }));
  await screen.findByText(/Cenário retomado/);
  confirm.mockRestore();
  expect(screen.queryByText(/Patrimônio projetado em/)).toBeNull();
  expect(api.project).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: /^Excluir$/ }));
  expect(saved.remove).not.toHaveBeenCalled();
  saved.remove.mockResolvedValue(undefined);
  saved.list.mockResolvedValue([]);
  fireEvent.click(screen.getByRole("button", { name: "Confirmar exclusão" }));
  await screen.findByText("Cenário excluído.");
  expect(saved.remove).toHaveBeenCalledWith(item.id, 1, expect.any(AbortSignal));
});

function selicReference(value = "12.35"): PlanningSelicReference {
  const today = formatLocalISODate(new Date());
  return {
    status: "AVAILABLE", as_of_date: today, freshness: "CURRENT", consulted_at: new Date().toISOString(),
    observation: {
      provider: "BCB_SGS", series_id: "432", unit: "PERCENT_PER_YEAR", value,
      observation_date: today, known_from: new Date(Date.now() - 60_000).toISOString(),
      source_url: "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados", license_id: "test-fixture",
    },
  };
}

describe("Optional Planning Selic assumption", () => {
  it("adopts an exact percentage only by click and keeps edits after refreshing", async () => {
    api.selic.mockResolvedValueOnce(selicReference()).mockResolvedValueOnce(selicReference("13.25"));
    render(<ProjectionCapability goals={[]} />);
    const field = screen.getByLabelText<HTMLInputElement>("Retorno esperado ao ano");
    expect(api.selic).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Consultar referência" }));
    expect(await screen.findByText("Frescor confirmado na consulta.")).toBeTruthy();
    expect(screen.getByText("12,35% a.a.")).toBeTruthy();
    expect(screen.getByText(new RegExp(formatBRDate(formatLocalISODate(new Date())) + " · Banco Central do Brasil"))).toBeTruthy();
    expect(field.value).toBe("");
    fireEvent.click(screen.getByRole("button", { name: "Usar como hipótese" }));
    expect(field.value).toBe("12,35");
    expect(screen.getByText(/Hipótese copiada da meta Selic/)).toBeTruthy();
    change("Retorno esperado ao ano", "10,25");
    expect(screen.getByText(/Retorno editado/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Consultar novamente" }));
    await screen.findByText("13,25% a.a.");
    expect(field.value).toBe("10,25");
    expect(api.project).not.toHaveBeenCalled();

    change("Patrimônio inicial", "50.000,00");
    change("Aporte mensal", "1.000,00");
    change("Horizonte (meses)", "12");
    fireEvent.click(screen.getByRole("button", { name: "Executar projeção" }));
    await waitFor(() => expect(api.project).toHaveBeenCalledOnce());
    expect(api.project.mock.calls[0][0].assumptions.expected_return_rate).toBe("0.1025");
  });

  it.each([
    ["without freshness", { ...selicReference(), status: "UNCONFIRMED_FRESHNESS", freshness: "UNKNOWN" }, /Frescor não confirmado/],
    ["absent", { ...selicReference(), status: "NO_OBSERVATION", freshness: null, observation: null }, /Não há observação elegível/],
    ["wrong series", { ...selicReference(), observation: { ...selicReference().observation, series_id: "11" } }, /Não foi possível ler/],
    ["temporally invalid", { ...selicReference(), status: "TEMPORALLY_INCOMPATIBLE", freshness: null, observation: null }, /não é compatível com a data-base/],
  ])("keeps manual entry when the reference is %s", async (_name, response, message) => {
    api.selic.mockResolvedValueOnce(response);
    render(<ProjectionCapability goals={[]} />);
    change("Retorno esperado ao ano", "9,00");
    fireEvent.click(screen.getByRole("button", { name: "Consultar referência" }));
    expect(await screen.findByText(message)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Usar como hipótese" })).toBeNull();
    expect(screen.getByLabelText<HTMLInputElement>("Retorno esperado ao ano").value).toBe("9,00");
  });

  it("discards an in-flight reference on date change and keeps the scenario input", async () => {
    let resolve!: (value: PlanningSelicReference) => void;
    api.selic.mockImplementationOnce(() => new Promise(value => { resolve = value; }));
    render(<ProjectionCapability goals={[]} />);
    change("Retorno esperado ao ano", "7,5");
    fireEvent.click(screen.getByRole("button", { name: "Consultar referência" }));
    expect(screen.getByText("Consultando referência…")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Opções avançadas/ }));
    change(/Data-base personalizada/, "18/11/2025");
    expect(screen.getByText(/apenas para a data-base de hoje/)).toBeTruthy();
    expect(api.selic.mock.calls[0][1].aborted).toBe(true);
    await act(async () => resolve(selicReference()));
    expect(screen.queryByText("12,35% a.a.")).toBeNull();
    expect(screen.getByLabelText<HTMLInputElement>("Retorno esperado ao ano").value).toBe("7,5");
  });

  it("clears adopted data on session change and exposes safe read failures", async () => {
    const view = render(<ProjectionCapability goals={[]} />);
    fireEvent.click(screen.getByRole("button", { name: "Consultar referência" }));
    fireEvent.click(await screen.findByRole("button", { name: "Usar como hipótese" }));
    auth.token = "other-session";
    view.rerender(<ProjectionCapability goals={[]} />);
    expect(screen.queryByText(/Hipótese copiada/)).toBeNull();
    expect(screen.getByLabelText<HTMLInputElement>("Retorno esperado ao ano").value).toBe("");
    api.selic.mockRejectedValueOnce(new Error("private detail"));
    fireEvent.click(screen.getByRole("button", { name: "Consultar referência" }));
    expect(await screen.findByText("Não foi possível ler a referência governada.")).toBeTruthy();
    expect(screen.queryByText("private detail")).toBeNull();
  });

  it("keeps the premise and clears its Selic metadata when the projection source changes", async () => {
    render(<ProjectionCapability goals={[]} />);
    fireEvent.click(screen.getByRole("button", { name: "Consultar referência" }));
    fireEvent.click(await screen.findByRole("button", { name: "Usar como hipótese" }));
    change("Origem do patrimônio inicial", "GOAL_CURRENT_AMOUNT");
    expect(screen.queryByText(/Hipótese copiada/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Usar como hipótese" })).toBeNull();
    expect(screen.getByLabelText<HTMLInputElement>("Retorno esperado ao ano").value).toBe("12,35");
  });
});

function ipcaReference(value = "0.35"): PlanningIpcaReference {
  return {
    status: "AVAILABLE", as_of_date: formatLocalISODate(new Date()), freshness: "CURRENT",
    consulted_at: new Date().toISOString(),
    observation: {
      provider: "BCB_SGS", series_id: "433", unit: "PERCENT_MONTHLY_CHANGE", source_name: "IBGE", value,
      reference_period_end: "2026-10-31", known_from: "2026-11-10T12:00:00Z",
      source_url: "https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados", license_id: "ODbL",
    },
  };
}

function openInflationField() {
  fireEvent.click(screen.getByRole("button", { name: /Opções avançadas/ }));
  change("Base de saída", "REAL");
  return screen.getByRole<HTMLInputElement>("textbox", { name: "Inflação esperada" });
}

function consultIpca() {
  fireEvent.click(screen.getByRole("button", { name: "Consultar IPCA mensal" }));
}

describe("Informational monthly IPCA", () => {
  it("fetches by action, refreshes only the displayed observation and submits the manual annual rate", async () => {
    api.ipca.mockResolvedValueOnce(ipcaReference()).mockResolvedValueOnce(ipcaReference("-0.05"));
    render(<ProjectionCapability goals={[]} />);
    expect(screen.queryByRole("button", { name: "Consultar IPCA mensal" })).toBeNull();
    const field = openInflationField();
    change(/Inflação esperada/, "4,50");
    expect(api.ipca).not.toHaveBeenCalled();
    consultIpca();
    await screen.findByText("0,35% no mês");
    expect(screen.getByText(/Competência 10\/2026 · IBGE \/ BCB\/SGS 433/)).toBeTruthy();
    expect(screen.getByText("Frescor confirmado na consulta.")).toBeTruthy();
    expect(field.value).toBe("4,50");
    expect(screen.queryByRole("button", { name: /Usar como hipótese|Aplicar IPCA/ })).toBeNull();
    change(/Inflação esperada/, "5,00");
    consultIpca();
    await screen.findByText("-0,05% no mês");
    expect(field.value).toBe("5,00");
    expect(api.project).not.toHaveBeenCalled();
    await calculate();
    const request = api.project.mock.calls[0][0];
    expect(request.assumptions.inflation_rate).toBe("0.05");
    expect(JSON.stringify(request)).not.toMatch(/IPCA|433|-0\.05/);
  });

  it.each([
    ["unknown", { ...ipcaReference(), status: "UNCONFIRMED_FRESHNESS", freshness: "UNKNOWN" }, /Frescor não confirmado/, true],
    ["stale", { ...ipcaReference(), status: "UNCONFIRMED_FRESHNESS", freshness: "STALE" }, /Observação desatualizada/, true],
    ["absent", { ...ipcaReference(), status: "NO_OBSERVATION", freshness: null, observation: null }, /Não há observação elegível/, false],
    ["incompatible", { ...ipcaReference(), observation: { ...ipcaReference().observation, series_id: "432" } }, /Não foi possível consultar/, false],
    ["read error", null, /Não foi possível consultar/, false],
  ])("preserves manual entry when IPCA is %s", async (_name, response, message, visible) => {
    if (response) api.ipca.mockResolvedValueOnce(response);
    else api.ipca.mockRejectedValueOnce(new Error("private storage detail"));
    render(<ProjectionCapability goals={[]} />);
    const field = openInflationField();
    change(/Inflação esperada/, "4,50");
    consultIpca();
    await screen.findByText(message);
    expect(Boolean(screen.queryByText("0,35% no mês"))).toBe(visible);
    expect(screen.queryByText("private storage detail")).toBeNull();
    expect(field.value).toBe("4,50");
    expect(api.project).not.toHaveBeenCalled();
  });

  it.each(["date", "source", "session"])("aborts a pending consultation when the %s changes", async (context) => {
    let resolve!: (value: PlanningIpcaReference) => void;
    api.ipca.mockImplementationOnce(() => new Promise(value => { resolve = value; }));
    const view = render(<ProjectionCapability goals={[]} />);
    const field = openInflationField();
    change(/Inflação esperada/, "4,50");
    consultIpca();
    expect(screen.getByRole("status").textContent).toContain("Consultando IPCA mensal");
    if (context === "date") {
      change(/Data-base personalizada/, "18/11/2025");
      expect(screen.getByText(/apenas para a data-base de hoje/)).toBeTruthy();
      expect(screen.queryByRole("button", { name: "Consultar IPCA mensal" })).toBeNull();
    } else if (context === "source") {
      change("Origem do patrimônio inicial", "GOAL_CURRENT_AMOUNT");
    } else {
      auth.token = "new-session";
      view.rerender(<ProjectionCapability goals={[]} />);
    }
    expect(api.ipca.mock.calls[0][1].aborted).toBe(true);
    await act(async () => resolve(ipcaReference()));
    expect(screen.queryByText("0,35% no mês")).toBeNull();
    if (context !== "session") expect(field.value).toBe("4,50");
    expect(api.project).not.toHaveBeenCalled();
  });
});

async function calculate() {
  change("Patrimônio inicial", "50.000,00");
  change("Aporte mensal", "1.000,00");
  change("Retorno esperado ao ano", "0");
  change("Horizonte (meses)", "12");
  fireEvent.click(screen.getByRole("button", { name: "Executar projeção" }));
  await waitFor(() => expect(api.project).toHaveBeenCalledOnce());
  await waitFor(() => expect(screen.queryByText("Calculando projeção")).toBeNull());
}

describe("Projection to comparison action", () => {
  const compareLabel = "Comparar a partir desta projeção";

  it("offers an explicit transfer from the accepted request and rejects subsequent edits", async () => {
    const onCompare = vi.fn();
    render(<ProjectionCapability goals={[]} onCompare={onCompare} />);
    expect(screen.queryByRole("button", { name: compareLabel })).toBeNull();
    await calculate();
    expect(onCompare).not.toHaveBeenCalled();
    change("Aporte mensal", "1000");
    fireEvent.click(await screen.findByRole("button", { name: compareLabel }));
    expect(onCompare).toHaveBeenCalledTimes(1);
    expect(onCompare.mock.calls[0][0].input.monthlyContribution).toBe("R$ 1.000,00");
    change("Aporte mensal", "1500");
    expect(screen.queryByRole("button", { name: compareLabel })).toBeNull();
    expect(screen.getByText(/premissas atuais antes de transferi-las/)).toBeTruthy();
  });

  it("does not offer a failed projection or keep an earlier session eligible", async () => {
    const onCompare = vi.fn();
    api.project.mockRejectedValueOnce(new Error("unavailable"));
    const view = render(<ProjectionCapability goals={[]} onCompare={onCompare} />);
    await calculate();
    expect(screen.queryByRole("button", { name: compareLabel })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Executar projeção" }));
    await screen.findByRole("button", { name: compareLabel });
    auth.token = "replacement-session";
    view.rerender(<ProjectionCapability goals={[]} onCompare={onCompare} />);
    expect(screen.queryByRole("button", { name: compareLabel })).toBeNull();
    expect(onCompare).not.toHaveBeenCalled();
  });
});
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
