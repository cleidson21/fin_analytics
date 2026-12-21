"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  Check,
  CheckCircle2,
  FileText,
  Loader2,
  RotateCcw,
  Trash2,
  XCircle,
} from "lucide-react";

import { EvolutionRegularizationD7Panel } from "@/components/governance/EvolutionRegularizationD7Panel";
import {
  EvolutionRevisionPanel,
  type EvolutionConflictItem,
} from "@/components/governance/EvolutionRevisionPanel";
import { ResumeImportDialog } from "@/components/governance/ResumeImportDialog";
import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { FieldLabel, Input, Textarea } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import {
  formatBrDate,
  formatBrDateTime,
  translateImportSource,
} from "@/lib/formatters";
import {
  classifyImportLifecycle,
  formatCompetenceMonth,
  formatCurrencyHint,
  formatExactDecimalPtBr,
  isEvolutionConflictComparison,
  translateEvolutionReviewError,
  translateImportLineReason,
  translateRecoveryReason,
  type EvolutionConflictComparison,
  type EvolutionDecisionDraft,
  type EvolutionDecisionPayload,
  type EvolutionReviewAction,
  type ImportRecoveryInfo,
} from "@/lib/importGovernance";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import { cn } from "@/lib/utils";

interface ImportRunDetail {
  id: string;
  source_type: string;
  file_name: string;
  checksum: string;
  started_at: string;
  finished_at: string | null;
  status: string;
  rows_read: number;
  rows_inserted: number;
  rows_updated: number;
  rows_failed: number;
  created_by: string;
  error_log: string | null;
  preview_summary?: string | null;
  canonical_account_id?: string | null;
  recovery?: ImportRecoveryInfo;
}

interface StagingItem {
  source_line_no: number;
  ticker: string | null;
  quantity?: string | number | null;
  avg_price?: string | number | null;
  sector?: string | null;
  validation_status: string;
  validation_message: string | null;
}

interface StagingData {
  run_id: string;
  file_type: string;
  items: StagingItem[];
}

interface ConflictComparison {
  account_id: string;
  asset: string;
  event_type: string;
  payment_date: string;
  ex_date: string | null;
  existing_amount: string | null;
  source_amount: string | null;
  difference: string | null;
  existing_currency: string | null;
  source_presentation_currency: string | null;
  payment_currency: string | null;
  existing_quantity: string | null;
  source_quantity: string | null;
  existing_value_per_unit: string | null;
  source_value_per_unit: string | null;
}

interface DestinationPreview {
  state: "READY" | "BLOCKED";
  revision?: string;
  decision_digest?: string;
  excluded_conflicts?: number;
  unresolved_conflicts?: number;
  review_decisions?: {
    source_line_no: number;
    reference_month: string;
    decision_fingerprint: string;
    action: EvolutionReviewAction;
    reason: string;
  }[];
  source_sha256: string;
  source_headers: string[];
  declarations: Record<string, string>;
  declaration_warnings?: string[];
  new: number;
  existing_new_evidence: number;
  existing_limited_evidence: number;
  conflicts: number;
  items: {
    source_line_no: number;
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
    comparison?: ConflictComparison | EvolutionConflictComparison;
  }[];
}

type SavedDivergence = {
  source_line_no: number;
  reason: string;
  conflict_reason: string;
  actor_id: string;
  decided_at: string;
  revision: string;
  state: string;
  comparison: {
    asset: string;
    event_type?: string | null;
    payment_date?: string | null;
    ex_date?: string | null;
    existing_amount: string;
    source_amount: string;
    difference?: string | null;
    existing_currency?: string | null;
    source_presentation_currency: string | null;
  };
};

const ROW_STATUS_META: Record<string, { label: string; tone: StatusTone }> = {
  SOURCE_VALID: { label: "Lido do arquivo", tone: "neutral" },
  NEW: { label: "Novo", tone: "positive" },
  EXISTING_NEW_EVIDENCE: { label: "Já registrado", tone: "info" },
  EXISTING_LIMITED_EVIDENCE: { label: "Já registrado (ajuste menor)", tone: "warning" },
  CONFLICT: { label: "Divergência", tone: "negative" },
};

function ReviewContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const runId = searchParams?.get("run");
  const arrivedFromResume = searchParams?.get("resumed") === "1";

  const [runData, setRunData] = useState<ImportRunDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [confirmMessage, setConfirmMessage] = useState<string | null>(null);
  const [resumedBanner, setResumedBanner] = useState(arrivedFromResume);
  const [stagingData, setStagingData] = useState<StagingData | null>(null);
  const [parsedLog, setParsedLog] = useState<{
    warnings: string[];
    errors: string[];
    missing_columns?: string[];
    ignored_columns?: string[];
    required_columns?: string[];
    optional_columns?: string[];
  } | null>(null);
  const [filter, setFilter] = useState<string>("ALL");
  const [isUnauthorized, setIsUnauthorized] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [cancelDialogOpen, setCancelDialogOpen] = useState(false);
  const [resumeDialogOpen, setResumeDialogOpen] = useState(false);

  const [accountId, setAccountId] = useState<string>("");
  const [referenceDate, setReferenceDate] = useState<string>("");
  const [destinationPreview, setDestinationPreview] = useState<DestinationPreview | null>(null);
  const [assessedFor, setAssessedFor] = useState("");
  const [exclusionReasons, setExclusionReasons] = useState<Record<number, string>>({});
  const [acknowledgePartial, setAcknowledgePartial] = useState(false);
  const [evolutionDecisions, setEvolutionDecisions] = useState<
    Record<number, EvolutionDecisionDraft>
  >({});
  const [acknowledgeEvolutionReview, setAcknowledgeEvolutionReview] = useState(false);
  const [decisionPreviewed, setDecisionPreviewed] = useState(false);
  const [savedDivergences, setSavedDivergences] = useState<SavedDivergence[]>([]);

  const isMyProfitAtivos = runData?.source_type === "MYPROFIT_ATIVOS";
  const isMyProfitEvolucao = runData?.source_type === "MYPROFIT_EVOLUCAO";
  const isMyProfitProventos = runData?.source_type === "MYPROFIT_PROVENTOS";

  const stagingByLine = useMemo(() => {
    const map = new Map<number, StagingItem>();
    for (const item of stagingData?.items ?? []) {
      map.set(item.source_line_no, item);
    }
    return map;
  }, [stagingData]);

  const stagingAvgByLine = useMemo(() => {
    const map = new Map<number, string | number | null | undefined>();
    for (const item of stagingData?.items ?? []) {
      map.set(item.source_line_no, item.avg_price);
    }
    return map;
  }, [stagingData]);

  function buildEvolutionDecisionsPayload(): {
    decisions: EvolutionDecisionPayload[];
    incomplete: boolean;
    hasIneligible: boolean;
  } {
    if (!destinationPreview || !isMyProfitEvolucao) {
      return { decisions: [], incomplete: false, hasIneligible: false };
    }
    const conflicts = destinationPreview.items.filter((row) => row.status === "CONFLICT");
    if (conflicts.length === 0) {
      return { decisions: [], incomplete: false, hasIneligible: false };
    }
    const hasIneligible = conflicts.some(
      (row) => row.review_eligible !== true || !row.decision_fingerprint,
    );
    const decisions: EvolutionDecisionPayload[] = [];
    let incomplete = false;
    for (const row of conflicts) {
      const draft = evolutionDecisions[row.source_line_no];
      const reason = draft?.reason?.trim() ?? "";
      if (!draft?.action || !reason || !row.decision_fingerprint) {
        incomplete = true;
      } else {
        decisions.push({
          source_line_no: row.source_line_no,
          decision_fingerprint: row.decision_fingerprint,
          action: draft.action,
          reason,
        });
      }
    }
    return { decisions, incomplete, hasIneligible };
  }

  function handleEvolutionDecisionChange(line: number, patch: Partial<EvolutionDecisionDraft>) {
    setDecisionPreviewed(false);
    setEvolutionDecisions((prev) => ({
      ...prev,
      [line]: {
        action: patch.action !== undefined ? patch.action : prev[line]?.action,
        reason: patch.reason !== undefined ? patch.reason : (prev[line]?.reason ?? ""),
      },
    }));
  }

  function handleEvolutionBulkFill(action: EvolutionReviewAction, reason: string) {
    if (!destinationPreview) return;
    setDecisionPreviewed(false);
    setEvolutionDecisions((prev) => {
      const next = { ...prev };
      for (const item of destinationPreview.items) {
        if (item.status === "CONFLICT" && item.review_eligible === true && item.decision_fingerprint) {
          next[item.source_line_no] = { action, reason };
        }
      }
      return next;
    });
  }

  const loadRunDetails = useCallback(async (id: string) => {
    setLoading(true);
    setIsUnauthorized(false);
    setLoadError(null);
    try {
      const data = await fetchFromAPI<ImportRunDetail>(`/governance/imports/${id}`);
      setRunData(data);
      if (!data) return;
      setAccountId(data.canonical_account_id ?? "");
      if (data.source_type === "MYPROFIT_PROVENTOS" && data.status === "SUCCESS") {
        try {
          const audit = await fetchFromAPI<{ divergences: SavedDivergence[] }>(
            `/governance/imports/${id}/divergences`,
          );
          setSavedDivergences(audit.divergences ?? []);
        } catch {
          setSavedDivergences([]);
        }
      } else {
        setSavedDivergences([]);
      }

      if (data.error_log) {
        try {
          setParsedLog(JSON.parse(data.error_log));
        } catch {
          setParsedLog({ warnings: [], errors: [data.error_log] });
        }
      } else {
        setParsedLog(null);
      }

      const sData = await fetchFromAPI<StagingData>(`/governance/imports/${id}/staging-items`);
      setStagingData(sData);
    } catch (e: unknown) {
      setRunData(null);
      setStagingData(null);
      setParsedLog(null);
      if (e instanceof Error && e.name === "AuthError") setIsUnauthorized(true);
      else setLoadError(e instanceof Error ? e.message : "Falha ao carregar importação");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (runId) void loadRunDetails(runId);
  }, [runId, loadRunDetails]);

  useEffect(() => {
    setResumedBanner(arrivedFromResume);
  }, [arrivedFromResume]);

  async function handleAssess(clearDecisions = false) {
    if (!runData || !accountId.trim() || (isMyProfitAtivos && !referenceDate)) return;

    // 1. Proventos CONF-01..18 partial exclusion decisions
    const selectedExclusions = clearDecisions || !isMyProfitProventos ? {} : exclusionReasons;
    const exclusions = Object.entries(selectedExclusions).map(([line, reason]) => {
      const item = destinationPreview?.items.find((row) => row.source_line_no === Number(line));
      return {
        source_line_no: Number(line),
        decision_fingerprint: item?.decision_fingerprint ?? "",
        reason: reason.trim(),
      };
    });
    if (
      exclusions.length &&
      (!acknowledgePartial ||
        exclusions.some((item) => !item.reason || !item.decision_fingerprint))
    ) {
      setConfirmMessage(
        "Erro: informe o motivo de cada exclusão e confirme que deseja uma importação parcial.",
      );
      return;
    }

    // 2. Evolução D1 competence review decisions
    const hasEvolutionDrafts =
      !clearDecisions &&
      isMyProfitEvolucao &&
      Object.values(evolutionDecisions).some(
        (d) => Boolean(d.action) || Boolean(d.reason.trim()),
      );
    let evoPayload: EvolutionDecisionPayload[] = [];
    if (hasEvolutionDrafts) {
      const built = buildEvolutionDecisionsPayload();
      if (built.hasIneligible) {
        setConfirmMessage(
          "Erro: existem conflitos incompatíveis ou estruturais que impedem a revisão de competências.",
        );
        return;
      }
      if (built.incomplete || !acknowledgeEvolutionReview) {
        setConfirmMessage(
          "Erro: selecione uma decisão (manter ou atualizar), informe o motivo de todas as competências em conflito e marque a confirmação da revisão.",
        );
        return;
      }
      evoPayload = built.decisions;
    }

    setConfirmMessage(null);
    setDecisionPreviewed(false);
    setFilter("ALL");
    try {
      const hasRevisionBoundDecisions = exclusions.length > 0 || evoPayload.length > 0;
      const bodyPayload: Record<string, unknown> = {
        account_id: accountId.trim(),
        reference_date: isMyProfitAtivos ? referenceDate : null,
        expected_revision: hasRevisionBoundDecisions ? destinationPreview?.revision : null,
      };
      if (isMyProfitProventos) {
        bodyPayload.conflict_exclusions = exclusions;
        bodyPayload.acknowledge_partial = exclusions.length > 0 && acknowledgePartial;
      }
      if (isMyProfitEvolucao && evoPayload.length > 0) {
        bodyPayload.evolution_decisions = evoPayload;
        bodyPayload.acknowledge_evolution_review = true;
      }

      const result = await fetchFromAPI<DestinationPreview>(
        `/governance/imports/${runData.id}/preview`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(bodyPayload),
        },
      );
      setDestinationPreview(result);
      setResumedBanner(false);
      setDecisionPreviewed(Boolean(result.decision_digest && result.state === "READY"));
      if (clearDecisions) {
        setExclusionReasons({});
        setAcknowledgePartial(false);
        setEvolutionDecisions({});
        setAcknowledgeEvolutionReview(false);
      }
      setAssessedFor(`${accountId.trim()}|${isMyProfitAtivos ? referenceDate : ""}`);
    } catch (error) {
      if (isMyProfitEvolucao) {
        const translated = translateEvolutionReviewError(error);
        if (translated.invalidatePreview) {
          setDestinationPreview(null);
          setDecisionPreviewed(false);
          setEvolutionDecisions({});
          setAcknowledgeEvolutionReview(false);
        }
        setConfirmMessage(`Erro na análise de efeitos: ${translated.message}`);
      } else {
        setConfirmMessage(
          "Erro na análise de efeitos: " +
            (error instanceof Error ? error.message : "Falha na prévia"),
        );
      }
    }
  }

  async function handleConfirm() {
    if (!runData) return;
    if (
      !destinationPreview ||
      destinationPreview.state !== "READY" ||
      (destinationPreview.conflicts > 0 &&
        (!decisionPreviewed || !destinationPreview.decision_digest)) ||
      assessedFor !== `${accountId.trim()}|${isMyProfitAtivos ? referenceDate : ""}`
    ) {
      setConfirmMessage("Erro: analise os efeitos da importação nesta conta antes de confirmar.");
      return;
    }
    if (isMyProfitAtivos && (!accountId || !referenceDate)) {
      setConfirmMessage("Erro: selecione a conta e a data de referência.");
      return;
    }
    if ((isMyProfitEvolucao || isMyProfitProventos) && !accountId) {
      setConfirmMessage("Erro: selecione a conta de destino.");
      return;
    }

    setConfirming(true);
    setConfirmMessage(null);
    try {
      const payload: Record<string, unknown> = {
        account_id: accountId.trim(),
        expected_revision: destinationPreview.revision ?? null,
        expected_decision_digest: destinationPreview.decision_digest ?? null,
      };
      if (isMyProfitAtivos) payload.reference_date = referenceDate;

      if (isMyProfitProventos) {
        const decisions = Object.entries(exclusionReasons).map(([line, reason]) => {
          const item = destinationPreview.items.find(
            (row) => row.source_line_no === Number(line),
          );
          return {
            source_line_no: Number(line),
            decision_fingerprint: item?.decision_fingerprint ?? "",
            reason: reason.trim(),
          };
        });
        payload.conflict_exclusions = decisions;
        payload.acknowledge_partial = decisions.length > 0 && acknowledgePartial;
      }

      if (isMyProfitEvolucao && destinationPreview.conflicts > 0) {
        const built = buildEvolutionDecisionsPayload();
        payload.evolution_decisions = built.decisions;
        payload.acknowledge_evolution_review = true;
      }

      const res = await fetchFromAPI(`/governance/imports/${runData.id}/confirm`, {
        method: "POST",
        body: JSON.stringify(payload),
        headers: { "Content-Type": "application/json" },
      });

      if (!res) throw new Error("Erro desconhecido na API ou falha de rede.");
      setConfirmMessage("Importação confirmada com sucesso!");
      setTimeout(() => {
        router.push("/governance/imports");
      }, 1500);
    } catch (e: unknown) {
      if (isMyProfitEvolucao) {
        const translated = translateEvolutionReviewError(e);
        if (translated.invalidatePreview) {
          setDestinationPreview(null);
          setDecisionPreviewed(false);
          setEvolutionDecisions({});
          setAcknowledgeEvolutionReview(false);
        }
        setConfirmMessage(`Erro ao confirmar: ${translated.message}`);
      } else {
        setConfirmMessage(
          "Erro ao confirmar: " + (e instanceof Error ? e.message : "Falha na confirmação"),
        );
      }
    } finally {
      setConfirming(false);
    }
  }

  async function executeCancelRollback() {
    if (!runData) return;
    setCancelDialogOpen(false);
    setConfirming(true);
    setConfirmMessage(null);
    try {
      await fetchFromAPI(`/governance/imports/${runData.id}/rollback`, { method: "POST" });
      router.push("/governance/imports");
    } catch (e: unknown) {
      setConfirmMessage(
        "Erro ao descartar revisão: " +
          (e instanceof Error ? e.message : "Falha ao interromper a revisão"),
      );
      setConfirming(false);
    }
  }

  const counters = destinationPreview
    ? {
        valid: destinationPreview.new,
        update: destinationPreview.existing_new_evidence,
        unchanged: destinationPreview.existing_limited_evidence,
        error: destinationPreview.conflicts,
      }
    : {
        valid: 0,
        update: 0,
        unchanged: 0,
        error: (stagingData?.items ?? []).filter(
          (i) => i.validation_status === "ERROR" || i.validation_status === "CONFLICT",
        ).length,
      };

  const displayItems = destinationPreview
    ? destinationPreview.items.map((item) => ({
        line: item.source_line_no,
        label: item.label,
        status: item.status,
        reason: item.reason,
        record_id: item.record_id,
        previous_run_id: item.previous_run_id,
        comparison: item.comparison,
        decision_fingerprint: item.decision_fingerprint,
        review_eligible: item.review_eligible,
        presentation_currency: item.presentation_currency,
        export_scope: item.export_scope,
        period_state: item.period_state,
      }))
    : (stagingData?.items ?? []).map((item) => ({
        line: item.source_line_no,
        label: item.ticker ?? "—",
        status: item.validation_status === "ERROR" ? "CONFLICT" : "SOURCE_VALID",
        reason: item.validation_message,
        record_id: undefined,
        previous_run_id: undefined,
        comparison: undefined,
        decision_fingerprint: undefined,
        review_eligible: undefined,
        presentation_currency: undefined,
        export_scope: undefined,
        period_state: undefined,
      }));

  const hasPendingDecisions =
    Object.keys(exclusionReasons).length > 0 ||
    Object.values(evolutionDecisions).some((d) => Boolean(d.action) || Boolean(d.reason.trim()));

  const conflictItems = displayItems.filter((item) => item.status === "CONFLICT");
  const filteredItems = displayItems.filter((item) => filter === "ALL" || item.status === filter);

  if (isUnauthorized) return <AuthRequiredCard title="Revisão de Importação" />;
  if (loadError) {
    return (
      <PageLayout title="Revisão de Importação" hideTitle>
        <StatePanel kind="error" title="Falha ao carregar importação" description={loadError} />
      </PageLayout>
    );
  }

  const isActionableRun =
    runData?.status === "AWAITING_CONFIRMATION" || runData?.status === "RUNNING";
  const canResumeRun = runData?.recovery?.state === "AVAILABLE_FOR_EXPLICIT_RESUME";
  const canConfirm =
    Boolean(destinationPreview) &&
    destinationPreview?.state === "READY" &&
    (destinationPreview.conflicts === 0 || decisionPreviewed) &&
    assessedFor === `${accountId.trim()}|${isMyProfitAtivos ? referenceDate : ""}`;

  const lifecycle = runData
    ? classifyImportLifecycle({
        status: runData.status,
        recovery: runData.recovery,
        hasDivergences:
          (destinationPreview?.conflicts ?? 0) > 0 || savedDivergences.length > 0,
      })
    : null;

  const currentStep = destinationPreview?.state === "READY" ? 5 : 4;

  return (
    <PageLayout title="Revisão de Importação" hideTitle>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Link
            href="/governance/imports"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Voltar para Importações
          </Link>
        </div>

        {/* 5-step indicator */}
        <nav aria-label="Etapas da importação">
          <ol className="grid grid-cols-5 gap-2">
            {["Origem", "Arquivo", "Prévia", "Revisão", "Confirmação"].map((label, idx) => {
              const stepNum = idx + 1;
              const done = stepNum < currentStep;
              const active = stepNum === currentStep;
              return (
                <li
                  key={label}
                  className={cn(
                    "flex items-center gap-2 rounded-lg border px-2.5 py-2 text-xs",
                    active
                      ? "border-brand/40 bg-brand-subtle/70 font-semibold text-foreground"
                      : done
                        ? "border-border bg-card text-foreground"
                        : "border-border-subtle bg-surface/40 text-muted-foreground",
                  )}
                >
                  <span
                    className={cn(
                      "flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold",
                      done
                        ? "bg-brand text-brand-foreground"
                        : active
                          ? "bg-brand/20 text-brand"
                          : "bg-muted text-muted-foreground",
                    )}
                  >
                    {done ? <Check className="h-3 w-3" aria-hidden="true" /> : stepNum}
                  </span>
                  <span className="truncate">{label}</span>
                </li>
              );
            })}
          </ol>
        </nav>

        {!runId && (
          <StatePanel
            kind="empty"
            title="Nenhuma execução selecionada"
            description="Abra uma execução na lista de Importações para revisar prévia e divergências."
            action={
              <Button asChild variant="outline" size="sm">
                <Link href="/governance/imports">Ver importações</Link>
              </Button>
            }
          />
        )}

        {loading && runId && (
          <SurfaceCard className="flex h-48 items-center justify-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin text-brand" aria-hidden="true" />
            Carregando detalhes da execução…
          </SurfaceCard>
        )}

        {!loading && runData && lifecycle && (
          <>
            {/* Run Header + Explicit Confirmation / Resume Actions */}
            <SurfaceCard as="section" aria-label="Cabeçalho da revisão" className="space-y-4 p-5">
              <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="truncate text-lg font-semibold tracking-tight text-foreground">
                      {runData.file_name}
                    </h1>
                    <StatusBadge tone={lifecycle.tone}>{lifecycle.label}</StatusBadge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {translateImportSource(runData.source_type)} · Iniciada em{" "}
                    {formatBrDateTime(runData.started_at)} · {runData.rows_read}{" "}
                    {runData.rows_read === 1 ? "linha lida" : "linhas lidas"}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {canResumeRun && (
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => setResumeDialogOpen(true)}
                      disabled={confirming}
                    >
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                      Retomar revisão
                    </Button>
                  )}

                  {isActionableRun && (
                    <>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setCancelDialogOpen(true)}
                        disabled={confirming}
                        className="text-destructive hover:text-destructive"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Descartar revisão
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        onClick={() => void handleConfirm()}
                        disabled={confirming || !canConfirm}
                      >
                        {confirming ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                        ) : (
                          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        )}
                        {destinationPreview?.excluded_conflicts
                          ? "Confirmar importação parcial"
                          : destinationPreview?.review_decisions?.length
                            ? "Confirmar revisão e importação"
                            : "Confirmar importação"}
                      </Button>
                    </>
                  )}
                </div>
              </div>

              {canResumeRun && (
                <div
                  role="status"
                  className="rounded-lg border border-info/35 bg-info/10 px-4 py-3 text-xs"
                >
                  <p className="font-semibold text-foreground">
                    Esta importação pode ser retomada a partir do staging preservado
                  </p>
                  <p className="mt-0.5 text-muted-foreground">
                    {translateRecoveryReason(runData.recovery?.reason)} Clique em{" "}
                    <strong className="text-foreground">Retomar revisão</strong> para reabrir a
                    análise de efeitos sem confirmar automaticamente.
                  </p>
                </div>
              )}

              {resumedBanner && isActionableRun && !destinationPreview && (
                <div
                  role="status"
                  className="rounded-lg border border-brand/35 bg-brand-subtle/60 px-4 py-3 text-xs"
                >
                  <p className="font-semibold text-foreground">
                    Revisão retomada com sucesso — importação ainda não confirmada
                  </p>
                  <p className="mt-0.5 text-muted-foreground">
                    Execute <strong className="text-foreground">Analisar efeitos nesta conta</strong>{" "}
                    abaixo para comparar novamente o arquivo preservado com os dados atuais da
                    conta.
                  </p>
                </div>
              )}
            </SurfaceCard>

            {confirmMessage && (
              <div
                role={confirmMessage.includes("Erro") ? "alert" : "status"}
                className={cn(
                  "rounded-xl border px-4 py-3 text-xs font-medium",
                  confirmMessage.includes("Erro")
                    ? "border-destructive/35 bg-destructive/10 text-destructive"
                    : "border-financial-positive/35 bg-financial-positive/10 text-financial-positive",
                )}
              >
                {confirmMessage}
              </div>
            )}

            {/* Counters */}
            <div className="grid grid-cols-2 gap-3.5 lg:grid-cols-4">
              <FinancialKpiCard
                label="Registros novos"
                value={String(counters.valid)}
                valueClassName="text-financial-positive"
              />
              <FinancialKpiCard
                label="Já registrados"
                value={String(counters.update)}
                valueClassName="text-info-foreground"
              />
              <FinancialKpiCard
                label="Ajustes menores"
                value={String(counters.unchanged)}
              />
              <FinancialKpiCard
                label="Divergências"
                value={String(counters.error)}
                valueClassName={counters.error > 0 ? "text-financial-negative" : undefined}
              />
            </div>

            {/* Destination Assessment Parameters */}
            {(isMyProfitAtivos || isMyProfitEvolucao || isMyProfitProventos) && isActionableRun && (
              <SurfaceCard
                as="section"
                aria-label="Análise de efeitos no destino"
                className="space-y-4 p-5"
              >
                <div>
                  <h2 className="text-sm font-semibold text-foreground">
                    Parâmetros de destino e análise de efeitos
                  </h2>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    Informe a conta de destino e execute a análise antes de confirmar a gravação.
                  </p>
                </div>

                <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
                  <div>
                    <FieldLabel htmlFor="review-account-id">Conta / carteira de destino</FieldLabel>
                    <Input
                      id="review-account-id"
                      type="text"
                      value={accountId}
                      onChange={(e) => {
                        setAccountId(e.target.value);
                        setDestinationPreview(null);
                        setExclusionReasons({});
                        setAcknowledgePartial(false);
                        setEvolutionDecisions({});
                        setAcknowledgeEvolutionReview(false);
                        setDecisionPreviewed(false);
                        setFilter("ALL");
                      }}
                      placeholder="Ex.: Minha Carteira Principal"
                    />
                  </div>
                  {isMyProfitAtivos && (
                    <div>
                      <FieldLabel htmlFor="review-reference-date">
                        Data de referência da posição *
                      </FieldLabel>
                      <Input
                        id="review-reference-date"
                        type="date"
                        value={referenceDate}
                        onChange={(e) => {
                          setReferenceDate(e.target.value);
                          setDestinationPreview(null);
                          setExclusionReasons({});
                          setDecisionPreviewed(false);
                          setFilter("ALL");
                        }}
                      />
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => void handleAssess()}
                    disabled={!accountId.trim() || (isMyProfitAtivos && !referenceDate) || confirming}
                  >
                    {isMyProfitEvolucao && hasPendingDecisions
                      ? "Recalcular efeitos da revisão"
                      : Object.keys(exclusionReasons).length > 0
                        ? "Recalcular efeitos da decisão parcial"
                        : "Analisar efeitos nesta conta"}
                  </Button>
                  {hasPendingDecisions && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => void handleAssess(true)}
                      disabled={confirming}
                    >
                      Descartar decisões e reanalisar
                    </Button>
                  )}
                </div>

                {!destinationPreview && (
                  <p role="status" className="text-xs font-medium text-warning-foreground">
                    Análise do destino pendente. A leitura inicial do arquivo não compara os dados
                    com o que já está registrado na conta.
                  </p>
                )}

                {destinationPreview && (
                  <div
                    className="space-y-3 border-t border-border-subtle pt-3 text-xs"
                    role="status"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge
                        tone={destinationPreview.state === "READY" ? "positive" : "negative"}
                      >
                        {destinationPreview.state === "READY"
                          ? "Pronto para confirmação"
                          : "Bloqueado por divergência"}
                      </StatusBadge>
                      <span className="text-muted-foreground">
                        A confirmação revalida esta análise antes de gravar na conta.
                      </span>
                    </div>

                    {destinationPreview.excluded_conflicts ? (
                      <p className="rounded-lg border border-warning/35 bg-warning/10 px-3 py-2 text-warning-foreground">
                        Prévia parcial: {destinationPreview.excluded_conflicts} divergência(s)
                        excluída(s) desta confirmação, {destinationPreview.unresolved_conflicts}{" "}
                        pendente(s). O registro anterior permanece intacto; não há correção
                        financeira automática.
                      </p>
                    ) : null}

                    {destinationPreview.review_decisions &&
                    destinationPreview.review_decisions.length > 0 ? (
                      <p className="rounded-lg border border-brand/35 bg-brand-subtle/50 px-3 py-2 text-foreground">
                        Prévia da revisão de competências pronta:{" "}
                        <strong>
                          {
                            destinationPreview.review_decisions.filter(
                              (d) => d.action === "ADMIT_SOURCE",
                            ).length
                          }
                        </strong>{" "}
                        competência(s) a atualizar e{" "}
                        <strong>
                          {
                            destinationPreview.review_decisions.filter(
                              (d) => d.action === "KEEP_EXISTING",
                            ).length
                          }
                        </strong>{" "}
                        mantida(s) como no registro anterior. Clique em{" "}
                        <strong>Confirmar revisão e importação</strong> para gravar.
                      </p>
                    ) : null}

                    {destinationPreview.declaration_warnings?.map((warning) => (
                      <p
                        key={warning}
                        className="rounded-lg border border-warning/35 bg-warning/10 px-3 py-2 text-warning-foreground"
                      >
                        {warning}
                      </p>
                    ))}

                    <CollapsibleSection title="Detalhes técnicos da análise (ID, SHA-256 e colunas)">
                      <dl className="space-y-1.5 text-xs">
                        <div>
                          <dt className="text-muted-foreground">Identificador da execução</dt>
                          <dd className="break-all font-mono text-foreground">{runData.id}</dd>
                        </div>
                        <div>
                          <dt className="text-muted-foreground">SHA-256 do arquivo</dt>
                          <dd className="break-all font-mono text-foreground">
                            {destinationPreview.source_sha256}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-muted-foreground">Colunas da fonte</dt>
                          <dd className="text-foreground">
                            {destinationPreview.source_headers.join(", ") || "Não informadas"}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-muted-foreground">Declarações informadas</dt>
                          <dd className="text-foreground">
                            {Object.entries(destinationPreview.declarations)
                              .map(([k, v]) => `${k}: ${v}`)
                              .join("; ") || "Nenhuma"}
                          </dd>
                        </div>
                      </dl>
                    </CollapsibleSection>
                  </div>
                )}
              </SurfaceCard>
            )}

            {/* Structured Divergence Comparison Section (Active Conflicts) */}
            {destinationPreview && conflictItems.length > 0 && isMyProfitEvolucao && (
              <EvolutionRevisionPanel
                key={destinationPreview.revision ?? "evo-panel"}
                conflicts={conflictItems as EvolutionConflictItem[]}
                decisions={evolutionDecisions}
                acknowledgeReview={acknowledgeEvolutionReview}
                decisionPreviewed={decisionPreviewed}
                isReady={destinationPreview.state === "READY"}
                runStatus={runData.status}
                stagingAvgByLine={stagingAvgByLine}
                onDecisionChange={handleEvolutionDecisionChange}
                onBulkFillEligible={handleEvolutionBulkFill}
                onAcknowledgeChange={(checked) => {
                  setAcknowledgeEvolutionReview(checked);
                  setDecisionPreviewed(false);
                }}
              />
            )}

            {destinationPreview && conflictItems.length > 0 && !isMyProfitEvolucao && (
              <SurfaceCard
                as="section"
                aria-label="Divergências identificadas"
                className="space-y-4 border-destructive/30 p-5"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="text-sm font-semibold text-foreground">
                      Divergências identificadas ({conflictItems.length})
                    </h2>
                    <p className="mt-0.5 text-xs text-muted-foreground">
                      Compare o que já está registrado com os dados do novo arquivo antes de
                      escolher uma ação disponível.
                    </p>
                  </div>
                  <StatusBadge tone="negative">Confirmação bloqueada</StatusBadge>
                </div>

                <div className="space-y-4">
                  {conflictItems.map((item) => {
                    const stagingRow = stagingByLine.get(item.line);
                    const comp =
                      item.comparison && !isEvolutionConflictComparison(item.comparison)
                        ? item.comparison
                        : undefined;
                    const canExcludeProvento =
                      isMyProfitProventos &&
                      Boolean(item.decision_fingerprint) &&
                      runData.status === "RUNNING";

                    const affectedTitle = comp
                      ? `${comp.asset} · ${comp.event_type} · Pagamento em ${formatBrDate(comp.payment_date)}`
                      : isMyProfitEvolucao
                        ? `Competência ${formatCompetenceMonth(item.label)}`
                        : item.label || `Linha ${item.line}`;

                    return (
                      <article
                        key={item.line}
                        className="space-y-3 rounded-xl border border-destructive/25 bg-destructive/5 p-4 text-xs"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="space-y-0.5">
                            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                              {isMyProfitEvolucao
                                ? "Competência afetada"
                                : isMyProfitProventos
                                  ? "Evento afetado"
                                  : "Registro afetado"}{" "}
                              · Linha {item.line}
                            </p>
                            <h3 className="text-sm font-semibold text-foreground">
                              {affectedTitle}
                            </h3>
                            {comp?.ex_date && (
                              <p className="text-[11px] text-muted-foreground">
                                Data COM: {formatBrDate(comp.ex_date)}
                              </p>
                            )}
                          </div>
                          <StatusBadge tone="negative">Conflito</StatusBadge>
                        </div>

                        {/* Reason in natural pt-BR */}
                        <div className="rounded-lg border border-border-subtle bg-card/80 px-3 py-2 text-foreground">
                          <span className="font-semibold">Motivo do conflito: </span>
                          {translateImportLineReason(item.reason)}
                        </div>

                        {/* Side-by-side comparison */}
                        {comp ? (
                          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                            <div className="rounded-lg border border-border bg-card p-3 space-y-1">
                              <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                                Informação anteriormente registrada
                              </p>
                              <p className="financial-figure text-sm font-semibold text-foreground">
                                {formatExactDecimalPtBr(comp.existing_amount)}{" "}
                                <span className="text-[11px] font-normal text-muted-foreground">
                                  ({formatCurrencyHint(comp.existing_currency, "moeda não informada")})
                                </span>
                              </p>
                              {(comp.existing_quantity || comp.existing_value_per_unit) && (
                                <p className="text-[11px] text-muted-foreground">
                                  Qtd: {formatExactDecimalPtBr(comp.existing_quantity)} · Valor/cota:{" "}
                                  {formatExactDecimalPtBr(comp.existing_value_per_unit)}
                                </p>
                              )}
                            </div>

                            <div className="rounded-lg border border-border bg-card p-3 space-y-1">
                              <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                                Informação do novo arquivo
                              </p>
                              <p className="financial-figure text-sm font-semibold text-foreground">
                                {formatExactDecimalPtBr(comp.source_amount)}{" "}
                                <span className="text-[11px] font-normal text-muted-foreground">
                                  (
                                  {formatCurrencyHint(
                                    comp.source_presentation_currency,
                                    "moeda não informada",
                                  )}
                                  )
                                </span>
                              </p>
                              {(comp.source_quantity || comp.source_value_per_unit) && (
                                <p className="text-[11px] text-muted-foreground">
                                  Qtd: {formatExactDecimalPtBr(comp.source_quantity)} · Valor/cota:{" "}
                                  {formatExactDecimalPtBr(comp.source_value_per_unit)}
                                </p>
                              )}
                            </div>

                            <div className="rounded-lg border border-destructive/25 bg-card p-3 space-y-1">
                              <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                                Diferença identificada
                              </p>
                              <p className="financial-figure text-sm font-semibold text-destructive">
                                {comp.difference !== null && comp.difference !== undefined
                                  ? formatExactDecimalPtBr(comp.difference)
                                  : "Não comparável"}
                              </p>
                              <p className="text-[11px] text-muted-foreground">
                                Diferença bruta entre o valor do arquivo e o registro anterior.
                              </p>
                            </div>
                          </div>
                        ) : (
                          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                            <div className="rounded-lg border border-border bg-card p-3 space-y-1">
                              <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                                Informação anteriormente registrada
                              </p>
                              <p className="text-foreground">
                                {isMyProfitEvolucao
                                  ? "Já existe fechamento mensal gravado nesta conta para esta competência."
                                  : "Já existe registro gravado na conta incompatível com esta linha."}
                              </p>
                              <p className="text-[11px] text-muted-foreground">
                                {isMyProfitEvolucao
                                  ? "O detalhamento campo a campo do registro anterior não é retornado nesta prévia."
                                  : "Consulte os dados atuais na conta antes de reenviar o arquivo."}
                              </p>
                            </div>

                            <div className="rounded-lg border border-border bg-card p-3 space-y-1">
                              <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                                Informação do novo arquivo
                              </p>
                              {isMyProfitEvolucao && stagingRow?.avg_price != null ? (
                                <>
                                  <p className="financial-figure text-sm font-semibold text-foreground">
                                    Patrimônio informado:{" "}
                                    {formatExactDecimalPtBr(stagingRow.avg_price)}
                                  </p>
                                  <p className="text-[11px] text-muted-foreground">
                                    Competência {formatCompetenceMonth(item.label)} (demais colunas
                                    mensais também são comparadas na conta).
                                  </p>
                                </>
                              ) : (
                                <p className="text-foreground">
                                  Linha {item.line}: {item.label || "Sem identificação"}
                                </p>
                              )}
                            </div>

                            <div className="rounded-lg border border-border bg-card p-3 space-y-1">
                              <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                                Diferença identificada
                              </p>
                              <p className="text-muted-foreground">
                                Não calculada automaticamente nesta prévia.
                              </p>
                            </div>
                          </div>
                        )}

                        {/* Effective Available Actions */}
                        <div className="rounded-lg border border-border bg-card p-3.5 space-y-2.5">
                          <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-muted-foreground">
                            Ações disponíveis
                          </p>

                          {canExcludeProvento ? (
                            <div className="space-y-2 text-foreground">
                              <label className="flex cursor-pointer items-start gap-2">
                                <input
                                  type="checkbox"
                                  checked={Object.hasOwn(exclusionReasons, item.line)}
                                  onChange={(event) => {
                                    setDecisionPreviewed(false);
                                    setAcknowledgePartial(false);
                                    setExclusionReasons((previous) => {
                                      const next = { ...previous };
                                      if (event.target.checked) next[item.line] = "";
                                      else delete next[item.line];
                                      return next;
                                    });
                                  }}
                                />
                                <span>
                                  Excluir somente esta linha da confirmação atual (mantém o
                                  registro anterior e deixa a divergência registrada)
                                </span>
                              </label>
                              {Object.hasOwn(exclusionReasons, item.line) && (
                                <div className="space-y-1">
                                  <FieldLabel htmlFor={`reason-${item.line}`}>
                                    Motivo individual obrigatório
                                  </FieldLabel>
                                  <Textarea
                                    id={`reason-${item.line}`}
                                    maxLength={500}
                                    rows={2}
                                    value={exclusionReasons[item.line] ?? ""}
                                    placeholder="Explique por que esta linha ficará fora desta confirmação…"
                                    onChange={(event) => {
                                      setDecisionPreviewed(false);
                                      setExclusionReasons((previous) => ({
                                        ...previous,
                                        [item.line]: event.target.value,
                                      }));
                                    }}
                                  />
                                </div>
                              )}
                            </div>
                          ) : isMyProfitEvolucao ? (
                            <p className="text-muted-foreground">
                              A exclusão parcial por linha não está disponível para{" "}
                              <strong className="text-foreground">MyProfit · Evolução</strong>.
                              Para prosseguir, revise a competência na origem e envie um novo
                              arquivo corrigido, ou descarte esta revisão (os dados em staging
                              permanecem preservados para auditoria).
                            </p>
                          ) : (
                            <p className="text-muted-foreground">
                              Este conflito não possui exclusão individual habilitada. Revise o
                              arquivo na origem e envie uma nova importação, ou descarte esta
                              revisão preservando o staging para auditoria.
                            </p>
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
                            {item.record_id && (
                              <div>
                                <dt className="text-muted-foreground">Registro existente</dt>
                                <dd className="break-all font-mono text-foreground">
                                  {item.record_id}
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
                      </article>
                    );
                  })}
                </div>

                {isMyProfitProventos && Object.keys(exclusionReasons).length > 0 && (
                  <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-warning/35 bg-warning/10 px-4 py-3 text-xs text-foreground">
                    <input
                      type="checkbox"
                      checked={acknowledgePartial}
                      onChange={(event) => {
                        setAcknowledgePartial(event.target.checked);
                        setDecisionPreviewed(false);
                      }}
                    />
                    <span>
                      Confirmo que estes conflitos individuais ficarão fora desta importação, os
                      registros anteriores serão mantidos e a divergência continuará aberta para
                      eventual correção financeira separada.
                    </span>
                  </label>
                )}
              </SurfaceCard>
            )}

            {/* Main Grid: Staging / Destination Lines + Log */}
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
              <SurfaceCard
                as="section"
                aria-label="Linhas do arquivo"
                className="overflow-hidden lg:col-span-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-subtle px-5 py-4">
                  <h2 className="text-sm font-semibold text-foreground">Linhas do arquivo</h2>
                  <SegmentedTabs
                    activeId={filter}
                    onChange={setFilter}
                    ariaLabel="Filtrar linhas do arquivo"
                    items={
                      destinationPreview
                        ? [
                            { id: "ALL", label: "Tudo" },
                            { id: "NEW", label: "Novos" },
                            { id: "EXISTING_NEW_EVIDENCE", label: "Já registrados" },
                            { id: "EXISTING_LIMITED_EVIDENCE", label: "Ajustes menores" },
                            { id: "CONFLICT", label: "Divergências" },
                          ]
                        : [{ id: "ALL", label: "Arquivo" }]
                    }
                  />
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                      <tr>
                        <th className="px-4 py-2.5 font-semibold">Linha</th>
                        <th className="px-4 py-2.5 font-semibold">
                          {isMyProfitEvolucao ? "Competência" : "Ativo / Referência"}
                        </th>
                        <th className="px-4 py-2.5 font-semibold">Situação</th>
                        <th className="px-4 py-2.5 font-semibold">Observação</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {filteredItems.map((item) => {
                        const meta = ROW_STATUS_META[item.status] ?? {
                          label: item.status,
                          tone: "neutral" as StatusTone,
                        };
                        return (
                          <tr key={item.line} className="align-top hover:bg-surface/50">
                            <td className="financial-figure px-4 py-3 text-muted-foreground">
                              {item.line}
                            </td>
                            <td className="px-4 py-3 font-medium text-foreground">
                              {isMyProfitEvolucao
                                ? formatCompetenceMonth(item.label)
                                : item.label || "—"}
                            </td>
                            <td className="whitespace-nowrap px-4 py-3">
                              <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                            </td>
                            <td className="px-4 py-3 text-muted-foreground">
                              {translateImportLineReason(item.reason)}
                            </td>
                          </tr>
                        );
                      })}
                      {filteredItems.length === 0 && (
                        <tr>
                          <td
                            colSpan={4}
                            className="px-4 py-10 text-center text-muted-foreground"
                          >
                            Nenhum registro para exibir neste filtro.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </SurfaceCard>

              {/* Log Column */}
              <SurfaceCard
                as="section"
                aria-label="Log e colunas da origem"
                className="space-y-4 p-5"
              >
                <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                  <FileText className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                  Diagnóstico da leitura
                </h2>

                {!parsedLog && !runData.error_log && counters.error === 0 && (
                  <p className="py-4 text-xs text-muted-foreground">
                    Nenhum erro ou aviso registrado na leitura do arquivo.
                  </p>
                )}

                {parsedLog?.errors && parsedLog.errors.length > 0 && (
                  <div className="space-y-2">
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-destructive">
                      <XCircle className="h-4 w-4" aria-hidden="true" />
                      Erros bloqueantes ({parsedLog.errors.length})
                    </p>
                    <ul className="space-y-1.5 text-xs">
                      {parsedLog.errors.map((err, i) => (
                        <li
                          key={i}
                          className="rounded-lg border border-destructive/25 bg-destructive/8 p-2.5 text-foreground"
                        >
                          {err}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {parsedLog?.missing_columns && parsedLog.missing_columns.length > 0 && (
                  <div className="space-y-1.5">
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-destructive">
                      <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                      Colunas obrigatórias ausentes ({parsedLog.missing_columns.length})
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {parsedLog.missing_columns.map((col, i) => (
                        <StatusBadge key={i} tone="negative">
                          {col}
                        </StatusBadge>
                      ))}
                    </div>
                  </div>
                )}

                {parsedLog?.warnings && parsedLog.warnings.length > 0 && (
                  <div className="space-y-2">
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-warning-foreground">
                      <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                      Avisos ({parsedLog.warnings.length})
                    </p>
                    <ul className="space-y-1.5 text-xs">
                      {parsedLog.warnings.map((warn, i) => (
                        <li
                          key={i}
                          className="rounded-lg border border-warning/25 bg-warning/8 p-2.5 text-foreground"
                        >
                          {warn}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {(parsedLog?.required_columns?.length ||
                  parsedLog?.optional_columns?.length ||
                  parsedLog?.ignored_columns?.length) && (
                  <CollapsibleSection title="Mapeamento de colunas do arquivo">
                    <div className="space-y-3 text-xs">
                      {parsedLog?.required_columns && parsedLog.required_columns.length > 0 && (
                        <div>
                          <p className="mb-1 font-medium text-muted-foreground">
                            Obrigatórias reconhecidas ({parsedLog.required_columns.length})
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {parsedLog.required_columns.map((col, i) => (
                              <StatusBadge key={i} tone="positive">
                                {col}
                              </StatusBadge>
                            ))}
                          </div>
                        </div>
                      )}
                      {parsedLog?.optional_columns && parsedLog.optional_columns.length > 0 && (
                        <div>
                          <p className="mb-1 font-medium text-muted-foreground">
                            Opcionais reconhecidas ({parsedLog.optional_columns.length})
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {parsedLog.optional_columns.map((col, i) => (
                              <StatusBadge key={i} tone="info">
                                {col}
                              </StatusBadge>
                            ))}
                          </div>
                        </div>
                      )}
                      {parsedLog?.ignored_columns && parsedLog.ignored_columns.length > 0 && (
                        <div>
                          <p className="mb-1 font-medium text-muted-foreground">
                            Ignoradas ({parsedLog.ignored_columns.length})
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {parsedLog.ignored_columns.map((col, i) => (
                              <StatusBadge key={i} tone="neutral">
                                {col}
                              </StatusBadge>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </CollapsibleSection>
                )}

                {runData.error_log && !parsedLog && (
                  <pre className="overflow-x-auto whitespace-pre-wrap rounded-lg border border-destructive/25 bg-surface p-3 font-mono text-[11px] text-destructive">
                    {runData.error_log}
                  </pre>
                )}

                <CollapsibleSection title="Identificação técnica da execução">
                  <dl className="space-y-1.5 text-[11px]">
                    <div>
                      <dt className="text-muted-foreground">Identificador</dt>
                      <dd className="break-all font-mono text-foreground">{runData.id}</dd>
                    </div>
                    {runData.checksum && (
                      <div>
                        <dt className="text-muted-foreground">SHA-256 do arquivo</dt>
                        <dd className="break-all font-mono text-foreground">{runData.checksum}</dd>
                      </div>
                    )}
                  </dl>
                </CollapsibleSection>
              </SurfaceCard>
            </div>

            {/* Saved Divergences (after partial confirmation) */}
            {savedDivergences.length > 0 && (
              <SurfaceCard
                as="section"
                aria-label="Divergências preservadas"
                className="space-y-3 border-warning/35 bg-warning/8 p-5 text-xs"
              >
                <div>
                  <h2 className="text-sm font-semibold text-foreground">
                    Divergências mantidas em aberto ({savedDivergences.length})
                  </h2>
                  <p className="mt-0.5 text-muted-foreground">
                    A exclusão desta linha na confirmação manteve o registro anterior intacto e não
                    realizou correção financeira automática.
                  </p>
                </div>

                <div className="space-y-3">
                  {savedDivergences.map((item) => (
                    <article
                      key={item.source_line_no}
                      className="space-y-2.5 rounded-lg border border-border-subtle bg-card p-3.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="font-semibold text-foreground">
                          Linha {item.source_line_no} · {item.comparison.asset}
                          {item.comparison.payment_date
                            ? ` · ${formatBrDate(item.comparison.payment_date)}`
                            : ""}
                        </p>
                        <StatusBadge tone="warning">Excluída desta confirmação</StatusBadge>
                      </div>
                      <p className="text-muted-foreground">
                        {translateImportLineReason(item.conflict_reason)}
                      </p>
                      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                        <div className="rounded-md border border-border-subtle bg-surface/60 p-2.5">
                          <p className="text-[10px] uppercase tracking-[0.06em] text-muted-foreground">
                            Anteriormente registrado
                          </p>
                          <p className="financial-figure mt-0.5 font-semibold text-foreground">
                            {formatExactDecimalPtBr(item.comparison.existing_amount)}
                          </p>
                        </div>
                        <div className="rounded-md border border-border-subtle bg-surface/60 p-2.5">
                          <p className="text-[10px] uppercase tracking-[0.06em] text-muted-foreground">
                            Novo arquivo
                          </p>
                          <p className="financial-figure mt-0.5 font-semibold text-foreground">
                            {formatExactDecimalPtBr(item.comparison.source_amount)}{" "}
                            <span className="text-[10px] font-normal text-muted-foreground">
                              (
                              {formatCurrencyHint(
                                item.comparison.source_presentation_currency,
                                "moeda não informada",
                              )}
                              )
                            </span>
                          </p>
                        </div>
                        <div className="rounded-md border border-border-subtle bg-surface/60 p-2.5">
                          <p className="text-[10px] uppercase tracking-[0.06em] text-muted-foreground">
                            Motivo registrado
                          </p>
                          <p className="mt-0.5 text-foreground">{item.reason}</p>
                        </div>
                      </div>
                      <CollapsibleSection title="Auditoria técnica da decisão">
                        <p className="font-mono text-[11px] text-muted-foreground">
                          Estado: {item.state} · Código: {item.conflict_reason} · Decidido em{" "}
                          {formatBrDateTime(item.decided_at)} · Revisão:{" "}
                          {item.revision.slice(0, 12)} · Ator: {item.actor_id}
                        </p>
                      </CollapsibleSection>
                    </article>
                  ))}
                </div>
              </SurfaceCard>
            )}

            {isMyProfitEvolucao &&
              (runData.status === "RUNNING" || runData.status === "SUCCESS") && (
                <CollapsibleSection
                  title="Regularização de histórico legado (D7 · evidência documental ou nova base observada)"
                  defaultOpen={Boolean(
                    destinationPreview?.items?.some(
                      (item) => item.reason === "EVOLUTION_VERSIONS_NOT_COMPARABLE",
                    ),
                  )}
                >
                  <EvolutionRegularizationD7Panel
                    runId={runData.id}
                    runStatus={runData.status}
                    accountId={accountId}
                    onConfirmed={() => {
                      setDestinationPreview(null);
                      setDecisionPreviewed(false);
                      void loadRunDetails(runData.id);
                    }}
                  />
                </CollapsibleSection>
              )}
          </>
        )}
      </div>

      {/* Explicit discard confirmation dialog — staging is preserved, NOT deleted */}
      <ModalDialog
        open={cancelDialogOpen}
        onOpenChange={setCancelDialogOpen}
        title="Descartar revisão da importação"
        description="Esta ação interrompe a revisão atual sem gravar nada na sua carteira. Os dados carregados em staging são preservados para auditoria e, quando elegíveis, podem ser retomados posteriormente."
      >
        <div className="space-y-4">
          <p className="text-xs text-muted-foreground">
            Arquivo: <strong className="text-foreground">{runData?.file_name}</strong>
          </p>
          <div className="flex flex-wrap justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCancelDialogOpen(false)}>
              Voltar à revisão
            </Button>
            <Button
              type="button"
              variant="destructive"
              onClick={() => void executeCancelRollback()}
            >
              Confirmar descarte
            </Button>
          </div>
        </div>
      </ModalDialog>

      {runData && canResumeRun && (
        <ResumeImportDialog
          open={resumeDialogOpen}
          onOpenChange={setResumeDialogOpen}
          runId={runData.id}
          fileName={runData.file_name}
          sourceType={runData.source_type}
          checksum={runData.checksum ?? ""}
          recovery={runData.recovery}
          onResumed={() => {
            setDestinationPreview(null);
            setExclusionReasons({});
            setAcknowledgePartial(false);
            setEvolutionDecisions({});
            setAcknowledgeEvolutionReview(false);
            setDecisionPreviewed(false);
            setAssessedFor("");
            setResumedBanner(true);
            void loadRunDetails(runData.id);
          }}
        />
      )}
    </PageLayout>
  );
}

export default function GovernanceReviewPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-64 items-center justify-center gap-2 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Carregando revisão…
        </div>
      }
    >
      <ReviewContent />
    </Suspense>
  );
}
