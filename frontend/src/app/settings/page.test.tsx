// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const authState = vi.hoisted(() => ({
  user: { id: "u1", name: "Titular", email: "titular@example.test", role: "USER" },
  token: "tok-1",
  login: vi.fn(),
  logout: vi.fn(),
  isLoading: false,
}));

const mockRequestFromAPI = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000/api/v1");
  return vi.fn();
});

vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => authState,
}));

vi.mock("@/components/layout/PageLayout", () => ({
  PageLayout: ({ title, children }: { title: string; children: React.ReactNode }) => (
    <main>
      <h1>{title}</h1>
      {children}
    </main>
  ),
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: (...args: unknown[]) => mockRequestFromAPI(...args),
}));

import SettingsPage from "./page";

const OPS_STATUS = {
  session: "AUTHENTICATED",
  certificate: {
    state: "VALID",
    expires_at: "2027-12-31T23:59:59Z",
    days_remaining: 380,
    expiry_attention: false,
  },
  wealth_authorization: {
    enabled: false,
    state: "DISABLED_LEGACY_FALLBACK",
    expires_at: null,
    days_remaining: null,
    expiry_attention: false,
    capabilities: [],
  },
  ai_runtime: {
    execution_policy: "LIVE_GATED",
    deterministic_state: "IMPLEMENTED_NOT_PROBED",
    ollama_state: "SUSPENDED_NOT_PROBED",
    remote_consent_state: "NOT_EVALUATED",
  },
  database: {
    schema_version: "20261201_01",
    quick_check: null,
    check_kind: "NOT_RUN_LIGHT_STATUS",
  },
  services: { backend: "OK", frontend: "OK" },
  providers: {
    BCB_SGS: "ADMITTED_NOT_PROBED",
    CVM: "ADMITTED_NOT_PROBED",
    brapi: "ABSENT",
    yfinance: "LEGACY_NOT_PROBED",
  },
  backups: { state: "MANUAL_INVENTORY_AVAILABLE_ON_REQUEST" },
  evaluated_at: "2026-12-13T10:00:00Z",
};

const DB_LIGHT = {
  schema_version: "20261201_01",
  available_revisions: ["20261201_01"],
  database_file_bytes: 2_097_152,
  wal_file_bytes: null,
  journal_mode: "wal",
  quick_check: null,
  foreign_key_issues: null,
  check_kind: "NOT_RUN_LIGHT_DIAGNOSTIC",
  owned_import_runs: 7,
  backups: { state: "MANUAL_INVENTORY_AVAILABLE_ON_REQUEST", paths_disclosed: false },
  evaluated_at: "2026-12-13T10:00:00Z",
};

const DB_DEEP = {
  ...DB_LIGHT,
  quick_check: "ok",
  foreign_key_issues: 0,
  check_kind: "READ_ONLY_QUICK_CHECK_AND_FOREIGN_KEYS",
};

