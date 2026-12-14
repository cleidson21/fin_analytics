"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Calendar,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CreditCard,
  Eye,
  FilterX,
  RefreshCw,
  Repeat,
  Search,
  SlidersHorizontal,
  Tag,
} from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { SlideOverDrawer } from "@/components/ui/SlideOverDrawer";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import {
  formatBrDate,
  formatBrDecimal,
  translateReason,
  translateTransactionStatus,
} from "@/lib/formatters";
import { formatNativeTransaction } from "@/lib/ledgerMoney";
import { cn } from "@/lib/utils";

export interface ObservedInstallmentItem {
  provider: string;
  external_id: string;
  account_provider: string;
  account_external_id: string;
  account_name?: string | null;
  description: string;
  description_source?: string;
  category_provider?: string | null;
  category_name?: string | null;
  category_display_name?: string | null;
  category_source?: string;
  date: string;
  transaction_status: string;
  installment_number: number | null;
  total_installments: number | null;
  metadata_status: "COMPLETE" | "INCOMPLETE" | "INCONSISTENT" | string;
  original_amount: string;
  original_currency: string | null;
  brl_amount: string | null;
  money_status: string;
  money_reason: string | null;
}

export interface CoverageRatio {
  numerator: number;
  denominator: number;
  percent: string | null;
}

export interface ObservedInstallmentsFilteredSummary {
  complete_metadata_count: number;
  insufficient_brl_evidence_count: number;
  metadata_coverage: CoverageRatio;
  brl_evidence_coverage: CoverageRatio;
  filters_applied?: string[];
}

export interface ObservedInstallmentsResponse {
  source: string;
  state: "OBSERVED" | "NO_OBSERVATIONS" | string;
  coverage: string;
  purchase_grouping_available?: boolean;
  purchase_grouping_reason?: string | null;
  future_obligations_available: boolean;
  items: ObservedInstallmentItem[];
  total: number;
  filtered_summary?: ObservedInstallmentsFilteredSummary;
  page: number;
  page_size: number;
}

interface LedgerAccount {
  name: string;
  provider: string;
  external_id: string;
}

type MetadataFilter = "ALL" | "COMPLETE" | "INCOMPLETE" | "INCONSISTENT";

type FailureState =
  | { kind: "unauthenticated" }
  | { kind: "forbidden"; detail?: string }
  | { kind: "validation"; detail?: string }
  | { kind: "unavailable" };

const COMPROMISSOS_TABS = [
  { id: "recorrencias", label: "Recorrências", href: "/recurring-expenses", icon: Repeat },
  { id: "parcelamentos", label: "Parcelamentos", href: "/installments", icon: CreditCard },
];

const METADATA_META: Record<string, { label: string; tone: StatusTone }> = {
  COMPLETE: { label: "Completa", tone: "positive" },
  INCOMPLETE: { label: "Incompleta", tone: "warning" },
  INCONSISTENT: { label: "Inconsistente", tone: "negative" },
};

const MONEY_STATUS_META: Record<string, { label: string; tone: StatusTone }> = {
  REPORTED: { label: "BRL reportado", tone: "positive" },
  PROVISIONAL: { label: "Provisório", tone: "warning" },
  UNAVAILABLE: { label: "Moeda indisponível", tone: "unavailable" },
};

function encodeAccountValue(provider: string, externalId: string) {
  return JSON.stringify([provider, externalId]);
}

function decodeAccountValue(value: string): [string, string] | null {
  if (!value || value === "all") return null;
  try {
    const parsed = JSON.parse(value);
    if (
      Array.isArray(parsed) &&
      parsed.length === 2 &&
      typeof parsed[0] === "string" &&
      typeof parsed[1] === "string" &&
      parsed[0] &&
      parsed[1]
    ) {
      return [parsed[0], parsed[1]];
    }
  } catch {
    return null;
  }
  return null;
}

function formatInstallmentRatio(item: ObservedInstallmentItem): string {
  if (item.installment_number != null && item.total_installments != null) {
    return `${item.installment_number}/${item.total_installments}x`;
  }
  if (item.installment_number != null) {
    return `${item.installment_number}/?`;
  }
  if (item.total_installments != null) {
    return `?/${item.total_installments}x`;
  }
  return "Parcial";
}

