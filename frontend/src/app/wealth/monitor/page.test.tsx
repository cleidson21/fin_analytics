// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { APIRequestError } from "@/lib/api";
import MonitorPage from "./page";

const mock = vi.hoisted(() => ({
  request: vi.fn(),
  auth: { user: { id: "synthetic" }, token: "synthetic" },
}));
vi.mock("@/contexts/AuthContext", () => ({ useAuth: () => mock.auth }));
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

it("excludes unsupported ASSET_PRICE and RSI14 kinds from creation and marks legacy rules unavailable", async () => {
  mock.request.mockImplementation(async (path: string) => {
    if (path === "/monitor/rules") {
      return {
        rules: [
          {
            id: "legacy-1",
            kind: "ASSET_PRICE",
            entity_key: "B3:PETR4",
            operator: "GT",
            threshold: "40.00",
            unit: "PRICE",
            currency: "BRL",
            state: "ENABLED",
            revision: 1,
            evaluation_state: "UNAVAILABLE",
          },
        ],
      };
    }
    return [];
  });

  render(<MonitorPage />);
  const kindSelect = await screen.findByLabelText("Tipo");
  const options = Array.from(kindSelect.querySelectorAll("option")).map((opt) => opt.value);
  expect(options).toEqual(["MACRO", "BUDGET_PERCENT"]);
  expect(await screen.findByText("Avaliador indisponível")).toBeTruthy();
  const evalBtn = screen.getByRole("button", { name: /Avaliar agora/i }) as HTMLButtonElement;
  expect(evalBtn.disabled).toBe(true);
});
