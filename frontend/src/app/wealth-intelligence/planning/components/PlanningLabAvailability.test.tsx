// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { PlanningLabAvailability } from "./PlanningLabAvailability";

const request = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", () => ({ requestFromAPI: request }));
vi.mock("./GeminiPlanningLab", () => ({ GeminiPlanningLab: () => <div>Gemini disponível</div> }));
vi.mock("./SimulatedComparison", () => ({ SimulatedComparison: () => <div>Comparação disponível</div> }));

afterEach(() => { cleanup(); request.mockReset(); });

it("renders the disabled state without mounting either operation", async () => {
  request.mockResolvedValue({ gemini_enabled: false, comparison_enabled: false });
  render(<PlanningLabAvailability />);
  expect(await screen.findByText("O laboratório de IA está desativado neste ambiente.")).toBeTruthy();
  expect(request).toHaveBeenCalledOnce();
  expect(screen.queryByText("Gemini disponível")).toBeNull();
  expect(screen.queryByText("Comparação disponível")).toBeNull();
});

it("keeps the two gates independent and treats a failed check as unexpected", async () => {
  request.mockRejectedValueOnce(new Error("Infrastructure unavailable"));
  request.mockResolvedValueOnce({ gemini_enabled: false, comparison_enabled: true });
  render(<PlanningLabAvailability />);
  expect((await screen.findByRole("alert")).textContent).toContain("Não foi possível verificar");
  fireEvent.click(screen.getByRole("button", { name: "Tentar novamente" }));
  expect(await screen.findByText("Comparação disponível")).toBeTruthy();
  expect(screen.queryByText("Gemini disponível")).toBeNull();
  expect(screen.getByText("O laboratório Gemini está desativado neste ambiente.")).toBeTruthy();
});