function formatObservedAmount(item: ObservedInstallmentItem): {
  primary: string;
  secondary: string | null;
  unavailable: boolean;
  provisional: boolean;
} {
  const provisional = item.money_status === "PROVISIONAL";
  if (item.brl_amount != null && item.money_status !== "UNAVAILABLE") {
    const brl = formatNativeTransaction(item.brl_amount, "BRL");
    const hasDistinctOriginal =
      item.original_currency &&
      item.original_currency !== "BRL" &&
      item.original_amount;
    return {
      primary: brl,
      secondary: hasDistinctOriginal
        ? formatNativeTransaction(item.original_amount, item.original_currency)
        : null,
      unavailable: false,
      provisional,
    };
  }

  if (item.original_currency && item.original_amount) {
    return {
      primary: formatNativeTransaction(item.original_amount, item.original_currency),
      secondary: "BRL indisponível",
      unavailable: true,
      provisional,
    };
  }

  return {
    primary: "Moeda indisponível",
    secondary: item.original_amount ? `Valor bruto: ${formatBrDecimal(item.original_amount)}` : null,
    unavailable: true,
    provisional,
  };
}

function formatCoveragePct(ratio?: CoverageRatio): string {
  if (!ratio || ratio.percent == null) return "—";
  return `${formatBrDecimal(ratio.percent)}%`;
}

function clampPercent(raw: string | null | undefined): number {
  if (!raw) return 0;
  const parsed = Number.parseFloat(raw);
  if (!Number.isFinite(parsed)) return 0;
  return Math.max(0, Math.min(100, parsed));
}

