// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/components/charts/MeasuredChart", () => ({
  MeasuredChart: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="fire-measured-chart">{children}</div>
  ),
}));

import {
  buildEngineTrajectoryPoints,
  FireTrajectoryChart,
} from "./FireTrajectoryChart";
import type { ForwardProjectionResponse } from "@/lib/planning";

const SAMPLE_PROJECTION: ForwardProjectionResponse = {
  initial_wealth_fact: {
    source: "INVESTMENT_PORTFOLIO_SNAPSHOT",
    amount: "200000.00",
    scope: "INVESTMENT_PORTFOLIO",
    as_of: { reference_month: "2026-11", observed_at: null },
    provenance: {
      source_type: "MYPROFIT_EVOLUCAO",
      goal_id: null,
      account_id: null,
      reference_month: "2026-11",
      run_id: "syn-run-1",
      created_at: null,
      updated_at: null,
    },
  },
  assumptions: {
    as_of_date: "2026-12-01",
    scenario_monthly_contribution: "4000.00",
    expected_return_rate: "0.05",
    return_type: "REAL",
    output_mode: "REAL",
    inflation_rate: null,
    horizon_months: 120,
    target_date: null,
    rate_basis: "EFFECTIVE_ANNUAL",
    contribution_timing: "END_OF_MONTH",
  },
  effective_projection_annual_rate: "0.05",
  monthly_equivalent_rate: "0.004074",
  initial_wealth: "200000.00",
  final_wealth: "950420.50",
  total_contributions: "480000.00",
  total_projected_growth: "270420.50",
  as_of_date: "2026-12-01",
  horizon_months: 120,
  periods: Array.from({ length: 120 }, (_, idx) => {
    const period = idx + 1;
    const year = 2027 + Math.floor(idx / 12);
    const month = String((idx % 12) + 1).padStart(2, "0");
    return {
      period,
      period_end: `${year}-${month}-01`,
      opening_wealth: `${200000 + idx * 6200}.00`,
      contribution: "4000.00",
      projected_return: "2200.00",
      ending_wealth: `${200000 + period * 6253}.50`,
      cumulative_contributions: `${period * 4000}.00`,
      cumulative_projected_growth: `${period * 2253}.50`,
    };
  }),
};

describe("FireTrajectoryChart", () => {
  afterEach(() => {
    cleanup();
  });

  it("preserves exact Engine values, achievement period, and endpoint without recalculating formulas", () => {
    const points = buildEngineTrajectoryPoints(SAMPLE_PROJECTION, 73);
    expect(points[0].endingWealthRaw).toBe("200000.00");
    expect(points.some((p) => p.period === 73)).toBe(true);
    expect(points.at(-1)?.period).toBe(120);
    expect(points.at(-1)?.endingWealthRaw).toBe(SAMPLE_PROJECTION.periods[119].ending_wealth);
  });

  it("renders Engine summary strip, hypothetical/portfolio distinction, and view toggle", () => {
    render(
      <FireTrajectoryChart
        projection={SAMPLE_PROJECTION}
        fireTarget="900000.00"
        achievementPeriod={73}
        achievementDate="2033-01-01"
        isHypothetical={false}
        scenarioLabel="Quando atinjo"
      />,
    );

    expect(screen.getByText("Trajetória projetada · Quando atinjo")).toBeTruthy();
    expect(screen.getByText("Carteira elegível")).toBeTruthy();
    expect(screen.getByText("Valores reais")).toBeTruthy();
    expect(screen.getByText("R$ 200.000,00")).toBeTruthy();
    expect(screen.getByText("R$ 480.000,00")).toBeTruthy();
    expect(screen.getByText("R$ 270.420,50")).toBeTruthy();
    expect(screen.getByText("R$ 950.420,50")).toBeTruthy();

    const toggleBtn = screen.getByRole("button", { name: "Capital vs. Aportes" });
    fireEvent.click(toggleBtn);
    expect(toggleBtn.getAttribute("aria-pressed")).toBe("true");
  });
});
