"use client";

import Link from "next/link";
import {
  CalendarDays,
  ChevronDown,
  CircleDollarSign,
  Flame,
  Pencil,
  Target,
  Trash2,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import type { GoalDataFlag, GoalMonitoringItem } from "@/lib/planning";
import { formatBRLDecimalString } from "@/lib/planningLocale";
import { goalFireContextFor } from "../wealth-intelligence/goalFireContext";
import { useGoalFireEntry } from "../wealth-intelligence/TransientAnalysisContext";
import { GOAL_STATUS_LABELS, GOAL_TYPE_LABELS, type Goal } from "./types";

const BRL = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
});

const PERCENT = new Intl.NumberFormat("pt-BR", {
  style: "percent",
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

const STATUS_TONE: Record<Goal["status"], StatusTone> = {
  ACTIVE: "positive",
  PAUSED: "warning",
  ACHIEVED: "info",
  CANCELLED: "neutral",
};

const PRIORITY_LABELS: Record<number, string> = {
  1: "Prioridade 1",
  2: "Prioridade 2",
  3: "Prioridade 3",
  4: "Prioridade 4",
  5: "Prioridade 5",
};

const DATA_FLAG_HINTS: Partial<Record<GoalDataFlag, string>> = {
  CURRENT_MISSING: "Informe o valor atual para acompanhar o progresso",
  MONTHLY_CONTRIBUTION_MISSING: "Defina um aporte mensal para simular prazos",
  CURRENT_NEGATIVE: "Valor atual negativo impede cálculo de progresso",
};

interface GoalCardProps {
  goal: Goal;
  monitoring?: GoalMonitoringItem;
  onEdit: (goal: Goal) => void;
  onDelete: (goal: Goal) => void;
}

export function GoalCard({ goal, monitoring, onEdit, onDelete }: GoalCardProps) {
  const fireEntry = useGoalFireEntry();
  const canContinueInFire =
    fireEntry?.goalFireOwnerId && goalFireContextFor(goal, fireEntry.goalFireOwnerId);
  const hasCurrentAmount = goal.current_amount !== null && goal.current_amount !== undefined;
  const authoritativePct =
    monitoring?.completion_percent !== null && monitoring?.completion_percent !== undefined
      ? Number(monitoring.completion_percent)
      : goal.progress_pct;
  const hasGovernedProgress =
    hasCurrentAmount && authoritativePct !== null && authoritativePct !== undefined && Number.isFinite(authoritativePct);
  const visualProgress = hasGovernedProgress
    ? Math.min(100, Math.max(0, authoritativePct as number))
    : null;
  const progressLabel = hasGovernedProgress
    ? PERCENT.format((authoritativePct as number) / 100)
    : null;
  const gapAmount = monitoring?.gap_amount ?? null;
  const gapNumber = gapAmount !== null ? Number(gapAmount) : null;
  const actionableHints = (monitoring?.data_flags ?? [])
    .map((flag) => DATA_FLAG_HINTS[flag])
    .filter((hint): hint is string => Boolean(hint));

  return (
    <SurfaceCard as="article" className="flex min-w-0 flex-col p-5">
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted-foreground">
            {GOAL_TYPE_LABELS[goal.goal_type]}
          </p>
          <h2 className="mt-0.5 truncate text-base font-semibold text-foreground" title={goal.name}>
            {goal.name}
          </h2>
        </div>
        <div className="flex shrink-0 flex-wrap justify-end gap-1.5">
          {goal.priority ? (
            <StatusBadge tone="neutral">{PRIORITY_LABELS[goal.priority]}</StatusBadge>
          ) : null}
          <StatusBadge tone={STATUS_TONE[goal.status]}>
            {GOAL_STATUS_LABELS[goal.status]}
          </StatusBadge>
        </div>
      </header>

      {/* Governed Progress Bar */}
      <div className="mt-4 min-h-10">
        {hasGovernedProgress && visualProgress !== null && progressLabel ? (
          <div>
            <div className="mb-1.5 flex items-end justify-between gap-3">
              <span className="text-[11px] font-medium text-muted-foreground">
                {gapAmount !== null && gapNumber !== null && Number.isFinite(gapNumber)
                  ? gapNumber > 0
                    ? `Faltam ${formatBRLDecimalString(gapAmount)}`
                    : gapNumber === 0
                      ? "Objetivo atingido"
                      : "Objetivo superado"
                  : "Progresso"}
              </span>
              <span className="financial-figure text-sm font-semibold text-brand">
                {progressLabel}
              </span>
            </div>
            <div
              role="progressbar"
              aria-label={`Progresso da meta ${goal.name}`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={visualProgress}
              aria-valuetext={progressLabel}
              className="h-2 overflow-hidden rounded-full bg-muted"
            >
              <div
                className="h-full rounded-full bg-brand transition-[width] motion-reduce:transition-none"
                style={{ width: `${visualProgress}%` }}
              />
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-dashed border-border bg-surface/50 px-3 py-2 text-xs text-muted-foreground">
            <span className="inline-flex items-center gap-2">
              <Target aria-hidden="true" className="h-3.5 w-3.5 shrink-0" />
              {actionableHints[0] ?? "Progresso ainda não disponível"}
            </span>
            <button
              type="button"
              onClick={() => onEdit(goal)}
              className="text-[11px] font-semibold text-brand hover:underline"
            >
              Completar dados
            </button>
          </div>
        )}
      </div>

      {hasGovernedProgress && actionableHints.length > 0 && (
        <div className="mt-2 flex items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface/40 px-3 py-1.5 text-[11px] text-muted-foreground">
          <span>{actionableHints[0]}</span>
          <button
            type="button"
            onClick={() => onEdit(goal)}
            className="shrink-0 font-semibold text-brand hover:underline"
          >
            Informar
          </button>
        </div>
      )}

      {/* Compact 4-metric strip (2x2 avoids truncation in 2-column desktop grids) */}
      <dl className="mt-4 grid grid-cols-2 gap-2.5 border-t border-border-subtle pt-4 text-xs">
        <div className="min-w-0 rounded-lg border border-border-subtle bg-surface/60 px-2.5 py-2">
          <dt className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
            Valor atual
          </dt>
          <dd
            className="financial-figure mt-0.5 truncate font-semibold text-foreground"
            title={hasCurrentAmount ? BRL.format(goal.current_amount as number) : "Não informado"}
          >
            {hasCurrentAmount ? BRL.format(goal.current_amount as number) : "Não informado"}
          </dd>
        </div>
        <div className="min-w-0 rounded-lg border border-border-subtle bg-surface/60 px-2.5 py-2">
          <dt className="flex items-center gap-1 text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
            <CircleDollarSign aria-hidden="true" className="h-3 w-3" />
            Aporte
          </dt>
          <dd
            className="financial-figure mt-0.5 truncate font-semibold text-foreground"
            title={
              goal.monthly_contribution !== null && goal.monthly_contribution !== undefined
                ? `${BRL.format(goal.monthly_contribution)}/mês`
                : "Não informado"
            }
          >
            {goal.monthly_contribution !== null && goal.monthly_contribution !== undefined
              ? `${BRL.format(goal.monthly_contribution)}/mês`
              : "Não informado"}
          </dd>
        </div>
        <div className="min-w-0 rounded-lg border border-border-subtle bg-surface/60 px-2.5 py-2">
          <dt className="flex items-center gap-1 text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
            <CalendarDays aria-hidden="true" className="h-3 w-3" />
            Data-alvo
          </dt>
          <dd className="financial-figure mt-0.5 truncate font-semibold text-foreground">
            {goal.target_date
              ? new Date(`${goal.target_date}T00:00:00`).toLocaleDateString("pt-BR")
              : "Não informada"}
          </dd>
        </div>
        <div className="min-w-0 rounded-lg border border-brand/25 bg-brand-subtle/60 px-2.5 py-2">
          <dt className="text-[10px] font-medium uppercase tracking-wider text-brand">Objetivo</dt>
          <dd
            className="financial-figure mt-0.5 truncate font-semibold text-foreground"
            title={BRL.format(goal.target_amount)}
          >
            {BRL.format(goal.target_amount)}
          </dd>
        </div>
      </dl>

      {goal.description ? (
        <details className="group mt-3 border-t border-border-subtle pt-3 text-xs text-muted-foreground">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-2 font-medium text-muted-foreground hover:text-foreground">
            Detalhes da meta
            <ChevronDown
              aria-hidden="true"
              className="h-4 w-4 transition-transform group-open:rotate-180"
            />
          </summary>
          <p className="mt-2 leading-5 text-muted-foreground">{goal.description}</p>
        </details>
      ) : null}

      <footer className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-3.5 mt-4">
        <div className="flex flex-wrap items-center gap-1.5">
          <Button asChild variant="outline" size="sm">
            <Link
              href={`/wealth-intelligence/planning?intent=objective&task=goals&goal=${encodeURIComponent(goal.id)}`}
            >
              <Target aria-hidden="true" className="h-3.5 w-3.5 text-brand" />
              Simular esta meta
            </Link>
          </Button>
          {canContinueInFire ? (
            <Button asChild variant="ghost" size="sm">
              <Link
                href="/wealth-intelligence/fire"
                onNavigate={(event) => {
                  if (!fireEntry.startGoalFire(goal)) event.preventDefault();
                }}
              >
                <Flame aria-hidden="true" className="h-3.5 w-3.5 text-warning-foreground" />
                Continuar no FIRE
              </Link>
            </Button>
          ) : null}
        </div>

        <div className="flex items-center gap-1.5">
          <Button type="button" variant="ghost" size="sm" onClick={() => onEdit(goal)}>
            <Pencil aria-hidden="true" className="h-3.5 w-3.5" />
            Editar
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="text-destructive hover:bg-destructive/10 hover:text-destructive"
            onClick={() => onDelete(goal)}
          >
            <Trash2 aria-hidden="true" className="h-3.5 w-3.5" />
            Excluir
          </Button>
        </div>
      </footer>
    </SurfaceCard>
  );
}
