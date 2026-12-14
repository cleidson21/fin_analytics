// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

const fetchMock = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", () => ({ fetchFromAPI: fetchMock }));
vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));
vi.mock("@/components/governance/GovernanceSubNav", () => ({
  GovernanceSubNav: () => <nav aria-label="Subáreas" />,
}));

import LearningDashboard from "./page";

afterEach(() => {
  cleanup();
  fetchMock.mockReset();
});

describe("LearningDashboard (/governance/learning)", () => {
  it("renders an honest unavailable state and never calls non-existent learning endpoints", () => {
    render(<LearningDashboard />);
    expect(screen.getByText("Memória automática de classificação desativada")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Ir para Revisão" })).toBeTruthy();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
