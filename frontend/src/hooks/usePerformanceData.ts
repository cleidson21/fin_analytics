import { useState, useEffect } from "react";
import { readEvolutionSummary } from "./evolutionReadModel";

export interface PerformanceMetrics {
  unrealized_gain: number | null;
  realized_gain: number | null;
  total_gain: number | null;
  dividends_received: number | null;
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
  cost_basis: number | null;
  market_value: number | null;
  reference_month: string | null;
  metrics: PerformanceMetrics;
  holding_days: number | null;
}

export async function fetchPerformanceDataShared(): Promise<PerformanceSummary | null> {
  const res = await readEvolutionSummary();
  if (!res) return null;
  return {
      // Net purchases minus sales is a cash-flow approximation, not cost basis.
      cost_basis: null,
      market_value: res.current_wealth,
      reference_month: res.reference_month,
      holding_days: null,
      metrics: {
        unrealized_gain: null,
        realized_gain: null,
        total_gain: null,
        dividends_received: res.total_dividends,
        total_return: null,
        unrealized_return_pct: null,
        realized_return_pct: null,
        // Provider-reported evolution is not certified portfolio performance.
        total_return_pct: null,
        yield_on_cost: res.yield_on_cost_pct ?? null,
        cagr: null,
        annualized_return_pct: null,
        monthly_return_pct: null,
        daily_return_pct: null,
        mwr: null,
        twr: null,
      }
  };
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
