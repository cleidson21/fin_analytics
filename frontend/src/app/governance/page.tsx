"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  FileSearch,
  History,
  ListChecks,
  RefreshCcw,
  Server,
  ShieldCheck,
  UploadCloud,
  Wallet,
} from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import {
  formatBrDateTime,
  translateImportSource,
  translateImportStatus,
} from "@/lib/formatters";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import {
  formatBrlTotal,
  INCOMPATIBLE_MONEY_NOTICE,
  PROVISIONAL_MONEY_NOTICE,
  type GovernanceMoneySummary,
} from "@/lib/ledgerMoney";

interface RecentImportItem {
  id: string;
  source_type: string;
  file_name: string;
  started_at: string;
  status: string;
  rows_read: number;
  rows_inserted: number;
  rows_failed: number;
}

interface RecentImportsResponse {
  items: RecentImportItem[];
  total: number;
}

interface PendingActionItem {
  id: string;
  nature: "FINANCIAL_REVIEW" | "TECHNICAL_FAILURE" | "FINANCIAL_DIVERGENCE" | string;
  severity: string;
  state: string;
  source: string;
  competence: string | null;
  run_id: string;
  source_line_no?: number;
  reason: string;
  evidence: {
    source_hash_present?: boolean;
    rows_reported?: number | null;
    decision_recorded?: boolean;
    financial_correction?: string;
  };
  actions: { code: string; href: string }[];
  detail_api: string;
  reference_time: string | null;
}

interface PendingActionsResponse {
  contract: string;
  items: PendingActionItem[];
  page: number;
  page_size: number;
  total: number;
  has_next: boolean;
  scope: string;
  summary: {
    financial_review: number;
    technical_failure: number;
    documentary_divergence: number;
  };
}

function importStatusTone(status: string): StatusTone {
  const s = status.toUpperCase();
  if (s === "CONFIRMED" || s === "SUCCESS") return "positive";
  if (s === "RUNNING" || s === "AWAITING_CONFIRMATION" || s === "PENDING") return "warning";
  if (s === "PARTIAL") return "info";
  if (s === "CANCELLED" || s === "CANCELED") return "neutral";
  return "negative";
}

function pendingNatureMeta(nature: string): { label: string; tone: StatusTone } {
  if (nature === "FINANCIAL_REVIEW") return { label: "Revisão pendente", tone: "warning" };
  if (nature === "FINANCIAL_DIVERGENCE") return { label: "Divergência aberta", tone: "info" };
  if (nature === "TECHNICAL_FAILURE") return { label: "Falha de importação", tone: "negative" };
  return { label: nature, tone: "neutral" };
}

function pendingReasonLabel(reason: string): string {
  if (reason === "IMPORT_AWAITING_EXPLICIT_CONFIRMATION") {
    return "Importação pronta aguardando sua confirmação.";
  }
  if (reason === "IMPORT_FAILED") {
    return "A execução falhou durante o processamento.";
  }
  if (reason === "DOCUMENTARY_CONFLICT") {
    return "Conflito de valores mantido fora da confirmação.";
  }
  return reason;
}

function pendingActionLabel(code: string): string {
  if (code === "OPEN_IMPORT_REVIEW") return "Revisar importação";
  if (code === "OPEN_IMPORT_DETAIL") return "Ver detalhes";
  if (code === "VIEW_DIVERGENCE") return "Ver divergência";
  return "Abrir";
}

