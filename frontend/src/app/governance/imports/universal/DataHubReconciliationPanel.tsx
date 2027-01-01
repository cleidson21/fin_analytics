"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ArrowLeftRight,
  CheckCircle2,
  GitCompare,
  Loader2,
  Lock,
  RefreshCw,
} from "lucide-react";

import type { DataHubRunSummary } from "./DataHubGovernancePanels";

import { Button } from "@/components/ui/button";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { requestFromAPI } from "@/lib/api";
import { formatBrDate, formatBrDecimal } from "@/lib/formatters";

interface CanonicalAccountLite {
  account_id: string;
  name: string;
  provider: string;
  currency_code: string;
}

export interface ReconciliationEvidenceItem {
  ref: string;
  source_namespace: string;
  authority: string;
  in_certified_ledger: boolean;
  canonical_account_id: string;
  canonical_account_name: string;
  account_type: string;
  institution_code: string | null;
  external_account_id: string | null;
  source_id: string | null;
  occurred_on: string;
  amount: string;
  currency: string;
  description: string;
  role: string;
  status: string;
  run_id: string | null;
}

export interface ReconciliationProposalItem {
  proposal_id: string;
  kind: string;
  requires_human_review: boolean;
  review_priority: "HIGH" | "MEDIUM" | "INFO";
  automation_state: string;
  evidence_refs: string[];
  evidence_items: ReconciliationEvidenceItem[];
  reason_codes: string[];
  financial_writes: number;
  financial_effects: null;
  certified_balance_delta: null;
  budget_delta: null;
  health_delta: null;
  decision: string;
}

export interface ReconciliationCoverageItem {
  source_namespace: string;
  authority: string;
  in_certified_ledger: boolean;
  canonical_account_id: string;
  canonical_account_name: string;
  currency: string;
  start_date: string | null;
  end_date: string | null;
  entry_count: number;
  complete: boolean;
  coverage_state: string;
}

export interface ReconciliationProposalsResponse {
  contract: string;
  evaluated_at: string;
  scope: {
    canonical_account_id: string | null;
    month: string | null;
    run_id: string | null;
    only_ambiguous: boolean;
    kind: string | null;
  };
  governance: {
    read_only: boolean;
    financial_writes: number;
    financial_effects: null;
    in_certified_ledger_modified: boolean;
    used_by_budget_or_balance_engines: boolean;
    used_by_health_engine: boolean;
    data_hub_schema_pending: boolean;
    limits_notice: string;
  };
  source_coverage: ReconciliationCoverageItem[];
  blocking_metrics: {
    naive_cross_source_comparisons: number;
    blocked_cross_source_comparisons: number;
    relationship_candidate_comparisons: number;
    total_candidate_comparisons: number;
    comparisons_saved_pct: number;
  };
  attention_summary: {
    total_proposals: number;
    requires_review_count: number;
    auto_classified_count: number;
    by_kind: Record<string, number>;
  };
  items: ReconciliationProposalItem[];
  total: number;
  limit: number;
  offset: number;
}

