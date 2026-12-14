"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CalendarClock,
  Check,
  CheckCircle2,
  ChevronRight,
  CreditCard,
  Info,
  Repeat2,
  Search,
  Sparkles,
} from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { Input } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { SlideOverDrawer } from "@/components/ui/SlideOverDrawer";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError } from "@/lib/api";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";
import { formatNativeTransaction } from "@/lib/ledgerMoney";
import { formatBRDate, formatBRLDecimalString } from "@/lib/planningLocale";
import { cn } from "@/lib/utils";

type Occurrence = {
  source_key: string;
  occurred_on: string;
  description: string;
  original_amount: string;
  original_currency: string;
  amount_brl: string | null;
  money_source: string | null;
  provisional: boolean;
};

type Candidate = {
  candidate_id: string;
  evidence_fingerprint: string;
  display_name: string;
  category_provider: string;
  category_name: string;
  periodicity: string;
  category_display_name?: string;
  state: string;
  decision: string | null;
  decision_revision: number;
  occurrence_count: number;
  observed_months: string[];
  first_occurrence_on: string | null;
  last_occurrence_on: string;
  window_start: string | null;
  window_end: string;
  current_month_partial: boolean | null;
  money_coverage: string;
  uncovered_count: number;
  observed_total_brl: string | null;
  last_amount_brl: string | null;
  estimated_monthly_brl: string | null;
  annual_equivalent_brl: string | null;
  estimate_reference_brl: string | null;
  estimate_reference_on: string | null;
  estimate_money_source: string | null;
  estimate_status: string;
  estimate_reason: string | null;
  duplicate_like: boolean;
  occurrences?: Occurrence[];
};

type OccurrencesResponse = {
  candidate_id: string;
  as_of: string;
  evidence_fingerprint: string;
  state: string;
  occurrence_count: number;
  money_coverage: string;
  occurrences: Occurrence[];
};

type EstimateSummary = {
  confirmed_count: number;
  estimated_count: number;
  unavailable_count: number;
  coverage: string;
  available_monthly_brl: string | null;
  available_annual_brl: string | null;
  method: string;
  not_future_obligation: boolean;
};

type Collection = {
  as_of: string;
  source: string;
  candidates: Candidate[];
  estimate_summary: EstimateSummary;
};

type HistoryEntry = {
  decision: string;
  revision: number;
  evidence_fingerprint: string;
  observed_count: number;
  last_occurrence_on: string;
  changed_at: string;
  periodicity: string;
  money_coverage: string;
  observed_total_brl: string | null;
  source_keys: string[];
};

type FilterTab = "ALL" | "CONFIRMED" | "CANDIDATE" | "REVIEW" | "REJECTED";

const PERIODICITY_LABELS: Record<string, string> = {
  WEEKLY: "Semanal",
  MONTHLY: "Mensal",
  BIMONTHLY: "Bimestral",
  QUARTERLY: "Trimestral",
  UNDETERMINED: "Indeterminada",
};

const STATE_META: Record<string, { label: string; tone: StatusTone }> = {
  CONFIRMED: { label: "Confirmada", tone: "positive" },
  CANDIDATE: { label: "Candidato", tone: "info" },
  REVIEW: { label: "Em revisão", tone: "warning" },
  REVIEW_REQUIRED: { label: "Revisar mudança", tone: "warning" },
  STALE: { label: "Desatualizada", tone: "unavailable" },
  REJECTED: { label: "Rejeitada", tone: "neutral" },
};

const COMMITMENTS_SUBNAV = [
  { id: "recurring", label: "Recorrências", href: "/recurring-expenses", icon: Repeat2 },
  { id: "installments", label: "Parcelamentos", href: "/installments", icon: CreditCard },
];

function safeBRL(value: string | null | undefined): string {
  if (value == null || value === "") return "Indisponível";
  try {
    return formatBRLDecimalString(value);
  } catch {
    return `${value} BRL`;
  }
}

