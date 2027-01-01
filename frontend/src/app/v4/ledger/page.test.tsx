// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const authState = vi.hoisted(() => ({
  user: { id: "u1", name: "Titular", email: "titular@example.test", role: "USER" },
  token: "tok-v4",
  isLoading: false,
}));

const mockRequestFromAPI = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://127.0.0.1:8101/api/v1");
  return vi.fn();
});

vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => authState,
}));

vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ children }: { children: ReactNode }) => <main>{children}</main>,
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: (...args: unknown[]) => mockRequestFromAPI(...args),
}));

import V4LedgerPage from "./page";

describe("V4LedgerPage (V4-01.2 + V4-02A functional simulated Pluggy journey)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("connects simulated Nubank, syncs balances & future installments, and submits inline override with rule creation", async () => {
    let connected = false;
    let synced = false;
    let patched = false;

    mockRequestFromAPI.mockImplementation(async (url: string, init?: RequestInit) => {
      if (url === "/v4/ledger/connections/simulated-nubank" && init?.method === "POST") {
        connected = true;
        return {
          created: true,
          connection: { id: "conn-sim-1", institution_name: "Nubank (Simulado)" },
        };
      }
      if (url === "/v4/ledger/connections/conn-sim-1/sync" && init?.method === "POST") {
        synced = true;
        return {
          status: "COMPLETED",
          transactions_inserted: 2,
          transactions_replayed: 0,
          balances_inserted: 3,
          error_message: null,
        };
      }
      if (url.startsWith("/v4/ledger/transactions/tx-1/classification") && init?.method === "PATCH") {
        patched = true;
        return { created_rule_id: "rule-1", rule_applied_count: 1 };
      }
      if (url === "/v4/ledger/overview") {
        return {
          contract: "FINANALYTICS_V4_LEDGER_OVERVIEW.v1",
          governance: {
            feeds_certified_balance_budget_health: false,
            feeds_planning: false,
            authority: "V4_OBSERVED_SYNTHETIC_CORE",
            simulated_transport_only: true,
            notice: "Observações do núcleo V4 em transporte simulado local.",
          },
          summary: {
            accounts_count: synced ? 2 : 0,
            connections_count: connected ? 1 : 0,
            transactions_count: synced ? 2 : 0,
            needs_review_count: synced ? (patched ? 0 : 1) : 0,
            classified_count: synced ? (patched ? 2 : 1) : 0,
            pending_count: synced ? 1 : 0,
            future_installments_count: synced ? 1 : 0,
            reconciliation_candidates_count: 0,
            investments_count: synced ? 1 : 0,
          },
          financial_control: { periods: synced ? [
            { month: "2027-01", currencies: [{ currency_code: "BRL", observed_spending: "20.00", provisional_card_spending: "20.00" }] },
            { month: "2026-12", currencies: [{ currency_code: "BRL", settled_outflows: "89.90" }] },
          ] : [] },
          connections: connected
            ? [
                {
                  id: "conn-sim-1",
                  provider: "PLUGGY",
                  institution_name: "Nubank (Simulado)",
                  connector_kind: "OPEN_FINANCE",
                  transport_mode: "SIMULATED",
                  consent_state: "ACTIVE",
                  last_synced_at: synced ? "2027-01-01T10:35:00Z" : null,
                  last_sync_status: synced ? "COMPLETED" : null,
                },
              ]
            : [],
          accounts: synced
            ? [
                { id: "a1", name: "Conta Nubank", account_type: "CHECKING", currency_code: "BRL", institution_name: "Nubank (Simulado)" },
                { id: "a2", name: "Cartão Nubank", account_type: "CREDIT_CARD", currency_code: "BRL", institution_name: "Nubank (Simulado)" },
              ]
            : [],
          balances: synced
            ? [
                {
                  id: "b1",
                  account_id: "a1",
                  account_name: "Conta Nubank",
                  account_type: "CHECKING",
                  balance_type: "BANK_CURRENT",
                  amount: "6420.35",
                  currency_code: "BRL",
                  reference_at: "2027-01-01T10:30:00Z",
                  availability_state: "AVAILABLE",
                  freshness_state: "FRESH",
                  source_namespace: "PLUGGY",
                  observed_at: "2027-01-01T10:35:00Z",
                },
                {
                  id: "b2",
                  account_id: "a2",
                  account_name: "Cartão Nubank",
                  account_type: "CREDIT_CARD",
                  balance_type: "CREDIT_LIMIT",
                  amount: "12000.00",
                  currency_code: "BRL",
                  reference_at: "2027-01-01T10:30:00Z",
                  availability_state: "AVAILABLE",
                  freshness_state: "FRESH",
                  source_namespace: "PLUGGY",
                  observed_at: "2027-01-01T10:35:00Z",
                },
              ]
            : [],
          coverage: synced
            ? [
                {
                  id: "c1",
                  account_id: "a2",
                  account_name: "Cartão Nubank",
                  source_namespace: "PLUGGY",
                  resource_kind: "BILLS",
                  coverage_state: "UNAVAILABLE",
                  period_start: null,
                  period_end: null,
                  record_count: 0,
                  reason_code: "BILLS_NOT_RETURNED_BY_PROVIDER",
                  limitations: ["Faturas fechadas indisponíveis na fonte."],
                },
              ]
            : [],
        };
      }
      if (url.startsWith("/v4/ledger/transactions")) {
        return {
          items: synced
            ? [
                {
                  id: "tx-1",
                  account_id: "a1",
                  account_name: "Conta Nubank",
                  account_type: "CHECKING",
                  source_namespace: "PLUGGY",
                  external_record_id: "sim-tx-chk-003",
                  provider_id: null,
                  occurred_on: "2026-12-22",
                  purchase_date: null,
                  official_due_date: null,
                  competence_month: "2026-12",
                  amount: "-89.90",
                  currency_code: "BRL",
                  direction: "DEBIT",
                  status: "POSTED",
                  status_interpretation: "CONFIRMED_POSTED",
                  raw_description: "ATELIE SERVICOS LOCAIS",
                  merchant_name: "Atelie Servicos Locais",
                  raw_provider_category_name: "Other",
                  installment_number: null,
                  total_installments: null,
                  reconciliation_flag: "NONE",
                  classification: {
                    economic_nature: "EXPENSE",
                    category_id: patched ? "cat_servicos" : null,
                    category_name: patched ? "Serviços e Utilidades" : null,
                    classification_source: patched ? "USER_OVERRIDE" : "ABSTAINED",
                    confidence: patched ? "1.00" : null,
                    needs_review: !patched,
                    reason_code: patched ? "HOLDER_EXPLICIT_DECISION" : "INSUFFICIENT_EVIDENCE_REVIEW_REQUIRED",
                    decision_revision: patched ? 2 : 1,
                  },
                },
                {
                  id: "tx-fut-1",
                  account_id: "a2",
                  account_name: "Cartão Nubank",
                  account_type: "CREDIT_CARD",
                  source_namespace: "PLUGGY",
                  external_record_id: "sim-tx-crd-fut-001",
                  provider_id: null,
                  occurred_on: "2027-02-15",
                  purchase_date: "2026-12-10",
                  bill_forecast_date: "2027-02",
                  official_due_date: null,
                  competence_month: "2027-02",
                  amount: "-189.90",
                  currency_code: "BRL",
                  direction: "DEBIT",
                  status: "PENDING",
                  status_interpretation: "OBSERVED_FUTURE_INSTALLMENT",
                  raw_description: "ELETRO CASA ONLINE 2/6",
                  merchant_name: "Eletro Casa Online",
                  raw_provider_category_name: "Online shopping",
                  installment_number: 2,
                  total_installments: 6,
                  reconciliation_flag: "NONE",
                  classification: {
                    economic_nature: "EXPENSE",
                    category_id: "cat_compras",
                    category_name: "Compras",
                    classification_source: "EXTERNAL_CATEGORY_MAPPED",
                    confidence: "0.80",
                    needs_review: true,
                    reason_code: "MAPPED_EXTERNAL_CATEGORY:v4.pluggy.v1",
                    decision_revision: 1,
                  },
                },
              ]
            : [],
        };
      }
      if (url === "/v4/ledger/categories") {
        return {
          items: [
            { id: "cat_servicos", slug: "servicos", display_name: "Serviços e Utilidades", default_economic_nature: "EXPENSE", is_system: true },
          ],
        };
      }
      if (url === "/v4/ledger/investments") {
        return { items: [] };
      }
      if (url === "/v4/ledger/pluggy/readiness") {
        return {
          contract: "FINANALYTICS_V4_PLUGGY_READINESS.v1",
          live_read_enabled: false,
          simulated_transport_available: true,
          live_sync_available: false,
          credential_custody: { custody_kind: "WINDOWS_DPAPI", configured: null },
          pilot_policy: {
            timeout_seconds: 15,
            max_calls_per_sync: 40,
            max_wall_seconds: 90,
            max_retries: 2,
            max_pages_per_account: 6,
            tx_window_days: 90,
            authorized_resources: ["ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS"],
          },
          investment_coverage_probe_ready: false,
          myprofit_complementary_domains: ["VARIABLE_INCOME_POSITIONS", "COST_BASIS_AND_AVERAGE_PRICE"],
        };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<V4LedgerPage />);
    expect(await screen.findByText(/Conexão simulada/i)).toBeTruthy();

    // 1. Register simulated Nubank connection
    fireEvent.click(screen.getByRole("button", { name: /Conectar Nubank \(simulado\)/i }));
    await waitFor(() => expect(screen.getByRole("button", { name: /^Sincronizar$/i })).toBeTruthy());

    // 2. Trigger simulated sync -> balances & transactions appear
    fireEvent.click(screen.getByRole("button", { name: /^Sincronizar$/i }));
    expect(await screen.findByText("ATELIE SERVICOS LOCAIS")).toBeTruthy();
    expect(screen.getByText(/6\.420,35/)).toBeTruthy();
    expect(screen.getByText(/12\.000,00/)).toBeTruthy();

    expect(screen.getByText("Consumo observado")).toBeTruthy();
    expect(screen.getByText("Inclui cartão pendente de consolidação")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Período"), { target: { value: "2026-12" } });
    fireEvent.click(screen.getByRole("button", { name: "Fluxo de caixa realizado" }));
    expect(screen.getByText("Saídas bancárias liquidadas")).toBeTruthy();

    // 3. Inline override + rule creation
    fireEvent.click(screen.getAllByRole("button", { name: /^Corrigir$/i })[0]);
    fireEvent.change(screen.getByLabelText(/^Categoria$/i), { target: { value: "cat_servicos" } });
    fireEvent.click(screen.getByRole("button", { name: /Salvar e criar regra/i }));

    await waitFor(() => expect(screen.getByText(/Confirmada por você/i)).toBeTruthy());
    expect(screen.getByText(/Serviços e Utilidades/i)).toBeTruthy();

    // 4. Open Parcelas futuras tab -> shows purchase_date separated from occurred_on
    fireEvent.click(screen.getByRole("tab", { name: /Parcelas futuras/i }));
    expect(await screen.findByText("ELETRO CASA ONLINE 2/6")).toBeTruthy();
    expect(screen.getByText(/Fora das despesas realizadas/i)).toBeTruthy();
    expect(screen.getByText("Previsto para 02/2027")).toBeTruthy();
  });

  it("clearly distinguishes LIVE_READ real data from simulated mode and configures DPAPI credentials + live connection", async () => {
    let credsSaved = false;
    let liveRegistered = false;
    let liveSynced = false;

    mockRequestFromAPI.mockImplementation(async (url: string, init?: RequestInit) => {
      if (url === "/v4/ledger/pluggy/readiness") {
        return {
          contract: "FINANALYTICS_V4_PLUGGY_READINESS.v1",
          live_read_enabled: true,
          simulated_transport_available: true,
          live_sync_available: true,
          credential_custody: { custody_kind: "WINDOWS_DPAPI", configured: credsSaved },
          pilot_policy: {
            timeout_seconds: 15,
            max_calls_per_sync: 40,
            max_wall_seconds: 90,
            max_retries: 2,
            max_pages_per_account: 6,
            tx_window_days: 90,
            authorized_resources: ["ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS"],
          },
          investment_coverage_probe_ready: true,
          myprofit_complementary_domains: ["VARIABLE_INCOME_POSITIONS", "COST_BASIS_AND_AVERAGE_PRICE"],
        };
      }
      if (url === "/v4/ledger/pluggy/credentials" && init?.method === "POST") {
        credsSaved = true;
        return { contract: "FINANALYTICS_V4_PLUGGY_CUSTODY.v1", credential_custody: { configured: true } };
      }
      if (url === "/v4/ledger/connections/pluggy-live" && init?.method === "POST") {
        liveRegistered = true;
        return { created: true, connection: { id: "conn-live-1", institution_name: "Nubank" } };
      }
      if (url === "/v4/ledger/connections/conn-live-1/sync?include_investment_probe=true" && init?.method === "POST") {
        liveSynced = true;
        return {
          status: "COMPLETED",
          transport_mode: "LIVE_READ",
          transactions_inserted: 1,
          transactions_replayed: 0,
          balances_inserted: 1,
          error_message: null,
        };
      }
      if (url === "/v4/ledger/overview") {
        return {
          contract: "FINANALYTICS_V4_LEDGER_OVERVIEW.v1",
          governance: {
            feeds_certified_balance_budget_health: false,
            feeds_planning: false,
            authority: liveRegistered ? "V4_OBSERVED_LIVE_READ_CORE" : "V4_OBSERVED_SYNTHETIC_CORE",
            simulated_transport_only: !liveRegistered,
            has_live_data: liveRegistered,
            has_simulated_data: false,
            notice: "Leitura real autorizada Pluggy LIVE_READ.",
          },
          summary: {
            accounts_count: liveSynced ? 1 : 0,
            connections_count: liveRegistered ? 1 : 0,
            transactions_count: liveSynced ? 1 : 0,
            needs_review_count: 0,
            classified_count: liveSynced ? 1 : 0,
            pending_count: 0,
            future_installments_count: 0,
            reconciliation_candidates_count: 0,
            investments_count: 0,
          },
          connections: liveRegistered
            ? [
                {
                  id: "conn-live-1",
                  provider: "PLUGGY",
                  institution_name: "Nubank",
                  connector_kind: "OPEN_FINANCE",
                  transport_mode: "LIVE_READ",
                  consent_state: "ACTIVE",
                  last_synced_at: liveSynced ? "2027-01-02T12:00:00Z" : null,
                  last_sync_status: liveSynced ? "COMPLETED" : null,
                },
              ]
            : [],
          accounts: [],
          balances: [],
          coverage: [],
          investment_probes: liveSynced
            ? [
                {
                  id: "probe-1",
                  connection_id: "conn-live-1",
                  transport_mode: "LIVE_READ",
                  coverage_verdict: "PARTIAL_VARIABLE_INCOME_MISSING",
                  resources_endpoint_state: "UNAVAILABLE_ON_MEUPLUGGY_PROXY",
                  http_calls_used: 3,
                  probed_at: "2027-01-02T12:00:00Z",
                  summary: { observed_types: ["FIXED_INCOME"], total_positions_observed: 2 },
                },
              ]
            : [],
        };
      }
      if (url.startsWith("/v4/ledger/transactions")) return { items: [] };
      if (url === "/v4/ledger/categories") return { items: [] };
      if (url === "/v4/ledger/investments") return { items: [] };
      throw new Error(`Unexpected URL: ${url}`);
    });

    render(<V4LedgerPage />);
    fireEvent.click(await screen.findByRole("button", { name: /Configurar Pluggy/i }));
    expect(await screen.findByText(/Transporte LIVE habilitado/i)).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Client ID"), { target: { value: "demo-client" } });
    fireEvent.change(screen.getByLabelText("Client Secret"), { target: { value: "demo-secret" } });
    fireEvent.click(screen.getByRole("button", { name: /Salvar no cofre local/i }));
    await waitFor(() => expect(screen.getByText(/Cofre DPAPI configurado/i)).toBeTruthy());

    fireEvent.change(screen.getByLabelText("Item ID Nubank"), { target: { value: "item-nubank-live-001" } });
    fireEvent.click(screen.getByRole("button", { name: /Registrar conexão real/i }));
    expect(await screen.findByText(/Dados reais · Pluggy LIVE/i)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /Sincronizar Pluggy/i }));
    await waitFor(() => expect(screen.getByText(/Sincronização real \(Pluggy LIVE\) concluída/i)).toBeTruthy());

    fireEvent.click(screen.getByRole("tab", { name: /Posições observadas/i }));
    expect(await screen.findByText(/Parcial · renda variável ausente na fonte/i)).toBeTruthy();
  });
});
