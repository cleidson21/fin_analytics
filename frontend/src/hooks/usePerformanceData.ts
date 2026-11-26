import { useState, useEffect } from "react";
import { fetchFromAPI } from "@/lib/api";

export interface PerformanceMetrics {
  unrealized_gain: number | null;
  realized_gain: number | null;
  total_gain: number;
  dividends_received: number;
  total_return: number | null;
  unrealized_return_pct: number | null;
  realized_return_pct: number | null;
  total_return_pct: number | null;
  yield_on_cost: number | null;
  cagr: number | null;
  annualized_return_pct: number | null;
  monthly_return_pct: number | null;
  daily_return_pct: number | null;
  mwr: number | null;
  twr: number | null;
}

export interface PerformanceSummary {
  cost_basis: number;
  market_value: number;
  metrics: PerformanceMetrics;
  holding_days: number | null;
}

interface EvolutionSummaryResponse {
  current_wealth: number | null;
  total_invested: number;
  total_dividends: number;
  accumulated_return_pct: number | null;
  yield_on_cost_pct: number | null;
}

let performancePromiseCache: Promise<PerformanceSummary | null> | null = null;
let lastFetchTime = 0;

export async function fetchPerformanceDataShared(): Promise<PerformanceSummary | null> {
  const now = Date.now();
  if (performancePromiseCache && (now - lastFetchTime < 5000)) {
    return performancePromiseCache;
  }
  
  const promise = fetchFromAPI<EvolutionSummaryResponse>("/investments/evolution/summary").then(res => {
    if (!res || res.current_wealth == null) return null;
    return {
      cost_basis: Number(res.total_invested || 0),
      market_value: Number(res.current_wealth || 0),
      holding_days: null,
      metrics: {
        unrealized_gain: Number(res.current_wealth || 0) - Number(res.total_invested || 0),
        realized_gain: null,
        total_gain: Number(res.current_wealth || 0) - Number(res.total_invested || 0) + Number(res.total_dividends || 0),
        dividends_received: Number(res.total_dividends || 0),
        total_return: null,
        unrealized_return_pct: null,
        realized_return_pct: null,
        total_return_pct: res.accumulated_return_pct ?? null,
        yield_on_cost: res.yield_on_cost_pct ?? null,
        cagr: null,
        annualized_return_pct: null,
        monthly_return_pct: null,
        daily_return_pct: null,
        mwr: null,
        twr: null,
      }
    };
  });

  performancePromiseCache = promise;
  lastFetchTime = now;
  
  try {
    const res = await performancePromiseCache;
    return res;
  } catch (err) {
    performancePromiseCache = null;
    throw err;
  }
}

export function usePerformanceData() {
  const [data, setData] = useState<PerformanceSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    let mounted = true;
    async function loadData() {
      setIsLoading(true);
      setIsError(false);
      try {
        const res = await fetchPerformanceDataShared();
        if (!mounted) return;
        if (res) setData(res);
        else setIsError(true);
      } catch {
        if (mounted) setIsError(true);
      } finally {
        if (mounted) setIsLoading(false);
      }
    }
    loadData();
    return () => { mounted = false; };
  }, []);

  return { data, isLoading, isError };
}