export default function InstallmentsPage() {
  const { user, token } = useAuth();
  const [data, setData] = useState<ObservedInstallmentsResponse | null>(null);
  const [accounts, setAccounts] = useState<LedgerAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [failure, setFailure] = useState<FailureState | null>(null);

  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [metadataFilter, setMetadataFilter] = useState<MetadataFilter>("ALL");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [selectedAccount, setSelectedAccount] = useState("all");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [showAdvancedFilters, setShowAdvancedFilters] = useState(false);
  const [reloadNonce, setReloadNonce] = useState(0);

  const [expandedKey, setExpandedKey] = useState<string | null>(null);
  const [selectedItem, setSelectedItem] = useState<ObservedInstallmentItem | null>(null);

  const sessionKey = `${user?.id ?? "anon"}:${token ?? ""}`;

  useEffect(() => {
    setSelectedItem(null);
    setExpandedKey(null);
  }, [sessionKey]);

  // Debounce search input cleanly to avoid redundant requests while typing
  useEffect(() => {
    const trimmed = searchInput.trim();
    if (trimmed === debouncedSearch) return;
    const handle = setTimeout(() => {
      setDebouncedSearch(trimmed);
      setPage(1);
    }, 220);
    return () => clearTimeout(handle);
  }, [searchInput, debouncedSearch]);

  // Certified accounts catalog for the filter dropdown
  useEffect(() => {
    const controller = new AbortController();
    requestFromAPI<LedgerAccount[]>("/accounts", { signal: controller.signal })
      .then((list) => {
        if (!controller.signal.aborted && Array.isArray(list)) {
          setAccounts(list);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setAccounts([]);
      });
    return () => controller.abort();
  }, [sessionKey]);

  const accountLabels = useMemo(() => {
    const map = new Map<string, string>();
    for (const acc of accounts) {
      map.set(encodeAccountValue(acc.provider, acc.external_id), acc.name);
    }
    return map;
  }, [accounts]);

  const resolveAccountLabel = useCallback(
    (item: ObservedInstallmentItem) =>
      item.account_name ??
      accountLabels.get(encodeAccountValue(item.account_provider, item.account_external_id)) ??
      `${item.account_provider} · ${item.account_external_id}`,
    [accountLabels],
  );

  const hasInvalidLocalDateRange = Boolean(startDate && endDate && startDate > endDate);

  const queryPath = useMemo(() => {
    const params = new URLSearchParams();
    params.set("page", String(page));
    params.set("page_size", String(pageSize));
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    if (debouncedSearch) params.set("q", debouncedSearch);
    if (metadataFilter !== "ALL") params.set("metadata_status", metadataFilter);
    const pair = decodeAccountValue(selectedAccount);
    if (pair) {
      params.set("account_provider", pair[0]);
      params.set("account_external_id", pair[1]);
    }
    return `/pierre/installments/observed?${params.toString()}`;
  }, [page, pageSize, startDate, endDate, debouncedSearch, metadataFilter, selectedAccount]);

  useEffect(() => {
    if (hasInvalidLocalDateRange) {
      setLoading(false);
      setData(null);
      setFailure({
        kind: "validation",
        detail: "A data inicial não pode ser posterior à data final.",
      });
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setFailure(null);

    requestFromAPI<ObservedInstallmentsResponse>(queryPath, { signal: controller.signal })
      .then((payload) => {
        if (controller.signal.aborted) return;
        setData(payload);
        setFailure(null);
      })
      .catch((caught: unknown) => {
        if (
          controller.signal.aborted ||
          (caught instanceof DOMException && caught.name === "AbortError")
        ) {
          return;
        }
        setData(null);
        if (caught instanceof APIRequestError) {
          if (caught.status === 401) {
            setFailure({ kind: "unauthenticated" });
            return;
          }
          if (caught.status === 403) {
            setFailure({ kind: "forbidden", detail: caught.code });
            return;
          }
          if (caught.status === 422) {
            setFailure({ kind: "validation", detail: caught.code });
            return;
          }
        }
        setFailure({ kind: "unavailable" });
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [queryPath, reloadNonce, sessionKey, hasInvalidLocalDateRange]);

  const items = useMemo(() => data?.items ?? [], [data]);
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const rangeStart = total > 0 ? (page - 1) * pageSize + 1 : 0;
  const rangeEnd = total > 0 ? Math.min(page * pageSize, total) : 0;

  const summary = data?.filtered_summary;
  const brlEvidencePct = clampPercent(summary?.brl_evidence_coverage?.percent);
  const metadataPct = clampPercent(summary?.metadata_coverage?.percent);

  const advancedFilterCount =
    (startDate ? 1 : 0) + (endDate ? 1 : 0) + (selectedAccount !== "all" ? 1 : 0);
  const hasActiveFilters =
    advancedFilterCount > 0 || Boolean(debouncedSearch) || metadataFilter !== "ALL";

  const clearFilters = () => {
    setSearchInput("");
    setDebouncedSearch("");
    setMetadataFilter("ALL");
    setStartDate("");
    setEndDate("");
    setSelectedAccount("all");
    setPage(1);
    setExpandedKey(null);
    setSelectedItem(null);
  };

  const groupingReasonText = data?.purchase_grouping_reason
    ? translateReason(data.purchase_grouping_reason)
    : "Agrupamento por compra indisponível na fonte atual.";

  return (
    <PageLayout title="Compromissos" hideTitle>
      <div className="space-y-5">
        <h1 className="sr-only">Parcelamentos</h1>

        {/* Pillar sub-navigation + contextual help + refresh */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <SegmentedTabs
              items={COMPROMISSOS_TABS}
              activeId="parcelamentos"
              ariaLabel="Subáreas de Compromissos"
            />
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre parcelas observadas e agrupamento"
              title="Parcelas observadas"
              technicalNote={
                data
                  ? `${data.source} · ${data.coverage}${data.purchase_grouping_reason ? ` · ${data.purchase_grouping_reason}` : ""}`
                  : undefined
              }
            >
              <p>
                Cada card representa <strong>uma parcela isolada</strong> já registrada no extrato
                certificado.
              </p>
              <p>{groupingReasonText}</p>
              {summary && (
                <p>
                  No recorte atual: {summary.metadata_coverage.numerator}/
                  {summary.metadata_coverage.denominator} com metadados completos (
                  {formatCoveragePct(summary.metadata_coverage)}) e{" "}
                  {summary.brl_evidence_coverage.numerator}/
                  {summary.brl_evidence_coverage.denominator} com evidência em BRL (
                  {formatCoveragePct(summary.brl_evidence_coverage)}).
                </p>
              )}
              <p>
                A visão agrupada por compra (com total, saldo restante e cronograma futuro) será
                habilitada somente quando o backend comprovar a identidade original de cada compra.
              </p>
            </ContextualHelp>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setReloadNonce((n) => n + 1)}
            disabled={loading}
          >
            <RefreshCw
              aria-hidden="true"
              className={cn("h-3.5 w-3.5", loading && "animate-spin")}
            />
            Atualizar
          </Button>
        </div>

        {/* Explicit error / authorization / validation states */}
        {failure?.kind === "unauthenticated" && (
          <StatePanel
            kind="blocked"
            title="Sessão necessária"
            description="Entre na sua conta para consultar as parcelas observadas nas transações certificadas."
            action={
              <Button asChild size="sm">
                <Link href="/login">Entrar na conta</Link>
              </Button>
            }
          />
        )}

        {failure?.kind === "forbidden" && (
          <StatePanel
            kind="blocked"
            title="Acesso restrito ao escopo certificado"
            description={
              failure.detail === "INSTALLMENTS_SCOPE_UNCERTIFIED"
                ? "O escopo das contas certificadas não está liberado para esta consulta."
                : "A sessão atual ou a conta selecionada não tem autorização no escopo financeiro certificado."
            }
            action={
              hasActiveFilters ? (
                <Button variant="outline" size="sm" onClick={clearFilters}>
                  Limpar filtro de conta
                </Button>
              ) : undefined
            }
          />
        )}

        {failure?.kind === "validation" && (
          <StatePanel
            kind="blocked"
            title="Parâmetros de filtro inválidos"
            description={
              failure.detail && failure.detail.length < 160
                ? failure.detail
                : "Confira o intervalo de datas, a busca e a conta selecionada."
            }
            action={
              <Button variant="outline" size="sm" onClick={clearFilters}>
                Redefinir filtros
              </Button>
            }
          />
        )}

        {failure?.kind === "unavailable" && (
          <StatePanel
            kind="error"
            title="Parcelas observadas indisponíveis"
            description="Não foi possível consultar as parcelas observadas agora. Nenhum saldo devedor ou obrigação futura foi presumido."
            action={
              <Button variant="outline" size="sm" onClick={() => setReloadNonce((n) => n + 1)}>
                Tentar novamente
              </Button>
            }
          />
        )}

        {/* Executive Summary Card (Pierre-inspired horizontal summary adapted to real filtered_summary) */}
        {!failure && (
          <SurfaceCard
            as="section"
            aria-label="Resumo das parcelas observadas"
            className="p-4 sm:p-5"
          >
            {loading && !data ? (
              <div className="space-y-4 animate-pulse motion-reduce:animate-none">
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                  {[1, 2, 3, 4].map((slot) => (
                    <div key={slot} className="h-12 rounded-lg bg-muted" />
                  ))}
                </div>
                <div className="h-2 w-full rounded-full bg-muted" />
              </div>
            ) : data ? (
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.11em] text-muted-foreground">
                      Parcelas no recorte
                    </p>
                    <p className="financial-figure mt-1 text-2xl font-semibold tracking-tight text-foreground">
                      {data.total}
                    </p>
                    <p className="text-xs text-muted-foreground">transações individuais</p>
                  </div>

                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.11em] text-muted-foreground">
                      Metadados completos
                    </p>
                    <p className="financial-figure mt-1 text-2xl font-semibold tracking-tight text-financial-positive">
                      {summary ? summary.complete_metadata_count : "—"}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {summary ? formatCoveragePct(summary.metadata_coverage) : "Aguardando resumo"}
                    </p>
                  </div>

                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.11em] text-muted-foreground">
                      Com evidência BRL
                    </p>
                    <p className="financial-figure mt-1 text-2xl font-semibold tracking-tight text-foreground">
                      {summary ? summary.brl_evidence_coverage.numerator : "—"}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {summary
                        ? formatCoveragePct(summary.brl_evidence_coverage)
                        : "Aguardando resumo"}
                    </p>
                  </div>

                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.11em] text-muted-foreground">
                      Sem evidência BRL
                    </p>
                    <p
                      className={cn(
                        "financial-figure mt-1 text-2xl font-semibold tracking-tight",
                        summary && summary.insufficient_brl_evidence_count > 0
                          ? "text-warning-foreground"
                          : "text-foreground",
                      )}
                    >
                      {summary ? summary.insufficient_brl_evidence_count : "—"}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {data.purchase_grouping_available === false
                        ? "Agrupamento indisponível"
                        : "Escopo observado"}
                    </p>
                  </div>
                </div>

                {/* Single clean coverage bar (full filtered scope, never page-local) */}
                {summary && data.total > 0 && (
                  <div className="space-y-1.5 border-t border-border-subtle pt-3.5">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-medium text-muted-foreground">
                        Evidência BRL no recorte filtrado
                      </span>
                      <div className="flex items-center gap-3">
                        <span className="financial-figure font-semibold text-financial-positive">
                          {formatCoveragePct(summary.brl_evidence_coverage)} em BRL
                        </span>
                        <span className="hidden text-muted-foreground sm:inline">
                          · {formatCoveragePct(summary.metadata_coverage)} metadados completos
                        </span>
                      </div>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                      <div
                        className="h-full rounded-full bg-brand transition-all duration-300 motion-reduce:transition-none"
                        style={{ width: `${brlEvidencePct}%` }}
                        aria-label={`Evidência BRL: ${brlEvidencePct}%`}
                      />
                    </div>
                    {metadataPct < 100 && (
                      <p className="text-[11px] text-muted-foreground">
                        Parte das parcelas no recorte possui metadados incompletos ou inconsistentes.
                      </p>
                    )}
                  </div>
                )}
              </div>
            ) : null}
          </SurfaceCard>
        )}

        {/* Discrete Toolbar: Metadata Status Tabs + Search + Collapsible Secondary Filters */}
        <div className="space-y-3">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <SegmentedTabs
              activeId={metadataFilter}
              onChange={(id) => {
                setMetadataFilter(id as MetadataFilter);
                setPage(1);
                setExpandedKey(null);
              }}
              ariaLabel="Filtrar parcelas por integridade dos metadados"
              items={[
                { id: "ALL", label: "Todas" },
                { id: "COMPLETE", label: "Completas" },
                { id: "INCOMPLETE", label: "Incompletas" },
                { id: "INCONSISTENT", label: "Inconsistentes" },
              ]}
            />

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative min-w-[210px] flex-1 sm:w-64 sm:flex-none">
                <Search
                  aria-hidden="true"
                  className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
                />
                <Input
                  type="search"
                  maxLength={120}
                  value={searchInput}
                  onChange={(event) => setSearchInput(event.target.value)}
                  placeholder="Buscar por descrição…"
                  aria-label="Buscar parcela por descrição"
                  className="pl-8"
                />
              </div>

              <Button
                type="button"
                variant="outline"
                size="sm"
                aria-expanded={showAdvancedFilters}
                onClick={() => setShowAdvancedFilters((prev) => !prev)}
                className="h-9"
              >
                <SlidersHorizontal aria-hidden="true" className="h-3.5 w-3.5" />
                Filtros
                {advancedFilterCount > 0 && (
                  <StatusBadge tone="info" className="ml-0.5 px-1.5 py-0 text-[10px]">
                    {advancedFilterCount}
                  </StatusBadge>
                )}
              </Button>

              {hasActiveFilters && (
                <Button variant="ghost" size="sm" onClick={clearFilters} className="h-9">
                  <FilterX aria-hidden="true" className="h-3.5 w-3.5" />
                  Limpar
                </Button>
              )}
            </div>
          </div>

          {showAdvancedFilters && (
            <SurfaceCard
              as="section"
              aria-label="Filtros avançados de parcelas"
              className="p-4"
            >
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <FieldLabel htmlFor="installments-start-date">Data inicial</FieldLabel>
                  <Input
                    id="installments-start-date"
                    type="date"
                    value={startDate}
                    onChange={(event) => {
                      setStartDate(event.target.value);
                      setPage(1);
                    }}
                  />
                </div>
                <div>
                  <FieldLabel htmlFor="installments-end-date">Data final</FieldLabel>
                  <Input
                    id="installments-end-date"
                    type="date"
                    value={endDate}
                    onChange={(event) => {
                      setEndDate(event.target.value);
                      setPage(1);
                    }}
                  />
                </div>
                <div>
                  <FieldLabel htmlFor="installments-account-filter">Conta certificada</FieldLabel>
                  <Select
                    id="installments-account-filter"
                    value={selectedAccount}
                    onChange={(event) => {
                      setSelectedAccount(event.target.value);
                      setPage(1);
                    }}
                    disabled={accounts.length === 0 && selectedAccount === "all"}
                  >
                    <option value="all">
                      {accounts.length > 0
                        ? "Todas as contas certificadas"
                        : "Catálogo de contas indisponível"}
                    </option>
                    {accounts.map((acc) => {
                      const val = encodeAccountValue(acc.provider, acc.external_id);
                      return (
                        <option key={val} value={val}>
                          {acc.name}
                        </option>
                      );
                    })}
                  </Select>
                </div>
                <div>
                  <FieldLabel htmlFor="installments-page-size">Por página</FieldLabel>
                  <Select
                    id="installments-page-size"
                    value={String(pageSize)}
                    onChange={(event) => {
                      setPageSize(Number(event.target.value));
                      setPage(1);
                    }}
                  >
                    <option value="25">25 itens</option>
                    <option value="50">50 itens</option>
                    <option value="100">100 itens</option>
                  </Select>
                </div>
              </div>
            </SurfaceCard>
          )}
        </div>

        {/* Loading list skeleton */}
        {loading && !failure && (
          <div className="space-y-2.5">
            {[1, 2, 3, 4].map((slot) => (
              <div
                key={slot}
                className="h-20 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none"
              />
            ))}
          </div>
        )}

        {/* Authorized list */}
        {!loading && !failure && data && (
          <>
            {data.state === "NO_OBSERVATIONS" || items.length === 0 ? (
              <StatePanel
                kind="empty"
                title="Nenhuma parcela observada neste recorte"
                description="A ausência de transações com metadados de parcela neste filtro não comprova inexistência de compras parceladas ou obrigações futuras."
                action={
                  hasActiveFilters ? (
                    <Button variant="outline" size="sm" onClick={clearFilters}>
                      Limpar filtros
                    </Button>
                  ) : undefined
                }
              />
            ) : (
              <section aria-label="Lista de parcelas observadas" className="space-y-2.5">
                <div className="flex items-center justify-between px-1 text-xs text-muted-foreground">
                  <span>
                    Exibindo <strong className="text-foreground">{rangeStart}–{rangeEnd}</strong>{" "}
                    de <strong className="text-foreground">{total}</strong> parcelas observadas
                  </span>
                  <span className="hidden sm:inline">Clique em um card para expandir detalhes</span>
                </div>

                {/* Pierre-inspired compact expandable cards (1 card = 1 observed transaction) */}
                {items.map((item) => {
                  const amountInfo = formatObservedAmount(item);
                  const metaInfo = METADATA_META[item.metadata_status] ?? {
                    label: item.metadata_status,
                    tone: "neutral" as StatusTone,
                  };
                  const moneyMeta = MONEY_STATUS_META[item.money_status] ?? {
                    label: item.money_status,
                    tone: "neutral" as StatusTone,
                  };
                  const rowKey = `${item.provider}:${item.external_id}`;
                  const isExpanded = expandedKey === rowKey;
                  const accountLabel = resolveAccountLabel(item);

                  return (
                    <SurfaceCard
                      key={rowKey}
                      as="article"
                      className={cn(
                        "overflow-hidden transition-colors",
                        isExpanded && "border-brand/35",
                      )}
                    >
                      <div className="flex flex-col gap-3 px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between sm:px-5">
                        <button
                          type="button"
                          aria-expanded={isExpanded}
                          onClick={() => setExpandedKey(isExpanded ? null : rowKey)}
                          className="flex min-w-0 flex-1 cursor-pointer items-start gap-3 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-lg"
                        >
                          <span
                            aria-hidden="true"
                            className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-border-subtle bg-surface text-muted-foreground"
                          >
                            <CreditCard className="h-4 w-4" />
                          </span>

                          <div className="min-w-0 flex-1 space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="truncate text-sm font-semibold text-foreground">
                                {item.description}
                              </span>
                              <StatusBadge tone={metaInfo.tone}>
                                {formatInstallmentRatio(item)}
                              </StatusBadge>
                              {item.metadata_status !== "COMPLETE" && (
                                <StatusBadge tone={metaInfo.tone}>{metaInfo.label}</StatusBadge>
                              )}
                            </div>

                            <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-muted-foreground">
                              <span className="inline-flex items-center gap-1">
                                <Calendar aria-hidden="true" className="h-3 w-3" />
                                {formatBrDate(item.date)}
                              </span>
                              <span aria-hidden="true">·</span>
                              <span className="truncate font-medium text-foreground/80">
                                {accountLabel}
                              </span>
                              {item.category_display_name && (
                                <>
                                  <span aria-hidden="true">·</span>
                                  <span className="inline-flex items-center gap-1 rounded bg-surface px-1.5 py-0.5 text-[11px] text-foreground/80">
                                    <Tag
                                      aria-hidden="true"
                                      className="h-3 w-3 text-muted-foreground"
                                    />
                                    {item.category_display_name}
                                  </span>
                                </>
                              )}
                            </div>
                          </div>
                        </button>

                        <div className="flex items-center justify-between gap-3 pl-12 sm:justify-end sm:pl-0">
                          <div className="text-left sm:text-right">
                            <div
                              className={cn(
                                "financial-figure text-sm font-semibold",
                                amountInfo.unavailable
                                  ? "text-unavailable-foreground"
                                  : "text-foreground",
                              )}
                            >
                              {amountInfo.primary}
                            </div>
                            <div className="flex flex-wrap items-center gap-1.5 sm:justify-end">
                              {amountInfo.secondary && (
                                <span className="text-[11px] text-muted-foreground">
                                  {amountInfo.secondary}
                                </span>
                              )}
                              {amountInfo.provisional && (
                                <StatusBadge tone="warning">Provisório</StatusBadge>
                              )}
                            </div>
                          </div>

                          <div className="flex items-center gap-1.5">
                            <Button
                              variant="outline"
                              size="sm"
                              aria-label={`Ver detalhes de ${item.description}`}
                              onClick={() => setSelectedItem(item)}
                            >
                              <Eye aria-hidden="true" className="h-3.5 w-3.5" />
                              <span className="hidden md:inline">Detalhes</span>
                            </Button>
                            <button
                              type="button"
                              aria-label={
                                isExpanded
                                  ? `Recolher ${item.description}`
                                  : `Expandir ${item.description}`
                              }
                              aria-expanded={isExpanded}
                              onClick={() => setExpandedKey(isExpanded ? null : rowKey)}
                              className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-border-subtle bg-surface text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                            >
                              <ChevronDown
                                aria-hidden="true"
                                className={cn(
                                  "h-4 w-4 transition-transform duration-150 motion-reduce:transition-none",
                                  isExpanded && "rotate-180",
                                )}
                              />
                            </button>
                          </div>
                        </div>
                      </div>

                      {/* Expandable detail body (4 mini-cards + status, never fabricating purchase debt) */}
                      {isExpanded && (
                        <div className="space-y-3 border-t border-border-subtle bg-surface/40 px-4 py-3.5 sm:px-5">
                          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                            <div className="rounded-lg border border-border-subtle bg-card px-3 py-2.5">
                              <p className="text-[11px] text-muted-foreground">Valor em BRL</p>
                              <p
                                className={cn(
                                  "financial-figure mt-0.5 text-sm font-semibold",
                                  item.brl_amount == null
                                    ? "text-unavailable-foreground"
                                    : "text-foreground",
                                )}
                              >
                                {item.brl_amount != null
                                  ? formatNativeTransaction(item.brl_amount, "BRL")
                                  : "Indisponível"}
                              </p>
                            </div>
                            <div className="rounded-lg border border-border-subtle bg-card px-3 py-2.5">
                              <p className="text-[11px] text-muted-foreground">Valor original</p>
                              <p className="financial-figure mt-0.5 text-sm font-semibold text-foreground">
                                {item.original_currency
                                  ? formatNativeTransaction(
                                      item.original_amount,
                                      item.original_currency,
                                    )
                                  : `${formatBrDecimal(item.original_amount)} · s/ moeda`}
                              </p>
                            </div>
                            <div className="rounded-lg border border-border-subtle bg-card px-3 py-2.5">
                              <p className="text-[11px] text-muted-foreground">Situação</p>
                              <p className="mt-0.5 text-sm font-medium text-foreground">
                                {translateTransactionStatus(item.transaction_status)}
                              </p>
                            </div>
                            <div className="rounded-lg border border-border-subtle bg-card px-3 py-2.5">
                              <p className="text-[11px] text-muted-foreground">Evidência BRL</p>
                              <div className="mt-1">
                                <StatusBadge tone={moneyMeta.tone}>{moneyMeta.label}</StatusBadge>
                              </div>
                            </div>
                          </div>

                          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                            <span>
                              Parcela isolada observada em {formatBrDate(item.date)} · agrupamento
                              por compra e parcelas futuras indisponíveis nesta fonte.
                            </span>
                            <button
                              type="button"
                              onClick={() => setSelectedItem(item)}
                              className="cursor-pointer font-medium text-brand hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                            >
                              Ver evidência completa →
                            </button>
                          </div>
                        </div>
                      )}
                    </SurfaceCard>
                  );
                })}

                {/* Pagination Footer */}
                {totalPages > 1 && (
                  <SurfaceCard
                    as="div"
                    className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5"
                  >
                    <span className="text-xs text-muted-foreground">
                      Página <strong className="text-foreground">{page}</strong> de{" "}
                      <strong className="text-foreground">{totalPages}</strong> · {total} observadas
                    </span>
                    <div className="flex items-center gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={page <= 1}
                        onClick={() => {
                          setPage((p) => Math.max(1, p - 1));
                          setExpandedKey(null);
                        }}
                      >
                        <ChevronLeft aria-hidden="true" className="h-3.5 w-3.5" />
                        Anterior
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={page >= totalPages}
                        onClick={() => {
                          setPage((p) => Math.min(totalPages, p + 1));
                          setExpandedKey(null);
                        }}
                      >
                        Próxima
                        <ChevronRight aria-hidden="true" className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </SurfaceCard>
                )}
              </section>
            )}
          </>
        )}
      </div>

      {/* On-demand Detail SlideOverDrawer */}
      <SlideOverDrawer
        open={selectedItem !== null}
        onOpenChange={(open) => {
          if (!open) setSelectedItem(null);
        }}
        title={selectedItem?.description ?? "Detalhes da parcela"}
        subtitle={
          selectedItem
            ? `Parcela ${formatInstallmentRatio(selectedItem)} · ${formatBrDate(selectedItem.date)}`
            : undefined
        }
        headerBadge={
          selectedItem ? (
            <StatusBadge tone={METADATA_META[selectedItem.metadata_status]?.tone ?? "neutral"}>
              {METADATA_META[selectedItem.metadata_status]?.label ?? selectedItem.metadata_status}
            </StatusBadge>
          ) : undefined
        }
      >
        {selectedItem && (
          <div className="space-y-5">
            {(() => {
              const amountInfo = formatObservedAmount(selectedItem);
              const moneyMeta = MONEY_STATUS_META[selectedItem.money_status] ?? {
                label: selectedItem.money_status,
                tone: "neutral" as StatusTone,
              };
              return (
                <>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div className="rounded-xl border border-border bg-surface/60 p-3.5">
                      <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted-foreground">
                        Valor em BRL
                      </p>
                      <p
                        className={cn(
                          "financial-figure mt-1 text-base font-semibold",
                          selectedItem.brl_amount == null
                            ? "text-unavailable-foreground"
                            : "text-foreground",
                        )}
                      >
                        {selectedItem.brl_amount != null
                          ? formatNativeTransaction(selectedItem.brl_amount, "BRL")
                          : "Indisponível"}
                      </p>
                      <div className="mt-1.5">
                        <StatusBadge tone={moneyMeta.tone}>{moneyMeta.label}</StatusBadge>
                      </div>
                    </div>

                    <div className="rounded-xl border border-border bg-surface/60 p-3.5">
                      <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted-foreground">
                        Valor original
                      </p>
                      <p className="financial-figure mt-1 text-base font-semibold text-foreground">
                        {selectedItem.original_currency
                          ? formatNativeTransaction(
                              selectedItem.original_amount,
                              selectedItem.original_currency,
                            )
                          : `${formatBrDecimal(selectedItem.original_amount)} · moeda indisponível`}
                      </p>
                      <p className="mt-1 text-xs text-muted-foreground">
                        Moeda: {selectedItem.original_currency ?? "Não comprovada"}
                      </p>
                    </div>
                  </div>

                  {selectedItem.money_reason && (
                    <div className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-xs text-warning-foreground">
                      {translateReason(selectedItem.money_reason)}{" "}
                      <code className="text-[10px] opacity-80">({selectedItem.money_reason})</code>
                    </div>
                  )}

                  <div className="rounded-xl border border-border bg-surface/40 p-4">
                    <h3 className="text-xs font-semibold uppercase tracking-[0.11em] text-muted-foreground">
                      Evidência da transação
                    </h3>
                    <dl className="mt-3 grid grid-cols-1 gap-2.5 text-xs sm:grid-cols-2">
                      <div>
                        <dt className="text-muted-foreground">Parcela</dt>
                        <dd className="mt-0.5 font-medium text-foreground">
                          {formatInstallmentRatio(selectedItem)} (
                          {METADATA_META[selectedItem.metadata_status]?.label ??
                            selectedItem.metadata_status}
                          )
                        </dd>
                      </div>
                      <div>
                        <dt className="text-muted-foreground">Data observada</dt>
                        <dd className="mt-0.5 font-medium text-foreground">
                          {formatBrDate(selectedItem.date)}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-muted-foreground">Conta</dt>
                        <dd className="mt-0.5 font-medium text-foreground">
                          {resolveAccountLabel(selectedItem)}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-muted-foreground">Categoria</dt>
                        <dd className="mt-0.5 font-medium text-foreground">
                          {selectedItem.category_display_name ?? "Sem categoria"}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-muted-foreground">Status</dt>
                        <dd className="mt-0.5 font-medium text-foreground">
                          {translateTransactionStatus(selectedItem.transaction_status)}
                        </dd>
                      </div>
                      <div className="sm:col-span-2">
                        <dt className="text-muted-foreground">Identidade composta</dt>
                        <dd className="mt-0.5 break-all font-mono text-[11px] text-foreground">
                          {selectedItem.provider} : {selectedItem.external_id}
                        </dd>
                      </div>
                    </dl>
                  </div>

                  <div className="rounded-xl border border-border bg-card p-3.5 text-xs leading-relaxed text-muted-foreground">
                    <strong className="text-foreground">Escopo observado:</strong> este registro
                    comprova apenas esta parcela ({amountInfo.primary}). {groupingReasonText}
                  </div>
                </>
              );
            })()}
          </div>
        )}
      </SlideOverDrawer>
    </PageLayout>
  );
}
