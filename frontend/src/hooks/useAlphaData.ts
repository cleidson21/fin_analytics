import { useState, useEffect } from "react";
import { readEvolutionHistory, readEvolutionSummary, presentEvolutionSummary,
  type PortfolioEvolutionPoint, type PortfolioEvolutionSummary } from "./evolutionReadModel";

export function useAlphaData(period: string) {
  const [history, setHistory] = useState<PortfolioEvolutionPoint[]>([]);
  const [summary, setSummary] = useState<PortfolioEvolutionSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    let mounted = true;
    async function loadData() {
      setIsLoading(true);
      setIsError(false);
      try {
        const [summaryRes, historyRes] = await Promise.all([readEvolutionSummary(), readEvolutionHistory()]);

        if (!mounted) return;
        if (summaryRes && historyRes) {
          setHistory(historyRes);
          setSummary(presentEvolutionSummary(summaryRes));
        } else {
          setIsError(true);
        }
      } catch {
        if (mounted) setIsError(true);
      } finally {
        if (mounted) setIsLoading(false);
      }
    }
    loadData();
    return () => { mounted = false; };
  }, []);

  const monthIndex = (month: string) => Number(month.slice(0, 4)) * 12 + Number(month.slice(5, 7)) - 1;
  const lastMonth = history.length ? monthIndex(history[history.length - 1].month) : null;
  const lengths: Record<string, number> = { "3M": 3, "6M": 6, "1A": 12, "2A": 24 };
  const length = lengths[period];
  const filteredHistory = lastMonth === null || !length ? history
    : history.filter((point) => monthIndex(point.month) >= lastMonth - length + 1);

  // Source-reported cumulative percentages retain their original reference.
  // Subtraction from the first visible month would fabricate a comparable
  // period return, especially when either endpoint is absent.
  const byMonth = new Map(filteredHistory.map((point) => [monthIndex(point.month), point]));
  const startMonth = filteredHistory.length ? monthIndex(filteredHistory[0].month) : null;
  const chartHistory = startMonth === null || lastMonth === null ? []
    : Array.from({ length: lastMonth - startMonth + 1 }, (_, offset) => {
    const cursor = startMonth + offset;
    const point = byMonth.get(cursor);
    if (!point) return {
      month: `${Math.floor(cursor / 12)}-${String(cursor % 12 + 1).padStart(2, "0")}`,
      rebased_cart: null, rebased_ibov: null, rebased_cdi: null,
      rebased_ipca: null, rebased_ifix: null, rebased_sp500: null, rebased_idiv: null,
    };
    return {
      ...point,
      rebased_cart: point.rentabilidade_acumulada_pct,
      rebased_ibov: point.rentabilidade_acumulada_pct == null ? null : point.ibov_acumulado_pct,
      rebased_cdi: point.rentabilidade_acumulada_pct == null ? null : point.cdi_acumulado_pct,
      rebased_ipca: point.rentabilidade_acumulada_pct == null ? null : point.ipca_acumulado_pct,
      rebased_ifix: point.rentabilidade_acumulada_pct == null ? null : point.ifix_acumulado_pct,
      rebased_sp500: point.rentabilidade_acumulada_pct == null ? null : point.sp500_acumulado_pct,
      rebased_idiv: point.rentabilidade_acumulada_pct == null ? null : point.idiv_acumulado_pct
    };
  });

  return {
    history: chartHistory,
    rawHistory: filteredHistory,
    summary,
    isLoading,
    isError
  };
}
