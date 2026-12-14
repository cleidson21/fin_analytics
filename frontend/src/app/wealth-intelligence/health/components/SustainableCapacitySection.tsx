"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { PiggyBank, ShieldAlert, TrendingUp } from "lucide-react";

import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { fetchFromAPI } from "@/lib/api";
import { formatCurrency } from "../formatters";
import { HealthPanel } from "./HealthPanel";

type Month = { month: string; net_cashflow: string | null; complete: boolean; provisional: boolean };
type Capacity = {
  status: "AVAILABLE" | "REDUCED_COVERAGE" | "UNAVAILABLE";
  reason: string | null;
  method: string;
  margin: string;
  eligible_months: number;
  coverage_window: number;
  period_start: string | null;
  period_end: string | null;
  months: Month[];
  mean: string | null;
  median: string | null;
  p25: string | null;
  minimum: string | null;
  maximum: string | null;
  amplitude: string | null;
  deficit_months: number | null;
  capacity_estimated: string | null;
  reserve_destination: string | null;
  capacity_residual: string | null;
  reserve_shortfall: string | null;
  provenance: string;
};

const REASONS: Record<string, string> = {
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
    fetchFromAPI<Capacity>(`/financial-health/sustainable-capacity?${query}`, {
      signal: controller.signal,
    })
      .then((result) => {
        if (!result) throw new Error("Capacity unavailable");
        setCapacity(result);
        setError(null);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Não foi possível consultar a capacidade.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [margin, reserve]);

  const statusBadge =
    capacity?.status === "AVAILABLE" ? (
      <StatusBadge tone="positive">Disponível</StatusBadge>
    ) : capacity?.status === "REDUCED_COVERAGE" ? (
      <StatusBadge tone="warning">Cobertura reduzida</StatusBadge>
    ) : capacity?.status === "UNAVAILABLE" ? (
      <StatusBadge tone="unavailable">Indisponível</StatusBadge>
    ) : null;

  const isZeroProven =
    capacity !== null &&
    capacity.status !== "UNAVAILABLE" &&
    capacity.capacity_estimated !== null &&
    Number(capacity.capacity_estimated) === 0;

  return (
    <HealthPanel
      title="Capacidade sustentável de aporte"
      action={statusBadge}
      help={
        <ContextualHelp
          variant="popover"
          icon="info"
          label="Sobre a capacidade sustentável de aporte"
          title="Estimativa histórica conservadora"
          technicalNote={capacity ? `${capacity.method} · ${capacity.provenance}` : undefined}
        >
          <p>
            Calculada sobre o histórico encerrado de até 12 meses (mínimo de 6 competências
            completas consecutivas), usando o percentil 25 dos fluxos líquidos com a margem de
            segurança informada.
          </p>
          <p>
            Não representa saldo disponível em conta, renda garantida nem recomendação de
            investimento. Consulte também{" "}
            <Link href="/budget" className="font-medium text-foreground underline">
              orçamento mensal
            </Link>{" "}
            e{" "}
            <Link href="/recurring-expenses" className="font-medium text-foreground underline">
              despesas recorrentes
            </Link>
            .
          </p>
        </ContextualHelp>
      }
    >
      <div className="space-y-4">
        {/* Compact adjustable parameters */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:max-w-xl">
          <div>
            <FieldLabel htmlFor="cap-margin">Margem de segurança (0 a 1)</FieldLabel>
            <Input
              id="cap-margin"
              aria-label="Margem de segurança"
              type="text"
              inputMode="decimal"
              value={margin}
              onChange={(event) => setMargin(event.target.value)}
            />
          </div>
          <div>
            <FieldLabel htmlFor="cap-reserve">Destinação mensal à reserva (BRL)</FieldLabel>
            <Input
              id="cap-reserve"
              aria-label="Destinação mensal à reserva"
              type="text"
              inputMode="decimal"
              placeholder="Opcional"
              value={reserve}
              onChange={(event) => setReserve(event.target.value)}
            />
          </div>
        </div>

        {loading && (
          <p role="status" className="text-xs text-muted-foreground">
            Calculando cobertura…
          </p>
        )}
        {error && (
          <p role="alert" className="text-xs font-medium text-destructive">
            {error}
          </p>
        )}

        {capacity && !loading && (
          <div className="space-y-4">
            {capacity.status === "UNAVAILABLE" ? (
              <div
                role="status"
                className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-border-subtle bg-surface/60 px-4 py-3.5"
              >
                <div className="space-y-1">
                  <p className="text-xs font-semibold text-foreground">
                    Capacidade indisponível nesta base
                  </p>
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    {REASONS[capacity.reason ?? ""] ?? capacity.reason ?? "Requisitos históricos não atingidos."}
                  </p>
                </div>
                <StatusBadge tone="neutral">
                  {capacity.eligible_months}/{capacity.coverage_window} meses elegíveis
                </StatusBadge>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <FinancialKpiCard
                  label="Capacidade estimada"
                  value={formatCurrency(capacity.capacity_estimated)}
                  valueClassName={isZeroProven ? "text-warning-foreground" : "text-financial-positive"}
                  note={
                    isZeroProven
                      ? "Sem folga de aporte comprovada no período"
                      : `${capacity.eligible_months} de ${capacity.coverage_window} meses elegíveis`
                  }
                  icon={TrendingUp}
                />
                {capacity.capacity_residual !== null && (
                  <FinancialKpiCard
                    label="Após destinação à reserva"
                    value={formatCurrency(capacity.capacity_residual)}
                    note={
                      capacity.reserve_shortfall && Number(capacity.reserve_shortfall) > 0
                        ? `Insuficiência: ${formatCurrency(capacity.reserve_shortfall)}`
                        : "Reserva coberta pela estimativa"
                    }
                    icon={PiggyBank}
                  />
                )}
                {capacity.deficit_months !== null && (
                  <FinancialKpiCard
                    label="Meses deficitários"
                    value={String(capacity.deficit_months)}
                    valueClassName={
                      capacity.deficit_months > 0 ? "text-warning-foreground" : undefined
                    }
                    note={
                      capacity.period_start && capacity.period_end
                        ? `${capacity.period_start} a ${capacity.period_end}`
                        : "Na janela avaliada"
                    }
                    icon={ShieldAlert}
                  />
                )}
              </div>
            )}

            <CollapsibleSection title="Metodologia, estatísticas e histórico observado">
              <div className="space-y-3 text-xs text-muted-foreground">
                {capacity.p25 !== null && (
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    <div className="rounded-lg border border-border-subtle bg-surface/50 px-3 py-2">
                      <span className="block text-[10px] uppercase tracking-wider">P25</span>
                      <span className="financial-figure font-semibold text-foreground">
                        {formatCurrency(capacity.p25)}
                      </span>
                    </div>
                    <div className="rounded-lg border border-border-subtle bg-surface/50 px-3 py-2">
                      <span className="block text-[10px] uppercase tracking-wider">Média</span>
                      <span className="financial-figure font-semibold text-foreground">
                        {formatCurrency(capacity.mean)}
                      </span>
                    </div>
                    <div className="rounded-lg border border-border-subtle bg-surface/50 px-3 py-2">
                      <span className="block text-[10px] uppercase tracking-wider">Mediana</span>
                      <span className="financial-figure font-semibold text-foreground">
                        {formatCurrency(capacity.median)}
                      </span>
                    </div>
                    <div className="rounded-lg border border-border-subtle bg-surface/50 px-3 py-2">
                      <span className="block text-[10px] uppercase tracking-wider">Extremos</span>
                      <span className="financial-figure font-semibold text-foreground">
                        {formatCurrency(capacity.minimum)} a {formatCurrency(capacity.maximum)}
                      </span>
                    </div>
                  </div>
                )}

                <p className="leading-relaxed">
                  Janela de até 12 meses encerrados (exige 6 completos e consecutivos). Aplica P25
                  nearest rank sobre fluxos líquidos, limitado a zero, com a margem declarada.
                  Orçamento e despesas recorrentes são referências separadas e não entram novamente
                  no cálculo.
                </p>

                {capacity.months.length > 0 && (
                  <ul className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                    {capacity.months.map((item) => (
                      <li
                        key={item.month}
                        className="flex items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface/40 px-3 py-1.5"
                      >
                        <span className="financial-figure font-medium text-foreground">
                          {item.month}
                        </span>
                        <span className="financial-figure">
                          {formatCurrency(item.net_cashflow)}
                          {!item.complete ? " · cobertura parcial" : ""}
                          {item.provisional ? " · provisório" : ""}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </CollapsibleSection>
          </div>
        )}
      </div>
    </HealthPanel>
  );
}
