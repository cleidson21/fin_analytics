// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { fetchMock, requestMock } = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000/api/v1");
  return { fetchMock: vi.fn(), requestMock: vi.fn() };
});

vi.mock("@/lib/api", () => ({
  fetchFromAPI: (...args: unknown[]) => fetchMock(...args),
  requestFromAPI: (...args: unknown[]) => requestMock(...args),
}));

vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

vi.mock("../wealth-intelligence/TransientAnalysisContext", () => ({
  useGoalFireEntry: () => null,
}));

import GoalsPage from "./page";

const GOALS_LIST = [
  {
    id: "11111111-1111-4111-8111-111111111111",
    user_id: "u1",
    name: "Reserva de Emergência",
    description: null,
    goal_type: "EMERGENCY_FUND",
    target_amount: 50000,
    target_date: "2028-12-31",
    status: "ACTIVE",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    current_amount: 20000,
    priority: 1,
    monthly_contribution: 1500,
    linked_account_id: null,
    assumptions_json: null,
    progress_pct: 40,
  },
  {
    id: "22222222-2222-4222-8222-222222222222",
    user_id: "u1",
    name: "Viagem Internacional",
    description: null,
    goal_type: "TRAVEL",
    target_amount: 30000,
    target_date: "2029-06-30",
    status: "ACTIVE",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    current_amount: null,
    priority: 2,
    monthly_contribution: null,
    linked_account_id: null,
    assumptions_json: null,
    progress_pct: null,
  },
];

const MONITORING_OVERVIEW = {
  summary: {
    total_goals: 2,
    not_started: 0,
    in_progress: 1,
    achieved: 0,
    exceeded: 0,
    negative_current: 0,
    unavailable: 1,
  },
  goals: [
    {
      goal_id: "11111111-1111-4111-8111-111111111111",
      name: "Reserva de Emergência",
      goal_type: "EMERGENCY_FUND",
      status: "ACTIVE",
      target_amount: "50000.00",
      current_amount: "20000.00",
      planned_monthly_contribution: "1500.00",
      target_date: "2028-12-31",
      gap_amount: "30000.00",
      completion_percent: "40.00",
      progress_state: "IN_PROGRESS",
      data_flags: [],
    },
    {
      goal_id: "22222222-2222-4222-8222-222222222222",
      name: "Viagem Internacional",
      goal_type: "TRAVEL",
      status: "ACTIVE",
      target_amount: "30000.00",
      current_amount: null,
      planned_monthly_contribution: null,
      target_date: "2029-06-30",
      gap_amount: null,
      completion_percent: null,
      progress_state: "UNAVAILABLE",
      data_flags: ["CURRENT_MISSING", "MONTHLY_CONTRIBUTION_MISSING"],
    },
  ],
};

describe("GoalsPage with Goal Monitoring Overview and Batch Contribution Drawer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    fetchMock.mockImplementation(async (path: string) => {
      if (path === "/goals") return GOALS_LIST;
      return null;
    });
    requestMock.mockImplementation(async (path: string) => {
      if (path === "/planning/goals/overview") return MONITORING_OVERVIEW;
      if (path === "/planning/goals/batch-contribution-preview") {
        return {
          results: [
            {
              goal_id: "11111111-1111-4111-8111-111111111111",
              name: "Reserva de Emergência",
              target_amount: "50000.00",
              current_amount: "20000.00",
              target_value_basis: "NOMINAL",
              availability: "CALCULATED",
              impediment_code: null,
              calculation_status: "SOLVED",
              required_monthly_contribution: "345.67",
            },
            {
              goal_id: "22222222-2222-4222-8222-222222222222",
              name: "Viagem Internacional",
              target_amount: "30000.00",
              current_amount: null,
              target_value_basis: "NOMINAL",
              availability: "UNAVAILABLE",
              impediment_code: "CURRENT_AMOUNT_UNAVAILABLE",
              calculation_status: null,
              required_monthly_contribution: null,
            },
          ],
        };
      }
      throw new Error(`Unexpected path: ${path}`);
    });
  });

  afterEach(() => cleanup());

  it("displays authoritative gap_amount, actionable data_flags hints, and executes batch contribution preview", async () => {
    render(<GoalsPage />);

    expect(await screen.findByText(/Faltam R\$\s*30\.000,00/)).toBeTruthy();
    expect(screen.getByText("Informe o valor atual para acompanhar o progresso")).toBeTruthy();
    expect(screen.getByText("1 em andamento · 1 sem valor atual")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /Simular aportes/i }));
    expect(await screen.findByText("Simular aportes em conjunto")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /Calcular aportes necessários/i }));

    await waitFor(() => {
      expect(requestMock).toHaveBeenCalledWith(
        "/planning/goals/batch-contribution-preview",
        expect.objectContaining({ method: "POST" }),
      );
      expect(screen.getByText(/R\$\s*345,67\/mês/)).toBeTruthy();
      expect(screen.getByText("Valor atual não informado")).toBeTruthy();
    });
  });
});
