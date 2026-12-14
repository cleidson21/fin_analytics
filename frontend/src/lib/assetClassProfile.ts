/**
 * Adaptive presentation profiles by investment asset class.
 *
 * Governs which sections, indicators, and labels are semantically meaningful
 * for each asset class without inventing financial data, quotes, or tickers.
 */

export type AssetClassCategory =
  | "FII"
  | "STOCK"
  | "ETF"
  | "BDR"
  | "FIXED_INCOME"
  | "TREASURY"
  | "CRYPTO"
  | "OTHER";

export interface AssetClassProfile {
  category: AssetClassCategory;
  label: string;
  shortTag: string;
  accentColor: string;
  accentBg: string;
  isExchangeTraded: boolean;
  supportsMarketQuotes: boolean;
  supportsDividends: boolean;
  supportsFundamentals: boolean;
  quantityLabel: string;
  averagePriceLabel: string;
  preferredIndicatorKeys: readonly string[];
  contractualFields: readonly string[];
}

const PROFILES: Record<AssetClassCategory, AssetClassProfile> = {
  FII: {
    category: "FII",
    label: "Fundo Imobiliário",
    shortTag: "FII",
    accentColor: "#7F77DD",
    accentBg: "rgba(127, 119, 221, 0.14)",
    isExchangeTraded: true,
    supportsMarketQuotes: true,
    supportsDividends: true,
    supportsFundamentals: true,
    quantityLabel: "Cotas",
    averagePriceLabel: "Preço médio",
    preferredIndicatorKeys: [
      "Div. Yield",
      "P/VP",
      "Último Rendimento",
      "Vacância",
      "Valor Patrimonial",
      "Liquidez Diária",
    ],
    contractualFields: [],
  },
  STOCK: {
    category: "STOCK",
    label: "Ação",
    shortTag: "AÇÃO",
    accentColor: "#3B82F6",
    accentBg: "rgba(59, 130, 246, 0.14)",
    isExchangeTraded: true,
    supportsMarketQuotes: true,
    supportsDividends: true,
    supportsFundamentals: true,
    quantityLabel: "Ações",
    averagePriceLabel: "Preço médio",
    preferredIndicatorKeys: [
      "P/L",
      "P/VP",
      "Div. Yield",
      "ROE",
      "EV/EBITDA",
      "Margem Líquida",
      "Dív. Líq./EBITDA",
    ],
    contractualFields: [],
  },
  ETF: {
    category: "ETF",
    label: "ETF",
    shortTag: "ETF",
    accentColor: "#D97706",
    accentBg: "rgba(217, 119, 6, 0.14)",
    isExchangeTraded: true,
    supportsMarketQuotes: true,
    supportsDividends: true,
    supportsFundamentals: true,
    quantityLabel: "Cotas",
    averagePriceLabel: "Preço médio",
    preferredIndicatorKeys: [
      "Taxa de Administração",
      "Div. Yield",
      "Patrimônio",
      "Liquidez Diária",
      "Beta",
    ],
    contractualFields: [],
  },
  BDR: {
    category: "BDR",
    label: "BDR",
    shortTag: "BDR",
    accentColor: "#0EA5E9",
    accentBg: "rgba(14, 165, 233, 0.14)",
    isExchangeTraded: true,
    supportsMarketQuotes: true,
    supportsDividends: true,
    supportsFundamentals: true,
    quantityLabel: "BDRs",
    averagePriceLabel: "Preço médio",
    preferredIndicatorKeys: ["P/L", "Div. Yield", "P/VP", "ROE", "Paridade"],
    contractualFields: [],
  },
  FIXED_INCOME: {
    category: "FIXED_INCOME",
    label: "Renda Fixa",
    shortTag: "RF",
    accentColor: "#10B981",
    accentBg: "rgba(16, 185, 129, 0.14)",
    isExchangeTraded: false,
    supportsMarketQuotes: false,
    supportsDividends: false,
    supportsFundamentals: false,
    quantityLabel: "Títulos",
    averagePriceLabel: "Custo médio registrado",
    preferredIndicatorKeys: [],
    contractualFields: [
      "Instituição emissora",
      "Modalidade",
      "Indexador",
      "Taxa contratada",
      "Data de aplicação",
      "Vencimento",
      "Liquidez",
    ],
  },
  TREASURY: {
    category: "TREASURY",
    label: "Tesouro Direto",
    shortTag: "TD",
    accentColor: "#059669",
    accentBg: "rgba(5, 150, 105, 0.14)",
    isExchangeTraded: false,
    supportsMarketQuotes: false,
    supportsDividends: false,
    supportsFundamentals: false,
    quantityLabel: "Títulos",
    averagePriceLabel: "Custo médio registrado",
    preferredIndicatorKeys: [],
    contractualFields: [
      "Título público",
      "Indexador",
      "Taxa contratada",
      "Data de aplicação",
      "Vencimento",
      "Liquidez",
    ],
  },
  CRYPTO: {
    category: "CRYPTO",
    label: "Criptomoeda",
    shortTag: "CRIPTO",
    accentColor: "#E11D48",
    accentBg: "rgba(225, 29, 72, 0.14)",
    isExchangeTraded: true,
    supportsMarketQuotes: true,
    supportsDividends: false,
    supportsFundamentals: false,
    quantityLabel: "Unidades",
    averagePriceLabel: "Preço médio",
    preferredIndicatorKeys: [],
    contractualFields: [],
  },
  OTHER: {
    category: "OTHER",
    label: "Outro investimento",
    shortTag: "OUTRO",
    accentColor: "#64748B",
    accentBg: "rgba(100, 116, 139, 0.14)",
    isExchangeTraded: false,
    supportsMarketQuotes: false,
    supportsDividends: false,
    supportsFundamentals: false,
    quantityLabel: "Quantidade",
    averagePriceLabel: "Custo médio registrado",
    preferredIndicatorKeys: [],
    contractualFields: ["Instituição", "Modalidade", "Data de aplicação", "Liquidez"],
  },
};

