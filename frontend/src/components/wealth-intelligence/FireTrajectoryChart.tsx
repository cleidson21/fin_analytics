"use client";

import { useMemo, useState } from "react";
import { TrendingUp } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { MeasuredChart } from "@/components/charts/MeasuredChart";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { formatBrDate, formatBrMonth } from "@/lib/formatters";
import type { ForwardProjectionResponse } from "@/lib/planning";
import { formatAnnualRateDecimalString, formatBRLDecimalString } from "@/lib/planningLocale";
import { cn } from "@/lib/utils";

type ChartViewMode = "wealth" | "composition";

interface TrajectoryPoint {
  period: number;
  date: string;
  label: string;
  endingWealth: number;
  endingWealthRaw: string;
  contributions: number;
  contributionsRaw: string;
  growthRaw: string;
}

interface FireTrajectoryChartProps {
  projection: ForwardProjectionResponse;
  fireTarget: string;
  achievementPeriod: number | null;
  achievementDate: string | null;
  isHypothetical: boolean;
  scenarioLabel: string;
}

function formatCompactBrlAxis(value: number): string {
  const abs = Math.abs(value);
  if (abs >= 1_000_000) {
    return `R$ ${(value / 1_000_000).toFixed(1).replace(".", ",")}M`;
  }
  if (abs >= 1_000) {
    return `R$ ${(value / 1_000).toFixed(0)}k`;
  }
  return `R$ ${value.toFixed(0)}`;
}

/** Downsamples only for visual SVG density when >60 points, preserving exact Engine values. */
export function buildEngineTrajectoryPoints(
  projection: ForwardProjectionResponse,
  achievementPeriod: number | null,
): TrajectoryPoint[] {
  const startLabel = formatBrMonth(projection.as_of_date.slice(0, 7), "short");
  const basePoint: TrajectoryPoint = {
    period: 0,
    date: projection.as_of_date,
    label: startLabel,
    endingWealth: Number(projection.initial_wealth),
    endingWealthRaw: projection.initial_wealth,
    contributions: 0,
    contributionsRaw: "0.00",
    growthRaw: "0.00",
  };

  const periods = projection.periods;
  if (!periods || periods.length === 0) return [basePoint];

  const stride = periods.length > 60 ? Math.ceil(periods.length / 60) : 1;
  const sampled: TrajectoryPoint[] = [basePoint];

  for (let i = 0; i < periods.length; i += 1) {
    const item = periods[i];
    const isLast = i === periods.length - 1;
    const isAchievement = achievementPeriod !== null && item.period === achievementPeriod;
    if (stride === 1 || i % stride === 0 || isLast || isAchievement) {
      sampled.push({
        period: item.period,
        date: item.period_end,
        label: formatBrMonth(item.period_end.slice(0, 7), "short"),
        endingWealth: Number(item.ending_wealth),
        endingWealthRaw: item.ending_wealth,
        contributions: Number(item.cumulative_contributions),
        contributionsRaw: item.cumulative_contributions,
        growthRaw: item.cumulative_projected_growth,
      });
    }
  }

  return sampled;
}

