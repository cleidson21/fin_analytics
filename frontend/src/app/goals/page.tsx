"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Calculator, CheckCircle2, CircleDollarSign, Plus, RefreshCw, Target } from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { fetchFromAPI } from "@/lib/api";
import {
  getGoalMonitoringOverview,
  type GoalMonitoringItem,
  type GoalMonitoringOverviewResponse,
} from "@/lib/planning";
import { formatCurrency } from "@/lib/utils";
import { GoalBatchContributionDrawer } from "./GoalBatchContributionDrawer";
import { GoalCard } from "./GoalCard";
import { ConfirmDeleteDialog, GoalFormModal } from "./GoalFormModal";
import type { Goal, GoalCreatePayload, GoalStatus, GoalUpdatePayload } from "./types";

type StatusFilter = "ALL" | GoalStatus;

export default function GoalsPage() {
  const [goals, setGoals] = useState<Goal[]>([]);
  const [overview, setOverview] = useState<GoalMonitoringOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("ALL");

  const [showCreate, setShowCreate] = useState(false);
  const [showBatchDrawer, setShowBatchDrawer] = useState(false);
  const [editingGoal, setEditingGoal] = useState<Goal | null>(null);
  const [deletingGoal, setDeletingGoal] = useState<Goal | null>(null);

  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const loadGoals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [goalsData, overviewData] = await Promise.all([
        fetchFromAPI<Goal[]>("/goals"),
        getGoalMonitoringOverview().catch(() => null),
      ]);
      setGoals(goalsData ?? []);
      setOverview(overviewData ?? null);
    } catch {
      setError("Não foi possível carregar as metas.");
    } finally {
      setLoading(false);
    }
  }, []);

  const monitoringByGoalId = useMemo(() => {
    const map = new Map<string, GoalMonitoringItem>();
    for (const item of overview?.goals ?? []) {
      map.set(item.goal_id, item);
    }
    return map;
  }, [overview]);

  useEffect(() => {
    void loadGoals();
  }, [loadGoals]);

  const handleCreate = async (payload: GoalCreatePayload | GoalUpdatePayload) => {
    setSaving(true);
    try {
      await fetchFromAPI("/goals", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setShowCreate(false);
      await loadGoals();
    } finally {
      setSaving(false);
    }
  };

  const handleUpdate = async (payload: GoalCreatePayload | GoalUpdatePayload) => {
    if (!editingGoal) return;
    setSaving(true);
    try {
      await fetchFromAPI(`/goals/${editingGoal.id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      setEditingGoal(null);
      await loadGoals();
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!deletingGoal) return;
    setDeleting(true);
    try {
      await fetchFromAPI(`/goals/${deletingGoal.id}`, {
        method: "DELETE",
      });
      setDeletingGoal(null);
      await loadGoals();
    } finally {
      setDeleting(false);
    }
  };

  const stats = useMemo(() => {
    const active = goals.filter((g) => g.status === "ACTIVE");
    const achieved = goals.filter((g) => g.status === "ACHIEVED");
    const paused = goals.filter((g) => g.status === "PAUSED");
    const activeWithContribution = active.filter(
      (g) => g.monthly_contribution !== null && g.monthly_contribution !== undefined,
    );
    const totalMonthlyPlanned =
      activeWithContribution.length > 0
        ? activeWithContribution.reduce((sum, g) => sum + (g.monthly_contribution ?? 0), 0)
        : null;
    return {
      activeCount: active.length,
      achievedCount: achieved.length,
      pausedCount: paused.length,
      totalMonthlyPlanned,
      activeWithContributionCount: activeWithContribution.length,
    };
  }, [goals]);

  const filteredGoals = useMemo(
    () =>
      statusFilter === "ALL" ? goals : goals.filter((goal) => goal.status === statusFilter),
    [goals, statusFilter],
  );

  return (
    <PageLayout title="Metas" subtitle="" hideTitle>
      <main className="mx-auto w-full max-w-6xl space-y-5 py-1">
        <h1 className="sr-only">Metas</h1>

        {/* Compact executive toolbar */}
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-xs text-muted-foreground" aria-live="polite">
              {loading
                ? "Carregando…"
                : goals.length === 0
                  ? "Nenhuma meta cadastrada"
                  : `${goals.length} ${goals.length === 1 ? "meta" : "metas"}`}
            </p>
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre o acompanhamento de metas"
              title="Metas declaradas pelo titular"
            >
              <p>
                Os objetivos, valores atuais e aportes mensais são declarados por você. O
                percentual de progresso só é exibido quando o contrato retorna o cálculo elegível
                para a meta — nunca é fabricado no navegador.
              </p>
            </ContextualHelp>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {stats.activeCount > 0 && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setShowBatchDrawer(true)}
              >
                <Calculator aria-hidden="true" className="h-3.5 w-3.5 text-brand" />
                Simular aportes
              </Button>
            )}
            <Button id="btn-create-goal" type="button" size="sm" onClick={() => setShowCreate(true)}>
              <Plus aria-hidden="true" className="h-4 w-4" />
              Nova meta
            </Button>
          </div>
        </header>

        {error && (
          <StatePanel
            kind="error"
            compact
            title="Não foi possível carregar as metas"
            description={error}
            action={
              <Button type="button" variant="outline" size="sm" onClick={() => void loadGoals()}>
                <RefreshCw aria-hidden="true" className="h-3.5 w-3.5" />
                Tentar novamente
              </Button>
            }
          />
        )}

        {loading && (
          <div aria-label="Carregando metas" className="space-y-4">
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
              {[1, 2, 3].map((i) => (
                <div
                  key={i}
                  aria-hidden="true"
                  className="h-24 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none"
                />
              ))}
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              {[1, 2].map((i) => (
                <div
                  key={i}
                  aria-hidden="true"
                  className="h-52 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none"
                />
              ))}
            </div>
          </div>
        )}

        {!loading && !error && goals.length === 0 && (
          <StatePanel
            kind="empty"
            title="Nenhuma meta cadastrada"
            description="Cadastre um objetivo para acompanhar prazos, aportes planejados e simular cenários."
            action={
              <Button type="button" size="sm" onClick={() => setShowCreate(true)}>
                <Plus aria-hidden="true" className="h-4 w-4" />
                Criar primeira meta
              </Button>
            }
          />
        )}

        {!loading && goals.length > 0 && (
          <>
            {/* Executive summary strip */}
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
              <FinancialKpiCard
                label="Metas ativas"
                value={String(stats.activeCount)}
                note={
                  overview
                    ? `${overview.summary.in_progress} em andamento${
                        overview.summary.unavailable > 0
                          ? ` · ${overview.summary.unavailable} sem valor atual`
                          : ""
                      }`
                    : stats.pausedCount > 0
                      ? `${stats.pausedCount} pausada${stats.pausedCount > 1 ? "s" : ""}`
                      : "Em acompanhamento"
                }
                icon={Target}
              />
              <FinancialKpiCard
                label="Metas alcançadas"
                value={String(
                  overview
                    ? overview.summary.achieved + overview.summary.exceeded
                    : stats.achievedCount,
                )}
                valueClassName={
                  (overview
                    ? overview.summary.achieved + overview.summary.exceeded
                    : stats.achievedCount) > 0
                    ? "text-financial-positive"
                    : undefined
                }
                note={`De ${goals.length} cadastrada${goals.length > 1 ? "s" : ""}`}
                icon={CheckCircle2}
              />
              <FinancialKpiCard
                label="Aporte mensal planejado"
                value={
                  stats.totalMonthlyPlanned !== null
                    ? formatCurrency(stats.totalMonthlyPlanned)
                    : "Não informado"
                }
                unavailable={stats.totalMonthlyPlanned === null}
                note={
                  stats.totalMonthlyPlanned !== null
                    ? `Soma declarada em ${stats.activeWithContributionCount} meta${stats.activeWithContributionCount > 1 ? "s" : ""} ativa${stats.activeWithContributionCount > 1 ? "s" : ""}`
                    : "Informe aportes nas metas ativas"
                }
                icon={CircleDollarSign}
              />
            </div>

            {goals.length > 1 && (
              <SegmentedTabs
                activeId={statusFilter}
                onChange={(id) => setStatusFilter(id as StatusFilter)}
                ariaLabel="Filtrar metas por status"
                items={[
                  { id: "ALL", label: "Todas", count: goals.length },
                  { id: "ACTIVE", label: "Ativas", count: stats.activeCount },
                  { id: "PAUSED", label: "Pausadas", count: stats.pausedCount },
                  { id: "ACHIEVED", label: "Concluídas", count: stats.achievedCount },
                ]}
              />
            )}

            {filteredGoals.length === 0 ? (
              <StatePanel
                kind="empty"
                compact
                title="Nenhuma meta neste status"
                description="Altere o filtro acima para visualizar as demais metas cadastradas."
              />
            ) : (
              <section aria-label="Metas cadastradas" className="grid gap-4 lg:grid-cols-2">
                {filteredGoals.map((goal) => (
                  <GoalCard
                    key={goal.id}
                    goal={goal}
                    monitoring={monitoringByGoalId.get(goal.id)}
                    onEdit={setEditingGoal}
                    onDelete={setDeletingGoal}
                  />
                ))}
              </section>
            )}
          </>
        )}

        {showCreate && (
          <GoalFormModal
            mode="create"
            onSave={handleCreate}
            onClose={() => setShowCreate(false)}
            saving={saving}
          />
        )}

        {editingGoal && (
          <GoalFormModal
            mode="edit"
            goal={editingGoal}
            onSave={handleUpdate}
            onClose={() => setEditingGoal(null)}
            saving={saving}
          />
        )}

        {deletingGoal && (
          <ConfirmDeleteDialog
            goal={deletingGoal}
            onConfirm={handleDelete}
            onCancel={() => setDeletingGoal(null)}
            deleting={deleting}
          />
        )}

        <GoalBatchContributionDrawer
          open={showBatchDrawer}
          onOpenChange={setShowBatchDrawer}
          goals={goals}
        />
      </main>
    </PageLayout>
  );
}
