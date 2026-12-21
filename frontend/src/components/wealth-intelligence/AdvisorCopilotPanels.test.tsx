// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const requestFromAPIMock = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000/api/v1");
  return vi.fn();
});

import { APIRequestError } from "@/lib/api";
import { GuidedCopilotPanel, StructuredAdvisorPanel } from "./AdvisorCopilotPanels";
import { ProjectionExplainerCard } from "./ProjectionExplainerCard";

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    requestFromAPI: (...args: unknown[]) => requestFromAPIMock(...args),
  };
});

describe("StructuredAdvisorPanel, GuidedCopilotPanel, and ProjectionExplainerCard", () => {
  beforeEach(() => {
    requestFromAPIMock.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it("renders StructuredAdvisorPanel diagnosis and handles 403 WEALTH_SCOPE_UNAVAILABLE", async () => {
    requestFromAPIMock
      .mockResolvedValueOnce({
        contract: "STRUCTURED_ADVISOR.v1",
        month: "2026-11",
        as_of_date: "2026-12-14",
        generated_at: "2026-12-14T21:00:00Z",
        state: "AVAILABLE",
        authorized_domains: ["BANKING", "WEALTH"],
        summary: "Foram identificados 1 fato(s) elegível(is) e 1 ponto(s) de atenção.",
        available_facts: [
          {
            code: "BUDGET_PLANNED",
            label: "Orçamento planejado",
            value: "R$ 4.000,00",
            source: "MONTHLY_BUDGET",
            reference: "2026-11",
            coverage: "COMPLETE",
            href: "/budget",
          },
        ],
        attention_points: [
          {
            id: "att-1",
            code: "BUDGET_OVER",
            severity: "ATTENTION",
            title: "Categoria acima do teto",
            detail: "Moradia ultrapassou o limite definido.",
            source: "MONTHLY_BUDGET",
            reference: "2026-11",
            href: "/budget",
          },
        ],
        next_steps: [
          {
            id: "step-1",
            code: "REVIEW_BUDGET",
            title: "Revisar orçamento mensal",
            detail: "Ajuste o teto de Moradia ou classifique pendências.",
            href: "/budget",
            cta_label: "Abrir Orçamento",
          },
        ],
        limitations: ["Projeções futuras permanecem separadas de fatos observados."],
        source_reference_ids: ["MONTHLY_BUDGET:2026-11"],
        allowed_tools: ["read_home_context"],
        read_only: true,
        llm_used: false,
        generative_gate_state: "BLOCKED_BY_R4_GATE",
      })
      .mockRejectedValueOnce(new APIRequestError(403, "denied", "WEALTH_SCOPE_UNAVAILABLE"));

    render(<StructuredAdvisorPanel month="2026-11" />);

    fireEvent.click(screen.getByRole("button", { name: /gerar diagnóstico/i }));

    await waitFor(() => {
      expect(screen.getByText(/categoria acima do teto/i)).toBeTruthy();
    });
    expect(screen.getByText(/orçamento planejado/i)).toBeTruthy();
    expect(screen.getByRole("link", { name: /abrir orçamento/i }).getAttribute("href")).toBe(
      "/budget",
    );

    fireEvent.change(screen.getByLabelText(/domínio autorizado/i), {
      target: { value: "WEALTH" },
    });
    fireEvent.click(screen.getByRole("button", { name: /gerar diagnóstico/i }));

    await waitFor(() => {
      expect(screen.getByText(/wealth\.read/i)).toBeTruthy();
    });
  });

  it("renders GuidedCopilotPanel across explicit R4-B subjects and surfaces TOOL_DENIED honestly", async () => {
    requestFromAPIMock
      .mockResolvedValueOnce({
        contract: "STRUCTURED_COPILOT.v1",
        subject: "FIRE",
        as_of_date: "2026-12-14",
        generated_at: "2026-12-14T21:00:00Z",
        state: "PARTIAL",
        answer:
          "Contexto mínimo parcial de Independência financeira (FIRE) carregado via read_fire_context.",
        minimal_context: { fire: { status: "PARTIAL" } },
        owned_goal_context: null,
        completeness: "PARTIAL",
        missing_fields: ["declared_monthly_expenses"],
        sources: [
          {
            reference_id: "ref:read_fire_context:2026-12-14",
            source_type: "r2-smart-context-b7",
            owner: "owner-1",
            version: "1.0",
            as_of_timestamp: "2026-12-14T21:00:00Z",
          },
        ],
        source_reference_ids: ["ref:read_fire_context:2026-12-14"],
        executed_tools: ["read_fire_context"],
        read_only: true,
        llm_used: false,
        generative_gate_state: "BLOCKED_BY_R4_GATE",
      })
      .mockRejectedValueOnce(new APIRequestError(403, "denied", "TOOL_DENIED"));

    render(<GuidedCopilotPanel />);

    fireEvent.click(screen.getByRole("button", { name: /independência financeira \(fire\)/i }));
    fireEvent.click(screen.getByRole("button", { name: /consultar assunto selecionado/i }));

    await waitFor(() => {
      expect(screen.getByText(/ferramentas: read_fire_context/i)).toBeTruthy();
    });
    expect(screen.getByText(/despesas mensais declaradas ausentes/i)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /consultar assunto selecionado/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/ferramenta recusada pela política somente leitura r4-b/i),
      ).toBeTruthy();
    });
  });

  it("renders ProjectionExplainerCard operational R4 blocked state with Engine metrics, assumptions, limitations, and sources", async () => {
    requestFromAPIMock.mockResolvedValueOnce({
      state: "BLOCKED",
      code: "AI_LOCAL_EXECUTION_GATED",
      llm_used: false,
      reason:
        "A explicação generativa local permanece bloqueada enquanto R4, runtime e auditoria durável estiverem fechados.",
      gate: {
        runtime_authorized: false,
        durable_audit_ready: false,
        r4_gate_open: false,
        inference_allowed: false,
      },
      explanation: {
        summary:
          "No cenário hipotético, o patrimônio inicial de 50000.00 BRL projeta 91450.25 BRL em 24 meses.",
        financial_meaning:
          "O resultado inclui aportes de 36000.00 BRL e crescimento projetado de 5450.25 BRL.",
        important_assumptions: ["Aporte mensal assumido: 1500.00 BRL."],
        limitations: ["Projeção condicionada às premissas; não garante resultado futuro."],
      },
      calculated_result: {
        initial_wealth: "50000.00",
        final_wealth: "91450.25",
        total_contributions: "36000.00",
        total_projected_growth: "5450.25",
        horizon_months: 24,
      },
      sources: [
        {
          reference_id: "planning:projection:fire-1",
          source_type: "ForwardProjectionEngine",
          owner: "owner-1",
          version: "1.0",
        },
      ],
    });

    render(
      <ProjectionExplainerCard
        scenarioId="fire-1"
        initialWealth={{
          source: "USER_PROVIDED_SCENARIO",
          amount: "50000.00",
          observed_at: "2026-12-14T21:00:00Z",
        }}
        assumptions={{
          as_of_date: "2026-12-14",
          scenario_monthly_contribution: "1500.00",
          expected_return_rate: "0.10",
          return_type: "NOMINAL",
          output_mode: "NOMINAL",
          inflation_rate: null,
          horizon_months: 24,
          target_date: null,
          rate_basis: "EFFECTIVE_ANNUAL",
          contribution_timing: "END_OF_MONTH",
        }}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /explicar projeção/i }));

    await waitFor(() => {
      expect(screen.getByText(/inferência local bloqueada \(r4\)/i)).toBeTruthy();
    });
    expect(screen.getByText(/91\.450,25/)).toBeTruthy();
    expect(screen.getByText(/aporte mensal assumido/i)).toBeTruthy();
    expect(screen.getByText(/projeção condicionada às premissas/i)).toBeTruthy();
  });

  it("reflects server-authorized local AI badge, rounds excessive Top 5 % visually without altering canonical value, and avoids duplicate React keys", async () => {
    const errorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    try {
      requestFromAPIMock.mockResolvedValueOnce({
        contract: "STRUCTURED_ADVISOR.v1",
        month: "2026-12",
        as_of_date: "2026-12-20",
        generated_at: "2026-12-20T12:00:00Z",
        state: "PARTIAL",
        authorized_domains: ["BANKING", "WEALTH"],
        summary: "Resumo determinístico preservado.",
        available_facts: [
          {
            code: "OBSERVED_PORTFOLIO_TOP5",
            label: "Concentração Top 5 (parcela coberta)",
            value: "68.42718904561234567890123456%",
            source: "OBSERVED_COMPOSITION",
            reference: "2026-12-18",
            coverage: "PARTIAL",
            href: "/wealth/allocation",
          },
          {
            code: "MARKET_LAST_KNOWN",
            label: "Taxa Selic",
            value: "12.25 % a.a.",
            source: "BCB_SGS",
            reference: "2026-12-02",
            coverage: "LAST_KNOWN",
            href: "/wealth/market",
          },
          {
            code: "MARKET_LAST_KNOWN",
            label: "CDI",
            value: "12.15 % a.a.",
            source: "BCB_SGS",
            reference: "2026-12-02",
            coverage: "LAST_KNOWN",
            href: "/wealth/market",
          },
        ],
        attention_points: [],
        next_steps: [],
        limitations: ["WEALTH_HOME_HEALTH_UNAVAILABLE"],
        source_reference_ids: ["OBSERVED_COMPOSITION:2026-12-18"],
        allowed_tools: ["read_home_context"],
        read_only: true,
        llm_used: true,
        fallback_used: false,
        generative_gate_state: "APPROVED_LOCAL_AI",
        ai_narration: {
          provider_id: "ollama.local",
          model_id: "qwen3.5:4b-q4_K_M",
          validation: { structure: "VALID", factual: "VALIDATED" },
          content: {
            resumo: "Síntese local validada em português.",
            pontos_de_atencao: ["Acompanhar cobertura parcial."],
            limitacoes: ["WEALTH_HOME_HEALTH_UNAVAILABLE"],
            proximos_passos: ["Revisar composição observada."],
          },
          source_reference_ids: ["OBSERVED_COMPOSITION:2026-12-18"],
        },
      });

      render(<StructuredAdvisorPanel month="2026-12" inferenceAuthorized />);
      expect(screen.getByText(/ia local ativa/i)).toBeTruthy();

      fireEvent.click(screen.getByRole("button", { name: /gerar diagnóstico/i }));

      await waitFor(() => {
        expect(screen.getByText(/síntese local validada em português/i)).toBeTruthy();
      });
      const pctNode = screen.getByText("68,43%");
      expect(pctNode.getAttribute("title")).toBe(
        "Valor canônico: 68.42718904561234567890123456%",
      );
      expect(
        errorSpy.mock.calls.some((args) => String(args[0]).includes("same key")),
      ).toBe(false);
    } finally {
      errorSpy.mockRestore();
    }
  });
});
