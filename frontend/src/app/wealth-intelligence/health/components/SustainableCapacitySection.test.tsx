// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

const fetchMock = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", () => ({ fetchFromAPI: fetchMock }));

import { SustainableCapacitySection } from "./SustainableCapacitySection";

afterEach(() => { cleanup(); fetchMock.mockReset(); });

it("shows unproven coverage without inventing investment capacity", async () => {
  fetchMock.mockResolvedValue({ status: "UNAVAILABLE", reason: "COMPLETENESS_NOT_CERTIFIED",
    method: "P25_NEAREST_RANK", margin: "0.20", eligible_months: 0, coverage_window: 12,
    period_start: null, period_end: null, months: [{ month: "2026-11", net_cashflow: "800.00", complete: false, provisional: false }],
    mean: null, median: null, p25: null, minimum: null, maximum: null, amplitude: null,
    deficit_months: null, capacity_estimated: null, reserve_destination: null,
    capacity_residual: null, reserve_shortfall: null, provenance: "CERTIFIED_CLOSED_MONTHLY_CASHFLOW_REQUIRED" });
  render(<SustainableCapacitySection />);
  expect(await screen.findByText(/cobertura integral das competências ainda não é certificada/i)).toBeTruthy();
  expect(screen.queryByText(/capacidade estimada: R\$/i)).toBeNull();
  expect(fetchMock).toHaveBeenCalledWith("/financial-health/sustainable-capacity?margin=0.20", expect.any(Object));
  fireEvent.change(screen.getByLabelText("Destinação mensal à reserva"), { target: { value: "300" } });
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(
    "/financial-health/sustainable-capacity?margin=0.20&reserve_destination=300", expect.any(Object)));
});
