"use client";

import { use, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  FileSearch,
  Info,
  RotateCcw,
  UploadCloud,
} from "lucide-react";

import { EvolutionRegularizationD7Panel } from "@/components/governance/EvolutionRegularizationD7Panel";
import { ResumeImportDialog } from "@/components/governance/ResumeImportDialog";
import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuditRunDetail, type CorrectionImpactInfo } from "@/hooks/useAudit";
import {
  formatBrDate,
  formatBrDateTime,
  translateImportSource,
} from "@/lib/formatters";
import {
  classifyImportLifecycle,
  translateRecoveryReason,
} from "@/lib/importGovernance";

const READ_MODEL_LABELS: Record<string, string> = {
  INCOME_REALIZED: "Proventos realizados",
  INCOME_COVERAGE: "Cobertura de proventos",
  OBSERVED_COMPOSITION: "Composição informada da carteira",
  POSITION_DETAIL: "Detalhe de posições",
};

function formatImpactCount(value: number | null): string {
  if (value === null) return "Indisponível";
  return value.toLocaleString("pt-BR");
}

function CorrectionImpactSection({ impact }: { impact: CorrectionImpactInfo }) {
  return (
    <SurfaceCard as="section" aria-label="Impacto de correção" className="space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Info className="h-4 w-4 text-info-foreground" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-foreground">
            Diagnóstico de impacto de correção
          </h2>
          <ContextualHelp
            label="Detalhes técnicos do impacto de correção"
            variant="popover"
            icon="info"
            title="Inventário somente leitura"
            technicalNote={`state=${impact.state} · reversibility=${impact.reversibility} · identity=${impact.fact_identity_contract}`}
          >
            <p>
              Este inventário identifica fatos diretos, evidências vinculadas e execuções
              dependentes desta importação. A política de retificação financeira ainda não está
              habilitada; nenhuma alteração ou invalidação pode ser executada por esta tela.
            </p>
          </ContextualHelp>
        </div>
        <StatusBadge tone="neutral">
          {impact.financial_correction_enabled ? "Política ativa" : "Somente leitura"}
        </StatusBadge>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-border-subtle bg-surface/60 p-3">
          <p className="text-[11px] text-muted-foreground">Fatos diretos desta importação</p>
          <p className="financial-figure mt-1 text-base font-semibold text-foreground">
            {formatImpactCount(impact.direct_fact_count)}
          </p>
        </div>
        <div className="rounded-lg border border-border-subtle bg-surface/60 p-3">
          <p className="text-[11px] text-muted-foreground">Evidências vinculadas a fatos existentes</p>
          <p className="financial-figure mt-1 text-base font-semibold text-foreground">
            {formatImpactCount(impact.linked_existing_fact_count)}
          </p>
        </div>
        <div className="rounded-lg border border-border-subtle bg-surface/60 p-3">
          <p className="text-[11px] text-muted-foreground">Execuções dependentes</p>
          <p className="financial-figure mt-1 text-base font-semibold text-foreground">
            {impact.dependent_run_ids.length.toLocaleString("pt-BR")}
          </p>
        </div>
      </div>

      {impact.affected_read_models.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
            Leituras potencialmente afetadas
          </p>
          <div className="flex flex-wrap gap-1.5">
            {impact.affected_read_models.map((rm) => (
              <StatusBadge key={rm} tone="info">
                {READ_MODEL_LABELS[rm] ?? rm}
              </StatusBadge>
            ))}
          </div>
        </div>
      )}

      {impact.dependent_run_ids.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
            Importações que referenciam este arquivo
          </p>
          <ul className="flex flex-wrap gap-2 text-xs">
            {impact.dependent_run_ids.map((depId) => (
              <li key={depId}>
                <Link
                  href={`/governance/imports/${encodeURIComponent(depId)}`}
                  className="inline-flex items-center gap-1 rounded-md border border-border bg-surface px-2.5 py-1 font-mono text-[11px] text-foreground transition-colors hover:border-brand/40 hover:text-brand"
                >
                  {depId.slice(0, 8)}…
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}

      {!impact.financial_correction_enabled && (
        <p className="rounded-lg border border-border-subtle bg-surface/50 px-3.5 py-2.5 text-xs text-muted-foreground">
          A retificação financeira para {translateImportSource(impact.source_type)} ainda não está
          habilitada. Reversibilidade não comprovada automaticamente; nenhum fato é substituído ou
          invalidado por esta página.
        </p>
      )}
    </SurfaceCard>
  );
}

export default function AuditRunPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const router = useRouter();
  const { data: run, isLoading, isUnauthorized, error } = useAuditRunDetail(resolvedParams.id);
  const [resumeOpen, setResumeOpen] = useState(false);

  if (isUnauthorized) {
    return <AuthRequiredCard title="Detalhamento da importação" />;
  }

  const lifecycle = run
    ? classifyImportLifecycle({
        status: run.status,
        recovery: run.recovery,
      })
    : null;
  const canResume = run?.recovery?.state === "AVAILABLE_FOR_EXPLICIT_RESUME";
  const isAwaitingReview =
    run?.status === "RUNNING" || run?.status === "AWAITING_CONFIRMATION";

  return (
    <PageLayout title="Detalhamento da importação" hideTitle>
      <div className="mx-auto max-w-4xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Link
            href="/governance/imports"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Voltar para Importações
          </Link>
        </div>

        {error && (
          <StatePanel
            kind="error"
            title="Não foi possível carregar a execução"
            description={error}
          />
        )}

        {isLoading && !error && (
          <SurfaceCard className="h-64 animate-pulse motion-reduce:animate-none" />
        )}

        {!isLoading && !error && !run && (
          <StatePanel
            kind="empty"
            title="Execução não encontrada"
            description="O identificador informado não corresponde a nenhuma importação acessível nesta sessão."
            action={
              <Button asChild variant="outline" size="sm">
                <Link href="/governance/imports">Ver importações</Link>
              </Button>
            }
          />
        )}

        {!isLoading && !error && run && lifecycle && (
          <>
            <SurfaceCard as="section" aria-label="Resumo da importação" className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="min-w-0 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <FileSearch className="h-4 w-4 text-brand" aria-hidden="true" />
                    <h1 className="truncate text-lg font-semibold text-foreground">
                      {run.file_name || "Execução sem nome de arquivo"}
                    </h1>
                    <StatusBadge tone={lifecycle.tone}>{lifecycle.label}</StatusBadge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {translateImportSource(run.source_type)} · Iniciada em{" "}
                    {formatBrDateTime(run.started_at)}
                  </p>
                  <p className="text-xs text-muted-foreground">{lifecycle.summary}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {canResume && (
                    <Button type="button" size="sm" onClick={() => setResumeOpen(true)}>
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                      Retomar revisão
                    </Button>
                  )}

                  {isAwaitingReview && (
                    <Button asChild size="sm">
                      <Link href={`/governance/imports/review?run=${encodeURIComponent(run.id)}`}>
                        Continuar revisão
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </Button>
                  )}

                  {!canResume &&
                    !isAwaitingReview &&
                    (run.status === "FAILED" || run.status === "PARTIAL") && (
                      <Button asChild variant="outline" size="sm">
                        <Link href="/governance/imports/new">
                          <UploadCloud className="h-3.5 w-3.5" aria-hidden="true" />
                          Nova importação
                        </Link>
                      </Button>
                    )}
                </div>
              </div>

              {canResume && (
                <div
                  role="status"
                  className="mt-4 flex flex-col gap-2 rounded-lg border border-info/35 bg-info/10 p-3.5 text-xs sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-0.5">
                    <p className="font-semibold text-foreground">
                      Dados em staging preservados e prontos para retomada
                    </p>
                    <p className="text-muted-foreground">
                      {translateRecoveryReason(run.recovery?.reason)} Ao retomar, você voltará para
                      a análise de efeitos antes de qualquer confirmação.
                    </p>
                  </div>
                </div>
              )}

              {!canResume && run.status === "FAILED" && run.recovery?.state === "BLOCKED" && (
                <div className="mt-4 rounded-lg border border-border-subtle bg-surface/60 p-3.5 text-xs text-muted-foreground">
                  <p className="font-medium text-foreground">Retomada indisponível</p>
                  <p className="mt-0.5">{translateRecoveryReason(run.recovery.reason)}</p>
                </div>
              )}
            </SurfaceCard>

            <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-4">
              <FinancialKpiCard label="Linhas lidas" value={String(run.rows_read ?? 0)} />
              <FinancialKpiCard
                label="Inseridas"
                value={
                  run.rows_inserted !== null && run.rows_inserted !== undefined
                    ? String(run.rows_inserted)
                    : "—"
                }
                valueClassName="text-financial-positive"
              />
              <FinancialKpiCard
                label="Atualizadas"
                value={
                  run.rows_updated !== null && run.rows_updated !== undefined
                    ? String(run.rows_updated)
                    : "—"
                }
                valueClassName="text-info-foreground"
              />
              <FinancialKpiCard
                label="Falhas"
                value={
                  run.rows_failed !== null && run.rows_failed !== undefined
                    ? String(run.rows_failed)
                    : "—"
                }
                valueClassName={run.rows_failed ? "text-financial-negative" : undefined}
              />
            </div>

            <SurfaceCard as="section" aria-label="Metadados da execução" className="space-y-4 p-5">
              <h2 className="text-sm font-semibold text-foreground">Detalhes registrados</h2>
              <dl className="divide-y divide-border-subtle text-xs">
                <div className="flex items-center justify-between gap-3 py-2.5">
                  <dt className="text-muted-foreground">Origem</dt>
                  <dd className="font-medium text-foreground">
                    {translateImportSource(run.source_type)}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-3 py-2.5">
                  <dt className="text-muted-foreground">Situação</dt>
                  <dd className="font-medium text-foreground">{lifecycle.label}</dd>
                </div>
                <div className="flex items-center justify-between gap-3 py-2.5">
                  <dt className="text-muted-foreground">Início do processamento</dt>
                  <dd className="financial-figure font-medium text-foreground">
                    {formatBrDateTime(run.started_at)}
                  </dd>
                </div>
                {run.finished_at && (
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">Encerramento</dt>
                    <dd className="financial-figure font-medium text-foreground">
                      {formatBrDateTime(run.finished_at)}
                    </dd>
                  </div>
                )}
                {run.account_id && (
                  <div className="flex items-center justify-between gap-3 py-2.5">
                    <dt className="text-muted-foreground">Conta de destino</dt>
                    <dd className="break-all font-medium text-foreground">{run.account_id}</dd>
                  </div>
                )}
              </dl>

              {(run.source_type === "MYPROFIT_ATIVOS" ||
                run.source_type === "MYPROFIT_EVOLUCAO") && (
                <div className="rounded-lg border border-border-subtle bg-surface/60 p-4 text-xs text-muted-foreground">
                  <p className="font-semibold text-foreground">Referência dos dados</p>
                  {run.source_type === "MYPROFIT_ATIVOS" ? (
                    <p className="mt-1">
                      Data de referência informada na confirmação:{" "}
                      <strong className="text-foreground">
                        {run.reference_date ? formatBrDate(run.reference_date) : "Não informada"}
                      </strong>
                      . Cada linha aplicada registra uma posição do arquivo nessa data.
                    </p>
                  ) : (
                    <p className="mt-1">
                      O arquivo informa as competências mensais e os valores agregados da carteira.
                      Consulte Evolução para ver os meses disponíveis.
                    </p>
                  )}
                </div>
              )}

              <CollapsibleSection title="Detalhes técnicos e integridade">
                <dl className="space-y-2 text-[11px]">
                  <div>
                    <dt className="text-muted-foreground">Identificador da execução</dt>
                    <dd className="break-all font-mono text-foreground">{run.id}</dd>
                  </div>
                  {run.checksum && (
                    <div>
                      <dt className="text-muted-foreground">Assinatura do arquivo (SHA-256)</dt>
                      <dd className="break-all font-mono text-foreground">{run.checksum}</dd>
                    </div>
                  )}
                  <div>
                    <dt className="text-muted-foreground">Responsável</dt>
                    <dd className="break-all font-mono text-foreground">
                      {run.created_by || "Sistema"}
                    </dd>
                  </div>
                  {run.recovery && (
                    <div>
                      <dt className="text-muted-foreground">Estado de recuperação</dt>
                      <dd className="font-mono text-foreground">
                        {run.recovery.state}
                        {run.recovery.reason ? ` · ${run.recovery.reason}` : ""}
                      </dd>
                    </div>
                  )}
                </dl>
              </CollapsibleSection>
            </SurfaceCard>

            {run.correction_impact && (
              <CorrectionImpactSection impact={run.correction_impact} />
            )}

            {run.source_type === "MYPROFIT_EVOLUCAO" &&
              (run.status === "SUCCESS" || run.status === "RUNNING") && (
                <EvolutionRegularizationD7Panel
                  runId={run.id}
                  runStatus={run.status}
                  accountId={run.account_id ?? run.canonical_account_id ?? ""}
                />
              )}
          </>
        )}
      </div>

      {run && canResume && (
        <ResumeImportDialog
          open={resumeOpen}
          onOpenChange={setResumeOpen}
          runId={run.id}
          fileName={run.file_name}
          sourceType={run.source_type}
          checksum={run.checksum ?? ""}
          recovery={run.recovery}
          onResumed={() => {
            router.push(`/governance/imports/review?run=${encodeURIComponent(run.id)}&resumed=1`);
          }}
        />
      )}
    </PageLayout>
  );
}