export function FireTrajectoryChart({
  projection,
  fireTarget,
  achievementPeriod,
  achievementDate,
  isHypothetical,
  scenarioLabel,
}: FireTrajectoryChartProps) {
  const [viewMode, setViewMode] = useState<ChartViewMode>("wealth");

  const points = useMemo(
    () => buildEngineTrajectoryPoints(projection, achievementPeriod),
    [projection, achievementPeriod],
  );

  const targetNum = Number(fireTarget);
  const hasFiniteTarget = Number.isFinite(targetNum) && targetNum > 0;

  const achievementPoint = useMemo(() => {
    if (achievementPeriod === null) return null;
    return points.find((p) => p.period === achievementPeriod) ?? null;
  }, [points, achievementPeriod]);

  if (points.length <= 1) return null;

  return (
    <SurfaceCard as="section" aria-label="Trajetória projetada pelo Engine FIRE">
      <SurfaceCardHeader className="flex-col items-start gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <TrendingUp className="h-4 w-4 text-brand" aria-hidden="true" />
          <SurfaceCardEyebrow>Trajetória projetada · {scenarioLabel}</SurfaceCardEyebrow>
          <StatusBadge tone={isHypothetical ? "info" : "neutral"}>
            {isHypothetical ? "Simulação hipotética" : "Carteira elegível"}
          </StatusBadge>
          <StatusBadge tone="neutral">Valores reais</StatusBadge>
          <ContextualHelp
            variant="popover"
            icon="info"
            label="Sobre a trajetória do Engine FIRE"
            title="Trajetória calculada pelo Engine FIRE"
          >
            <p>
              Todos os pontos mensais exibidos vêm diretamente do resultado determinístico do
              servidor (<code>projection_result.periods</code>), sem recálculo de juros ou fórmulas
              no navegador.
            </p>
            <p>
              Taxa real anual efetiva utilizada:{" "}
              <strong className="text-foreground">
                {formatAnnualRateDecimalString(projection.effective_projection_annual_rate)}
              </strong>{" "}
              em horizonte de{" "}
              <strong className="text-foreground">{projection.horizon_months} meses</strong>.
            </p>
          </ContextualHelp>
        </div>

        <div
          role="group"
          aria-label="Modo de exibição do gráfico FIRE"
          className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface/60 p-0.5"
        >
          <button
            type="button"
            aria-pressed={viewMode === "wealth"}
            onClick={() => setViewMode("wealth")}
            className={cn(
              "rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors",
              viewMode === "wealth"
                ? "bg-card text-foreground shadow-xs"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            Capital projetado
          </button>
          <button
            type="button"
            aria-pressed={viewMode === "composition"}
            onClick={() => setViewMode("composition")}
            className={cn(
              "rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors",
              viewMode === "composition"
                ? "bg-card text-foreground shadow-xs"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            Capital vs. Aportes
          </button>
        </div>
      </SurfaceCardHeader>

      <SurfaceCardContent className="space-y-4">
        <div className="h-[260px] w-full">
          <MeasuredChart width="100%" height={260}>
            <AreaChart data={points} margin={{ top: 10, right: 16, left: 6, bottom: 0 }}>
              <defs>
                <linearGradient id="fireWealthFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--brand)" stopOpacity={0.28} />
                  <stop offset="100%" stopColor="var(--brand)" stopOpacity={0.02} />
                </linearGradient>
                <linearGradient id="fireContribFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--info)" stopOpacity={0.22} />
                  <stop offset="100%" stopColor="var(--info)" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" opacity={0.45} vertical={false} />
              <XAxis
                dataKey="label"
                minTickGap={28}
                tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                width={74}
                tickFormatter={formatCompactBrlAxis}
                tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                content={({ active, payload }) => {
                  if (!active || !payload || payload.length === 0) return null;
                  const row = payload[0].payload as TrajectoryPoint;
                  return (
                    <div className="rounded-xl border border-border bg-popover px-3.5 py-2.5 text-xs text-popover-foreground shadow-lg">
                      <p className="font-semibold text-foreground">
                        {formatBrDate(row.date)} · Mês {row.period}
                      </p>
                      <div className="mt-1.5 space-y-1">
                        <p className="flex items-center justify-between gap-4">
                          <span className="text-muted-foreground">Capital projetado:</span>
                          <span className="financial-figure font-semibold text-brand">
                            {formatBRLDecimalString(row.endingWealthRaw)}
                          </span>
                        </p>
                        <p className="flex items-center justify-between gap-4">
                          <span className="text-muted-foreground">Aportes acumulados:</span>
                          <span className="financial-figure font-medium text-foreground">
                            {formatBRLDecimalString(row.contributionsRaw)}
                          </span>
                        </p>
                        <p className="flex items-center justify-between gap-4">
                          <span className="text-muted-foreground">Crescimento acumulado:</span>
                          <span className="financial-figure font-medium text-foreground">
                            {formatBRLDecimalString(row.growthRaw)}
                          </span>
                        </p>
                        <p className="flex items-center justify-between gap-4 border-t border-border-subtle pt-1">
                          <span className="text-muted-foreground">Capital-alvo FIRE:</span>
                          <span className="financial-figure font-medium text-warning-foreground">
                            {formatBRLDecimalString(fireTarget)}
                          </span>
                        </p>
                      </div>
                    </div>
                  );
                }}
              />
              {hasFiniteTarget && (
                <ReferenceLine
                  y={targetNum}
                  stroke="var(--warning)"
                  strokeDasharray="5 4"
                  strokeWidth={1.5}
                  label={{
                    value: `Alvo ${formatCompactBrlAxis(targetNum)}`,
                    position: "insideTopRight",
                    fill: "var(--warning-foreground)",
                    fontSize: 11,
                    fontWeight: 600,
                  }}
                />
              )}
              {achievementPoint && (
                <ReferenceLine
                  x={achievementPoint.label}
                  stroke="var(--brand)"
                  strokeDasharray="3 3"
                  strokeWidth={1.25}
                />
              )}
              <Area
                type="monotone"
                dataKey="endingWealth"
                name="Capital projetado"
                stroke="var(--brand)"
                strokeWidth={2}
                fill="url(#fireWealthFill)"
                isAnimationActive={false}
              />
              {viewMode === "composition" && (
                <Area
                  type="monotone"
                  dataKey="contributions"
                  name="Aportes acumulados"
                  stroke="var(--info)"
                  strokeWidth={1.75}
                  fill="url(#fireContribFill)"
                  isAnimationActive={false}
                />
              )}
            </AreaChart>
          </MeasuredChart>
        </div>

        {/* Engine Summary Strip (strictly server-calculated values) */}
        <div className="grid grid-cols-2 gap-3 border-t border-border-subtle pt-3 text-xs sm:grid-cols-4">
          <div>
            <p className="text-[11px] text-muted-foreground">Capital inicial</p>
            <p className="financial-figure mt-0.5 font-semibold text-foreground">
              {formatBRLDecimalString(projection.initial_wealth)}
            </p>
          </div>
          <div>
            <p className="text-[11px] text-muted-foreground">Total de aportes</p>
            <p className="financial-figure mt-0.5 font-semibold text-foreground">
              {formatBRLDecimalString(projection.total_contributions)}
            </p>
          </div>
          <div>
            <p className="text-[11px] text-muted-foreground">Crescimento projetado</p>
            <p className="financial-figure mt-0.5 font-semibold text-financial-positive">
              {formatBRLDecimalString(projection.total_projected_growth)}
            </p>
          </div>
          <div>
            <p className="text-[11px] text-muted-foreground">
              {achievementDate ? `Meta em ${formatBrDate(achievementDate)}` : `Final (${projection.horizon_months}m)`}
            </p>
            <p className="financial-figure mt-0.5 font-semibold text-brand">
              {formatBRLDecimalString(projection.final_wealth)}
            </p>
          </div>
        </div>
      </SurfaceCardContent>
    </SurfaceCard>
  );
}
