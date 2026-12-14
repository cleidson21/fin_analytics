// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { requestMock, authMock } = vi.hoisted(() => ({
  requestMock: vi.fn(),
  authMock: { user: { id: "syn-1" }, token: "syn-tok" },
}));
vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => authMock,
}));
vi.mock("@/lib/api", () => ({ requestFromAPI: requestMock }));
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
            source: "BUDGET",
            reference: "2026-11",
            coverage: "AVAILABLE",
            href: "/budget",
          },
        ],
        insights: [
          {
            id: "i-1",
            code: "BUDGET_EXCEEDED",
            severity: "OCCURRENCE",
            title: "Limite excedido",
            detail: "R$ 120,00 acima do teto",
            source: "BUDGET",
            reference: "2026-11",
            href: "/budget",
          },
        ],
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

    fireEvent.click(screen.getByRole("tab", { name: /Briefings/i }));
    fireEvent.click(screen.getByRole("button", { name: /Gerar briefing/i }));
    expect(await screen.findByText("Resumo mensal determinístico.")).toBeTruthy();

    fireEvent.click(screen.getByRole("tab", { name: /Consulta estruturada/i }));
    fireEvent.click(screen.getByRole("button", { name: /Consultar/i }));
    await waitFor(() =>
      expect(screen.getByText("Orçamento com 1 categoria acima do teto.")).toBeTruthy(),
    );
  });
});
