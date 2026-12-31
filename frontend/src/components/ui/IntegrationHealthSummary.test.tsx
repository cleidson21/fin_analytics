// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const authState = vi.hoisted(() => ({
  user: { id: "u1", name: "Titular", email: "titular@example.test", role: "USER" },
  token: "tok-1",
}));

const mockRequestFromAPI = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8000/api/v1");
  return vi.fn();
});

vi.mock("@/contexts/AuthContext", () => ({
  useAuth: () => authState,
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: (...args: unknown[]) => mockRequestFromAPI(...args),
}));

import {
  IntegrationHealthSummary,
  type MarketIntegrationsHealthResponse,
} from "./IntegrationHealthSummary";

const HEALTH_FIXTURE: MarketIntegrationsHealthResponse = {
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
        locally_observed_used: 2,
        locally_observed_limit: 60,
        locally_observed_window_seconds: 3600,
        provider_reported_remaining: null,
        provider_reported_limit: null,
        provider_reported_reset_at: null,
        provider_reported_note: "Sem cabeçalho de franquia",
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
    {
      source_id: "BRAPI",
      label: "brapi.dev (B3)",
      semantic_categories: ["ADJUSTED_QUOTE"],
      last_updated_at: null,
      freshness_state: "NOT_PROBED",
      availability_state: "ON_DEMAND",
      coverage_summary: "4 símbolos B3 admitidos",
      quota: {
        locally_observed_used: 1,
        locally_observed_limit: 12,
        locally_observed_window_seconds: 86400,
        provider_reported_remaining: null,
        provider_reported_limit: null,
        provider_reported_reset_at: null,
        provider_reported_note: "Contador local não mede franquia real.",
      },
      retention: {
        rights_state: "PENDING_TERMS_VERIFICATION",
        persistence_allowed: false,
        persisted_entries: 0,
        notes: "Retenção persistente bloqueada até confirmação dos termos.",
      },
      circuit_state: "CLOSED",
      impediments: ["Retenção persistente desativada até confirmação formal dos termos da brapi.dev."],
      allowed_manual_action: {
        action: "PROBE_BRAPI_CREDENTIAL",
        label: "Testar credencial brapi",
        target_route: "/settings",
        enabled: true,
      },
    },
  ],
};

describe("IntegrationHealthSummary", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockRequestFromAPI.mockResolvedValue(HEALTH_FIXTURE);
  });

  afterEach(() => {
    cleanup();
  });

  it("renders compact expandable strip separating local observed quota from provider balance", async () => {
    render(<IntegrationHealthSummary variant="compact" />);

    expect(await screen.findByText("Saúde das fontes de mercado")).toBeTruthy();
    expect(screen.getByText("BCB · Atualizado")).toBeTruthy();
    expect(screen.getByText("brapi · Sob demanda")).toBeTruthy();

    // Expand details
    fireEvent.click(screen.getByRole("button", { name: /Detalhes/i }));
    expect(screen.getByText("5/5 séries oficiais atualizadas")).toBeTruthy();
    expect(screen.getAllByText("Não informada pelo fornecedor").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Somente memória · termos pendentes")).toBeTruthy();
    expect(screen.getByText("Persistência autorizada")).toBeTruthy();
  });

  it("renders detailed card in settings with summary counts, impediments, and allowed manual action", async () => {
    render(<IntegrationHealthSummary variant="detailed" />);

    expect(await screen.findByText("Banco Central (SGS)")).toBeTruthy();
    expect(screen.getByText("brapi.dev (B3)")).toBeTruthy();
    expect(
      screen.getByText(
        "• Retenção persistente desativada até confirmação formal dos termos da brapi.dev.",
      ),
    ).toBeTruthy();
    expect(screen.getByRole("link", { name: /Atualizar séries BCB/i })).toBeTruthy();
  });

  it("degrades honestly when health endpoint fails", async () => {
    mockRequestFromAPI.mockRejectedValueOnce(new Error("offline"));
    render(<IntegrationHealthSummary variant="compact" />);

    expect(
      await screen.findByText("Diagnóstico de fontes públicas indisponível nesta sessão."),
    ).toBeTruthy();
  });
});