function safeDate(value: string | null | undefined): string {
  if (!value) return "—";
  try {
    return formatBRDate(value.slice(0, 10));
  } catch {
    return value;
  }
}

function formatCategoryName(item: Candidate): string {
  const raw = item.category_display_name ?? item.category_name;
  if (!raw) return "Sem categoria";
  if (item.category_provider === "finanalytics") return raw;
  return raw.toLowerCase().replace(/_/g, " ");
}

function isReviewState(state: string) {
  return state === "REVIEW" || state === "REVIEW_REQUIRED" || state === "STALE";
}

export default function RecurringExpensesPage() {
  const { user, token, isLoading } = useAuth();
  const [data, setData] = useState<Collection | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<{
    kind: "blocked" | "unavailable" | "error";
    message: string;
  } | null>(null);
  const [feedback, setFeedback] = useState<{ tone: "positive" | "negative"; message: string } | null>(null);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<FilterTab>("ALL");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  // On-demand detail state (occurrences + history fetched only when drawer opens)
  const [detailOccurrences, setDetailOccurrences] = useState<OccurrencesResponse | null>(null);
  const [loadingOccurrences, setLoadingOccurrences] = useState(false);
  const [occurrencesError, setOccurrencesError] = useState<string | null>(null);
  const [history, setHistory] = useState<HistoryEntry[] | null>(null);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const [showMethodology, setShowMethodology] = useState(false);
  const detailControllerRef = useRef<AbortController | null>(null);

  // Reset transient state on session/user change
  useEffect(() => {
    detailControllerRef.current?.abort();
    setSelectedId(null);
    setDetailOccurrences(null);
    setOccurrencesError(null);
    setHistory(null);
    setHistoryError(null);
    setFeedback(null);
  }, [user?.id, token]);

  const load = useCallback(async (signal: AbortSignal) => {
    setLoading(true);
    setLoadError(null);
    try {
      const collection = await requestLedgerFromAPI<Collection>(
        "/recurring-expenses?include_occurrences=false",
        { signal },
      );
      if (!signal.aborted) {
        setData(collection);
      }
    } catch (error) {
      if (signal.aborted) return;
      setData(null);
      if (error instanceof APIRequestError && error.status === 503) {
        setLoadError({
          kind: "blocked",
          message: "Recorrências aguardam atualização do banco desta instalação.",
        });
      } else if (error instanceof APIRequestError && error.status === 403) {
        setLoadError({
          kind: "blocked",
          message: "Autorização financeira indisponível.",
        });
      } else {
        setLoadError({
          kind: "error",
          message: "Não foi possível consultar as recorrências.",
        });
      }
    } finally {
      if (!signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [user, token, load, revision]);

  const counts = useMemo(() => {
    const candidates = data?.candidates ?? [];
    return {
      all: candidates.length,
      confirmed: candidates.filter((c) => c.state === "CONFIRMED").length,
      candidate: candidates.filter((c) => c.state === "CANDIDATE").length,
      review: candidates.filter((c) => isReviewState(c.state)).length,
      rejected: candidates.filter((c) => c.state === "REJECTED").length,
    };
  }, [data]);

  const rows = useMemo(() => {
    const q = search.trim().toLocaleLowerCase("pt-BR");
    return (data?.candidates ?? []).filter((item) => {
      const hay = `${item.display_name} ${item.category_display_name ?? item.category_name}`.toLocaleLowerCase("pt-BR");
      const matchesSearch = !q || hay.includes(q);
      if (!matchesSearch) return false;
      if (filter === "ALL") return true;
      if (filter === "REVIEW") return isReviewState(item.state);
      return item.state === filter;
    });
  }, [data, search, filter]);

  const selectedItem = useMemo(
    () => (selectedId ? (data?.candidates.find((c) => c.candidate_id === selectedId) ?? null) : null),
    [data, selectedId],
  );

  const loadCandidateDetail = useCallback(async (candidateId: string, asOf?: string) => {
    detailControllerRef.current?.abort();
    const controller = new AbortController();
    detailControllerRef.current = controller;

    setDetailOccurrences(null);
    setOccurrencesError(null);
    setLoadingOccurrences(true);

    setHistory(null);
    setHistoryError(null);
    setLoadingHistory(true);

    const encodedId = encodeURIComponent(candidateId);
    const asOfQuery = asOf ? `?as_of=${encodeURIComponent(asOf)}` : "";

    const [occResult, histResult] = await Promise.allSettled([
      requestLedgerFromAPI<OccurrencesResponse>(
        `/recurring-expenses/${encodedId}/occurrences${asOfQuery}`,
        { signal: controller.signal },
      ),
      requestLedgerFromAPI<HistoryEntry[]>(
        `/recurring-expenses/${encodedId}/history`,
        { signal: controller.signal },
      ),
    ]);

    if (controller.signal.aborted) return;

    if (occResult.status === "fulfilled") {
      setDetailOccurrences(occResult.value);
    } else {
      const err = occResult.reason;
      setOccurrencesError(
        err instanceof APIRequestError && err.status === 404
          ? "Evidência indisponível nesta referência. Recarregue a lista."
          : "Não foi possível carregar as ocorrências observadas.",
      );
    }
    setLoadingOccurrences(false);

    if (histResult.status === "fulfilled") {
      setHistory(histResult.value);
    } else {
      setHistoryError("Não foi possível carregar o histórico de decisões.");
    }
    setLoadingHistory(false);
  }, []);

  const openDetail = useCallback(
    (item: Candidate) => {
      setSelectedId(item.candidate_id);
      void loadCandidateDetail(item.candidate_id, data?.as_of);
    },
    [data?.as_of, loadCandidateDetail],
  );

  useEffect(() => {
    return () => detailControllerRef.current?.abort();
  }, []);

  async function decide(item: Candidate, decision: "CONFIRMED" | "REJECTED" | "REVIEW") {
    if (busy || item.state === "STALE") return;
    setBusy(true);
    setFeedback(null);
    const asOfQuery = data?.as_of ? `?as_of=${encodeURIComponent(data.as_of)}` : "";
    try {
      await requestLedgerFromAPI(
        `/recurring-expenses/${encodeURIComponent(item.candidate_id)}/decision${asOfQuery}`,
        {
          method: "PUT",
          body: JSON.stringify({
            decision,
            evidence_fingerprint: item.evidence_fingerprint,
            expected_revision: item.decision_revision,
          }),
        },
      );
      setFeedback({ tone: "positive", message: "Decisão registrada." });
      setRevision((value) => value + 1);
      if (selectedId === item.candidate_id) {
        void loadCandidateDetail(item.candidate_id, data?.as_of);
      }
    } catch (error) {
      setFeedback({
        tone: "negative",
        message:
          error instanceof APIRequestError && error.status === 409
            ? "A evidência ou decisão mudou. Recarregue e revise."
            : "Não foi possível registrar a decisão.",
      });
    } finally {
      setBusy(false);
    }
  }

  if (!isLoading && (!user || !token)) {
    return (
      <PageLayout title="Compromissos" hideTitle>
        <div className="space-y-5">
          <SegmentedTabs items={COMMITMENTS_SUBNAV} activeId="recurring" ariaLabel="Subáreas de Compromissos" />
          <StatePanel
            kind="blocked"
            title="Autenticação necessária"
            description="Entre na sua conta para consultar e revisar despesas recorrentes observadas."
            action={
              <Button asChild>
                <Link href="/login">Entrar para consultar recorrências</Link>
              </Button>
            }
          />
        </div>
      </PageLayout>
    );
  }

  const triageCount = counts.candidate + counts.review;
  const fingerprintDrifted = Boolean(
    selectedItem &&
      detailOccurrences &&
      detailOccurrences.evidence_fingerprint !== selectedItem.evidence_fingerprint,
  );

  return (
    <PageLayout title="Despesas recorrentes" hideTitle>
      <div className="min-w-0 space-y-5">
        {/* Pillar sub-navigation + Header */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="sr-only">Despesas recorrentes</h1>
            <SegmentedTabs
              items={COMMITMENTS_SUBNAV}
              activeId="recurring"
              ariaLabel="Subáreas de Compromissos"
            />
          </div>

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setShowMethodology((prev) => !prev)}
            aria-expanded={showMethodology}
            className="self-start sm:self-center"
          >
            <Info aria-hidden="true" className="h-3.5 w-3.5" />
            Metodologia
          </Button>
        </div>

        {/* Progressive disclosure methodology note */}
        {showMethodology && (
          <div className="rounded-xl border border-border-subtle bg-surface/75 px-4 py-3 text-xs leading-relaxed text-muted-foreground">
            Estimativas usam a última cobrança elegível de recorrências confirmadas e fatores de
            anualização. <strong className="font-semibold text-foreground">Não representam obrigações futuras</strong>{" "}
            nem despesas realizadas adicionais. Valores sem cobertura BRL certificada permanecem
            explicitamente indisponíveis.
          </div>
        )}

        {/* Action feedback */}
        {feedback && (
          <div role="status" className="flex items-center justify-between gap-2">
            <StatusBadge tone={feedback.tone}>{feedback.message}</StatusBadge>
          </div>
        )}

        {/* Loading / Error states — never display fabricated zero KPI cards */}
        {loading && !data ? (
          <StatePanel kind="loading" description="Consultando evidências de despesas recorrentes…" />
        ) : loadError ? (
          <StatePanel
            kind={loadError.kind}
            title="Despesas recorrentes indisponíveis"
            description={loadError.message}
            action={
              loadError.kind === "error" ? (
                <Button type="button" variant="outline" size="sm" onClick={() => setRevision((v) => v + 1)}>
                  Tentar novamente
                </Button>
              ) : undefined
            }
          />
        ) : data ? (
          <>
            {/* Executive KPI Strip */}
            <section aria-label="Resumo de recorrências" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <FinancialKpiCard
                label="Equivalente mensal"
                value={safeBRL(data.estimate_summary.available_monthly_brl)}
                unavailable={data.estimate_summary.available_monthly_brl === null}
                icon={Repeat2}
                badge={
                  data.estimate_summary.coverage === "PARTIAL" ? (
                    <StatusBadge tone="warning">Cobertura parcial</StatusBadge>
                  ) : undefined
                }
                note={`${data.estimate_summary.estimated_count} de ${data.estimate_summary.confirmed_count} confirmadas`}
              />

              <FinancialKpiCard
                label="Equivalente anual"
                value={safeBRL(data.estimate_summary.available_annual_brl)}
                unavailable={data.estimate_summary.available_annual_brl === null}
                icon={CalendarClock}
                note="Base anualizada de referência"
              />

              <FinancialKpiCard
                label="Confirmadas"
                value={counts.confirmed}
                icon={CheckCircle2}
                iconClassName="border-financial-positive/25 bg-financial-positive/10 text-financial-positive"
                note="Reconhecidas pelo titular"
              />

              <FinancialKpiCard
                label="Aguardando triagem"
                value={triageCount}
                valueClassName={triageCount > 0 ? "text-warning-foreground" : undefined}
                icon={triageCount > 0 ? Sparkles : CheckCircle2}
                iconClassName={
                  triageCount > 0
                    ? "border-warning/30 bg-warning/12 text-warning-foreground"
                    : undefined
                }
                note={
                  triageCount > 0
                    ? `${counts.candidate} candidato(s) · ${counts.review} revisão`
                    : "Fila de triagem em dia"
                }
              />
            </section>

            {/* Filter & Search Toolbar */}
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <SegmentedTabs
                activeId={filter}
                onChange={(id) => setFilter(id as FilterTab)}
                ariaLabel="Filtrar recorrências por estado"
                items={[
                  { id: "ALL", label: "Todas", count: counts.all },
                  { id: "CONFIRMED", label: "Confirmadas", count: counts.confirmed },
                  { id: "CANDIDATE", label: "Candidatos", count: counts.candidate },
                  { id: "REVIEW", label: "Revisão", count: counts.review },
                  { id: "REJECTED", label: "Rejeitadas", count: counts.rejected },
                ]}
              />

              <div className="relative w-full lg:max-w-xs">
                <Search
                  aria-hidden="true"
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                />
                <Input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Buscar descrição ou categoria…"
                  aria-label="Pesquisar descrição ou categoria"
                  className="pl-9"
                />
              </div>
            </div>

            {/* Structured Scannable List */}
            {rows.length === 0 ? (
              <StatePanel
                kind="empty"
                title="Nenhuma recorrência neste recorte"
                description={
                  search.trim()
                    ? "Ajuste a busca ou mude o filtro de estado para ver outras evidências."
                    : "Nenhuma evidência recorrente encontrada para o filtro selecionado."
                }
                action={
                  search.trim() || filter !== "ALL" ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setSearch("");
                        setFilter("ALL");
                      }}
                    >
                      Limpar filtros
                    </Button>
                  ) : undefined
                }
              />
            ) : (
              <SurfaceCard as="section" aria-label="Lista de despesas recorrentes" className="overflow-hidden">
                <ul className="divide-y divide-border-subtle">
                  {rows.map((item) => {
                    const stateMeta = STATE_META[item.state] ?? {
                      label: item.state,
                      tone: "neutral" as StatusTone,
                    };
                    const needsAttention =
                      item.duplicate_like ||
                      item.uncovered_count > 0 ||
                      item.state === "REVIEW_REQUIRED" ||
                      item.state === "STALE";
                    const canQuickConfirm =
                      item.state === "CANDIDATE" || item.state === "REVIEW_REQUIRED";

                    return (
                      <li
                        key={item.candidate_id}
                        className="flex flex-col gap-3 px-4 py-3.5 transition-colors hover:bg-surface/65 sm:flex-row sm:items-center sm:justify-between sm:px-5"
                      >
                        <button
                          type="button"
                          onClick={() => openDetail(item)}
                          className="group flex min-w-0 flex-1 cursor-pointer items-start gap-3 rounded-lg text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          <span
                            aria-hidden="true"
                            className={cn(
                              "mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border text-xs font-semibold",
                              item.state === "CONFIRMED"
                                ? "border-brand/25 bg-brand-subtle text-brand-subtle-foreground"
                                : "border-border-subtle bg-surface text-muted-foreground",
                            )}
                          >
                            {item.display_name.charAt(0).toUpperCase()}
                          </span>

                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="truncate text-sm font-semibold text-foreground group-hover:text-brand">
                                {item.display_name}
                              </span>
                              <StatusBadge tone={stateMeta.tone}>{stateMeta.label}</StatusBadge>
                              {needsAttention && (
                                <span
                                  title="Possui alertas de cobertura, duplicidade ou revisão pendente"
                                  className="inline-flex items-center gap-1 text-[11px] font-medium text-warning-foreground"
                                >
                                  <AlertTriangle aria-hidden="true" className="h-3 w-3" />
                                  Atenção
                                </span>
                              )}
                            </div>

                            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-muted-foreground">
                              <span className="capitalize">{formatCategoryName(item)}</span>
                              <span aria-hidden="true">·</span>
                              <span>{PERIODICITY_LABELS[item.periodicity] ?? item.periodicity}</span>
                              <span aria-hidden="true">·</span>
                              <span className="financial-figure">
                                {item.occurrence_count} ocorrência{item.occurrence_count !== 1 ? "s" : ""}
                              </span>
                              <span aria-hidden="true">·</span>
                              <span className="financial-figure">Última {safeDate(item.last_occurrence_on)}</span>
                            </div>
                          </div>
                        </button>

                        <div className="flex items-center justify-between gap-4 pl-12 sm:justify-end sm:pl-0">
                          <div className="text-left sm:text-right">
                            {item.state === "CONFIRMED" ? (
                              <>
                                <p
                                  className={cn(
                                    "financial-figure whitespace-nowrap text-sm font-semibold",
                                    item.estimated_monthly_brl
                                      ? "text-foreground"
                                      : "text-unavailable-foreground",
                                  )}
                                >
                                  {item.estimated_monthly_brl
                                    ? `${safeBRL(item.estimated_monthly_brl)}/mês`
                                    : "Indisponível"}
                                </p>
                                <p className="financial-figure whitespace-nowrap text-[11px] text-muted-foreground">
                                  Última: {safeBRL(item.last_amount_brl)}
                                </p>
                              </>
                            ) : (
                              <>
                                <p
                                  className={cn(
                                    "financial-figure whitespace-nowrap text-sm font-semibold",
                                    item.last_amount_brl
                                      ? "text-foreground"
                                      : "text-unavailable-foreground",
                                  )}
                                >
                                  {safeBRL(item.last_amount_brl)}
                                </p>
                                <p className="financial-figure whitespace-nowrap text-[11px] text-muted-foreground">
                                  Última cobrança
                                </p>
                              </>
                            )}
                          </div>

                          <div className="flex shrink-0 items-center gap-1.5">
                            {canQuickConfirm && (
                              <Button
                                type="button"
                                size="sm"
                                variant="outline"
                                disabled={busy}
                                onClick={() => void decide(item, "CONFIRMED")}
                                className="border-brand/30 bg-brand-subtle text-brand-subtle-foreground hover:bg-brand-subtle/80"
                              >
                                <Check aria-hidden="true" className="h-3.5 w-3.5" />
                                Confirmar
                              </Button>
                            )}
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              onClick={() => openDetail(item)}
                              aria-label={`Ver detalhes de ${item.display_name}`}
                            >
                              Detalhes
                              <ChevronRight aria-hidden="true" className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </SurfaceCard>
            )}
          </>
        ) : null}
      </div>

      {/* Progressive Disclosure Slide-Over Drawer with On-Demand Occurrences & History */}
      <SlideOverDrawer
        open={Boolean(selectedItem)}
        onOpenChange={(open) => {
          if (!open) {
            detailControllerRef.current?.abort();
            setSelectedId(null);
            setDetailOccurrences(null);
            setOccurrencesError(null);
            setHistory(null);
            setHistoryError(null);
          }
        }}
        title={selectedItem?.display_name ?? ""}
        subtitle={
          selectedItem
            ? `${formatCategoryName(selectedItem)} · ${PERIODICITY_LABELS[selectedItem.periodicity] ?? selectedItem.periodicity} · Janela até ${safeDate(selectedItem.window_end)}`
            : undefined
        }
        headerBadge={
          selectedItem ? (
            <StatusBadge tone={(STATE_META[selectedItem.state] ?? { tone: "neutral" }).tone}>
              {(STATE_META[selectedItem.state] ?? { label: selectedItem.state }).label}
            </StatusBadge>
          ) : undefined
        }
        footer={
          selectedItem && selectedItem.state !== "STALE" ? (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-medium text-muted-foreground">
                Decisão do titular
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant={selectedItem.state === "CONFIRMED" ? "default" : "outline"}
                  disabled={busy || fingerprintDrifted}
                  onClick={() => void decide(selectedItem, "CONFIRMED")}
                >
                  Confirmar
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={busy || fingerprintDrifted}
                  onClick={() => void decide(selectedItem, "REVIEW")}
                >
                  Marcar revisão
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="destructive"
                  disabled={busy || fingerprintDrifted}
                  onClick={() => void decide(selectedItem, "REJECTED")}
                >
                  Rejeitar
                </Button>
              </div>
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">
              Evidência desatualizada. Aguarde nova observação no extrato para reavaliar.
            </p>
          )
        }
      >
        {selectedItem && (
          <div className="space-y-5">
            {fingerprintDrifted && (
              <StatePanel
                kind="blocked"
                compact
                title="Evidência atualizada desde o carregamento da lista"
                description="Recarregue a lista antes de registrar uma nova decisão para garantir integridade do fingerprint."
                action={
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setRevision((v) => v + 1);
                      void loadCandidateDetail(selectedItem.candidate_id, data?.as_of);
                    }}
                  >
                    Recarregar evidências
                  </Button>
                }
              />
            )}

            {/* Key Metrics 2x2 */}
            <div className="grid grid-cols-2 gap-2.5">
              <div className="rounded-lg border border-border-subtle bg-surface/75 p-3">
                <p className="text-[11px] font-medium text-muted-foreground">Última cobrança</p>
                <p className="financial-figure mt-1 text-base font-semibold text-foreground">
                  {safeBRL(selectedItem.last_amount_brl)}
                </p>
                <p className="financial-figure mt-0.5 text-[11px] text-muted-foreground">
                  {safeDate(selectedItem.last_occurrence_on)}
                </p>
              </div>

              <div className="rounded-lg border border-border-subtle bg-surface/75 p-3">
                <p className="text-[11px] font-medium text-muted-foreground">Total na janela</p>
                <p className="financial-figure mt-1 text-base font-semibold text-foreground">
                  {safeBRL(selectedItem.observed_total_brl)}
                </p>
                <p className="financial-figure mt-0.5 text-[11px] text-muted-foreground">
                  {selectedItem.occurrence_count} ocorrência{selectedItem.occurrence_count !== 1 ? "s" : ""}
                </p>
              </div>

              <div className="rounded-lg border border-border-subtle bg-surface/75 p-3">
                <p className="text-[11px] font-medium text-muted-foreground">Estimativa mensal</p>
                <p className="financial-figure mt-1 text-base font-semibold text-foreground">
                  {selectedItem.state === "CONFIRMED"
                    ? safeBRL(selectedItem.estimated_monthly_brl)
                    : "Disponível ao confirmar"}
                </p>
              </div>

              <div className="rounded-lg border border-border-subtle bg-surface/75 p-3">
                <p className="text-[11px] font-medium text-muted-foreground">Equivalente anual</p>
                <p className="financial-figure mt-1 text-base font-semibold text-foreground">
                  {selectedItem.state === "CONFIRMED"
                    ? safeBRL(selectedItem.annual_equivalent_brl)
                    : "Disponível ao confirmar"}
                </p>
              </div>
            </div>

            {/* Governance & Coverage Notices */}
            {(selectedItem.current_month_partial ||
              selectedItem.duplicate_like ||
              selectedItem.uncovered_count > 0 ||
              selectedItem.money_coverage !== "COMPLETE" ||
              selectedItem.estimate_reason ||
              selectedItem.estimate_status === "AVAILABLE_WITH_PARTIAL_HISTORY") && (
              <div className="space-y-1.5 rounded-lg border border-warning/30 bg-warning/[0.07] p-3 text-xs text-warning-foreground">
                <p className="font-semibold">Notas de evidência e cobertura</p>
                <ul className="space-y-1">
                  {selectedItem.current_month_partial && <li>· Mês atual ainda parcial.</li>}
                  {selectedItem.duplicate_like && (
                    <li>· Cobranças semelhantes no mesmo dia: revise possível duplicata.</li>
                  )}
                  {selectedItem.uncovered_count > 0 && (
                    <li>· {selectedItem.uncovered_count} ocorrência(s) sem BRL certificado.</li>
                  )}
                  {selectedItem.money_coverage === "DUPLICATE_LIKE" && (
                    <li>· Total retido até revisão da duplicidade.</li>
                  )}
                  {selectedItem.estimate_status === "AVAILABLE_WITH_PARTIAL_HISTORY" && (
                    <li>· Histórico monetário parcial na janela observada.</li>
                  )}
                  {selectedItem.estimate_reason && <li>· Motivo: {selectedItem.estimate_reason}.</li>}
                </ul>
              </div>
            )}

            {/* Estimate Reference provenance */}
            {selectedItem.state === "CONFIRMED" && selectedItem.estimate_reference_on && (
              <p className="text-xs text-muted-foreground">
                Referência da estimativa:{" "}
                <span className="financial-figure font-medium text-foreground">
                  {safeBRL(selectedItem.estimate_reference_brl)}
                </span>{" "}
                em {safeDate(selectedItem.estimate_reference_on)} (
                {selectedItem.estimate_money_source ?? "fonte indisponível"}).
              </p>
            )}

            {/* On-Demand Occurrences Table */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Ocorrências observadas ({detailOccurrences?.occurrence_count ?? selectedItem.occurrence_count})
                </h3>
                <span className="text-[11px] text-muted-foreground">Pierre governado</span>
              </div>

              {loadingOccurrences ? (
                <StatePanel kind="loading" compact description="Carregando ocorrências sob demanda…" />
              ) : occurrencesError ? (
                <StatePanel
                  kind="error"
                  compact
                  description={occurrencesError}
                  action={
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => void loadCandidateDetail(selectedItem.candidate_id)}
                    >
                      Tentar novamente
                    </Button>
                  }
                />
              ) : !detailOccurrences || detailOccurrences.occurrences.length === 0 ? (
                <StatePanel
                  kind="empty"
                  compact
                  description="Nenhuma ocorrência encontrada na janela atual."
                />
              ) : (
                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-surface/80 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                      <tr>
                        <th className="px-3 py-2">Data</th>
                        <th className="px-3 py-2">Descrição</th>
                        <th className="px-3 py-2 text-right">Valor</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {detailOccurrences.occurrences.map((occ) => (
                        <tr key={occ.source_key}>
                          <td className="financial-figure whitespace-nowrap px-3 py-2 text-muted-foreground">
                            {safeDate(occ.occurred_on)}
                          </td>
                          <td className="max-w-[200px] px-3 py-2">
                            <p className="truncate font-medium text-foreground">{occ.description}</p>
                            <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                              <span>
                                {formatNativeTransaction(occ.original_amount, occ.original_currency)}
                              </span>
                              {occ.provisional && <StatusBadge tone="warning">Provisório</StatusBadge>}
                            </div>
                          </td>
                          <td className="financial-figure whitespace-nowrap px-3 py-2 text-right font-semibold text-foreground">
                            {safeBRL(occ.amount_brl)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Collapsible Audit / Revision History */}
            <CollapsibleSection
              title="Histórico de decisões"
              badge={
                history ? (
                  <span className="financial-figure rounded-full bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                    {history.length}
                  </span>
                ) : undefined
              }
            >
              {loadingHistory ? (
                <p>Carregando histórico…</p>
              ) : historyError ? (
                <p className="text-destructive">{historyError}</p>
              ) : !history || history.length === 0 ? (
                <p>Nenhuma decisão registrada ainda para esta recorrência.</p>
              ) : (
                <ul className="space-y-2">
                  {history.map((ev) => {
                    const meta = STATE_META[ev.decision] ?? { label: ev.decision, tone: "neutral" as StatusTone };
                    return (
                      <li
                        key={ev.revision}
                        className="rounded-md border border-border-subtle bg-card p-2.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="financial-figure text-[11px] font-semibold text-foreground">
                              #{ev.revision}
                            </span>
                            <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                          </div>
                          <span className="financial-figure text-[11px] text-muted-foreground">
                            {safeDate(ev.changed_at)}
                          </span>
                        </div>
                        <p className="mt-1 text-[11px] text-muted-foreground">
                          {ev.observed_count} ocorrências · {PERIODICITY_LABELS[ev.periodicity] ?? ev.periodicity} · Total{" "}
                          {safeBRL(ev.observed_total_brl)} · Cobertura {ev.money_coverage}
                        </p>
                      </li>
                    );
                  })}
                </ul>
              )}
            </CollapsibleSection>
          </div>
        )}
      </SlideOverDrawer>
    </PageLayout>
  );
}