const PROPOSAL_KIND_META: Record<string, { label: string; tone: StatusTone; summary: string }> = {
  PROBABLE_DUPLICATE: {
    label: "Provável duplicidade",
    tone: "warning",
    summary: "Mesmo valor, data, conta e moeda entre fontes distintas — nunca deduplicado automaticamente.",
  },
  IDENTITY_DIVERGENCE: {
    label: "Divergência de identidade",
    tone: "negative",
    summary: "Mesmo identificador composto na mesma fonte com valor, data ou descrição alterados.",
  },
  AMOUNT_DIVERGENCE_CANDIDATE: {
    label: "Divergência de valor",
    tone: "negative",
    summary: "Mesma conta, data e descrição entre fontes distintas, porém com valores diferentes.",
  },
  SOURCE_STATUS_TRANSITION_REVIEW: {
    label: "Transição Pendente → Lançado",
    tone: "warning",
    summary: "Mesmo identificador composto transitou de pendente para lançado na fonte.",
  },
  TRANSFER_PAIR_CANDIDATE: {
    label: "Par de transferência",
    tone: "info",
    summary: "Valores opostos em contas distintas na mesma data — relação entre pernas, não duplicidade.",
  },
  CARD_SETTLEMENT_CANDIDATE: {
    label: "Pagamento de fatura",
    tone: "info",
    summary: "Saída bancária correspondente a crédito na fatura do cartão — não duplica compras.",
  },
  REVERSAL_PAIR_CANDIDATE: {
    label: "Par de estorno",
    tone: "info",
    summary: "Operação original e estorno na mesma conta — ambos os registros permanecem preservados.",
  },
  MULTIPLE_CANDIDATES: {
    label: "Múltiplos candidatos",
    tone: "warning",
    summary: "Mais de uma correspondência possível encontrada; nenhuma escolha automática foi feita.",
  },
  SOURCE_GAP_CANDIDATE: {
    label: "Lacuna de fonte",
    tone: "warning",
    summary: "Lançamento sem correspondência em outra fonte que declarou cobertura completa no período.",
  },
  SAME_SOURCE_REPEAT: {
    label: "Repetição na mesma fonte",
    tone: "neutral",
    summary: "Mesma identidade composta e mesmos dados repetidos na mesma origem.",
  },
  UNMATCHED_COVERAGE_UNVERIFIED: {
    label: "Sem cobertura comparável",
    tone: "neutral",
    summary: "Sem outra fonte com cobertura completa declarada neste período para comparar.",
  },
};

const REASON_CODE_LABELS: Record<string, string> = {
  SAME_COMPOSITE_ID_AND_FACT: "Mesmo identificador composto e dados idênticos",
  SAME_COMPOSITE_ID_FACT_CHANGED: "Mesmo identificador composto com fato alterado",
  PENDING_TO_POSTED_REQUIRES_SOURCE_VERSION_REVIEW: "Transição de pendente para efetivado requer conferência",
  SAME_ACCOUNT_DATE_AMOUNT_CURRENCY: "Mesma conta, data, valor exato e moeda",
  CROSS_SOURCE_ID_UNPROVEN: "Identidade entre provedores distintos não comprovada",
  DESCRIPTION_DIFFERS: "Descrições diferem entre as fontes",
  SAME_ACCOUNT_DATE_DESCRIPTION: "Mesma conta, data e descrição normalizada",
  AMOUNT_DIFFERS: "Valores diferem entre as fontes",
  OPPOSITE_SIGN_DIFFERENT_ACCOUNT: "Sinais opostos em contas distintas",
  OPPOSITE_SIGN_BANK_TO_CARD: "Saída bancária e crédito equivalente no cartão",
  RELATION_UNPROVEN: "Relação sugerida para revisão explícita",
  SOURCE_REVERSAL_REFERENCE: "Referência explícita de estorno na fonte",
  SAME_ACCOUNT_OPPOSITE_AMOUNT_REVERSAL_HINT: "Valor oposto na mesma conta em janela de estorno",
  BOTH_POSTINGS_REMAIN_DISTINCT: "Lançamento original e estorno permanecem distintos",
  ONE_TO_MANY_CANDIDATES: "Múltiplos candidatos possíveis",
  NO_AUTOMATIC_PAIR_SELECTION: "Nenhuma pareação automática aplicada",
  NO_COMPARABLE_COMPLETE_COVERAGE: "Sem cobertura completa comparável em outra fonte",
};

function formatMoney(amount: string, currency: string): string {
  const formatted = formatBrDecimal(amount);
  return currency.toUpperCase() === "BRL" ? `R$ ${formatted}` : `${formatted} ${currency.toUpperCase()}`;
}

function formatSourceAuthorityBadge(source: string, authority: string): { label: string; tone: StatusTone } {
  if (authority === "CERTIFIED_PIERRE_LEDGER" || source === "PIERRE") {
    return { label: "Pierre · ledger certificado", tone: "positive" };
  }
  if (authority === "STAGED_PREVIEW_ONLY") {
    return { label: `${source} · staging (prévia)`, tone: "info" };
  }
  return { label: `${source} · observado`, tone: "neutral" };
}

