"use client";

import { useEffect, useState } from "react";
import { fetchFromAPI } from "@/lib/api";
import { HealthPanel } from "./HealthPanel";
import { formatCurrency } from "../formatters";

type Month = { month: string; net_cashflow: string | null; complete: boolean; provisional: boolean };
type Capacity = {
  status: "AVAILABLE" | "REDUCED_COVERAGE" | "UNAVAILABLE";
  reason: string | null; method: string; margin: string;
  eligible_months: number; coverage_window: number; period_start: string | null; period_end: string | null;
  months: Month[]; mean: string | null; median: string | null; p25: string | null;
  minimum: string | null; maximum: string | null; amplitude: string | null;
  deficit_months: number | null; capacity_estimated: string | null;
  reserve_destination: string | null; capacity_residual: string | null; reserve_shortfall: string | null;
  provenance: string;
};

const reasons: Record<string, string> = {
  COMPLETENESS_NOT_CERTIFIED: "A cobertura integral das competências ainda não é certificada pela fonte.",
  MISSING_MONTH: "Falta uma competência na sequência mais recente.",
  MONETARY_COVERAGE_INSUFFICIENT: "Há valor ausente, provisório ou moeda incompatível.",
  INSUFFICIENT_COMPLETE_MONTHS: "São necessárias seis competências completas e consecutivas.",
};

export function SustainableCapacitySection() {
  const [margin, setMargin] = useState("0.20");
  const [reserve, setReserve] = useState("");
  const [capacity, setCapacity] = useState<Capacity | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    const query = new URLSearchParams({ margin });
    if (reserve.trim() !== "") query.set("reserve_destination", reserve);
    fetchFromAPI<Capacity>(`/financial-health/sustainable-capacity?${query}`, { signal: controller.signal })
      .then((result) => { if (!result) throw new Error("Capacity unavailable"); setCapacity(result); setError(null); })
      .catch(() => { if (!controller.signal.aborted) setError("Não foi possível consultar a capacidade."); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [margin, reserve]);

  return <HealthPanel title="Capacidade sustentável de aporte">
    <p className="text-sm text-muted-foreground">Estimativa histórica conservadora. Não representa saldo disponível, renda garantida ou recomendação de investimento.</p>
    <p className="mt-2 text-xs text-muted-foreground">Referências complementares, sem soma ao fluxo realizado: <a className="underline" href="/budget">orçamento mensal</a> e <a className="underline" href="/recurring-expenses">despesas recorrentes</a>.</p>
    <div className="mt-4 flex flex-wrap gap-3">
      <label className="text-xs text-muted-foreground">Margem de segurança (proporção de 0 a 1)
        <input aria-label="Margem de segurança" type="text" inputMode="decimal" value={margin} onChange={(event) => setMargin(event.target.value)} className="mt-1 block min-h-10 rounded-xl border border-border bg-card px-3 text-foreground" />
      </label>
      <label className="text-xs text-muted-foreground">Destinação mensal à reserva (opcional, BRL)
        <input aria-label="Destinação mensal à reserva" type="text" inputMode="decimal" value={reserve} onChange={(event) => setReserve(event.target.value)} className="mt-1 block min-h-10 rounded-xl border border-border bg-card px-3 text-foreground" />
      </label>
    </div>
    {loading && <p role="status" className="mt-3 text-sm text-muted-foreground">Calculando cobertura…</p>}
    {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
    {capacity && !loading && <div className="mt-4 space-y-3 text-sm">
      <p role="status">{capacity.status === "UNAVAILABLE" ? `Indisponível: ${reasons[capacity.reason ?? ""] ?? capacity.reason}` : `Capacidade estimada: ${formatCurrency(capacity.capacity_estimated)}`}</p>
      <p>{capacity.eligible_months} de {capacity.coverage_window} competências elegíveis{capacity.period_start && capacity.period_end ? ` (${capacity.period_start} a ${capacity.period_end})` : ""}.</p>
      {capacity.capacity_residual !== null && <p>Após destinação declarada à reserva: {formatCurrency(capacity.capacity_residual)}. Insuficiência: {formatCurrency(capacity.reserve_shortfall)}.</p>}
      {capacity.p25 !== null && <p>P25 nearest rank: {formatCurrency(capacity.p25)}; média: {formatCurrency(capacity.mean)}; mediana: {formatCurrency(capacity.median)}; déficits: {capacity.deficit_months}; extremos: {formatCurrency(capacity.minimum)} a {formatCurrency(capacity.maximum)}.</p>}
      <details><summary className="cursor-pointer">Metodologia e histórico observado</summary>
        <p className="mt-2 text-muted-foreground">Até 12 meses encerrados; exige seis completos e consecutivos. P25 nearest rank dos fluxos líquidos, limitado a zero, com margem declarada. Despesas recorrentes e orçamento são referências separadas e não entram novamente no cálculo. Proveniência: {capacity.provenance}.</p>
        <ul className="mt-2 space-y-1">{capacity.months.map((item) => <li key={item.month}>{item.month}: {formatCurrency(item.net_cashflow)}{!item.complete ? " · completude não certificada" : ""}{item.provisional ? " · provisório" : ""}</li>)}</ul>
      </details>
    </div>}
  </HealthPanel>;
}
