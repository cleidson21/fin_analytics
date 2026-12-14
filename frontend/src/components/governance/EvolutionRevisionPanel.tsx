"use client";

import { useState } from "react";
import {
  AlertTriangle,
  Check,
  ChevronDown,
  ChevronRight,
  Layers,
  ShieldAlert,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { FieldLabel, Input, Textarea } from "@/components/ui/Field";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import {
  EVOLUTION_FIELD_META,
  formatCompetenceMonth,
  formatEvolutionFieldValue,
  formatExactDecimalPtBr,
  isEvolutionConflictComparison,
  translateEvolutionAction,
  translateImportLineReason,
  translatePeriodState,
  type EvolutionConflictComparison,
  type EvolutionDecisionDraft,
  type EvolutionReviewAction,
} from "@/lib/importGovernance";
import { cn } from "@/lib/utils";

export interface EvolutionConflictItem {
  line: number;
  label: string;
  status: string;
  reason: string | null;
  record_id?: string | null;
  previous_run_id?: string | null;
  decision_fingerprint?: string;
  review_eligible?: boolean;
  presentation_currency?: string | null;
  export_scope?: string | null;
  period_state?: string | null;
  comparison?: EvolutionConflictComparison | unknown;
}

interface EvolutionRevisionPanelProps {
  conflicts: EvolutionConflictItem[];
  decisions: Record<number, EvolutionDecisionDraft>;
  acknowledgeReview: boolean;
  decisionPreviewed: boolean;
  isReady: boolean;
  runStatus: string;
  stagingAvgByLine: Map<number, string | number | null | undefined>;
  onDecisionChange: (line: number, patch: Partial<EvolutionDecisionDraft>) => void;
  onBulkFillEligible: (action: EvolutionReviewAction, reason: string) => void;
  onAcknowledgeChange: (checked: boolean) => void;
}

export function EvolutionRevisionPanel({
  conflicts,
  decisions,
  acknowledgeReview,
  decisionPreviewed,
  isReady,
  runStatus,
  stagingAvgByLine,
  onDecisionChange,
  onBulkFillEligible,
  onAcknowledgeChange,
}: EvolutionRevisionPanelProps) {
  const [expandedLines, setExpandedLines] = useState<Record<number, boolean>>(() => {
    const initial: Record<number, boolean> = {};
    conflicts.forEach((item, index) => {
      initial[item.line] = conflicts.length <= 3 || index < 2;
    });
    return initial;
  });

  // Optional collective fill state (NEVER pre-selected, ONLY fills review_eligible items)
  const [bulkAction, setBulkAction] = useState<EvolutionReviewAction | "">("");
  const [bulkReason, setBulkReason] = useState("");
  const [bulkError, setBulkError] = useState<string | null>(null);

  const canAct = runStatus === "RUNNING";
  const eligibleConflicts = conflicts.filter(
    (item) => item.review_eligible === true && Boolean(item.decision_fingerprint),
  );
  const ineligibleConflicts = conflicts.filter(
    (item) => item.review_eligible !== true || !item.decision_fingerprint,
  );
  const hasAnyEligible = eligibleConflicts.length > 0;
  const allConflictsEligible =
    conflicts.length > 0 && ineligibleConflicts.length === 0 && hasAnyEligible;

  const reviewedCount = eligibleConflicts.filter((item) => {
    const draft = decisions[item.line];
    return Boolean(draft?.action && draft.reason.trim().length > 0);
  }).length;

  function toggleExpanded(line: number) {
    setExpandedLines((prev) => ({ ...prev, [line]: !(prev[line] ?? false) }));
  }

  function handleApplyBulk() {
    setBulkError(null);
    if (!bulkAction) {
      setBulkError("Escolha uma decisão (Manter informação anterior ou Atualizar competência) antes de preencher.");
      return;
    }
    if (!bulkReason.trim()) {
      setBulkError("Informe um motivo para preencher as decisões individuais.");
      return;
    }
    onBulkFillEligible(bulkAction, bulkReason.trim());
  }

  return (
    <SurfaceCard
      as="section"
      aria-label="Divergências identificadas"
      className={cn(
        "space-y-4 p-5",
        isReady ? "border-brand/35" : "border-destructive/30",
      )}
    >
      {/* Header + Progress Counter */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-foreground">
            Divergências identificadas ({conflicts.length})
          </h2>
          <p className="mt-0.5 text-xs text-muted-foreground">
            Compare cada competência registrada com o novo arquivo e escolha individualmente manter
            a versão anterior ou atualizar a competência.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {hasAnyEligible && (
            <StatusBadge
              tone={reviewedCount === eligibleConflicts.length ? "positive" : "info"}
            >
              {reviewedCount} de {eligibleConflicts.length}{" "}
              {eligibleConflicts.length === 1
                ? "competência revisada"
                : "competências revisadas"}
            </StatusBadge>
          )}
          <StatusBadge tone={isReady && decisionPreviewed ? "positive" : "negative"}>
            {isReady && decisionPreviewed ? "Revisão pronta para confirmar" : "Confirmação bloqueada"}
          </StatusBadge>
        </div>
      </div>

      {/* Warning when any conflict is structural / incompatible */}
      {ineligibleConflicts.length > 0 && hasAnyEligible && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-warning/35 bg-warning/10 px-4 py-3 text-xs text-foreground"
        >
          <ShieldAlert
            className="mt-0.5 h-4 w-4 shrink-0 text-warning-foreground"
            aria-hidden="true"
          />
          <div className="space-y-0.5">
            <p className="font-semibold">
              {ineligibleConflicts.length}{" "}
              {ineligibleConflicts.length === 1
                ? "conflito incompatível ou estrutural detectado"
                : "conflitos incompatíveis ou estruturais detectados"}
            </p>
            <p className="text-muted-foreground">
              Conflitos não comparáveis não podem ser resolvidos nesta revisão nem preenchidos
              coletivamente. A confirmação permanecerá bloqueada até correção na origem.
            </p>
          </div>
        </div>
      )}

      {/* Optional Collective Fill Helper (exclusively for eligible conflicts, >= 2) */}
      {canAct && eligibleConflicts.length >= 2 && (
        <div className="space-y-3 rounded-xl border border-border bg-surface/55 p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 font-semibold text-foreground">
              <Layers className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
              <span>Preenchimento coletivo (somente conflitos elegíveis)</span>
            </div>
            <span className="text-[11px] text-muted-foreground">
              Preenche as {eligibleConflicts.length} decisões individuais para sua revisão antes de
              recalcular
            </span>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-12 md:items-end">
            <div className="space-y-1.5 md:col-span-5">
              <FieldLabel htmlFor="bulk-evo-action">Ação para preencher</FieldLabel>
              <div className="flex flex-wrap gap-2" role="group" aria-label="Ação coletiva">
                <button
                  type="button"
                  aria-pressed={bulkAction === "KEEP_EXISTING"}
                  onClick={() => {
                    setBulkAction("KEEP_EXISTING");
                    setBulkError(null);
                  }}
                  className={cn(
                    "rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors",
                    bulkAction === "KEEP_EXISTING"
                      ? "border-brand/40 bg-brand/12 text-brand"
                      : "border-border bg-card text-muted-foreground hover:text-foreground",
                  )}
                >
                  Manter informação anterior
                </button>
                <button
                  type="button"
                  aria-pressed={bulkAction === "ADMIT_SOURCE"}
                  onClick={() => {
                    setBulkAction("ADMIT_SOURCE");
                    setBulkError(null);
                  }}
                  className={cn(
                    "rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors",
                    bulkAction === "ADMIT_SOURCE"
                      ? "border-brand/40 bg-brand/12 text-brand"
                      : "border-border bg-card text-muted-foreground hover:text-foreground",
                  )}
                >
                  Atualizar competência
                </button>
              </div>
            </div>

            <div className="space-y-1.5 md:col-span-4">
              <FieldLabel htmlFor="bulk-evo-reason">Motivo comum</FieldLabel>
              <Input
                id="bulk-evo-reason"
                type="text"
                maxLength={500}
                value={bulkReason}
                onChange={(e) => {
                  setBulkReason(e.target.value);
                  setBulkError(null);
                }}
                placeholder="Ex.: Reprocessamento mensal MyProfit"
              />
            </div>

            <div className="md:col-span-3">
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="w-full"
                onClick={handleApplyBulk}
              >
                Preencher {eligibleConflicts.length} elegíveis
              </Button>
            </div>
          </div>

          {bulkError && (
            <p role="alert" className="text-xs font-medium text-destructive">
              {bulkError}
            </p>
          )}
        </div>
      )}

      {/* Expandable Cards per Competence */}
      <div className="space-y-3">
        {conflicts.map((item) => {
          const isExpanded = expandedLines[item.line] ?? false;
          const isEligible = item.review_eligible === true && Boolean(item.decision_fingerprint);
          const draft = decisions[item.line] ?? { reason: "" };
          const isDecided = Boolean(draft.action && draft.reason.trim().length > 0);
          const periodMeta = translatePeriodState(item.period_state);
          const comp = isEvolutionConflictComparison(item.comparison) ? item.comparison : null;
          const fieldEntries = comp ? Object.entries(comp.fields) : [];
          const stagingAvg = stagingAvgByLine.get(item.line);

          return (
            <article
              key={item.line}
              aria-label={`Competência ${formatCompetenceMonth(item.label)}`}
              className={cn(
                "overflow-hidden rounded-xl border text-xs transition-colors",
                isEligible
                  ? isDecided
                    ? "border-brand/35 bg-card"
                    : "border-destructive/25 bg-destructive/4"
                  : "border-warning/35 bg-warning/5",
              )}
            >
              {/* Expandable Competence Summary Bar */}
              <button
                type="button"
                aria-expanded={isExpanded}
                onClick={() => toggleExpanded(item.line)}
                className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-surface/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  {isExpanded ? (
                    <ChevronDown className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                  ) : (
                    <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                  )}
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-foreground">
                        Competência {formatCompetenceMonth(item.label)}
                      </span>
                      <span className="text-[11px] text-muted-foreground">
                        Linha {item.line}
                      </span>
                      {item.period_state && (
                        <StatusBadge tone={periodMeta.tone}>{periodMeta.label}</StatusBadge>
                      )}
                      {item.presentation_currency && (
                        <StatusBadge tone="neutral">{item.presentation_currency}</StatusBadge>
                      )}
                      {fieldEntries.length > 0 && (
                        <span className="text-[11px] text-muted-foreground">
                          {fieldEntries.length}{" "}
                          {fieldEntries.length === 1 ? "campo alterado" : "campos alterados"}
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="shrink-0">
                  {!isEligible ? (
                    <StatusBadge tone="warning">Incompatível</StatusBadge>
                  ) : draft.action ? (
                    <StatusBadge tone={isDecided ? "positive" : "info"}>
                      {draft.action === "KEEP_EXISTING"
                        ? "Manter anterior"
                        : "Atualizar competência"}
                      {!isDecided ? " (falta motivo)" : ""}
                    </StatusBadge>
                  ) : (
                    <StatusBadge tone="negative">Revisão pendente</StatusBadge>
                  )}
                </div>
              </button>

              {/* Expanded Comparison & Decision Form */}
              {isExpanded && (
                <div className="space-y-3 border-t border-border-subtle px-4 py-4">
                  {/* Reason */}
                  <div className="rounded-lg border border-border-subtle bg-surface/60 px-3 py-2 text-foreground">
                    <span className="font-semibold">Motivo do conflito: </span>
                    {translateImportLineReason(item.reason)}
                  </div>

                  {/* Field-by-Field Comparison Table */}
                  {fieldEntries.length > 0 ? (
                    <div className="overflow-x-auto rounded-lg border border-border">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.06em] text-muted-foreground">
                          <tr>
                            <th className="px-3 py-2 font-semibold">Campo alterado</th>
                            <th className="px-3 py-2 text-right font-semibold">
                              Anteriormente registrado
                            </th>
                            <th className="px-3 py-2 text-right font-semibold">Novo arquivo</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border-subtle bg-card">
                          {fieldEntries.map(([field, diff]) => {
                            const meta = EVOLUTION_FIELD_META[field];
                            return (
                              <tr key={field}>
                                <td className="px-3 py-2 font-medium text-foreground">
                                  {meta?.label ?? field}
                                </td>
                                <td className="financial-figure px-3 py-2 text-right text-muted-foreground">
                                  {formatEvolutionFieldValue(
                                    field,
                                    diff.existing,
                                    item.presentation_currency,
                                  )}
                                </td>
                                <td className="financial-figure px-3 py-2 text-right font-semibold text-foreground">
                                  {formatEvolutionFieldValue(
                                    field,
                                    diff.source,
                                    item.presentation_currency,
                                  )}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      <div className="space-y-1 rounded-lg border border-border bg-card p-3">
                        <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                          Informação anteriormente registrada
                        </p>
                        <p className="text-foreground">
                          Já existe fechamento mensal gravado nesta conta para esta competência.
                        </p>
                      </div>
                      <div className="space-y-1 rounded-lg border border-border bg-card p-3">
                        <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                          Informação do novo arquivo
                        </p>
                        {stagingAvg != null ? (
                          <p className="financial-figure text-sm font-semibold text-foreground">
                            Patrimônio informado: {formatExactDecimalPtBr(stagingAvg)}
                          </p>
                        ) : (
                          <p className="text-foreground">
                            Competência {formatCompetenceMonth(item.label)} (linha {item.line})
                          </p>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Individual Decision Controls (ONLY for review_eligible items) */}
                  <div className="space-y-3 rounded-lg border border-border bg-card p-3.5">
                    <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                      Decisão para {formatCompetenceMonth(item.label)}
                    </p>

                    {isEligible && canAct ? (
                      <div className="space-y-3">
                        <div
                          role="radiogroup"
                          aria-label={`Decisão para competência ${formatCompetenceMonth(item.label)}`}
                          className="grid grid-cols-1 gap-2 sm:grid-cols-2"
                        >
                          {(["KEEP_EXISTING", "ADMIT_SOURCE"] as const).map((action) => {
                            const selected = draft.action === action;
                            return (
                              <button
                                key={action}
                                type="button"
                                role="radio"
                                aria-checked={selected}
                                onClick={() => onDecisionChange(item.line, { action })}
                                className={cn(
                                  "flex items-center justify-between gap-2 rounded-lg border px-3.5 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                                  selected
                                    ? "border-brand bg-brand/10 text-foreground"
                                    : "border-border bg-surface/40 text-muted-foreground hover:bg-surface hover:text-foreground",
                                )}
                              >
                                <div>
                                  <p className="text-xs font-semibold text-foreground">
                                    {translateEvolutionAction(action)}
                                  </p>
                                  <p className="mt-0.5 text-[11px] text-muted-foreground">
                                    {action === "KEEP_EXISTING"
                                      ? "Preserva o registro atual e documenta a revisão"
                                      : "Substitui o mês inteiro pelos valores do novo arquivo"}
                                  </p>
                                </div>
                                <span
                                  className={cn(
                                    "flex h-4 w-4 shrink-0 items-center justify-center rounded-full border",
                                    selected
                                      ? "border-brand bg-brand text-brand-foreground"
                                      : "border-border",
                                  )}
                                >
                                  {selected && <Check className="h-2.5 w-2.5" aria-hidden="true" />}
                                </span>
                              </button>
                            );
                          })}
                        </div>

                        <div className="space-y-1">
                          <FieldLabel htmlFor={`evo-reason-${item.line}`}>
                            Motivo da decisão ({formatCompetenceMonth(item.label)}) *
                          </FieldLabel>
                          <Textarea
                            id={`evo-reason-${item.line}`}
                            maxLength={500}
                            rows={2}
                            value={draft.reason}
                            placeholder="Explique o motivo para manter o registro anterior ou admitir o novo arquivo…"
                            onChange={(e) =>
                              onDecisionChange(item.line, { reason: e.target.value })
                            }
                          />
                        </div>
                      </div>
                    ) : (
                      <div className="flex items-start gap-2 text-muted-foreground">
                        <AlertTriangle
                          className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning-foreground"
                          aria-hidden="true"
                        />
                        <p>
                          {hasAnyEligible
                            ? "Este conflito não é elegível para revisão de competência (incompatibilidade estrutural, moeda ou escopo divergente). A exclusão parcial por linha não está disponível para MyProfit · Evolução."
                            : "A exclusão parcial por linha não está disponível para MyProfit · Evolução. Para prosseguir, revise a competência na origem e envie um novo arquivo corrigido, ou descarte esta revisão (os dados em staging permanecem preservados para auditoria)."}
                        </p>
                      </div>
                    )}
                  </div>

                  {/* Secondary Technical Metadata */}
                  <CollapsibleSection title="Detalhes técnicos da divergência">
                    <dl className="grid grid-cols-1 gap-2 text-[11px] sm:grid-cols-2">
                      <div>
                        <dt className="text-muted-foreground">Código do conflito</dt>
                        <dd className="font-mono text-foreground">{item.reason ?? "—"}</dd>
                      </div>
                      <div>
                        <dt className="text-muted-foreground">Linha do arquivo</dt>
                        <dd className="font-mono text-foreground">{item.line}</dd>
                      </div>
                      {item.export_scope && (
                        <div>
                          <dt className="text-muted-foreground">Escopo de exportação</dt>
                          <dd className="text-foreground">{item.export_scope}</dd>
                        </div>
                      )}
                      {item.previous_run_id && (
                        <div>
                          <dt className="text-muted-foreground">Execução anterior</dt>
                          <dd className="break-all font-mono text-foreground">
                            {item.previous_run_id}
                          </dd>
                        </div>
                      )}
                      {item.decision_fingerprint && (
                        <div className="sm:col-span-2">
                          <dt className="text-muted-foreground">Fingerprint da decisão</dt>
                          <dd className="break-all font-mono text-foreground">
                            {item.decision_fingerprint}
                          </dd>
                        </div>
                      )}
                    </dl>
                  </CollapsibleSection>
                </div>
              )}
            </article>
          );
        })}
      </div>

      {/* Explicit Evolution Review Acknowledgement (ONLY when all conflicts are eligible & active) */}
      {canAct && allConflictsEligible && (
        <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-brand/30 bg-brand-subtle/40 px-4 py-3 text-xs text-foreground">
          <input
            type="checkbox"
            checked={acknowledgeReview}
            onChange={(event) => onAcknowledgeChange(event.target.checked)}
          />
          <span>
            Confirmo que revisei individualmente as {eligibleConflicts.length}{" "}
            {eligibleConflicts.length === 1 ? "competência divergente" : "competências divergentes"}{" "}
            acima e autorizo o recálculo dos efeitos conforme as decisões registradas (manter
            anterior ou atualizar competência), preservando o histórico auditado.
          </span>
        </label>
      )}
    </SurfaceCard>
  );
}
