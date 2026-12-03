// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { APIRequestError } from "@/lib/api";
import MonitorPage from "./page";

const mock = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => ({ user: { id: "synthetic" }, token: "synthetic" }) }));
vi.mock("@/lib/api", () => ({ requestFromAPI: mock.request,
  APIRequestError: class extends Error { constructor(public status: number, public endpoint: string,
    public code?: string) { super("API request failed"); } },
}));
vi.mock("@/components/layout/PageLayout", () => ({ PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));

afterEach(() => { cleanup(); mock.request.mockReset(); });

it("shows pending migration instead of a usable save form on the current schema", async () => {
  mock.request.mockImplementation(async (path: string) => {
    if (path === "/monitor/rules") throw new APIRequestError(503, path, "MONITOR_SCHEMA_PENDING");
    return [];
  });
  render(<MonitorPage />);
  await waitFor(() => expect(screen.getByText("Persistência aguardando ativação")).toBeTruthy());
  expect(screen.queryByRole("button", { name: "Criar regra" })).toBeNull();
});
