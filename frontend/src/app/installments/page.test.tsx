// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { APIRequestError } from "@/lib/api";
import InstallmentsPage from "./page";

const request = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8082/api/v1");
  return vi.fn();
});
vi.mock("@/lib/api", async importOriginal => ({ ...await importOriginal<typeof import("@/lib/api")>(), requestFromAPI: request }));
vi.mock("@/components/layout/PageLayout", () => ({ PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main> }));
afterEach(() => { cleanup(); request.mockReset(); });

it.each([
  [403, "INSTALLMENTS_SCOPE_UNCERTIFIED", /Pierre fornece um resumo global/],
  [403, undefined, /sessão atual não tem autorização/],
  [503, undefined, /Não foi possível consultar os parcelamentos agora/],
] as const)("distinguishes unavailable installment states (%s %s)", async (status, code, message) => {
  request.mockRejectedValue(new APIRequestError(status, "/pierre/installments", code));
  render(<InstallmentsPage />);
  expect(await screen.findByText(message)).toBeTruthy();
  expect(screen.queryByText(/Nenhum parcelamento/)).toBeNull();
  expect(screen.queryByText("Em andamento (0)")).toBeNull();
});

it("only shows the empty state for a successful authorized summary", async () => {
  request.mockResolvedValue({ items: [], last_installment_date: null });
  render(<InstallmentsPage />);
  expect(await screen.findByText("Nenhum parcelamento para esta aba.")).toBeTruthy();
});
