import { requestFromAPI } from "@/lib/api";

export interface PublicAssetPoint {
  date: string;
  adjusted_close: string;
  currency?: string | null;
  source?: string | null;
  acquired_at?: string | null;
}

export interface PublicAssetTechnicalIndicator {
  key: string;
  label?: string;
  state: string;
  value?: string | null;
  unit?: string | null;
  reason?: string | null;
}

export interface PublicAssetResponse {
  contract: string;
  identity: {
    market: string;
    symbol: string;
    state: string;
  };
  quote: {
    state: string;
    value: string | null;
    reason: string | null;
  };
  history: {
    state: "OBSERVED" | "UNAVAILABLE" | string;
    provider_state: string;
    reason: string | null;
    period: string;
    price_basis: string;
    currency: string | null;
    last_observed: {
      date: string;
      adjusted_close: string;
      currency?: string | null;
      source?: string | null;
      acquired_at?: string | null;
    } | null;
    points: PublicAssetPoint[];
    observed_sessions: number;
    known_gaps: number;
    coverage: string;
    freshness: string;
    freshness_reason: string | null;
    acquisition_health: string;
  };
  technical: {
    indicators: PublicAssetTechnicalIndicator[];
  };
  fundamentals: {
    state: string;
    reason: string | null;
  };
  private_position: {
    state: string;
    reason: string | null;
  };
  provenance: {
    provider: string;
    attribution: string;
    observation_source: string | null;
    acquired_at: string | null;
  };
  portfolio_valuation_authority: boolean;
}

export function buildPublicAssetHref(market: string, symbol: string): string {
  return `/wealth/market/${encodeURIComponent(market)}/${encodeURIComponent(symbol)}`;
}

export function fetchPublicAsset(
  market: string,
  symbol: string,
  options?: { period?: "1mo" | "3mo"; refresh?: boolean; signal?: AbortSignal },
): Promise<PublicAssetResponse> {
  const params = new URLSearchParams();
  params.set("period", options?.period ?? "3mo");
  if (options?.refresh) params.set("refresh", "true");
  return requestFromAPI<PublicAssetResponse>(
    `/market/assets/${encodeURIComponent(market)}/${encodeURIComponent(symbol)}?${params.toString()}`,
    { signal: options?.signal },
  );
}
