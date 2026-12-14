// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { APIRequestError } from "@/lib/api";

const { mockRequestFromAPI, mockBack } = vi.hoisted(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:8082/api/v1");
  return {
    mockRequestFromAPI: vi.fn(),
    mockBack: vi.fn(),
  };
});
let mockTickerParam = "KNCR11";

vi.mock("next/navigation", () => ({
  useParams: () => ({ ticker: mockTickerParam }),
  useRouter: () => ({ back: mockBack, push: vi.fn() }),
}));

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api")>()),
  requestFromAPI: (...args: unknown[]) => mockRequestFromAPI(...args),
}));

import AssetDetailPage from "./page";

function makeFiiPayload() {
  return {
    position: {
      ticker: "KNCR11",
      quantidade: 120,
      preco_medio: 101.5,
      valor_investido: 12180,
      preco_atual: 104.2,
      valor_atual: 12504,
      ganho: 324,
      position_date: "2026-12-02",
      valuation_source: "YFINANCE" as const,
      price_date: "2026-12-10",
      fetched_at: "2026-12-10T14:30:00Z",
      fx_source_ticker: null,
      asset_class: "FII",
      asset_subclass: "Papel",
      peso: 14.8,
    },
    market_data: {
      available: false,
      provider: "Yahoo Finance",
      currency: "BRL",
      history: [],
    },
    indicators: {
      available: true,
      indicators: {
        "P/VP": "1,02",
        "Div. Yield": "11,85%",
        "Último Rendimento": "R$ 1,05",
      },
    },
    dividends: {
      items: [
        { data: "2026-11-14", valor: 126, tipo: "RENDIMENTO" },
        { data: "2026-10-14", valor: 120, tipo: "RENDIMENTO" },
      ],
      kpis: { total: 1480, last_12m: 1480, yield_on_cost_12m_pct: 12.15 },
    },
    timeline: [
      {
        date: "2026-12-02",
        title: "Posição atualizada",
        description: "Importação MyProfit",
        type: "SNAPSHOT",
      },
    ],
  };
}

