// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { APIRequestError } from "@/lib/api";

const { mockRequestFromAPI, mockBack } = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8082/api/v1");
  return {
    mockRequestFromAPI: vi.fn(),
    mockBack: vi.fn(),
  };
});

let mockAssetIdParam = "11111111-1111-4111-8111-111111111111";

vi.mock("next/navigation", () => ({
  useParams: () => ({ assetId: mockAssetIdParam }),
  useRouter: () => ({ back: mockBack, push: vi.fn() }),
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: (...args: unknown[]) => mockRequestFromAPI(...args),
}));

import OwnedAssetDetailPage from "./page";

describe("OwnedAssetDetailPage (/wealth/assets/[assetId])", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockAssetIdParam = "11111111-1111-4111-8111-111111111111";
  });

  afterEach(() => {
    cleanup();
  });

  it("renders PRODUCT_WITHOUT_CERTIFIED_TICKER by stable UUID without market buttons or invented contractual terms", async () => {
    mockRequestFromAPI.mockResolvedValueOnce({
      state: "OBSERVED_NOT_CERTIFIED",
      coverage: "OWNED_SCOPE_ONLY; POSITION_VALUATION_UNCERTIFIED",
      portfolio_readiness: {
        state: "EVIDENCE_REQUIRED",
        reasons: ["CUSTODY_NOT_CERTIFIED"],
      },
      identity: {
        asset_id: "11111111-1111-4111-8111-111111111111",
        kind: "PRODUCT_WITHOUT_CERTIFIED_TICKER",
        source_label: "RDB Pós 100% CDI",
        reported_symbol: null,
        market: null,
        issuer: null,
        public_identity_state: "UNVERIFIED",
        asset_class: "FIXED_INCOME",
        asset_class_source: "MYPROFIT_ATIVOS",
      },
      position: {
        quantity: "1",
        average_purchase_price: "35000.00",
        reported_current_value: "38920.40",
        value_status: "LEGACY_SEMANTICS_UNVERIFIED",
        reference_date: "2026-12-02",
        reference_date_status: "DECLARED_OR_IMPORTED_NOT_CERTIFIED",
        custody: null,
        custody_status: "NOT_CERTIFIED",
        native_currency: null,
        presentation_currency: null,
        source: "MYPROFIT_ATIVOS",
        run_id: "run-1",
      },
    });

    render(<OwnedAssetDetailPage />);

    expect(await screen.findByRole("heading", { name: "RDB Pós 100% CDI" })).toBeTruthy();
    expect(screen.getByText("Informado pela fonte")).toBeTruthy();
    expect(screen.getByText("Valor informado pela fonte")).toBeTruthy();
    expect(screen.getByText("38.920,40")).toBeTruthy();
    expect(screen.getByText("Características contratuais")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Consultar referência pública/i })).toBeNull();

    // Provenance tab exposes stable UUID
    fireEvent.click(screen.getByRole("tab", { name: /Proveniência/i }));
    expect(screen.getByText("11111111-1111-4111-8111-111111111111")).toBeTruthy();
  });

  it("renders REPORTED_LISTED_INSTRUMENT with explicit separation from public market reference", async () => {
    mockAssetIdParam = "22222222-2222-4222-8222-222222222222";
    mockRequestFromAPI.mockResolvedValueOnce({
      state: "OBSERVED_NOT_CERTIFIED",
      coverage: "OWNED_SCOPE_ONLY; POSITION_VALUATION_UNCERTIFIED",
      portfolio_readiness: { state: "EVIDENCE_REQUIRED", reasons: [] },
      identity: {
        asset_id: "22222222-2222-4222-8222-222222222222",
        kind: "REPORTED_LISTED_INSTRUMENT",
        source_label: "KNCR11",
        reported_symbol: "KNCR11",
        market: null,
        issuer: null,
        public_identity_state: "UNVERIFIED",
        asset_class: "FII",
        asset_class_source: "MYPROFIT_ATIVOS",
      },
      position: {
        quantity: "180",
        average_purchase_price: "100.85",
        reported_current_value: "18756.00",
        value_status: "LEGACY_SEMANTICS_UNVERIFIED",
        reference_date: "2026-12-02",
        reference_date_status: "DECLARED_OR_IMPORTED_NOT_CERTIFIED",
        custody: null,
        custody_status: "NOT_CERTIFIED",
        native_currency: null,
        presentation_currency: null,
        source: "MYPROFIT_ATIVOS",
        run_id: "run-1",
      },
    });

    render(<OwnedAssetDetailPage />);

    expect(await screen.findByRole("heading", { name: "KNCR11" })).toBeTruthy();
    expect(screen.getByText("Mercado público (referência separada)")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Consultar referência pública/i })).toBeTruthy();
  });

  it.each([
    [401, undefined, "Sessão necessária"],
    [403, "PORTFOLIO_SCOPE_UNAUTHORIZED_OR_UNAVAILABLE", "Escopo da carteira indisponível ou não autorizado"],
    [404, "OWNED_ASSET_NOT_FOUND", "Ativo não encontrado na carteira"],
    [422, "ASSET_ID_INVALID", "Identificador de ativo inválido"],
  ] as const)("handles HTTP %s explicitly", async (status, code, expectedTitle) => {
    mockRequestFromAPI.mockRejectedValueOnce(
      new APIRequestError(status, `/investments/owned-assets/${mockAssetIdParam}`, code),
    );

    render(<OwnedAssetDetailPage />);
    expect(await screen.findByText(expectedTitle)).toBeTruthy();
  });
});
