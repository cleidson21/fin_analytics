"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { AlertTriangle, CheckCircle2, Pencil, Plus, Tag, Wallet } from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { Input, Select } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { MonthStepper } from "@/components/ui/MonthStepper";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { APIRequestError } from "@/lib/api";
import { getCategoryColor } from "@/lib/colors";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";
import { resolveMonth } from "@/lib/period";
import { formatBRLDecimalString } from "@/lib/planningLocale";
import { cn } from "@/lib/utils";

type Category = { provider: string; name: string; display_name?: string };

type BudgetRow = {
  category_provider: string;
  category_name: string;
  limit_brl: string | null;
  category_display_name?: string;
  revision: number;
  realized_brl: string | null;
  remaining_brl: string | null;
  exceeded_brl: string | null;
  used_percent: string | null;
  uncovered_count: number;
  provisional: boolean;
};

type Budget = {
  month: string;
  partial_month: boolean;
  planned_brl: string | null;
  realized_brl: string | null;
  provisional: boolean;
  categories: BudgetRow[];
};

type BudgetFilter = "ALL" | "LIMITED" | "EXCEEDED" | "UNLIMITED";

function safeBRL(value: string | null | undefined, fallback = "Indisponível"): string {
  if (value == null || value === "") return fallback;
  try {
    return formatBRLDecimalString(value);
  } catch {
    return `${value} BRL`;
  }
}

function formatCategoryLabel(row: BudgetRow): string {
  if (row.category_display_name) return row.category_display_name;
  if (row.category_provider === "finanalytics") return row.category_name;
  return row.category_name.toLowerCase().replace(/_/g, " ");
}

function isExceeded(row: BudgetRow): boolean {
  return Boolean(row.exceeded_brl && row.exceeded_brl !== "0" && row.exceeded_brl !== "0.00");
}

