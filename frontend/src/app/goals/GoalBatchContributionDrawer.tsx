"use client";

import { type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { Calculator, CheckCircle2, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { SlideOverDrawer } from "@/components/ui/SlideOverDrawer";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { sumExactDecimalStrings } from "@/lib/formatters";
import {
  previewGoalBatchContribution,
  type GoalBatchContributionItem,
  type GoalBatchContributionPreviewResponse,
  type OutputMode,
} from "@/lib/planning";
import { formatBRLDecimalString, formatLocalISODate } from "@/lib/planningLocale";
import type { Goal } from "./types";

const IMPEDIMENT_LABELS: Record<string, string> = {
  GOAL_NOT_ACTIVE: "Meta não está ativa",
  TARGET_AMOUNT_UNAVAILABLE: "Valor-alvo ausente",
  TARGET_AMOUNT_NONPOSITIVE: "Valor-alvo inválido",
  CURRENT_AMOUNT_UNAVAILABLE: "Valor atual não informado",
  CURRENT_AMOUNT_NEGATIVE: "Valor atual negativo",
  INITIAL_WEALTH_UNAVAILABLE: "Patrimônio inicial indisponível",
};

const CALC_STATUS_META: Record<string, { label: string; tone: StatusTone }> = {
  SOLVED: { label: "Aporte calculado", tone: "positive" },
  ZERO_CONTRIBUTION_REQUIRED: { label: "Sem aporte adicional", tone: "info" },
  IMPOSSIBLE_HORIZON: { label: "Inviável no horizonte", tone: "warning" },
  OUT_OF_SUPPORTED_RANGE: { label: "Fora do intervalo suportado", tone: "warning" },
};

function parsePercentToDecimalFraction(raw: string): string | null {
  const normalized = raw.trim().replace(",", ".");
  if (!normalized || !/^-?\d+(?:\.\d+)?$/.test(normalized)) return null;
  const num = Number(normalized);
  if (!Number.isFinite(num) || num <= -100 || num > 1000) return null;
  // Convert percentage (e.g. "10" or "8.5") to decimal fraction string ("0.10", "0.085") safely.
  const scaled = num / 100;
  return scaled.toFixed(6).replace(/\.?0+$/, "") || "0";
}

interface GoalBatchContributionDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  goals: Goal[];
}

export function GoalBatchContributionDrawer({
  open,
  onOpenChange,
  goals,
}: GoalBatchContributionDrawerProps) {
  const activeGoals = useMemo(() => goals.filter((g) => g.status === "ACTIVE"), [goals]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [annualReturnPct, setAnnualReturnPct] = useState("10");
  const [outputMode, setOutputMode] = useState<OutputMode>("NOMINAL");
  const [inflationPct, setInflationPct] = useState("4.5");
  const [horizonMonths, setHorizonMonths] = useState("60");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<GoalBatchContributionPreviewResponse | null>(null);
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (open) {
      setSelectedIds(activeGoals.slice(0, 10).map((g) => g.id));
      setError(null);
      setResponse(null);
    } else {
      controllerRef.current?.abort();
    }
  }, [open, activeGoals]);

  useEffect(() => () => controllerRef.current?.abort(), []);

  function toggleGoal(id: string) {
    setResponse(null);
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (selectedIds.length === 0) {
      setError("Selecione ao menos uma meta ativa para simular.");
      return;
    }

    const expectedRate = parsePercentToDecimalFraction(annualReturnPct);
    if (expectedRate === null) {
      setError("Informe uma taxa anual válida (ex.: 10 ou 8,5).");
      return;
    }

    const months = Number.parseInt(horizonMonths, 10);
    if (!Number.isInteger(months) || months < 1 || months > 1200) {
      setError("Informe um horizonte entre 1 e 1.200 meses.");
      return;
    }

    let inflationRate: string | null = null;
    if (outputMode === "REAL") {
      inflationRate = parsePercentToDecimalFraction(inflationPct);
      if (inflationRate === null) {
        setError("Informe uma inflação anual válida para simulação em valores reais.");
        return;
      }
    }

    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setLoading(true);
    setResponse(null);

    try {
      const result = await previewGoalBatchContribution(
        {
          goal_ids: selectedIds,
          target_value_basis: outputMode,
          assumptions: {
            as_of_date: formatLocalISODate(new Date()),
            expected_return_rate: expectedRate,
            return_type: outputMode,
            output_mode: outputMode,
            inflation_rate: inflationRate,
            horizon_months: months,
            rate_basis: "EFFECTIVE_ANNUAL",
            contribution_timing: "END_OF_MONTH",
          },
        },
        controller.signal,
      );
      if (!controller.signal.aborted) {
        setResponse(result);
      }
    } catch {
      if (!controller.signal.aborted) {
        setError(
          "Não foi possível calcular os aportes necessários. Confira se as metas possuem valor atual informado e premissas válidas.",
        );
      }
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  const allCalculatedValues = useMemo(() => {
    if (!response || response.results.length === 0) return null;
    const solvable = response.results.every(
      (item) =>
        item.availability === "CALCULATED" &&
        item.required_monthly_contribution !== null,
    );
    if (!solvable) return null;
    return sumExactDecimalStrings(
      response.results.map((item) => item.required_monthly_contribution as string),
    );
  }, [response]);

  return (
    <SlideOverDrawer
      open={open}
      onOpenChange={onOpenChange}
      title="Simular aportes em conjunto"
      subtitle="Calcula o aporte mensal necessário para cada meta selecionada usando o motor de planejamento."
      className="max-w-2xl"
    >
      <div className="space-y-5">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="info">Premissas declaradas</StatusBadge>
            <StatusBadge tone="neutral">Simulação transitória</StatusBadge>
            <StatusBadge tone="warning">Aporte necessário ≠ capacidade disponível</StatusBadge>
          </div>
          <p className="text-xs text-muted-foreground">
            O valor calculado indica o aporte mensal teórico necessário para atingir os objetivos
            nas premissas informadas — não representa sua capacidade financeira mensal disponível.
          </p>
        </div>

        {activeGoals.length === 0 ? (
          <StatePanel
            kind="empty"
            compact
            title="Nenhuma meta ativa disponível"
            description="Cadastre ou reative ao menos uma meta com valor atual informado para simular aportes em conjunto."
          />
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <fieldset className="space-y-2">
              <legend className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Metas incluídas ({selectedIds.length} de {activeGoals.length})
              </legend>
              <div className="max-h-44 space-y-1.5 overflow-y-auto rounded-lg border border-border-subtle bg-surface/50 p-2.5">
                {activeGoals.map((goal) => {
                  const checked = selectedIds.includes(goal.id);
                  const missingCurrent = goal.current_amount === null || goal.current_amount === undefined;
                  return (
                    <label
                      key={goal.id}
                      className="flex cursor-pointer items-center justify-between gap-2 rounded-md px-2 py-1.5 text-xs transition-colors hover:bg-accent/50"
                    >
                      <span className="flex min-w-0 items-center gap-2">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleGoal(goal.id)}
                          className="h-3.5 w-3.5 rounded border-border accent-brand"
                        />
                        <span className="truncate font-medium text-foreground">{goal.name}</span>
                      </span>
                      <span className="shrink-0 text-[11px] text-muted-foreground">
                        {missingCurrent ? "Sem valor atual" : formatBRLDecimalString(String(goal.target_amount))}
                      </span>
                    </label>
                  );
                })}
              </div>
            </fieldset>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <FieldLabel htmlFor="batch-return">Retorno anual (%)</FieldLabel>
                <Input
                  id="batch-return"
                  type="text"
                  inputMode="decimal"
                  value={annualReturnPct}
                  onChange={(e) => {
                    setAnnualReturnPct(e.target.value);
                    setResponse(null);
                  }}
                />
              </div>
              <div>
                <FieldLabel htmlFor="batch-horizon">Horizonte (meses)</FieldLabel>
                <Input
                  id="batch-horizon"
                  type="number"
                  min={1}
                  max={1200}
                  value={horizonMonths}
                  onChange={(e) => {
                    setHorizonMonths(e.target.value);
                    setResponse(null);
                  }}
                />
              </div>
              <div>
                <FieldLabel htmlFor="batch-basis">Base de cálculo</FieldLabel>
                <Select
                  id="batch-basis"
                  value={outputMode}
                  onChange={(e) => {
                    setOutputMode(e.target.value as OutputMode);
                    setResponse(null);
                  }}
                >
                  <option value="NOMINAL">Valores nominais</option>
                  <option value="REAL">Valores reais (descontando inflação)</option>
                </Select>
              </div>
            </div>

            {outputMode === "REAL" && (
              <div className="max-w-xs">
                <FieldLabel htmlFor="batch-inflation">Inflação anual estimada (%)</FieldLabel>
                <Input
                  id="batch-inflation"
                  type="text"
                  inputMode="decimal"
                  value={inflationPct}
                  onChange={(e) => {
                    setInflationPct(e.target.value);
                    setResponse(null);
                  }}
                />
              </div>
            )}

            {error && (
              <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
                {error}
              </p>
            )}

            <Button type="submit" size="sm" disabled={loading || selectedIds.length === 0}>
              {loading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Calculator className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {loading ? "Calculando aportes…" : "Calcular aportes necessários"}
            </Button>
          </form>
        )}

        {response && (
          <section aria-label="Resultado da simulação de aportes" className="space-y-3 border-t border-border-subtle pt-4">
            {allCalculatedValues !== null && (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-brand/30 bg-brand-subtle/40 px-4 py-3">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-brand" aria-hidden="true" />
                  <span className="text-xs font-medium text-foreground">
                    Soma dos aportes mensais calculados ({response.results.length}{" "}
                    {response.results.length === 1 ? "meta" : "metas"})
                  </span>
                </div>
                <span className="financial-figure text-base font-semibold text-brand">
                  {formatBRLDecimalString(allCalculatedValues)}/mês
                </span>
              </div>
            )}

            <ul className="divide-y divide-border-subtle rounded-xl border border-border-subtle bg-card">
              {response.results.map((item: GoalBatchContributionItem) => {
                const statusMeta = item.calculation_status
                  ? CALC_STATUS_META[item.calculation_status]
                  : null;
                return (
                  <li
                    key={item.goal_id}
                    className="flex flex-col gap-1.5 px-4 py-3 text-xs sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 space-y-0.5">
                      <p className="truncate font-semibold text-foreground">{item.name}</p>
                      <p className="text-[11px] text-muted-foreground">
                        {item.availability === "CALCULATED"
                          ? `Objetivo ${item.target_amount ? formatBRLDecimalString(item.target_amount) : "—"}`
                          : item.impediment_code
                            ? IMPEDIMENT_LABELS[item.impediment_code] ?? item.impediment_code
                            : "Dados insuficientes para cálculo"}
                      </p>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      {item.availability === "CALCULATED" &&
                      item.required_monthly_contribution !== null ? (
                        <span className="financial-figure text-sm font-semibold text-foreground">
                          {formatBRLDecimalString(item.required_monthly_contribution)}/mês
                        </span>
                      ) : (
                        <span className="text-muted-foreground">Indisponível</span>
                      )}
                      {statusMeta ? (
                        <StatusBadge tone={statusMeta.tone}>{statusMeta.label}</StatusBadge>
                      ) : (
                        <StatusBadge tone="warning">Pendência</StatusBadge>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>
        )}
      </div>
    </SlideOverDrawer>
  );
}
