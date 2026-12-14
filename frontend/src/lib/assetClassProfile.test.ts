import { describe, expect, it } from "vitest";

import {
  resolveAssetClassProfile,
  resolveQuoteFreshness,
  safeDecodeAssetIdentifier,
  sortIndicatorsForProfile,
} from "./assetClassProfile";

describe("assetClassProfile", () => {
  it("resolves all 8 asset classes with appropriate capabilities", () => {
    const fii = resolveAssetClassProfile("FII", "KNCR11");
    expect(fii.category).toBe("FII");
    expect(fii.supportsMarketQuotes).toBe(true);
    expect(fii.supportsDividends).toBe(true);
    expect(fii.supportsFundamentals).toBe(true);
    expect(fii.quantityLabel).toBe("Cotas");

    const stock = resolveAssetClassProfile("STOCK", "PETR4");
    expect(stock.category).toBe("STOCK");
    expect(stock.quantityLabel).toBe("Ações");

    const etf = resolveAssetClassProfile("ETF_GLOBAL", "IVVB11");
    expect(etf.category).toBe("ETF");
    expect(etf.supportsMarketQuotes).toBe(true);

    const bdr = resolveAssetClassProfile("BDR", "AAPL34");
    expect(bdr.category).toBe("BDR");
    expect(bdr.quantityLabel).toBe("BDRs");

    const fixedIncome = resolveAssetClassProfile("FIXED_INCOME", "RDB Pós 100% CDI");
    expect(fixedIncome.category).toBe("FIXED_INCOME");
    expect(fixedIncome.isExchangeTraded).toBe(false);
    expect(fixedIncome.supportsMarketQuotes).toBe(false);
    expect(fixedIncome.supportsFundamentals).toBe(false);
    expect(fixedIncome.contractualFields).toContain("Indexador");
    expect(fixedIncome.contractualFields).toContain("Vencimento");

    const treasury = resolveAssetClassProfile("FIXED_INCOME", "Tesouro Selic 2029");
    expect(treasury.category).toBe("TREASURY");
    expect(treasury.supportsMarketQuotes).toBe(false);
    expect(treasury.contractualFields).toContain("Título público");

    const crypto = resolveAssetClassProfile("CRYPTO", "BTC");
    expect(crypto.category).toBe("CRYPTO");
    expect(crypto.supportsMarketQuotes).toBe(true);
    expect(crypto.supportsDividends).toBe(false);
    expect(crypto.supportsFundamentals).toBe(false);

    const other = resolveAssetClassProfile("OTHER", "Fundo Exclusivo");
    expect(other.category).toBe("OTHER");
    expect(other.supportsMarketQuotes).toBe(false);
  });

  it("defers quote freshness to backend authority without promoting a 7-day UI rule to contract", () => {
    expect(resolveQuoteFreshness("2026-12-09", "FRESH")).toEqual({
      authority: "BACKEND",
      tone: "positive",
      label: "Atualizada na fonte",
    });
    expect(resolveQuoteFreshness("2026-10-01", "STALE")).toEqual({
      authority: "BACKEND",
      tone: "warning",
      label: "Defasada segundo a fonte",
    });
    expect(resolveQuoteFreshness("2026-10-01", "UNKNOWN")).toEqual({
      authority: "BACKEND",
      tone: "neutral",
      label: "Atualidade não confirmada",
    });
    expect(resolveQuoteFreshness("2026-10-01", null)).toEqual({
      authority: "UNCONFIRMED",
      tone: "neutral",
      label: "Atualidade não confirmada pela fonte",
    });
    expect(resolveQuoteFreshness(null, null)).toBeNull();
  });

  it("safely decodes encoded non-ticker asset names", () => {
    expect(safeDecodeAssetIdentifier("RDB%20P%C3%B3s%20100%25%20CDI")).toBe("RDB Pós 100% CDI");
    expect(safeDecodeAssetIdentifier("KNCR11")).toBe("KNCR11");
    expect(safeDecodeAssetIdentifier("100%CDI")).toBe("100%CDI");
  });

  it("orders indicators prioritizing class-preferred keys", () => {
    const fii = resolveAssetClassProfile("FII", "KNCR11");
    const sorted = sortIndicatorsForProfile(
      {
        "Vacância": "0,0%",
        "Outro Indicador": "12",
        "P/VP": "1,02",
        "Div. Yield": "11,4%",
      },
      fii,
    );
    expect(sorted.map(([k]) => k)).toEqual([
      "Div. Yield",
      "P/VP",
      "Vacância",
      "Outro Indicador",
    ]);
  });
});