function formatReason(code: string): string {
  if (REASON_CODE_LABELS[code]) return REASON_CODE_LABELS[code];
  if (code.startsWith("OTHER_SOURCE_DECLARED_COMPLETE:")) {
    const sources = code.slice("OTHER_SOURCE_DECLARED_COMPLETE:".length);
    return `Outra fonte declarou cobertura completa no recorte (${sources})`;
  }
  return code;
}

interface DataHubReconciliationPanelProps {
  canonicalAccounts: CanonicalAccountLite[];
  runsHistory: DataHubRunSummary[];
  initialRunId?: string | null;
  translateError: (err: unknown) => string;
}

export function DataHubReconciliationPanel({
  canonicalAccounts,
  runsHistory,
  initialRunId = null,
  translateError,
}: DataHubReconciliationPanelProps) {
  const [viewMode, setViewMode] = useState<string>("ambiguous");
  const [selectedAccount, setSelectedAccount] = useState<string>("");
  const [month, setMonth] = useState<string>("");
  const [selectedRunId, setSelectedRunId] = useState<string>(initialRunId ?? "");
  const [data, setData] = useState<ReconciliationProposalsResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (initialRunId) {
      setSelectedRunId(initialRunId);
    }
  }, [initialRunId]);

  const loadProposals = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const params = new URLSearchParams();
      if (selectedAccount) params.set("canonical_account_id", selectedAccount);
      if (month.trim()) params.set("month", month.trim());
      if (selectedRunId) params.set("run_id", selectedRunId);
      params.set("only_ambiguous", viewMode === "ambiguous" ? "true" : "false");
      params.set("limit", "100");

      const res = await requestFromAPI<ReconciliationProposalsResponse>(
        `/governance/data-hub/reconciliation/proposals?${params.toString()}`,
      );
      setData(res);
    } catch (err) {
      setErrorMsg(translateError(err));
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [selectedAccount, month, selectedRunId, viewMode, translateError]);

  useEffect(() => {
    void loadProposals();
  }, [loadProposals]);

  const uniqueSources = Array.from(
    new Set((data?.source_coverage ?? []).map((c) => c.source_namespace)),
  );

  return (
    <div className="space-y-5">
      {/* Header & Automated-by-default controls */}
      <SurfaceCard as="section" aria-label="Reconciliação multiorigem governada" className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <GitCompare className="h-4 w-4 text-brand" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-foreground">
              Propostas de reconciliação (Pierre × OFX/CSV)
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="info">Triagem automática ativa</StatusBadge>
            <StatusBadge tone="warning">
              <Lock className="h-3 w-3" aria-hidden="true" />
              Somente leitura · zero escrita financeira
            </StatusBadge>
          </div>
        </div>

        <p className="text-xs text-muted-foreground">
          O motor compara automaticamente identidades compostas, datas, valores exatos e relações de
          transferência, fatura e estorno. Por padrão, exibimos apenas ambiguidades que pedem sua
          atenção.
        </p>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <FieldLabel htmlFor="rec-account">Conta canônica</FieldLabel>
            <Select
              id="rec-account"
              value={selectedAccount}
              onChange={(e) => setSelectedAccount(e.target.value)}
              className="h-9 text-xs"
            >
              <option value="">Todas as contas</option>
              {canonicalAccounts.map((acct) => (
                <option key={acct.account_id} value={acct.account_id}>
                  {acct.name} ({acct.currency_code || "—"})
                </option>
              ))}
            </Select>
          </div>

          <div>
            <FieldLabel htmlFor="rec-month">Competência (AAAA-MM)</FieldLabel>
            <Input
              id="rec-month"
              placeholder="Ex.: 2026-12"
              value={month}
              onChange={(e) => setMonth(e.target.value)}
              className="h-9 text-xs"
            />
          </div>

          <div>
            <FieldLabel htmlFor="rec-run">Incluir execução em staging</FieldLabel>
            <Select
              id="rec-run"
              value={selectedRunId}
              onChange={(e) => setSelectedRunId(e.target.value)}
              className="h-9 text-xs"
            >
              <option value="">Apenas Pierre × observados</option>
              {runsHistory.map((run) => (
                <option key={run.run_id} value={run.run_id}>
                  {run.source_namespace} · {run.institution_code}/{run.external_account_id} ({run.valid_rows_parsed} lanç.)
                </option>
              ))}
            </Select>
          </div>

          <div className="flex items-end">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={loading}
              onClick={() => void loadProposals()}
              className="h-9 w-full text-xs"
            >
              {loading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  Analisando…
                </>
              ) : (
                <>
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Atualizar análise
                </>
              )}
            </Button>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border-subtle pt-3">
          <SegmentedTabs
            activeId={viewMode}
            onChange={setViewMode}
            ariaLabel="Modo de visualização de propostas"
            items={[
              {
                id: "ambiguous",
                label: "Apenas ambiguidades",
                count: data?.attention_summary.requires_review_count,
              },
              {
                id: "all",
                label: "Todas as propostas",
                count: data?.attention_summary.total_proposals,
              },
            ]}
          />
          {data && data.blocking_metrics.comparisons_saved_pct > 0 && (
            <span className="text-[11px] text-muted-foreground">
              Bloqueio determinístico economizou{" "}
              <strong className="text-foreground">
                {data.blocking_metrics.comparisons_saved_pct}%
              </strong>{" "}
              das comparações cruzadas
            </span>
          )}
        </div>
      </SurfaceCard>

      {errorMsg && (
        <StatePanel
          kind="error"
          compact
          title="Não foi possível gerar propostas de reconciliação"
          description={errorMsg}
        />
      )}

      {data && (
        <>
          {/* KPI Strip */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <FinancialKpiCard
              label="Requerem revisão"
              value={String(data.attention_summary.requires_review_count)}
              valueClassName={
                data.attention_summary.requires_review_count > 0
                  ? "text-warning-foreground"
                  : "text-positive-foreground"
              }
            />
            <FinancialKpiCard
              label="Triadas automaticamente"
              value={String(data.attention_summary.auto_classified_count)}
            />
            <FinancialKpiCard
              label="Fontes comparadas"
              value={uniqueSources.length > 0 ? uniqueSources.join(" × ") : "Nenhuma"}
            />
            <FinancialKpiCard
              label="Impacto no ledger"
              value="0 escritas"
              valueClassName="text-positive-foreground"
            />
          </div>

          {/* Source Coverage Strip */}
          {data.source_coverage.length > 0 && (
            <SurfaceCard as="section" aria-label="Cobertura por fonte e período" className="space-y-2.5 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-semibold text-foreground">
                  Cobertura observada por fonte e período
                </h3>
                <span className="text-[11px] text-muted-foreground">
                  Ausência de registro sem cobertura completa não indica lacuna nem saldo zero.
                </span>
              </div>
              <div className="flex flex-wrap gap-2">
                {data.source_coverage.map((cov) => {
                  const badge = formatSourceAuthorityBadge(cov.source_namespace, cov.authority);
                  return (
                    <div
                      key={`${cov.source_namespace}:${cov.canonical_account_id}:${cov.currency}`}
                      className="flex flex-wrap items-center gap-1.5 rounded-lg border border-border-subtle bg-surface/60 px-2.5 py-1.5 text-[11px]"
                    >
                      <StatusBadge tone={badge.tone}>{badge.label}</StatusBadge>
                      <span className="font-medium text-foreground">{cov.canonical_account_name}</span>
                      <span className="text-muted-foreground">
                        · {cov.entry_count} lanç. ({cov.currency})
                        {cov.start_date && cov.end_date
                          ? ` · ${formatBrDate(cov.start_date)} a ${formatBrDate(cov.end_date)}`
                          : ""}
                      </span>
                    </div>
                  );
                })}
              </div>
            </SurfaceCard>
          )}

          {/* Proposals List */}
          {data.items.length === 0 ? (
            <SurfaceCard className="flex flex-col items-center justify-center gap-2 p-8 text-center">
              <CheckCircle2 className="h-6 w-6 text-positive-foreground" aria-hidden="true" />
              <p className="text-xs font-semibold text-foreground">
                {viewMode === "ambiguous"
                  ? "Nenhuma ambiguidade relevante requer revisão neste recorte."
                  : "Nenhuma proposta gerada para o recorte selecionado."}
              </p>
              <p className="max-w-md text-[11px] text-muted-foreground">
                Selecione uma execução em staging (OFX/CSV) ou amplie a competência para comparar
                múltiplas fontes contra o ledger certificado Pierre.
              </p>
            </SurfaceCard>
          ) : (
            <div className="space-y-3">
              {data.items.map((prop) => {
                const meta = PROPOSAL_KIND_META[prop.kind] ?? {
                  label: prop.kind,
                  tone: "neutral" as StatusTone,
                  summary: "",
                };
                return (
                  <SurfaceCard
                    key={prop.proposal_id}
                    as="article"
                    className="space-y-3 p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                          <StatusBadge tone={prop.requires_human_review ? "warning" : "neutral"}>
                            {prop.requires_human_review
                              ? "Revisão recomendada"
                              : "Classificada automaticamente"}
                          </StatusBadge>
                        </div>
                        {meta.summary && (
                          <p className="text-xs text-muted-foreground">{meta.summary}</p>
                        )}
                      </div>
                      <span className="font-mono text-[10px] text-muted-foreground">
                        #{prop.proposal_id.slice(0, 10)}
                      </span>
                    </div>

                    {/* Side-by-side evidence cards */}
                    <div
                      className={
                        prop.evidence_items.length > 1
                          ? "grid grid-cols-1 gap-2.5 sm:grid-cols-2"
                          : "grid grid-cols-1 gap-2.5"
                      }
                    >
                      {prop.evidence_items.map((ev) => {
                        const srcBadge = formatSourceAuthorityBadge(
                          ev.source_namespace,
                          ev.authority,
                        );
                        return (
                          <div
                            key={ev.ref}
                            className="space-y-1.5 rounded-xl border border-border-subtle bg-surface/55 p-3 text-xs"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-1.5">
                              <StatusBadge tone={srcBadge.tone}>{srcBadge.label}</StatusBadge>
                              <span className="financial-figure font-semibold text-foreground">
                                {formatMoney(ev.amount, ev.currency)}
                              </span>
                            </div>
                            <p className="font-medium text-foreground">
                              {ev.description || "Sem descrição"}
                            </p>
                            <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-muted-foreground">
                              <span>Data: {formatBrDate(ev.occurred_on)}</span>
                              <span>Conta: {ev.canonical_account_name}</span>
                              {ev.institution_code && ev.external_account_id && (
                                <span>
                                  Origem: {ev.institution_code}/{ev.external_account_id}
                                </span>
                              )}
                              {ev.source_id && (
                                <span className="font-mono">ID: {ev.source_id}</span>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>

                    {/* Human-readable reasons */}
                    {prop.reason_codes.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 border-t border-border-subtle pt-2 text-[11px] text-muted-foreground">
                        <ArrowLeftRight className="h-3 w-3 shrink-0" aria-hidden="true" />
                        <span>{prop.reason_codes.map(formatReason).join(" · ")}</span>
                      </div>
                    )}
                  </SurfaceCard>
                );
              })}
            </div>
          )}

          {/* Read-only governance footer */}
          <div className="rounded-xl border border-warning/30 bg-warning/10 px-4 py-3 text-xs text-foreground">
            <p className="font-medium">{data.governance.limits_notice}</p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">
              Efeitos financeiros aplicados: {data.governance.financial_writes}. Ledger certificado
              Pierre, saldos, orçamento e Health permanecem inalterados.
            </p>
          </div>
        </>
      )}
    </div>
  );
}
