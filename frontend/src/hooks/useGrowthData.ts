import { useState, useEffect } from "react";
import { fetchFromAPI } from "@/lib/api";
// Let's define local types based on the backend schema.

export interface PortfolioEvolutionSummary {
  patrimonio_atual: string | null;
  patrimonio_atual_value: number | null;
  reference_month?: string | null;
  rentabilidade_acumulada: number | null;
  proventos_totais: number;
  compras_totais: number;
  vendas_totais: number;
  ibov_acumulado_pct: number;
  cdi_acumulado_pct: number;
  alpha_vs_ibov: number;
  alpha_vs_cdi: number;
}

export interface PortfolioEvolutionPoint {
  month: string;
  patrimonio: string;
  patrimonio_value: number;
  compras: string | null;
  compras_value: number | null;
  vendas: string | null;
  vendas_value: number | null;
  proventos: string | null;
  proventos_value: number | null;
  rentabilidade_mensal_pct: number | null;
  rentabilidade_acumulada_pct: number;
  ibov_mensal_pct: number;
  ibov_acumulado_pct: number;
  cdi_mensal_pct: number;
  cdi_acumulado_pct: number;
  ipca_mensal_pct: number;
  ipca_acumulado_pct: number;
  ifix_mensal_pct: number;
  ifix_acumulado_pct: number;
  sp500_mensal_pct: number;
  sp500_acumulado_pct: number;
  idiv_mensal_pct: number;
  idiv_acumulado_pct: number;
}

type PortfolioGrowthResponse = {
  current_wealth: number | null;
  reference_month: string | null;
  accumulated_return_pct: number | null;
  total_dividends: number;
  total_invested: number;
};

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
        const summaryRes = await fetchFromAPI<PortfolioGrowthResponse>("/investments/evolution/summary");
        const historyRes = await fetchFromAPI<PortfolioEvolutionPoint[]>("/investments/evolution/history");

        if (!mounted) return;

        if (summaryRes && historyRes) {
          setSummary({
            patrimonio_atual: summaryRes.current_wealth === null ? null : String(summaryRes.current_wealth),
            patrimonio_atual_value: summaryRes.current_wealth,
            reference_month: summaryRes.reference_month,
            rentabilidade_acumulada: summaryRes.accumulated_return_pct,
            proventos_totais: Number(summaryRes.total_dividends || 0),
            compras_totais: Number(summaryRes.total_invested || 0),
            vendas_totais: 0,
            ibov_acumulado_pct: 0,
            cdi_acumulado_pct: 0,
            alpha_vs_ibov: 0,
            alpha_vs_cdi: 0
          });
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