describe("AssetDetailPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockTickerParam = "KNCR11";
  });

  afterEach(() => {
    cleanup();
  });

  it("renders FII adaptive layout with private position, public quote, indicators, and dividends tab", async () => {
    mockRequestFromAPI.mockResolvedValueOnce(makeFiiPayload());

    render(<AssetDetailPage />);

    expect(await screen.findByRole("heading", { name: "KNCR11" })).toBeTruthy();
    expect(screen.getByText("Fundo Imobiliário")).toBeTruthy();
    expect(screen.getByText("Na carteira")).toBeTruthy();
    expect(screen.getByText("Cotas")).toBeTruthy();
    expect(screen.getByText("Indicadores · Fundo Imobiliário")).toBeTruthy();
    expect(screen.getByText("11,85%")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Atualizar mercado/i })).toBeTruthy();

    fireEvent.click(screen.getByRole("tab", { name: /Proventos/i }));
    expect(screen.getByText("Proventos registrados")).toBeTruthy();
    expect(screen.getAllByText("Rendimento").length).toBeGreaterThan(0);
    expect(screen.getByText("14/11/2026")).toBeTruthy();
  });

  it("renders non-exchange FIXED_INCOME layout without market/quote controls or invented contractual fields", async () => {
    mockTickerParam = encodeURIComponent("RDB Pós 100% CDI");
    mockRequestFromAPI.mockResolvedValueOnce({
      position: {
        ticker: "RDB Pós 100% CDI",
        quantidade: 1,
        preco_medio: 25000,
        valor_investido: 25000,
        preco_atual: null,
        valor_atual: 27840.5,
        ganho: 2840.5,
        position_date: "2026-12-02",
        valuation_source: "GOVERNANCE",
        price_date: null,
        fx_source_ticker: null,
        asset_class: "FIXED_INCOME",
        asset_subclass: "Pós-fixado",
        peso: 32.4,
      },
      market_data: { available: false, history: [] },
      indicators: { available: false, indicators: {} },
      dividends: { items: [], kpis: { total: 0, last_12m: 0, yield_on_cost_12m_pct: null } },
      timeline: [],
    });

    render(<AssetDetailPage />);

    expect(await screen.findByRole("heading", { name: "RDB Pós 100% CDI" })).toBeTruthy();
    expect(screen.getByText(/Instrumento sem negociação em bolsa/i)).toBeTruthy();
    expect(screen.getByText("Características contratuais")).toBeTruthy();
    expect(screen.getByText("Instituição emissora")).toBeTruthy();
    expect(screen.getByText("Vencimento")).toBeTruthy();
    expect(screen.getAllByText("Não informado na fonte").length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: /Atualizar mercado/i })).toBeNull();
    expect(screen.queryByRole("tab", { name: /Proventos/i })).toBeNull();
  });

  it("preserves fundamentals when quote is unavailable", async () => {
    mockTickerParam = "NOQUOTE4";
    mockRequestFromAPI.mockResolvedValueOnce({
      position: {
        ticker: "NOQUOTE4",
        quantidade: 50,
        preco_medio: 30,
        valor_investido: 1500,
        preco_atual: null,
        valor_atual: null,
        ganho: null,
        position_date: "2026-12-02",
        valuation_source: null,
        price_date: null,
        fx_source_ticker: null,
        asset_class: "STOCK",
        asset_subclass: "",
        peso: 2.1,
      },
      market_data: { available: false, history: [] },
      indicators: {
        available: true,
        indicators: { "P/L": "6,4", ROE: "19,2%" },
      },
      dividends: { items: [], kpis: { total: 0, last_12m: 0, yield_on_cost_12m_pct: null } },
      timeline: [],
    });

    render(<AssetDetailPage />);

    expect(await screen.findByRole("heading", { name: "NOQUOTE4" })).toBeTruthy();
    expect(screen.getByText("Cotação indisponível")).toBeTruthy();
    expect(screen.getByText("Fundamentos disponíveis sem cotação")).toBeTruthy();
    expect(screen.getByText("6,4")).toBeTruthy();
    expect(screen.getByText("19,2%")).toBeTruthy();
  });

  it("respects backend freshness authority instead of inventing a 7-day UI rule", async () => {
    mockTickerParam = "PETR4";
    mockRequestFromAPI.mockResolvedValueOnce({
      ...makeFiiPayload(),
      position: {
        ...makeFiiPayload().position,
        ticker: "PETR4",
        asset_class: "STOCK",
        price_date: "2026-09-15",
        price_freshness: "STALE",
      },
    });

    render(<AssetDetailPage />);

    expect(await screen.findByText(/Defasada segundo a fonte/i)).toBeTruthy();
    expect(screen.getByText(/em 15\/09\/2026/i)).toBeTruthy();
  });

  it("renders clean 404 state for nonexistent asset", async () => {
    mockTickerParam = "INEXIST99";
    mockRequestFromAPI.mockRejectedValueOnce(
      new APIRequestError(404, "/investments/asset/INEXIST99"),
    );

    render(<AssetDetailPage />);

    expect(await screen.findByText("INEXIST99 — Ativo não encontrado")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Ver posições" }).getAttribute("href")).toBe(
      "/wealth/allocation",
    );
  });

  it("renders honest missing-private-position state when quantity and invested value are zero", async () => {
    mockTickerParam = "ITUB4";
    const payload = makeFiiPayload();
    payload.position.ticker = "ITUB4";
    payload.position.asset_class = "STOCK";
    payload.position.quantidade = 0;
    payload.position.valor_investido = 0;
    mockRequestFromAPI.mockResolvedValueOnce(payload);

    render(<AssetDetailPage />);

    await waitFor(() => {
      expect(screen.getByText("Sem posição ativa")).toBeTruthy();
    });
    expect(screen.getByText("Sem posição privada ativa")).toBeTruthy();
  });
});