export function resolveAssetClassProfile(
  assetClass: string | null | undefined,
  ticker?: string | null,
  assetSubclass?: string | null,
): AssetClassProfile {
  const cls = (assetClass ?? "").trim().toUpperCase();
  const sub = (assetSubclass ?? "").trim().toUpperCase();
  const name = (ticker ?? "").trim().toUpperCase();

  if (
    cls === "TREASURY" ||
    cls.includes("TESOURO") ||
    sub.includes("TESOURO") ||
    name.includes("TESOURO")
  ) {
    return PROFILES.TREASURY;
  }

  if (cls === "FII" || cls.includes("FII") || cls.includes("IMOBIL")) {
    return PROFILES.FII;
  }

  if (cls === "BDR" || cls.includes("BDR")) {
    return PROFILES.BDR;
  }

  if (cls === "ETF" || cls === "ETF_GLOBAL" || cls.includes("ETF") || cls.includes("GLOBAL")) {
    return PROFILES.ETF;
  }

  if (
    cls === "STOCK" ||
    cls === "STOCKS" ||
    cls.includes("AÇ") ||
    cls.includes("ACAO") ||
    cls.includes("STOCK")
  ) {
    return PROFILES.STOCK;
  }

  if (
    cls === "FIXED_INCOME" ||
    cls.includes("RENDA FIXA") ||
    cls.includes("FIXED") ||
    /\b(CDB|RDB|LCI|LCA|CRI|CRA|DEBENTURE|POUPAN)\b/.test(name)
  ) {
    return PROFILES.FIXED_INCOME;
  }

  if (cls === "CRYPTO" || cls.includes("CRIPTO") || cls.includes("CRYPTO")) {
    return PROFILES.CRYPTO;
  }

  return PROFILES.OTHER;
}

/**
 * Safely decodes URL route segments (e.g. "RDB%20P%C3%B3s%20100%25%20CDI").
 */
export function safeDecodeAssetIdentifier(raw: string | undefined): string {
  if (!raw) return "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export interface QuoteFreshnessView {
  /** Authoritative backend status when supplied; "UNCONFIRMED" when backend does not certify freshness. */
  authority: "BACKEND" | "UNCONFIRMED";
  tone: "positive" | "warning" | "neutral";
  label: string;
}

/**
 * Resolves quote freshness presentation strictly from backend authority when provided.
 * Never promotes an arbitrary calendar-day UI heuristic into a financial freshness contract.
 */
export function resolveQuoteFreshness(
  priceDateIso: string | null | undefined,
  backendFreshness?: string | null,
): QuoteFreshnessView | null {
  const normalized = (backendFreshness ?? "").trim().toUpperCase();
  if (normalized === "FRESH" || normalized === "RECENT") {
    return {
      authority: "BACKEND",
      tone: "positive",
      label: normalized === "FRESH" ? "Atualizada na fonte" : "Recente na fonte",
    };
  }
  if (normalized === "STALE") {
    return {
      authority: "BACKEND",
      tone: "warning",
      label: "Defasada segundo a fonte",
    };
  }
  if (normalized === "UNKNOWN") {
    return {
      authority: "BACKEND",
      tone: "neutral",
      label: "Atualidade não confirmada",
    };
  }
  if (!priceDateIso) return null;
  return {
    authority: "UNCONFIRMED",
    tone: "neutral",
    label: "Atualidade não confirmada pela fonte",
  };
}

/**
 * Orders indicator entries placing class-relevant keys first, preserving all
 * remaining verified indicators without omitting backend-returned metrics.
 */
export function sortIndicatorsForProfile(
  indicators: Record<string, string>,
  profile: AssetClassProfile,
): [string, string][] {
  const entries = Object.entries(indicators);
  if (entries.length === 0) return [];
  const preferredOrder = new Map(
    profile.preferredIndicatorKeys.map((key, index) => [key.toLowerCase(), index]),
  );

  return [...entries].sort(([keyA], [keyB]) => {
    const idxA = preferredOrder.get(keyA.toLowerCase());
    const idxB = preferredOrder.get(keyB.toLowerCase());
    if (idxA !== undefined && idxB !== undefined) return idxA - idxB;
    if (idxA !== undefined) return -1;
    if (idxB !== undefined) return 1;
    return keyA.localeCompare(keyB, "pt-BR");
  });
}
