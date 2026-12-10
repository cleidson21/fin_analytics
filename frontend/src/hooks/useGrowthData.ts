import { useState, useEffect } from "react";
import { readEvolutionHistory, readEvolutionSummary, presentEvolutionSummary,
  type PortfolioEvolutionPoint, type PortfolioEvolutionSummary } from "./evolutionReadModel";
export type { PortfolioEvolutionPoint, PortfolioEvolutionSummary } from "./evolutionReadModel";

export type PortfolioGrowthMonth = {
  month: string;
  patrimonio_value: number | null;
  compras_value: number | null;
  vendas_value: number | null;
  proventos_value: number | null;
  rentabilidade_mensal_pct: number | null;
};

export function portfolioMonths(history: readonly PortfolioGrowthMonth[], period: string): PortfolioGrowthMonth[] {
  if (history.length === 0) return [];
  const monthIndex = (month: string) => Number(month.slice(0, 4)) * 12 + Number(month.slice(5, 7)) - 1;
  const byMonth = new Map(history.map((point) => [monthIndex(point.month), point]));
  const first = monthIndex(history[0].month);
  const last = monthIndex(history[history.length - 1].month);
  const lengths: Record<string, number> = { "3M": 3, "6M": 6, "1A": 12, "2A": 24 };
  const length = lengths[period];
  const start = length ? Math.max(first, last - length + 1) : first;

  return Array.from({ length: last - start + 1 }, (_, index) => {
    const cursor = start + index;
    const point = byMonth.get(cursor);
    if (point) return point;
    return {
      month: `${Math.floor(cursor / 12)}-${String(cursor % 12 + 1).padStart(2, "0")}`,
      patrimonio_value: null, compras_value: null, vendas_value: null, proventos_value: null,
      rentabilidade_mensal_pct: null,
    };
  });
}

export function useGrowthData(period: string) {
  const [summary, setSummary] = useState<PortfolioEvolutionSummary | null>(null);
  const [history, setHistory] = useState<PortfolioEvolutionPoint[]>([]);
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
          setSummary(presentEvolutionSummary(summaryRes));
          setHistory(historyRes || []); 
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

    return () => {
      mounted = false;
    };
  }, []);

  // Calculate milestones
  const milestones: { value: number; label: string; date: string }[] = [];
  if (history.length > 0) {
    const checkMilestone = (value: number, label: string) => {
      const point = history.find(p => p.patrimonio_value >= value);
      if (point) {
        milestones.push({ value, label, date: point.month });
        return true;
      }
      return false;
    };
    checkMilestone(10000, "Primeiros R$ 10k");
    checkMilestone(50000, "R$ 50k Acumulados");
    checkMilestone(100000, "R$ 100k Alcançados");
    
    let nextCheck = 150000;
    while (checkMilestone(nextCheck, `R$ ${nextCheck / 1000}k Alcançados`)) {
      nextCheck += 50000;
    }
  }

  let nextTarget = 10000;
  const pat = summary?.patrimonio_atual_value || 0;
  if (pat < 10000) nextTarget = 10000;
  else if (pat < 50000) nextTarget = 50000;
  else if (pat < 100000) nextTarget = 100000;
  else {
    nextTarget = Math.floor(pat / 50000) * 50000 + 50000;
  }

  return {
    summary,
    history: portfolioMonths(history, period),
    milestones,
    nextTarget,
    isLoading,
    isError
  };
}
