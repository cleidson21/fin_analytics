// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const authState = vi.hoisted(() => ({
  user: { id: "u1", name: "Titular", email: "t@example.test", role: "USER" },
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

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: (...args: unknown[]) => mockRequestFromAPI(...args),
}));

vi.mock("@/components/wealth/charts/AllocationDonut", () => ({
  AllocationDonut: ({ data }: { data: Array<{ name: string }> }) => (
    <div data-testid="allocation-donut">{data.map((d) => d.name).join(",")}</div>
  ),
}));

vi.mock("@/components/wealth/charts/AllocationTreemap", () => ({
  AllocationTreemap: ({ data }: { data: Array<{ name: string }> }) => (
    <div data-testid="allocation-treemap">{data.map((d) => d.name).join(",")}</div>
  ),
}));

vi.mock("./ManualAllocationSimulator", () => ({
  ManualAllocationSimulator: () => <div data-testid="manual-sim" />,
}));

import AllocationPage from "./page";

const OWNED_ASSETS_FIXTURE = {
  state: "OBSERVED_NOT_CERTIFIED",
  items: [
    {
      identity: {
        asset_id: "asset-kncr",
        source_label: "KNCR11",
        kind: "REPORTED_LISTED_INSTRUMENT",
        asset_class: "FII",
        reported_symbol: "KNCR11",
        public_identity_state: "UNVERIFIED",
      },
      position: {
        quantity: "120.00000000",
        reported_current_value: "12000.00",
        presentation_currency: "BRL",
        reference_date: "2026-12-01",
      },
    },
    {
      identity: {
        asset_id: "asset-btc",
        source_label: "BTC",
        kind: "REPORTED_LISTED_INSTRUMENT",
        asset_class: "CRYPTO",
        reported_symbol: "BTC",
        public_identity_state: "UNVERIFIED",
      },
      position: {
        quantity: "0.01542800",
        reported_current_value: "8000.00",
        presentation_currency: "BRL",
        reference_date: "2026-12-01",
      },
    },
  ],
};

const READINESS_FIXTURE = {
  state: "EVIDENCE_REQUIRED",
  certified_composition_available: false,
  certified_position_total_brl: null,
  reasons: ["POSITION_VALUE_SEMANTICS_NOT_CERTIFIED"],
  aggregate_observation: { reference_month: "2026-11" },
  positions: { snapshot_count: 2, value_present_count: 2, declared_reference_date: "2026-12-01" },
};

const DESIRED_FIXTURE = {
  state: "ACTIVE",
  revision: 2,
  updated_at: "2026-12-01",
  classes: [
    { asset_class: "FII", percent: "50.00" },
    { asset_class: "CRYPTO", percent: "50.00" },
  ],
  recognized_classes: ["FIXED_INCOME", "STOCK", "FII", "CRYPTO"],
};

function setupResponses(compositionPayload: unknown) {
  mockRequestFromAPI.mockImplementation(async (url: string) => {
    if (url.startsWith("/investments/observed-composition")) return compositionPayload;
    if (url.startsWith("/investments/owned-assets")) return OWNED_ASSETS_FIXTURE;
    if (url.startsWith("/investments/portfolio-readiness")) return READINESS_FIXTURE;
    if (url === "/investments/desired-allocation") return DESIRED_FIXTURE;
    if (url === "/investments/desired-allocation/revisions") {
      return { state: "ACTIVE", revisions: [] };
    }
    if (url === "/market/integrations/health") {
      return {
        as_of: "2026-12-21T14:00:00Z",
        persistent_cache_mode: "PROCESS_MEMORY_BOUNDED",
        semantic_policy_version: "data-hub-02.v1",
        summary: {
          total_sources: 2,
          fresh_count: 1,
          stale_count: 0,
          unavailable_count: 0,
          blocked_count: 0,
          on_demand_count: 1,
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
              provider_reported_note: "Sem cabeçalho.",
            },
            retention: {
              rights_state: "AUTHORIZED_PUBLIC_OFFICIAL",
              persistence_allowed: true,
              persisted_entries: 5,
              notes: "Oficial.",
            },
            circuit_state: "CLOSED",
            impediments: [],
            allowed_manual_action: null,
          },
        ],
      };
    }
    throw new Error(`Unexpected URL: ${url}`);
  });
}

