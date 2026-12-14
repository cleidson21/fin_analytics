// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { APIRequestError } from "@/lib/api";
import InstallmentsPage from "./page";

const request = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8082/api/v1");
  return vi.fn();
});

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: request,
}));
vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => ({ user: { id: "u-1", name: "Teste" }, token: "tok-1" }),
}));
vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: React.ReactNode }) => <main>{children}</main>,
}));

afterEach(() => {
  cleanup();
  request.mockReset();
});

describe("InstallmentsPage (/pierre/installments/observed)", () => {
  it.each([
    [401, undefined, /Sessão necessária/],
    [403, "INSTALLMENTS_SCOPE_UNCERTIFIED", /escopo das contas certificadas/i],
    [403, undefined, /não tem autorização no escopo financeiro certificado/i],
    [422, "Invalid date range", /Parâmetros de filtro inválidos/],
    [503, undefined, /Não foi possível consultar as parcelas observadas agora/],
  ] as const)("handles HTTP error state (%s %s) explicitly", async (status, code, expected) => {
    request.mockImplementation(async (path: string) => {
      if (path === "/accounts") return [];
      throw new APIRequestError(status, path, code);
    });

    render(<InstallmentsPage />);
    expect(await screen.findByText(expected)).toBeTruthy();
    expect(screen.queryByText(/Nenhuma parcela observada/)).toBeNull();
  });

  it("renders NO_OBSERVATIONS without claiming absence of future obligations", async () => {
    request.mockImplementation(async (path: string) => {
      if (path === "/accounts") return [];
      return {
        source: "GOVERNED_PIERRE_TRANSACTIONS",
        state: "NO_OBSERVATIONS",
        coverage: "OBSERVED_ONLY",
        future_obligations_available: false,
        filtered_summary: {
          complete_metadata_count: 0,
          insufficient_brl_evidence_count: 0,
          metadata_coverage: { numerator: 0, denominator: 0, percent: null },
          brl_evidence_coverage: { numerator: 0, denominator: 0, percent: null },
          filters_applied: [],
        },
        items: [],
        total: 0,
        page: 1,
        page_size: 50,
      };
    });

    render(<InstallmentsPage />);
    expect(await screen.findByText("Nenhuma parcela observada neste recorte")).toBeTruthy();
    expect(screen.getByText(/não comprova inexistência de compras parceladas/i)).toBeTruthy();
  });

  it("uses full-scope filtered_summary counts, supports q/metadata_status/account filters, inline expand, and detail drawer", async () => {
    request.mockImplementation(async (path: string) => {
      if (path === "/accounts") {
        return [{ provider: "pierre", external_id: "acc-1", name: "Cartão Principal" }];
      }
      return {
        source: "GOVERNED_PIERRE_TRANSACTIONS",
        state: "OBSERVED",
        coverage: "OBSERVED_ONLY",
        purchase_grouping_available: false,
        purchase_grouping_reason: "ORIGINAL_PURCHASE_ID_NOT_PRESERVED",
        future_obligations_available: false,
        filtered_summary: {
          complete_metadata_count: 199,
          insufficient_brl_evidence_count: 6,
          metadata_coverage: { numerator: 199, denominator: 204, percent: "97.55" },
          brl_evidence_coverage: { numerator: 198, denominator: 204, percent: "97.06" },
          filters_applied: [],
        },
        total: 204,
        page: 1,
        page_size: 50,
        items: [
          {
            provider: "pierre",
            external_id: "tx-inst-1",
            account_provider: "pierre",
            account_external_id: "acc-1",
            account_name: "Cartão Principal",
            description: "Notebook Trabalho 06/12",
            category_display_name: "Eletrônicos",
            date: "2026-12-08",
            transaction_status: "POSTED",
            installment_number: 6,
            total_installments: 12,
            metadata_status: "COMPLETE",
            original_amount: "450.00",
            original_currency: "BRL",
            brl_amount: "450.00",
            money_status: "REPORTED",
            money_reason: null,
          },
          {
            provider: "pierre",
            external_id: "tx-inst-2",
            account_provider: "pierre",
            account_external_id: "acc-1",
            account_name: "Cartão Principal",
            description: "Compra Internacional 02/03",
            category_display_name: "Viagem",
            date: "2026-12-05",
            transaction_status: "POSTED",
            installment_number: 2,
            total_installments: 3,
            metadata_status: "COMPLETE",
            original_amount: "99.00",
            original_currency: null,
            brl_amount: null,
            money_status: "UNAVAILABLE",
            money_reason: "CURRENCY_UNVERIFIED",
          },
        ],
      };
    });

    render(<InstallmentsPage />);
    expect(await screen.findByText("Notebook Trabalho 06/12")).toBeTruthy();

    // Full-scope filtered_summary numbers (204 / 199 / 198 / 6), NOT page items.length (2)
    expect(screen.getAllByText("204").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("199")).toBeTruthy();
    expect(screen.getByText("198")).toBeTruthy();
    expect(screen.getByText("6")).toBeTruthy();

    expect(screen.getByText("Eletrônicos")).toBeTruthy();
    expect(screen.getByText("6/12x")).toBeTruthy();
    expect(screen.getByText("Moeda indisponível")).toBeTruthy();
    expect(screen.queryByText(/Em andamento/)).toBeNull();

    // Expand inline card
    fireEvent.click(screen.getByRole("button", { name: /Expandir Notebook Trabalho/i }));
    expect(screen.getByText("Valor em BRL")).toBeTruthy();
    expect(screen.getByText("Evidência BRL")).toBeTruthy();

    // Open drawer on demand and close it cleanly before interacting with background controls
    fireEvent.click(screen.getByRole("button", { name: /Ver detalhes de Compra Internacional/i }));
    expect(await screen.findByText(/CURRENCY_UNVERIFIED/)).toBeTruthy();
    expect(screen.getByText(/identificador da compra original/i)).toBeTruthy();
    expect(screen.getByText(/pierre : tx-inst-2/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Fechar painel de detalhes" }));

    // Switch metadata_status tab -> sends metadata_status=COMPLETE
    fireEvent.click(screen.getByRole("tab", { name: "Completas" }));
    await waitFor(() => {
      const calledStatus = request.mock.calls.some(
        ([url]) =>
          typeof url === "string" &&
          url.includes("/pierre/installments/observed?") &&
          url.includes("metadata_status=COMPLETE"),
      );
      expect(calledStatus).toBe(true);
    });

    // Global search q -> sends q=Notebook
    fireEvent.change(screen.getByLabelText("Buscar parcela por descrição"), {
      target: { value: "Notebook" },
    });
    await waitFor(
      () => {
        const calledSearch = request.mock.calls.some(
          ([url]) =>
            typeof url === "string" &&
            url.includes("/pierre/installments/observed?") &&
            url.includes("q=Notebook"),
        );
        expect(calledSearch).toBe(true);
      },
      { timeout: 1500 },
    );

    // Open discrete Filtros panel and filter by account -> sends BOTH account_provider and account_external_id
    fireEvent.click(screen.getByRole("button", { name: /Filtros/i }));
    const accountSelect = screen.getByLabelText("Conta certificada");
    fireEvent.change(accountSelect, { target: { value: JSON.stringify(["pierre", "acc-1"]) } });
    await waitFor(() => {
      const calledObserved = request.mock.calls.some(
        ([url]) =>
          typeof url === "string" &&
          url.includes("/pierre/installments/observed?") &&
          url.includes("account_provider=pierre") &&
          url.includes("account_external_id=acc-1"),
      );
      expect(calledObserved).toBe(true);
    });
  });
});
