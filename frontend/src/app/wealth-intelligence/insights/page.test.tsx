// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { requestMock, authMock } = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000/api/v1");
  return {
    requestMock: vi.fn(),
    authMock: { user: { id: "syn-1" }, token: "syn-tok" },
  };
});
vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => authMock,
}));
vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    requestFromAPI: requestMock,
  };
});
vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

import IntelligencePage from "./page";

beforeEach(() => {
  requestMock.mockReset();
  requestMock.mockImplementation(async (path: string) => {
    if (path.startsWith("/intelligence/insights")) {
      return {
        contract: "DETERMINISTIC_INSIGHTS.v1",
        month: "2026-11",
        generated_at: "2026-12-08T12:00:00Z",
        state: "PARTIAL",
        historical_mode: "RECOMPUTED_CURRENT_EVIDENCE",
        limitations: ["COMPLETENESS"],
        facts: [
          {
            code: "BUDGET_USED",
            label: "Orçamento utilizado",
            value: "74,2%",
            source: "MONTHLY_BUDGET",
            reference: "2026-11",
            coverage: "AVAILABLE",
            href: "/budget",
          },
          {
            code: "OBSERVED_PORTFOLIO_SUBTOTAL",
            label: "Subtotal informado da carteira (MyProfit)",
            value: "184250.00 BRL",
            source: "OBSERVED_COMPOSITION",
            reference: "2026-11-30",
            coverage: "PARTIAL",
            href: "/wealth/allocation",
          },
        ],
        insights: [
          {
            id: "i-1",
            code: "BUDGET_EXCEEDED",
            severity: "OCCURRENCE",
            title: "Limite excedido",
            detail: "R$ 120,00 acima do teto",
            source: "MONTHLY_BUDGET",
            reference: "2026-11",
            href: "/budget",
          },
        ],
        next_steps: [
          {
            id: "STEP:COMPLETE_GOAL_CURRENT_AMOUNT",
            code: "COMPLETE_GOAL_CURRENT_AMOUNT",
            title: "Informar valor atual nas metas",
            detail: "1 meta sem valor atual declarado.",
            href: "/wealth-intelligence/goals",
            cta_label: "Atualizar metas",
          },
        ],
      };
    }
    if (path.startsWith("/intelligence/briefings/runs") && path.includes("?")) {
      return {
        items: [
          {
            run_id: "br-1",
            kind: "MONTHLY",
            month: "2026-11",
            reference_date: "2026-12-14",
            period_key: "2026-11",
            state: "SUCCEEDED",
            attempt: 1,
            started_at: "2026-12-14T18:00:00Z",
            finished_at: "2026-12-14T18:00:01Z",
            failure_code: null,
            coverage: "PARTIAL",
            sources: ["MONTHLY_BUDGET"],
            limitations: [],
            persisted: true,
            historical_mode: "PERSISTED_SNAPSHOT",
          },
        ],
        total: 1,
        limit: 10,
        offset: 0,
      };
    }
    if (path === "/intelligence/briefings/runs") {
      return {
        run_id: "br-2",
        kind: "MONTHLY",
        month: "2026-11",
        reference_date: "2026-12-14",
        period_key: "2026-11",
        state: "SUCCEEDED",
        attempt: 2,
        started_at: "2026-12-14T20:00:00Z",
        finished_at: "2026-12-14T20:00:01Z",
        failure_code: null,
        coverage: "PARTIAL",
        sources: ["MONTHLY_BUDGET"],
        limitations: [],
        persisted: true,
        historical_mode: "PERSISTED_SNAPSHOT",
        idempotent_replay: false,
        briefing: {
          kind: "MONTHLY",
          reference_date: "2026-12-14",
          month: "2026-11",
          state: "PARTIAL",
          content: "Snapshot persistido do briefing mensal.",
          sources: ["MONTHLY_BUDGET"],
          limitations: [],
          llm_used: false,
        },
      };
    }
    if (path.startsWith("/intelligence/briefings/")) {
      return {
        kind: "MONTHLY",
        reference_date: "2026-12-08",
        month: "2026-11",
        state: "PARTIAL",
        content: "Resumo mensal determinístico.",
        sources: ["BUDGET"],
        limitations: [],
        llm_used: false,
      };
    }
    if (path.startsWith("/intelligence/ask")) {
      return {
        intent: "BUDGET",
        state: "AVAILABLE",
        answer: "Orçamento com 1 categoria acima do teto.",
        model_id: "DETERMINISTIC_NO_LLM.v1",
        sources: ["BUDGET"],
        limitations: [],
        llm_used: false,
      };
    }
    return null;
  });
});

afterEach(() => cleanup());