describe("AllocationPage observed-composition states & smart quantity formatting", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders AVAILABLE composition with Donut, Treemap, Top positions, indicative comparison, and trimmed quantities", async () => {
    setupResponses({
      state: "AVAILABLE",
      authority: "SOURCE_OBSERVED",
      certified_10_5_b: false,
      reference_date: "2026-12-01",
      currency: "BRL",
      denominator: "COVERED_SOURCE_ROWS_ONLY",
      coverage: { included: 2, source_rows: 2, excluded: 0 },
      observed_subtotal: "20000.00",
      by_class: [
        { asset_class: "FII", value: "12000.00", share_percent: "60.00" },
        { asset_class: "CRYPTO", value: "8000.00", share_percent: "40.00" },
      ],
      top_positions: [
        { asset_id: "asset-kncr", source_label: "KNCR11", asset_class: "FII", value: "12000.00", share_percent: "60.00" },
        { asset_id: "asset-btc", source_label: "BTC", asset_class: "CRYPTO", value: "8000.00", share_percent: "40.00" },
      ],
    });

    render(<AllocationPage />);

    expect(await screen.findByText("Base disponível")).toBeTruthy();
    expect(screen.getByTestId("allocation-donut").textContent).toContain("FIIs");
    expect(screen.getByTestId("allocation-treemap").textContent).toContain("KNCR11");
    expect(screen.getByText("Maiores posições (Top 2)")).toBeTruthy();
    expect(
      await screen.findByText("Comparação indicativa · Informado pelo MyProfit vs. Desejada"),
    ).toBeTruthy();

    // Smart quantity formatting: integer without 8 zeros, crypto precision preserved
    expect(screen.getByText("120")).toBeTruthy();
    expect(screen.getByText("0,015428")).toBeTruthy();
    expect(document.body.textContent).not.toContain("120,00000000");
  });

  it("renders PARTIAL composition with explicit partial-data warning and position coverage", async () => {
    setupResponses({
      state: "PARTIAL",
      authority: "SOURCE_OBSERVED",
      certified_10_5_b: false,
      reference_date: "2026-12-01",
      currency: "BRL",
      coverage: { included: 1, source_rows: 2, excluded: 1 },
      observed_subtotal: "12000.00",
      excluded: [{ source_line_no: 2, reason: "VALUE_OR_CURRENCY_UNPROVEN" }],
      by_class: [{ asset_class: "FII", value: "12000.00", share_percent: "100.00" }],
      top_positions: [
        { asset_id: "asset-kncr", source_label: "KNCR11", asset_class: "FII", value: "12000.00", share_percent: "100.00" },
      ],
    });

    render(<AllocationPage />);

    expect(await screen.findByText("Subtotal parcial informado")).toBeTruthy();
    expect(screen.getAllByText("Dados parciais").length).toBeGreaterThan(0);
    expect(screen.getByText(/1 de 2 posições/i)).toBeTruthy();
    expect(screen.getByText(/não equivale à carteira integral/i)).toBeTruthy();
  });

  it("renders UNAVAILABLE state without charts while keeping registered investments table", async () => {
    setupResponses({
      state: "UNAVAILABLE",
      reason: "NO_HOMOGENEOUS_PRESENTATION_CURRENCY",
      authority: "SOURCE_OBSERVED",
      certified_10_5_b: false,
    });

    render(<AllocationPage />);

    expect(await screen.findByText("Composição informada indisponível")).toBeTruthy();
    expect(screen.getByText(/moedas diferentes sem conversão homogênea/i)).toBeTruthy();
    expect(screen.queryByTestId("allocation-donut")).toBeNull();
    await waitFor(() => expect(screen.getByText("KNCR11")).toBeTruthy());
  });

  it("renders BLOCKED state cleanly with reason", async () => {
    setupResponses({
      state: "BLOCKED",
      reason: "MULTIPLE_PORTFOLIO_SCOPES",
      authority: "SOURCE_OBSERVED",
      certified_10_5_b: false,
    });

    render(<AllocationPage />);

    expect(await screen.findByText("Composição bloqueada neste escopo")).toBeTruthy();
    expect(screen.getByText(/múltiplas contas de carteira/i)).toBeTruthy();
    expect(screen.queryByTestId("allocation-donut")).toBeNull();
  });
});