describe("SettingsPage redesigned 4-tab layout and honest contracts", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.history.replaceState({}, "", "/settings");
    mockRequestFromAPI.mockImplementation(async (url: string) => {
      if (url === "/operations/status") return OPS_STATUS;
      if (url === "/auth/password-change/availability") return { available: true };
      if (url === "/operations/database") return DB_LIGHT;
      if (url === "/operations/database?deep=true") return DB_DEEP;
      if (url === "/operations/backups") {
        return { state: "NO_RECOGNIZED_BACKUPS", paths_disclosed: false, backups: [] };
      }
      if (url === "/market/integrations/health") {
        return {
          as_of: "2026-12-21T14:00:00Z",
          persistent_cache_mode: "PROCESS_MEMORY_BOUNDED",
          semantic_policy_version: "data-hub-02.v1",
          summary: {
            total_sources: 4,
            fresh_count: 1,
            stale_count: 0,
            unavailable_count: 0,
            blocked_count: 0,
            on_demand_count: 3,
          },
          sources: [
            {
              source_id: "BCB_SGS",
              label: "Banco Central (SGS)",
              semantic_categories: ["MACRO_INDICATOR"],
              last_updated_at: "2026-12-21T12:00:00Z",
              freshness_state: "FRESH",
              availability_state: "AVAILABLE",
              coverage_summary: "5/5 séries oficiais atualizadas",
              quota: {
                locally_observed_used: 1,
                locally_observed_limit: 60,
                locally_observed_window_seconds: 3600,
                provider_reported_remaining: null,
                provider_reported_limit: null,
                provider_reported_reset_at: null,
                provider_reported_note: "Sem cabeçalho oficial.",
              },
              retention: {
                rights_state: "AUTHORIZED_PUBLIC_OFFICIAL",
                persistence_allowed: true,
                persisted_entries: 5,
                notes: "Dados públicos oficiais.",
              },
              circuit_state: "CLOSED",
              impediments: [],
              allowed_manual_action: {
                action: "REFRESH_BCB_SERIES",
                label: "Atualizar séries BCB",
                target_route: "/wealth/market",
                enabled: true,
              },
            },
          ],
        };
      }
      if (url === "/operations/ai/probe-local") {
        return {
          probe_state: "SERVICE_FOUND_MODELS_IDENTIFIED",
          execution_policy_state: "EXECUTION_SUSPENDED",
          service_version: "0.40.6",
          models: [{ model_id: "qwen3.5:4b-q4_K_M" }],
          model_count: 1,
          priority_model: {
            id: "qwen3.5:4b",
            label: "Qwen 3.5 4B",
            detected: true,
            matched_model_id: "qwen3.5:4b-q4_K_M",
          },
          redirect_blocked: false,
          inference_executed: false,
          reason: null,
          probed_at: "2026-12-14T21:30:00Z",
        };
      }
      throw new Error(`Unexpected URL: ${url}`);
    });
  });

  afterEach(() => {
    cleanup();
  });

  it("renders human-readable certificate validity, Eye/EyeOff password toggles, and no fake 2FA", async () => {
    render(<SettingsPage />);

    expect(await screen.findByText("Acesso autorizado até 31/12/2027")).toBeTruthy();
    expect(
      screen.getByText(
        "Investimentos · Escopo independente desativado (usando autorização local principal)",
      ),
    ).toBeTruthy();
    expect(document.body.textContent).not.toContain("Autenticação de dois fatores");
    expect(document.body.textContent).not.toContain("Em breve");

    // Password input toggle switches type without submitting form
    const currentInput = (await screen.findByLabelText("Senha atual")) as HTMLInputElement;
    expect(currentInput.type).toBe("password");
    const toggleBtn = screen.getByRole("button", { name: "Mostrar senha atual" });
    fireEvent.click(toggleBtn);
    expect(currentInput.type).toBe("text");
  });

  it("displays honest integration states without probing external APIs or exposing secrets", async () => {
    render(<SettingsPage />);

    fireEvent.click(screen.getByRole("tab", { name: "Integrações" }));

    expect(await screen.findByText("Pierre Finance (Open Finance)")).toBeTruthy();
    expect(screen.getByText("MyProfit")).toBeTruthy();
    expect(screen.getByText("brapi (Mercado brasileiro)")).toBeTruthy();
    expect(screen.getByText("Não configurada")).toBeTruthy();
    expect(screen.getByText("Legada · uso restrito")).toBeTruthy();
    expect(
      await screen.findByText("Saúde, frescor e retenção das integrações de mercado"),
    ).toBeTruthy();
    expect(await screen.findByText("5/5 séries oficiais atualizadas")).toBeTruthy();
  });

  it("displays honest AI governance states matching exact backend ai_runtime contract", async () => {
    render(<SettingsPage />);

    fireEvent.click(screen.getByRole("tab", { name: "Inteligência Artificial" }));

    expect((await screen.findAllByText("Execução generativa bloqueada")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Implementada (não sondada)")).toBeTruthy();
    expect(screen.getByText("Suspensa (não sondada)")).toBeTruthy();
    expect(screen.getByText("Estados operacionais consolidados")).toBeTruthy();
    expect(screen.getByText(/Inferência bloqueada \(R4\)/i)).toBeTruthy();
    expect(screen.getByText("Não avaliado · bloqueado")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Verificar disponibilidade local" }));
    expect(
      (await screen.findAllByText("Serviço encontrado · modelos identificados")).length,
    ).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Execução suspensa")).toBeTruthy();
    expect(screen.getByText("Qwen 3.5 4B: detectado (qwen3.5:4b-q4_K_M)")).toBeTruthy();
  });

  it("never shows unexecuted lightweight diagnostic as OK and runs deep verification on explicit click", async () => {
    render(<SettingsPage />);

    fireEvent.click(screen.getByRole("tab", { name: "Dados e operações" }));

    expect(await screen.findByText("Não executada")).toBeTruthy();
    expect(screen.getByText("Não verificada")).toBeTruthy();
    expect(screen.getByText("Diagnóstico leve (integridade não executada)")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Executar verificação profunda" }));

    await waitFor(() => {
      expect(mockRequestFromAPI).toHaveBeenCalledWith(
        "/operations/database?deep=true",
        expect.anything(),
      );
      expect(screen.getByText("OK")).toBeTruthy();
      expect(screen.getByText("Sem violações detectadas")).toBeTruthy();
    });
  });
});