function parsePercentNumber(value: string | null): number | null {
  if (value == null) return null;
  const parsed = Number.parseFloat(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function MonthlyBudgetPageBody() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [month, setMonthState] = useState(() => resolveMonth(searchParams.get("month")));

  const setMonth = useCallback(
    (nextMonth: string) => {
      setMonthState(nextMonth);
      const next = new URLSearchParams(searchParams.toString());
      next.set("month", nextMonth);
      router.replace(`${pathname}?${next.toString()}`, { scroll: false });
    },
    [pathname, router, searchParams],
  );

  const budgetSubnav = useMemo(
    () => [
      { id: "limits", label: "Limites", href: `/budget?month=${encodeURIComponent(month)}`, icon: Wallet },
      { id: "categories", label: "Categorias", href: `/categories?month=${encodeURIComponent(month)}`, icon: Tag },
    ],
    [month],
  );
  const [budget, setBudget] = useState<Budget | null>(null);
  const [catalog, setCatalog] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<{ kind: "blocked" | "error"; message: string } | null>(null);
  const [feedback, setFeedback] = useState<{ tone: "positive" | "negative"; message: string } | null>(null);
  const [filter, setFilter] = useState<BudgetFilter>("ALL");

  // Modal state for creating / editing a limit
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingLabel, setEditingLabel] = useState<string | null>(null);
  const [selected, setSelected] = useState("");
  const [limit, setLimit] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);

  const load = useCallback(async (signal: AbortSignal) => {
    setLoading(true);
    setLoadError(null);
    try {
      const [data, categories] = await Promise.all([
        requestLedgerFromAPI<Budget>(`/budget/monthly/${month}`, { signal }),
        requestLedgerFromAPI<Category[]>("/budget/monthly/categories", { signal }),
      ]);
      if (!signal.aborted) {
        setBudget(data);
        setCatalog(categories);
      }
    } catch (error) {
      if (signal.aborted) return;
      setBudget(null);
      if (error instanceof APIRequestError && error.status === 503) {
        setLoadError({
          kind: "blocked",
          message: "O orçamento aguarda a atualização do banco desta instalação.",
        });
      } else {
        setLoadError({
          kind: "error",
          message: "Não foi possível consultar o orçamento.",
        });
      }
    } finally {
      if (!signal.aborted) setLoading(false);
    }
  }, [month]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load, revision]);

  function openNewLimitModal() {
    setEditingLabel(null);
    setSelected("");
    setLimit("");
    setDialogOpen(true);
  }

  function openEditLimitModal(row: BudgetRow) {
    setEditingLabel(formatCategoryLabel(row));
    setSelected(`${row.category_provider}\u0000${row.category_name}`);
    setLimit(row.limit_brl ?? "");
    setDialogOpen(true);
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    const category = catalog.find((item) => `${item.provider}\u0000${item.name}` === selected);
    if (!category || busy) return;
    const previous = budget?.categories.find(
      (item) =>
        item.category_provider === category.provider && item.category_name === category.name,
    );
    setBusy(true);
    setFeedback(null);
    try {
      await requestLedgerFromAPI("/budget/monthly/limits", {
        method: "PUT",
        body: JSON.stringify({
          month,
          category_provider: category.provider,
          category_name: category.name,
          limit_brl: limit,
          expected_revision: previous?.revision ?? 0,
        }),
      });
      setDialogOpen(false);
      setLimit("");
      setSelected("");
      setFeedback({ tone: "positive", message: "Limite salvo." });
      setRevision((value) => value + 1);
    } catch (error) {
      setFeedback({
        tone: "negative",
        message:
          error instanceof APIRequestError && error.status === 409
            ? "O limite mudou em outra sessão. Recarregue antes de editar."
            : "Não foi possível salvar o limite.",
      });
    } finally {
      setBusy(false);
    }
  }

  const stats = useMemo(() => {
    const rows = budget?.categories ?? [];
    const limited = rows.filter((r) => r.limit_brl !== null);
    const exceeded = rows.filter(isExceeded);
    const unlimited = rows.filter((r) => r.limit_brl === null);
    const hasUncovered = rows.some((r) => r.uncovered_count > 0);
    return {
      all: rows.length,
      limited: limited.length,
      exceeded: exceeded.length,
      unlimited: unlimited.length,
      hasUncovered,
    };
  }, [budget]);

  const filteredRows = useMemo(() => {
    const rows = budget?.categories ?? [];
    if (filter === "LIMITED") return rows.filter((r) => r.limit_brl !== null);
    if (filter === "EXCEEDED") return rows.filter(isExceeded);
    if (filter === "UNLIMITED") return rows.filter((r) => r.limit_brl === null);
    return rows;
  }, [budget, filter]);

  return (
    <PageLayout title="Orçamento mensal" hideTitle>
      <div className="min-w-0 space-y-5">
        {/* Sub-navigation + Month Stepper + Primary CTA */}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-center gap-2">
            <h1 className="sr-only">Orçamento mensal</h1>
            <SegmentedTabs
              items={budgetSubnav}
              activeId="limits"
              ariaLabel="Subáreas de Orçamento"
            />
            <ContextualHelp
              variant="tooltip"
              label="Sobre os limites do orçamento mensal"
            >
              <p>
                Compara os limites planejados às despesas classificadas da competência selecionada.
              </p>
            </ContextualHelp>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <MonthStepper month={month} onChange={setMonth} />
            <Button
              type="button"
              onClick={openNewLimitModal}
              disabled={loading || Boolean(loadError) || catalog.length === 0}
            >
              <Plus aria-hidden="true" className="h-4 w-4" />
              Definir limite
            </Button>
          </div>
        </div>

        {/* Save feedback */}
        {feedback && (
          <div role="status">
            <StatusBadge tone={feedback.tone}>{feedback.message}</StatusBadge>
          </div>
        )}

        {/* Loading / Error */}
        {loading && !budget ? (
          <StatePanel kind="loading" description="Carregando orçamento da competência…" />
        ) : loadError ? (
          <StatePanel
            kind={loadError.kind}
            title="Orçamento indisponível"
            description={loadError.message}
            action={
              loadError.kind === "error" ? (
                <Button type="button" variant="outline" size="sm" onClick={() => setRevision((v) => v + 1)}>
                  Tentar novamente
                </Button>
              ) : undefined
            }
          />
        ) : budget ? (
          <>
            {/* Status badges for partial month / provisional */}
            {(budget.partial_month || budget.provisional) && (
              <div className="flex flex-wrap items-center gap-2">
                {budget.partial_month && (
                  <StatusBadge tone="info" dot>
                    Competência em andamento
                  </StatusBadge>
                )}
                {budget.provisional && (
                  <StatusBadge tone="warning" dot>
                    Inclui valores provisórios
                  </StatusBadge>
                )}
              </div>
            )}

            {/* 3 KPI Summary Cards */}
            <section aria-label="Resumo do orçamento" className="grid gap-4 md:grid-cols-3">
              <FinancialKpiCard
                label="Limites planejados"
                value={safeBRL(budget.planned_brl, "Sem limites")}
                unavailable={budget.planned_brl === null}
                icon={Wallet}
                note={`${stats.limited} categoria${stats.limited !== 1 ? "s" : ""} com limite`}
              />

              <FinancialKpiCard
                label="Despesas elegíveis"
                value={
                  budget.realized_brl !== null
                    ? safeBRL(budget.realized_brl)
                    : stats.hasUncovered
                      ? "Moeda indisponível"
                      : "Sem despesas no mês"
                }
                unavailable={budget.realized_brl === null}
                note={
                  budget.realized_brl !== null
                    ? "Despesas classificadas em BRL"
                    : stats.hasUncovered
                      ? "Há lançamentos sem conversão em BRL"
                      : "Nenhuma despesa classificada na competência"
                }
              />

              <FinancialKpiCard
                label="Situação dos limites"
                value={
                  stats.exceeded > 0
                    ? `${stats.exceeded} excedido${stats.exceeded !== 1 ? "s" : ""}`
                    : stats.limited > 0
                      ? "Dentro do plano"
                      : "Sem limites ativos"
                }
                valueClassName={
                  stats.exceeded > 0
                    ? "text-financial-negative"
                    : stats.limited > 0
                      ? "text-financial-positive"
                      : "text-muted-foreground text-lg"
                }
                icon={stats.exceeded > 0 ? AlertTriangle : CheckCircle2}
                iconClassName={
                  stats.exceeded > 0
                    ? "border-destructive/25 bg-destructive/10 text-destructive"
                    : stats.limited > 0
                      ? "border-financial-positive/25 bg-financial-positive/10 text-financial-positive"
                      : undefined
                }
                note={`${stats.all} categorias na competência`}
              />
            </section>

            {/* Filter tabs */}
            {budget.categories.length > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <SegmentedTabs
                  activeId={filter}
                  onChange={(id) => setFilter(id as BudgetFilter)}
                  ariaLabel="Filtrar categorias do orçamento"
                  items={[
                    { id: "ALL", label: "Todas", count: stats.all },
                    { id: "LIMITED", label: "Com limite", count: stats.limited },
                    { id: "EXCEEDED", label: "Excedidas", count: stats.exceeded },
                    { id: "UNLIMITED", label: "Sem limite", count: stats.unlimited },
                  ]}
                />
              </div>
            )}

            {/* Category Budget Rows */}
            {budget.categories.length === 0 ? (
              <StatePanel
                kind="empty"
                title="Sem categorias nesta competência"
                description="Não há despesas classificadas nem limites cadastrados neste mês."
                action={
                  catalog.length > 0 ? (
                    <Button type="button" size="sm" onClick={openNewLimitModal}>
                      <Plus aria-hidden="true" className="h-3.5 w-3.5" />
                      Definir primeiro limite
                    </Button>
                  ) : undefined
                }
              />
            ) : filteredRows.length === 0 ? (
              <StatePanel
                kind="empty"
                description="Nenhuma categoria corresponde a este filtro."
                action={
                  <Button type="button" variant="outline" size="sm" onClick={() => setFilter("ALL")}>
                    Mostrar todas
                  </Button>
                }
              />
            ) : (
              <SurfaceCard as="section" aria-label="Limites por categoria" className="overflow-hidden">
                <ul className="divide-y divide-border-subtle">
                  {filteredRows.map((row, index) => {
                    const exceeded = isExceeded(row);
                    const pctNum = parsePercentNumber(row.used_percent);
                    const barPct = pctNum !== null ? Math.min(100, Math.max(0, pctNum)) : 0;
                    const barColor = exceeded
                      ? "bg-financial-negative"
                      : pctNum !== null && pctNum >= 85
                        ? "bg-warning"
                        : "bg-brand";
                    const dotColor = getCategoryColor(row.category_name, index);

                    return (
                      <li
                        key={`${row.category_provider}:${row.category_name}`}
                        className="px-4 py-3.5 transition-colors hover:bg-surface/60 sm:px-5"
                      >
                        <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
                          {/* Category identity */}
                          <div className="flex min-w-0 items-center gap-2.5">
                            <span
                              aria-hidden="true"
                              className="h-2.5 w-2.5 shrink-0 rounded-full"
                              style={{ backgroundColor: dotColor }}
                            />
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="truncate text-sm font-semibold capitalize text-foreground">
                                  {formatCategoryLabel(row)}
                                </span>
                                {row.category_provider === "finanalytics" && (
                                  <StatusBadge tone="brand">Própria</StatusBadge>
                                )}
                                {row.provisional && (
                                  <StatusBadge tone="warning">Provisório</StatusBadge>
                                )}
                                {row.uncovered_count > 0 && (
                                  <StatusBadge tone="unavailable">
                                    {row.uncovered_count} sem cobertura
                                  </StatusBadge>
                                )}
                              </div>
                            </div>
                          </div>

                          {/* Amounts + Action */}
                          <div className="flex flex-wrap items-center justify-between gap-3 sm:justify-end">
                            <div className="flex flex-wrap items-center gap-2 text-right">
                              <span
                                className={cn(
                                  "financial-figure text-sm font-semibold",
                                  row.realized_brl === null
                                    ? "text-xs font-medium text-muted-foreground"
                                    : "text-foreground",
                                )}
                              >
                                {row.realized_brl !== null
                                  ? safeBRL(row.realized_brl)
                                  : row.uncovered_count > 0
                                    ? "Moeda indisponível"
                                    : "Sem despesas"}
                              </span>
                              <span className="text-xs text-muted-foreground">
                                / {safeBRL(row.limit_brl, "sem limite")}
                              </span>
                              {row.limit_brl !== null && (
                                <StatusBadge
                                  tone={
                                    row.realized_brl === null
                                      ? row.uncovered_count > 0
                                        ? "unavailable"
                                        : "neutral"
                                      : exceeded
                                        ? "negative"
                                        : pctNum !== null && pctNum >= 85
                                          ? "warning"
                                          : "positive"
                                  }
                                  className="financial-figure"
                                >
                                  {row.realized_brl === null
                                    ? row.uncovered_count > 0
                                      ? "Moeda indisponível"
                                      : "Sem gastos no mês"
                                    : exceeded
                                      ? `Excedido ${safeBRL(row.exceeded_brl)}`
                                      : `Restam ${safeBRL(row.remaining_brl)}`}
                                  {row.used_percent !== null ? ` · ${row.used_percent}%` : ""}
                                </StatusBadge>
                              )}
                            </div>

                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={() => openEditLimitModal(row)}
                            >
                              <Pencil aria-hidden="true" className="h-3.5 w-3.5" />
                              {row.limit_brl !== null ? "Editar" : "Definir"}
                            </Button>
                          </div>
                        </div>

                        {/* Progress Bar when limit is set */}
                        {row.limit_brl !== null && (
                          <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-muted">
                            <div
                              className={cn(
                                "h-full rounded-full transition-all duration-300 motion-reduce:transition-none",
                                barColor,
                              )}
                              style={{ width: `${barPct}%` }}
                            />
                          </div>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </SurfaceCard>
            )}
          </>
        ) : null}

        <p className="text-xs text-muted-foreground">
          O saldo restante representa apenas o planejamento desta competência, sem gerar compromissos
          automáticos.
        </p>
      </div>

      {/* Modal Dialog for Defining / Editing Category Limit */}
      <ModalDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        title={editingLabel ? `Editar limite · ${editingLabel}` : "Definir limite mensal"}
        description="Informe o valor máximo planejado em reais (ex.: 1500.00) para a categoria nesta competência."
      >
        <form onSubmit={save} className="space-y-4">
          <label className="block space-y-1.5 text-xs font-medium text-foreground">
            <span>Categoria</span>
            <Select
              required
              value={selected}
              onChange={(event) => {
                setSelected(event.target.value);
                const match = budget?.categories.find(
                  (c) => `${c.category_provider}\u0000${c.category_name}` === event.target.value,
                );
                setLimit(match?.limit_brl ?? "");
              }}
            >
              <option value="">Selecione uma categoria</option>
              {catalog.map((item) => (
                <option
                  key={`${item.provider}:${item.name}`}
                  value={`${item.provider}\u0000${item.name}`}
                >
                  {item.display_name ?? item.name} ·{" "}
                  {item.provider === "finanalytics" ? "própria" : item.provider}
                </option>
              ))}
            </Select>
          </label>

          <label className="block space-y-1.5 text-xs font-medium text-foreground">
            <span>Limite em BRL</span>
            <Input
              required
              inputMode="decimal"
              pattern="(0|[1-9][0-9]{0,9})(\.[0-9]{2})?"
              placeholder="Ex.: 1200.00"
              value={limit}
              onChange={(event) => setLimit(event.target.value)}
            />
          </label>

          <div className="flex items-center justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" disabled={busy}>
              {busy ? "Salvando…" : "Salvar limite"}
            </Button>
          </div>
        </form>
      </ModalDialog>
    </PageLayout>
  );
}

export default function MonthlyBudgetPage() {
  return (
    <Suspense fallback={<div className="p-6 text-sm text-muted-foreground">Carregando orçamento…</div>}>
      <MonthlyBudgetPageBody />
    </Suspense>
  );
}