export default function GovernanceDashboardPage() {
  const [summary, setSummary] = useState<GovernanceMoneySummary | null>(null);
  const [recentImports, setRecentImports] = useState<RecentImportItem[]>([]);
  const [importsTotal, setImportsTotal] = useState<number | null>(null);
  const [pendingQueue, setPendingQueue] = useState<PendingActionsResponse | null>(null);
  const [pendingPage, setPendingPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = useCallback(
    async (page = pendingPage, signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const [summaryRes, importsRes, pendingRes] = await Promise.allSettled([
          fetchFromAPI<GovernanceMoneySummary>("/governance/summary", { signal }),
          fetchFromAPI<RecentImportsResponse>("/governance/imports?limit=5", { signal }),
          fetchFromAPI<PendingActionsResponse>(
            `/governance/pending-actions?page=${page}&page_size=20`,
            { signal },
          ),
        ]);

        if (signal?.aborted) return;

        if (summaryRes.status === "fulfilled") {
          setSummary(summaryRes.value);
        } else {
          setSummary(null);
          const reason = summaryRes.reason;
          setError(reason instanceof Error ? reason.message : "Falha ao carregar governança");
        }

        if (importsRes.status === "fulfilled" && importsRes.value) {
          setRecentImports(importsRes.value.items ?? []);
          setImportsTotal(
            typeof importsRes.value.total === "number" ? importsRes.value.total : null,
          );
        } else {
          setRecentImports([]);
          setImportsTotal(null);
        }

        if (pendingRes.status === "fulfilled" && pendingRes.value) {
          setPendingQueue(pendingRes.value);
        } else {
          setPendingQueue(null);
        }
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [pendingPage],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadOverview(pendingPage, controller.signal);
    return () => controller.abort();
  }, [loadOverview, pendingPage]);

  // Set of run IDs already surfaced in the authoritative pending-actions queue
  // so we never duplicate an actionable import across two banners.
  const pendingRunIds = new Set((pendingQueue?.items ?? []).map((item) => item.run_id));
  const fallbackPendingImports =
    pendingQueue === null
      ? recentImports.filter(
          (item) => item.status === "RUNNING" || item.status === "AWAITING_CONFIRMATION",
        )
      : [];

  if (error) {
    return (
      <PageLayout title="Governança" hideTitle>
        <div className="space-y-4">
          <StatePanel
            kind="error"
            title="Resumo de governança indisponível"
            description={error}
            action={
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void loadOverview(pendingPage)}
              >
                <RefreshCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Tentar novamente
              </Button>
            }
          />
          <div className="flex flex-wrap gap-3 text-xs">
            <Link
              className="font-medium text-brand hover:underline"
              href="/governance/reconciliation"
            >
              Reconciliação documental
            </Link>
            <Link className="font-medium text-brand hover:underline" href="/governance/database">
              Diagnóstico do banco
            </Link>
          </div>
        </div>
      </PageLayout>
    );
  }

  return (
    <PageLayout title="Governança" hideTitle>
      <h1 className="sr-only">Visão Geral de Governança</h1>

      <div className="space-y-5">
        {/* Compact Operational Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted-foreground">
              Central operacional de confiabilidade, revisão e importações
            </span>
            <ContextualHelp
              label="Sobre a central de governança"
              variant="popover"
              icon="info"
              title="Como funciona a revisão dos dados"
            >
              <p>
                Os contadores vêm diretamente do servidor. Importações só atualizam seus registros
                após prévia de efeitos e confirmação explícita, e todas as decisões ficam salvas no
                histórico de auditoria.
              </p>
            </ContextualHelp>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void loadOverview(pendingPage)}
              disabled={loading}
            >
              <RefreshCcw
                aria-hidden="true"
                className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              />
              Atualizar
            </Button>
            <Button asChild size="sm">
              <Link href="/governance/imports/new">
                <UploadCloud className="h-3.5 w-3.5" aria-hidden="true" />
                Nova importação
              </Link>
            </Button>
          </div>
        </div>

        {/* Actionable Transaction Classification Alert (Pierre) */}
        {!loading && summary && summary.pending_count > 0 && (
          <SurfaceCard
            as="section"
            aria-label="Pendências de classificação"
            className="flex flex-col gap-3 border-warning/35 bg-warning/8 px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between sm:px-5"
          >
            <div className="flex items-start gap-2.5 text-sm">
              <AlertTriangle
                className="mt-0.5 h-4 w-4 shrink-0 text-warning-foreground"
                aria-hidden="true"
              />
              <div>
                <p className="font-medium text-foreground">
                  <strong className="financial-figure">{summary.pending_count}</strong>{" "}
                  {summary.pending_count === 1
                    ? "transação aguarda classificação manual."
                    : "transações aguardam classificação manual."}
                </p>
                <p className="text-xs text-muted-foreground">
                  Transações pendentes não entram no resultado consolidado até você definir se são
                  entrada, saída ou ignoradas.
                </p>
              </div>
            </div>
            <Button asChild size="sm" variant="outline" className="shrink-0">
              <Link href="/governance/classify">
                Revisar fila
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </SurfaceCard>
        )}

        {/* Fallback pending import alert ONLY if pending-actions endpoint is unavailable */}
        {!loading && fallbackPendingImports.length > 0 && (
          <SurfaceCard
            as="section"
            aria-label="Importações em revisão"
            className="flex flex-col gap-3 border-info/35 bg-info/8 px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between sm:px-5"
          >
            <div className="flex items-start gap-2.5 text-sm">
              <Clock className="mt-0.5 h-4 w-4 shrink-0 text-info-foreground" aria-hidden="true" />
              <div>
                <p className="font-medium text-foreground">
                  {fallbackPendingImports.length === 1
                    ? `Importação em aberto: ${fallbackPendingImports[0].file_name}`
                    : `${fallbackPendingImports.length} importações aguardando revisão e confirmação`}
                </p>
                <p className="text-xs text-muted-foreground">
                  Analise efeitos e conflitos antes de confirmar ou descartar a execução.
                </p>
              </div>
            </div>
            <Button asChild size="sm" variant="outline" className="shrink-0">
              <Link
                href={`/governance/imports/review?run=${encodeURIComponent(fallbackPendingImports[0].id)}`}
              >
                Continuar revisão
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </SurfaceCard>
        )}

        {/* Executive KPI Strip (authoritative global counts from backend) */}
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          <FinancialKpiCard
            label="Transações pendentes"
            value={summary ? String(summary.pending_count) : "Indisponível"}
            valueClassName={
              summary && summary.pending_count > 0 ? "text-warning-foreground" : "text-foreground"
            }
            note={
              summary && summary.pending_count === 0
                ? "Fila zerada no período"
                : "Aguardando classificação"
            }
            icon={AlertTriangle}
            loading={loading && !summary}
            unavailable={!loading && !summary}
          />
          <FinancialKpiCard
            label="Pendências de importação"
            value={pendingQueue ? String(pendingQueue.total) : "Indisponível"}
            valueClassName={
              pendingQueue && pendingQueue.total > 0 ? "text-info-foreground" : "text-foreground"
            }
            note={
              pendingQueue
                ? `${pendingQueue.summary.financial_review} revisão · ${pendingQueue.summary.documentary_divergence} divergência · ${pendingQueue.summary.technical_failure} falha`
                : "Fila indisponível"
            }
            icon={Clock}
            loading={loading && !pendingQueue}
            unavailable={!loading && !pendingQueue}
          />
          <FinancialKpiCard
            label="Classificadas"
            value={summary ? String(summary.classified_count) : "Indisponível"}
            note={
              summary
                ? `${summary.ignored_count} ignorada${summary.ignored_count !== 1 ? "s" : ""}`
                : "Sem dados"
            }
            icon={CheckCircle2}
            loading={loading && !summary}
            unavailable={!loading && !summary}
          />
          <FinancialKpiCard
            label="Resultado classificado"
            value={summary ? formatBrlTotal(summary.resultado) : "Indisponível"}
            valueClassName={
              summary && summary.resultado !== null
                ? summary.resultado >= 0
                  ? "text-financial-positive"
                  : "text-financial-negative"
                : undefined
            }
            note={
              summary
                ? `Entradas ${formatBrlTotal(summary.total_entrada)} · Saídas ${formatBrlTotal(summary.total_saida)}`
                : "Sem dados"
            }
            icon={Wallet}
            loading={loading && !summary}
            unavailable={!loading && (!summary || summary.resultado === null)}
          />
        </div>

        {/* Explicit Monetary Notices */}
        {summary?.provisional && (
          <p role="status" className="text-xs text-muted-foreground">
            {PROVISIONAL_MONEY_NOTICE}
          </p>
        )}
        {summary?.currency_status === "INCOMPATIBLE_CURRENCY" && (
          <p role="status" className="text-xs text-muted-foreground">
            {INCOMPATIBLE_MONEY_NOTICE}
          </p>
        )}

        {/* Authoritative Pending Actions Queue (/governance/pending-actions) */}
        {pendingQueue && pendingQueue.total > 0 && (
          <SurfaceCard as="section" aria-label="Fila de pendências de importação" className="p-5">
            <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold text-foreground">
                  Pendências de importação e divergências
                </h2>
                <StatusBadge tone="info">{pendingQueue.total}</StatusBadge>
              </div>
              <span className="text-xs text-muted-foreground">
                Página {pendingQueue.page} · {pendingQueue.items.length} de {pendingQueue.total}
              </span>
            </div>

            <ul className="divide-y divide-border-subtle">
              {pendingQueue.items.map((item) => {
                const meta = pendingNatureMeta(item.nature);
                const primaryAction = item.actions[0];
                return (
                  <li
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                  >
                    <div className="min-w-0 flex-1 space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-medium text-foreground">
                          {translateImportSource(item.source)}
                        </span>
                        <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                        {item.source_line_no !== undefined && (
                          <StatusBadge tone="neutral">Linha {item.source_line_no}</StatusBadge>
                        )}
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {pendingReasonLabel(item.reason)}
                        {item.reference_time ? ` · ${formatBrDateTime(item.reference_time)}` : ""}
                        {item.evidence.rows_reported != null
                          ? ` · ${item.evidence.rows_reported} linhas`
                          : ""}
                      </p>
                    </div>

                    {primaryAction && (
                      <Button asChild size="sm" variant="outline" className="shrink-0">
                        <Link href={primaryAction.href}>
                          {pendingActionLabel(primaryAction.code)}
                          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                        </Link>
                      </Button>
                    )}
                  </li>
                );
              })}
            </ul>

            {(pendingPage > 1 || pendingQueue.has_next) && (
              <div className="mt-3 flex items-center justify-end gap-2 border-t border-border-subtle pt-3">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={pendingPage === 1}
                  onClick={() => setPendingPage((p) => Math.max(1, p - 1))}
                >
                  Anterior
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={!pendingQueue.has_next}
                  onClick={() => setPendingPage((p) => p + 1)}
                >
                  Próxima
                </Button>
              </div>
            )}
          </SurfaceCard>
        )}

        {/* Operational Workspace: Recent Imports + Quick Reliability Actions */}
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <SurfaceCard as="section" aria-label="Importações recentes" className="p-5 lg:col-span-7">
            <div className="mb-3.5 flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-semibold text-foreground">Importações recentes</h2>
                {importsTotal !== null && (
                  <span className="text-xs text-muted-foreground">({importsTotal} no total)</span>
                )}
              </div>
              <Link
                href="/governance/imports"
                className="inline-flex items-center gap-1 text-xs font-medium text-brand hover:underline"
              >
                Ver todas
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>

            {loading && recentImports.length === 0 ? (
              <div className="space-y-2.5 animate-pulse motion-reduce:animate-none">
                {[1, 2, 3].map((slot) => (
                  <div key={slot} className="h-14 rounded-lg bg-surface" />
                ))}
              </div>
            ) : recentImports.length === 0 ? (
              <StatePanel
                kind="empty"
                compact
                title="Nenhuma importação recente"
                description="Envie um arquivo MyProfit para iniciar o fluxo guiado de prévia e confirmação."
                action={
                  <Button asChild size="sm" variant="outline">
                    <Link href="/governance/imports/new">Iniciar importação</Link>
                  </Button>
                }
              />
            ) : (
              <ul className="divide-y divide-border-subtle">
                {recentImports.map((item) => {
                  const isPending =
                    item.status === "RUNNING" || item.status === "AWAITING_CONFIRMATION";
                  const inPendingQueue = pendingRunIds.has(item.id);
                  return (
                    <li
                      key={item.id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="truncate text-sm font-medium text-foreground">
                            {item.file_name}
                          </span>
                          <StatusBadge tone={importStatusTone(item.status)}>
                            {translateImportStatus(item.status)}
                          </StatusBadge>
                          {inPendingQueue && (
                            <span className="text-[11px] text-muted-foreground">· na fila acima</span>
                          )}
                        </div>
                        <p className="mt-0.5 text-xs text-muted-foreground">
                          {translateImportSource(item.source_type)} ·{" "}
                          {formatBrDateTime(item.started_at)} · {item.rows_read} lidas /{" "}
                          {item.rows_inserted} inseridas
                        </p>
                      </div>

                      <Button asChild size="sm" variant="outline">
                        <Link
                          href={
                            isPending
                              ? `/governance/imports/review?run=${encodeURIComponent(item.id)}`
                              : `/governance/imports/${encodeURIComponent(item.id)}`
                          }
                        >
                          {isPending ? "Revisar" : "Detalhes"}
                        </Link>
                      </Button>
                    </li>
                  );
                })}
              </ul>
            )}
          </SurfaceCard>

          <SurfaceCard as="section" aria-label="Próximas ações" className="p-5 lg:col-span-5">
            <h2 className="mb-3.5 text-sm font-semibold text-foreground">
              Rotinas de confiabilidade
            </h2>
            <div className="divide-y divide-border-subtle">
              {[
                {
                  href: "/governance/classify",
                  icon: ListChecks,
                  title: "Fila de classificação",
                  desc: "Definir entrada, saída ou ignorar nas transações importadas.",
                },
                {
                  href: "/governance/reconciliation",
                  icon: FileSearch,
                  title: "Reconciliação documental",
                  desc: "Conferir execuções, cobertura e divergências registradas.",
                },
                {
                  href: "/governance/quality",
                  icon: ShieldCheck,
                  title: "Qualidade e completude",
                  desc: "Avaliar regras de consistência e lacunas da competência.",
                },
                {
                  href: "/governance/audit",
                  icon: History,
                  title: "Auditoria de decisões",
                  desc: "Histórico imutável de classificações, edições e reversões.",
                },
                {
                  href: "/governance/database",
                  icon: Server,
                  title: "Diagnóstico do banco",
                  desc: "Verificação local somente leitura de revisão e integridade.",
                },
              ].map(({ href, icon: Icon, title, desc }) => (
                <Link
                  key={href}
                  href={href}
                  className="group flex items-center justify-between gap-3 py-3 transition-colors first:pt-0 last:pb-0 hover:text-brand"
                >
                  <div className="flex min-w-0 items-start gap-3">
                    <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-border-subtle bg-surface text-muted-foreground transition-colors group-hover:border-brand/30 group-hover:text-brand">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-foreground group-hover:text-brand">
                        {title}
                      </p>
                      <p className="text-xs text-muted-foreground">{desc}</p>
                    </div>
                  </div>
                  <ArrowRight
                    className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-brand"
                    aria-hidden="true"
                  />
                </Link>
              ))}
            </div>
          </SurfaceCard>
        </div>
      </div>
    </PageLayout>
  );
}
