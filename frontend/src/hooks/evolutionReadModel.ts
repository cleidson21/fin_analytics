import { fetchFromAPI } from "@/lib/api";

export interface EvolutionSummaryResponse {
  current_wealth: number | null;
  current_wealth_decimal?: string | null;
  reference_month: string | null;
  accumulated_return_pct: number | null;
  total_dividends: number | null;
  total_invested: number | null;
  yield_on_cost_pct: number | null;
  ibov_acumulado: number | null;
  cdi_acumulado: number | null;
  alpha_vs_ibov: number | null;
  alpha_vs_cdi: number | null;
  observation_basis?: string | null;
}

export interface PortfolioEvolutionSummary {
  patrimonio_atual: string | null;
  patrimonio_atual_value: number | null;
  reference_month: string | null;
  rentabilidade_acumulada: number | null;
  proventos_totais: number | null;
  compras_totais: number | null;
  vendas_totais: number | null;
  ibov_acumulado_pct: number | null;
  cdi_acumulado_pct: number | null;
  alpha_vs_ibov: number | null;
  alpha_vs_cdi: number | null;
  observation_basis?: string | null;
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
  rentabilidade_acumulada_pct: number | null;
  ibov_mensal_pct: number | null;
  ibov_acumulado_pct: number | null;
  cdi_mensal_pct: number | null;
  cdi_acumulado_pct: number | null;
  ipca_mensal_pct: number | null;
  ipca_acumulado_pct: number | null;
  ifix_mensal_pct: number | null;
  ifix_acumulado_pct: number | null;
  sp500_mensal_pct: number | null;
  sp500_acumulado_pct: number | null;
  idiv_mensal_pct: number | null;
  idiv_acumulado_pct: number | null;
}

// Share only simultaneous requests within one browser session. Never retain a
// financial response across a logout, a data refresh, or a different owner.
const pending = new Map<string, Promise<unknown>>();
function read<T>(path: string): Promise<T | null> {
  const token = typeof window === "undefined" ? "" : localStorage.getItem("fin_token") ?? "";
  const key = `${token}:${path}`;
  const active = pending.get(key);
  if (active) return active as Promise<T | null>;
  const request = fetchFromAPI<T>(path).finally(() => { pending.delete(key); });
  pending.set(key, request);
  return request;
}

export const readEvolutionSummary = () => read<EvolutionSummaryResponse>("/investments/evolution/summary");
export const readEvolutionHistory = () => read<PortfolioEvolutionPoint[]>("/investments/evolution/history");

export function presentEvolutionSummary(value: EvolutionSummaryResponse): PortfolioEvolutionSummary {
  const patrimonioDecimal =
    value.current_wealth_decimal ??
    (value.current_wealth == null ? null : String(value.current_wealth));
  return {
    patrimonio_atual: patrimonioDecimal,
    patrimonio_atual_value:
      value.current_wealth != null
        ? value.current_wealth
        : patrimonioDecimal != null
          ? Number(patrimonioDecimal)
          : null,
    reference_month: value.reference_month,
    rentabilidade_acumulada: value.accumulated_return_pct,
    proventos_totais: value.total_dividends,
    compras_totais: value.total_invested,
    vendas_totais: null,
    ibov_acumulado_pct: value.ibov_acumulado,
    cdi_acumulado_pct: value.cdi_acumulado,
    alpha_vs_ibov: value.accumulated_return_pct == null || value.ibov_acumulado == null
      ? null : value.alpha_vs_ibov,
    alpha_vs_cdi: value.accumulated_return_pct == null || value.cdi_acumulado == null
      ? null : value.alpha_vs_cdi,
    observation_basis: value.observation_basis ?? null,
  };
}
