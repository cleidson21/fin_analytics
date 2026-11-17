import { beforeEach, describe, expect, it, vi } from "vitest";

const fetchFromAPIMock = vi.hoisted(() => vi.fn());
const requestFromAPIMock = vi.hoisted(() => vi.fn());

vi.mock("@/lib/api", () => ({
  fetchFromAPI: fetchFromAPIMock,
  requestFromAPI: requestFromAPIMock,
}));

import { explainPlanningProjection, generateGeminiLab, getPlanningGoalContext, getPortfolioSourcePreview, projectGoal } from "./planning";

beforeEach(() => {
  fetchFromAPIMock.mockReset();
  requestFromAPIMock.mockReset();
});

describe("Planning authenticated client", () => {
  it("loads an exact typed MyProfit preview with cancellation and no POST", async () => {
    const preview = { availability: "AVAILABLE", source: "INVESTMENT_PORTFOLIO_SNAPSHOT", scope: "INVESTMENT_PORTFOLIO",
      amount: "0.0000", currency: "BRL", as_of_date: "2026-11-12", reference_month: "2026-10",
      source_type: "MYPROFIT_EVOLUCAO", snapshot_version_updated_at: "2026-11-01T00:00:00" };
    requestFromAPIMock.mockResolvedValue(preview);
    const signal = new AbortController().signal;
    await expect(getPortfolioSourcePreview("2026-11-12", signal)).resolves.toEqual(preview);
    expect(requestFromAPIMock).toHaveBeenCalledWith("/planning/portfolio-source-preview?as_of_date=2026-11-12", { signal });
    expect(fetchFromAPIMock).not.toHaveBeenCalled();
  });

  it("refuses an incompatible preview response", async () => {
    requestFromAPIMock.mockResolvedValue({ availability: "AVAILABLE", amount: 10 });
    await expect(getPortfolioSourcePreview("2026-11-12", new AbortController().signal)).rejects.toThrow("Invalid portfolio preview contract");
  });

  it("sends only explicit versioned synthetic consent to the Gemini laboratory", async () => {
    const signal = new AbortController().signal;
    await generateGeminiLab(signal);
    expect(requestFromAPIMock).toHaveBeenCalledWith("/planning/ai-lab/gemini-explanation", {
      method: "POST", signal, body: JSON.stringify({ explanation_requested: true, consent: true, consent_version: "planning-gemini-synthetic-v1" }),
    });
    expect(fetchFromAPIMock).not.toHaveBeenCalled();
  });
  it("sends only the server reference and explicit action using the cancellable authenticated client", async () => {
    const controller = new AbortController();
    await explainPlanningProjection("x".repeat(43), controller.signal);
    expect(requestFromAPIMock).toHaveBeenCalledWith("/planning/projection/explanation", {
      method: "POST", body: JSON.stringify({ reference: "x".repeat(43), explanation_requested: true }), signal: controller.signal,
    });
    expect(fetchFromAPIMock).not.toHaveBeenCalled();
  });
  it("loads Goal context through the shared authenticated GET client", async () => {
    const response = {
      goal_id: "abcdefab-1234-5678-90ab-abcdefabcdef",
      name: "Reserva",
      goal_type: "EMERGENCY_RESERVE",
      status: "ACTIVE",
      target_amount: "50000.00",
      current_amount: "0.00",
      planned_monthly_contribution: null,
      target_date: null,
    };
    requestFromAPIMock.mockResolvedValue(response);

    await expect(getPlanningGoalContext(response.goal_id)).resolves.toBe(response);
    expect(requestFromAPIMock).toHaveBeenCalledWith(
      `/planning/goals/${response.goal_id}/context`,
    );
    expect(fetchFromAPIMock).not.toHaveBeenCalled();
  });

  it("keeps the existing Goal projection as an explicit POST", async () => {
    const request = {
      initial_wealth: { source: "GOAL_CURRENT_AMOUNT" as const },
      assumptions: {
        as_of_date: "2026-10-26",
        scenario_monthly_contribution: "750.00",
        expected_return_rate: "0.08",
        return_type: "NOMINAL" as const,
        output_mode: "NOMINAL" as const,
        inflation_rate: null,
        horizon_months: 24,
        target_date: null,
        rate_basis: "EFFECTIVE_ANNUAL" as const,
        contribution_timing: "END_OF_MONTH" as const,
      },
      target_value_basis: null,
    };

    await projectGoal("abcdefab-1234-5678-90ab-abcdefabcdef", request);

    expect(fetchFromAPIMock).toHaveBeenCalledWith(
      "/planning/goals/abcdefab-1234-5678-90ab-abcdefabcdef/projection",
      { method: "POST", body: JSON.stringify(request) },
    );
  });
});
