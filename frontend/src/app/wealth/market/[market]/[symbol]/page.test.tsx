// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { APIRequestError } from "@/lib/api";

const { mockRequestFromAPI, mockBack } = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8082/api/v1");
  return { mockRequestFromAPI: vi.fn(), mockBack: vi.fn() };
});

let mockParams = { market: "B3", symbol: "PETR4" };

vi.mock("next/navigation", () => ({
  useParams: () => mockParams,
  useRouter: () => ({ back: mockBack, push: vi.fn() }),
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: (...args: unknown[]) => mockRequestFromAPI(...args),
}));

import PublicAssetPage from "./page";

describe("PublicAssetPage (/wealth/market/[market]/[symbol])", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockParams = { market: "B3", symbol: "PETR4" };
  });

  afterEach(() => {
    cleanup();
  });

  it("renders adjusted historical close clearly separated from current quote, fundamentals, and private position", async () => {
    mockRequestFromAPI.mockResolvedValueOnce({
      contract: "PUBLIC_ASSET_R3_G.v1",
      identity: { market: "B3", symbol: "PETR4", state: "ADMITTED_FOR_BRAPI_ADJUSTED_CLOSE" },
      quote: { state: "NOT_ADMITTED", value: null, reason: "CURRENT_QUOTE_FIELD_NOT_ADMITTED" },
      history: {
        state: "OBSERVED",
        provider_state: "AVAILABLE",
        reason: null,
        period: "3mo",
        price_basis: "ADJUSTED",
        currency: "BRL",
        last_observed: { date: "2026-12-08", adjusted_close: "37.85", currency: "BRL", source: "BRAPI_FREE" },
        points: [
          { date: "2026-11-08", adjusted_close: "36.20" },
          { date: "2026-12-08", adjusted_close: "37.85" },
        ],
        observed_sessions: 2,
        known_gaps: 0,
        coverage: "OBSERVED_SESSIONS_ONLY",
        freshness: "UNKNOWN",
        freshness_reason: "TRADING_CALENDAR_NOT_CERTIFIED",
        acquisition_health: "UNKNOWN",
      },
      technical: {
        indicators: [{ key: "RSI14", label: "RSI 14", state: "AVAILABLE", value: "58.40", unit: null }],
      },
      fundamentals: { state: "NOT_LINKED", reason: "POINT_IN_TIME_ISSUER_LINK_NOT_CERTIFIED" },
      private_position: { state: "NOT_INCLUDED", reason: "PUBLIC_READ_INDEPENDENT_OF_PORTFOLIO" },
      provenance: { provider: "BRAPI_FREE", attribution: "brapi.dev", observation_source: "BRAPI_FREE", acquired_at: "2026-12-10T10:00:00Z" },
      portfolio_valuation_authority: false,
    });

    render(<PublicAssetPage />);

    expect(await screen.findByRole("heading", { name: "PETR4" })).toBeTruthy();
    expect(screen.getByText("R$ 37,85")).toBeTruthy();
    expect(screen.getByText("Não disponível")).toBeTruthy();
    expect(screen.getByText("Não vinculados")).toBeTruthy();
    expect(screen.getByText("Não incluída")).toBeTruthy();
    expect(screen.getByText("58,40")).toBeTruthy();
  });

  it("handles 404 PUBLIC_INSTRUMENT_NOT_ADMITTED without admitting rejected symbols", async () => {
    mockParams = { market: "B3", symbol: "UNADMIT4" };
    mockRequestFromAPI.mockRejectedValueOnce(
      new APIRequestError(404, "/market/assets/B3/UNADMIT4", "PUBLIC_INSTRUMENT_NOT_ADMITTED"),
    );

    render(<PublicAssetPage />);

    expect(await screen.findByText("B3:UNADMIT4 — Instrumento não admitido nesta fonte")).toBeTruthy();
  });
});