describe("IntelligencePage (/wealth-intelligence/insights)", () => {
  it("renders deterministic badges, pt-BR tabs, briefings, and structured inquiry without generative AI", async () => {
    render(<IntelligencePage />);

    expect(await screen.findByText("Limite excedido")).toBeTruthy();
    expect(screen.getByText("Análise determinística")).toBeTruthy();
    expect(screen.getByText("IA generativa desativada")).toBeTruthy();
    expect(screen.getByText("Informar valor atual nas metas")).toBeTruthy();
    expect(screen.getByText("R$ 184.250,00")).toBeTruthy();
    expect(screen.getAllByText("Orçamento mensal").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Composição informada").length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("tab", { name: /Briefings/i }));
    expect(await screen.findByText(/Histórico salvo \(1\)/i)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Gerar briefing/i }));
    expect(await screen.findByText("Resumo mensal determinístico.")).toBeTruthy();
    expect(screen.getByText("Recomputação atual (não salva)")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /Salvar no histórico/i }));
    expect(await screen.findByText("Snapshot persistido do briefing mensal.")).toBeTruthy();
    expect(screen.getByText("Histórico persistido · #2")).toBeTruthy();

    fireEvent.click(screen.getByRole("tab", { name: /Consulta estruturada/i }));
    expect(screen.getByRole("button", { name: /Metas/i })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Carteira/i })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Consultar/i }));
    await waitFor(() =>
      expect(screen.getByText("Orçamento com 1 categoria acima do teto.")).toBeTruthy(),
    );
  });

  it("displays contention, technical lock failures, persisted recovery justification, and explicit RUNNING recovery", async () => {
    const { APIRequestError } = await import("@/lib/api");
    let recovered = false;

    requestMock.mockImplementation(async (path: string, init?: RequestInit) => {
      if (path.startsWith("/intelligence/insights")) {
        return {
          contract: "DETERMINISTIC_INSIGHTS.v1",
          month: "2026-11",
          generated_at: "2026-12-16T14:00:00Z",
          state: "AVAILABLE",
          historical_mode: "RECOMPUTED_CURRENT_EVIDENCE",
          limitations: [],
          facts: [],
          insights: [],
          next_steps: [],
        };
      }
      if (path.startsWith("/intelligence/briefings/runs?") || (path.startsWith("/intelligence/briefings/runs") && path.includes("?"))) {
        return {
          items: [
            {
              run_id: "br-running",
              kind: "MONTHLY",
              month: "2026-11",
              reference_date: "2026-12-16",
              period_key: "2026-11",
              state: recovered ? "FAILED" : "RUNNING",
              attempt: 3,
              started_at: "2026-12-16T14:00:00Z",
              finished_at: recovered ? "2026-12-16T14:05:00Z" : null,
              failure_code: recovered ? "INTERRUPTED_PROCESS_RECOVERED" : null,
              coverage: null,
              sources: [],
              limitations: [],
              recovery: recovered
                ? {
                    actor_id: "syn-1",
                    recovered_at: "2026-12-16T14:05:00Z",
                    previous_state: "RUNNING",
                    new_state: "FAILED",
                    transition: "RUNNING->FAILED",
                    reason: "Processo encerrado abruptamente na máquina local.",
                    abandonment_proof: "OS_LEASE_RELEASED_AND_IN_PROCESS_INACTIVE",
                  }
                : null,
              persisted: true,
              historical_mode: "PERSISTED_SNAPSHOT",
            },
            {
              run_id: "br-tech-fail",
              kind: "BUDGET",
              month: "2026-11",
              reference_date: "2026-12-15",
              period_key: "2026-11",
              state: "FAILED",
              attempt: 2,
              started_at: "2026-12-15T10:00:00Z",
              finished_at: "2026-12-15T10:00:02Z",
              failure_code: "DETERMINISTIC_RENDER_FAILED",
              coverage: null,
              sources: [],
              limitations: [],
              recovery: null,
              persisted: true,
              historical_mode: "PERSISTED_SNAPSHOT",
            },
          ],
          total: 2,
          limit: 10,
          offset: 0,
        };
      }
      if (path === "/intelligence/briefings/runs/br-running/recover" && init?.method === "POST") {
        recovered = true;
        return {
          run_id: "br-running",
          state: "FAILED",
          failure_code: "INTERRUPTED_PROCESS_RECOVERED",
          recovered: true,
        };
      }
      if (path === "/intelligence/briefings/runs" && init?.method === "POST") {
        if (!recovered) {
          throw new APIRequestError(409, "lock contention", "BRIEFING_LOCK_CONTENTION");
        }
        throw new APIRequestError(503, "perm denied", "BRIEFING_LOCK_PERMISSION_DENIED");
      }
      return null;
    });

    render(<IntelligencePage />);
    await screen.findByText("Análise determinística");
    fireEvent.click(screen.getByRole("tab", { name: /Briefings/i }));

    // Technical failure badge & explanation rendered clearly
    expect(await screen.findByText("Falha técnica")).toBeTruthy();
    expect(
      screen.getByText(/Falha técnica durante a geração determinística do snapshot/i),
    ).toBeTruthy();

    // Contention error on save while RUNNING
    fireEvent.click(screen.getByRole("button", { name: /Salvar no histórico/i }));
    expect(await screen.findByText(/Já existe uma execução ativa deste briefing/i)).toBeTruthy();

    // Explicit recovery of RUNNING run
    fireEvent.click(screen.getByRole("button", { name: /Recuperar execução/i }));
    fireEvent.change(screen.getByLabelText(/Motivo auditável da recuperação/i), {
      target: { value: "Processo encerrado abruptamente na máquina local." },
    });
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /Confirmar recuperação/i }));

    // Persisted recovery badge, transition, and reason displayed in reloaded history!
    expect(await screen.findByText("Recuperada")).toBeTruthy();
    expect(screen.getByText(/RUNNING->FAILED/)).toBeTruthy();
    expect(
      screen.getByText(/Motivo: Processo encerrado abruptamente na máquina local\./i),
    ).toBeTruthy();

    // Fail-closed lock permission error surfaced clearly
    fireEvent.click(screen.getByRole("button", { name: /Salvar no histórico/i }));
    expect(
      await screen.findByText(/mecanismo de lock do sistema está indisponível ou sem permissão/i),
    ).toBeTruthy();
  });
});
