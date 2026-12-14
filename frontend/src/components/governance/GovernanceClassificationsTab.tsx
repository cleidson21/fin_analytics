"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  FilterX,
  Pencil,
  SlidersHorizontal,
} from "lucide-react";

import {
  TransactionGovernanceModal,
  transactionGovernancePath,
  type GovernedTransaction,
  type TransactionDetail,
} from "@/components/governance/TransactionGovernanceModal";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { formatBrDate } from "@/lib/formatters";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import { formatLedgerTransaction } from "@/lib/ledgerMoney";
import { cn } from "@/lib/utils";

interface GovernanceListResponse {
  items: GovernedTransaction[];
  total: number;
  page: number;
  page_size: number;
}

const GOV_META: Record<string, { label: string; tone: StatusTone }> = {
  ENTRADA: { label: "Entrada", tone: "positive" },
  SAIDA: { label: "Saída", tone: "negative" },
  IGNORAR: { label: "Ignorar", tone: "warning" },
  PENDING: { label: "Pendente", tone: "neutral" },
};

const PAGE_SIZE = 30;

export function GovernanceClassificationsTab() {
  const [items, setItems] = useState<GovernedTransaction[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [filterStatus, setFilterStatus] = useState("");
  const [filterClassification, setFilterClassification] = useState("");
  const [filterStartDate, setFilterStartDate] = useState("");
  const [filterEndDate, setFilterEndDate] = useState("");
  const [filterCategory, setFilterCategory] = useState("");
  const [filterSortDir, setFilterSortDir] = useState("desc");
  const [showFilters, setShowFilters] = useState(false);
  const [loading, setLoading] = useState(true);
  const [reload, setReload] = useState(0);
  const [modalTx, setModalTx] = useState<TransactionDetail | null>(null);
  const [loadingModal, setLoadingModal] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const provider = params.get("provider");
    const externalId = params.get("external_id");
    if (!provider || !externalId) return;
    let active = true;
    setLoadingModal(true);
    void fetchFromAPI<TransactionDetail>(transactionGovernancePath(provider, externalId))
      .then((detail) => {
        if (active) setModalTx(detail);
      })
      .catch(() => {
        if (active) setError("Não foi possível abrir a transação governada.");
      })
      .finally(() => {
        if (active) setLoadingModal(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const request = new AbortController();
    const params = new URLSearchParams();
    params.set("page", String(page));
    params.set("page_size", String(PAGE_SIZE));
    if (filterStatus) params.set("governance_status", filterStatus);
    if (filterClassification) params.set("economic_classification", filterClassification);
    if (filterStartDate) params.set("start_date", filterStartDate);
    if (filterEndDate) params.set("end_date", filterEndDate);
    if (filterCategory) params.set("effective_category", filterCategory);
    params.set("sort_dir", filterSortDir);

    void fetchFromAPI<GovernanceListResponse>(`/governance/transactions?${params.toString()}`, {
      signal: request.signal,
    })
      .then((data) => {
        if (request.signal.aborted) return;
        setItems(data.items);
        setTotal(data.total);
      })
      .catch((err) => {
        if (request.signal.aborted) return;
        setItems([]);
        setTotal(0);
        setModalTx(null);
        setError(err instanceof Error ? err.message : "Falha ao carregar governança");
      })
      .finally(() => {
        if (!request.signal.aborted) setLoading(false);
      });
    return () => request.abort();
  }, [
    page,
    filterStatus,
    filterClassification,
    filterStartDate,
    filterEndDate,
    filterCategory,
    filterSortDir,
    reload,
  ]);

  function refreshList() {
    setLoading(true);
    setError(null);
    setReload((value) => value + 1);
  }

  function changeFilter(update: () => void) {
    update();
    setPage(1);
    refreshList();
  }

  async function openModal(tx: GovernedTransaction) {
    setLoadingModal(true);
    try {
      const detail = await fetchFromAPI<TransactionDetail>(
        transactionGovernancePath(tx.raw.provider, tx.raw.external_id),
      );
      if (detail) setModalTx(detail);
    } catch (err) {
      setModalTx(null);
      setItems([]);
      setTotal(0);
      setError(err instanceof Error ? err.message : "Falha ao carregar governança");
    } finally {
      setLoadingModal(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const pendingInPage = items.filter((t) => t.governance.governance_status === "PENDING").length;
  const secondaryFilterCount = [
    filterClassification,
    filterStartDate,
    filterEndDate,
    filterCategory,
    filterSortDir !== "desc" ? filterSortDir : "",
  ].filter(Boolean).length;
  const hasAnyFilter = Boolean(filterStatus || secondaryFilterCount > 0);

  if (error) {
    return (
      <StatePanel
        kind="error"
        title="Fila de classificação indisponível"
        description={error}
        action={
          <Button type="button" variant="outline" size="sm" onClick={refreshList}>
            Tentar novamente
          </Button>
        }
      />
    );
  }

  return (
    <div className="space-y-4">
      {/* Toolbar */}
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <SegmentedTabs
            activeId={filterStatus || "ALL"}
            onChange={(id) =>
              changeFilter(() => setFilterStatus(id === "ALL" ? "" : id))
            }
            ariaLabel="Filtrar transações por status de governança"
            items={[
              { id: "ALL", label: "Todas" },
              { id: "PENDING", label: "Pendentes" },
              { id: "CLASSIFIED", label: "Classificadas" },
            ]}
          />
          <ContextualHelp
            label="Sobre a classificação manual"
            variant="popover"
            icon="info"
            title="Classificação econômica governada"
          >
            <p>
              Cada transação importada recebe uma decisão individual (<strong>Entrada</strong>,{" "}
              <strong>Saída</strong> ou <strong>Ignorar</strong>). Os dados originais da fonte
              permanecem preservados e cada alteração pode ser revertida pelo histórico de
              auditoria.
            </p>
          </ContextualHelp>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted-foreground">
            <strong className="financial-figure text-foreground">{total}</strong>{" "}
            {total === 1 ? "transação no recorte" : "transações no recorte"}
          </span>

          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-expanded={showFilters}
            onClick={() => setShowFilters((v) => !v)}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
            Filtros
            {secondaryFilterCount > 0 && (
              <StatusBadge tone="info" className="ml-0.5 px-1.5 py-0 text-[10px]">
                {secondaryFilterCount}
              </StatusBadge>
            )}
          </Button>

          {hasAnyFilter && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() =>
                changeFilter(() => {
                  setFilterStatus("");
                  setFilterClassification("");
                  setFilterStartDate("");
                  setFilterEndDate("");
                  setFilterCategory("");
                  setFilterSortDir("desc");
                })
              }
            >
              <FilterX className="h-3.5 w-3.5" aria-hidden="true" />
              Limpar
            </Button>
          )}
        </div>
      </div>

      {/* Collapsible Secondary Filters */}
      {showFilters && (
        <SurfaceCard as="section" aria-label="Filtros avançados de classificação" className="p-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <FieldLabel htmlFor="classify-econ-filter">Classificação econômica</FieldLabel>
              <Select
                id="classify-econ-filter"
                value={filterClassification}
                onChange={(e) => changeFilter(() => setFilterClassification(e.target.value))}
              >
                <option value="">Todas</option>
                <option value="ENTRADA">Entrada</option>
                <option value="SAIDA">Saída</option>
                <option value="IGNORAR">Ignorar</option>
              </Select>
            </div>
            <div>
              <FieldLabel htmlFor="classify-start-date">Data inicial</FieldLabel>
              <Input
                id="classify-start-date"
                type="date"
                value={filterStartDate}
                onChange={(e) => changeFilter(() => setFilterStartDate(e.target.value))}
              />
            </div>
            <div>
              <FieldLabel htmlFor="classify-end-date">Data final</FieldLabel>
              <Input
                id="classify-end-date"
                type="date"
                value={filterEndDate}
                onChange={(e) => changeFilter(() => setFilterEndDate(e.target.value))}
              />
            </div>
            <div>
              <FieldLabel htmlFor="classify-sort-dir">Ordenação</FieldLabel>
              <Select
                id="classify-sort-dir"
                value={filterSortDir}
                onChange={(e) => changeFilter(() => setFilterSortDir(e.target.value))}
              >
                <option value="desc">Mais recentes primeiro</option>
                <option value="asc">Mais antigas primeiro</option>
              </Select>
            </div>
          </div>
        </SurfaceCard>
      )}

      {/* Subtle page-level pending callout */}
      {!loading && pendingInPage > 0 && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-warning/30 bg-warning/8 px-4 py-2.5 text-xs text-foreground"
        >
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-warning-foreground" aria-hidden="true" />
          <span>
            <strong className="financial-figure">{pendingInPage}</strong>{" "}
            {pendingInPage === 1
              ? "transação nesta página aguarda classificação."
              : "transações nesta página aguardam classificação."}
          </span>
        </div>
      )}

      {/* Table */}
      <SurfaceCard as="section" aria-label="Tabela de classificação de transações" className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
              <tr>
                <th className="px-4 py-3 font-semibold">Data</th>
                <th className="px-4 py-3 font-semibold">Descrição</th>
                <th className="px-4 py-3 text-right font-semibold">Valor</th>
                <th className="px-4 py-3 font-semibold">Categoria</th>
                <th className="px-4 py-3 font-semibold">Classificação</th>
                <th className="px-4 py-3 font-semibold">Investimento</th>
                <th className="px-4 py-3 text-right font-semibold">Ação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-muted-foreground">
                    Carregando transações…
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-muted-foreground">
                    Nenhuma transação encontrada neste filtro.
                  </td>
                </tr>
              ) : (
                items.map((tx) => {
                  const key =
                    tx.governance.governance_status === "PENDING"
                      ? "PENDING"
                      : tx.governance.economic_classification || "PENDING";
                  const meta = GOV_META[key] ?? GOV_META.PENDING;
                  const amountTone =
                    tx.governance.governance_status === "PENDING"
                      ? "text-muted-foreground"
                      : tx.governance.economic_classification === "ENTRADA"
                        ? "text-financial-positive"
                        : tx.governance.economic_classification === "SAIDA"
                          ? "text-financial-negative"
                          : "text-muted-foreground";

                  return (
                    <tr
                      key={`${tx.raw.provider}/${tx.raw.external_id}`}
                      className="transition-colors hover:bg-surface/60"
                    >
                      <td className="financial-figure whitespace-nowrap px-4 py-3 text-muted-foreground">
                        {formatBrDate(tx.raw.date)}
                      </td>
                      <td className="max-w-[260px] px-4 py-3">
                        <p className="truncate font-medium text-foreground">
                          {tx.customization?.effective_description ?? tx.raw.description}
                        </p>
                        {tx.raw.merchant_name && (
                          <p className="truncate text-[11px] text-muted-foreground">
                            {tx.raw.merchant_name}
                          </p>
                        )}
                      </td>
                      <td
                        className={cn(
                          "financial-figure whitespace-nowrap px-4 py-3 text-right font-semibold",
                          amountTone,
                        )}
                      >
                        {formatLedgerTransaction(tx.raw.amount, tx.raw.currency, tx.raw.monetary)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">
                        {(tx.customization ? tx.customization.effective_category : tx.raw.category) ||
                          "—"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">
                        {tx.governance.investment_name || "—"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => void openModal(tx)}
                          disabled={loadingModal}
                        >
                          <Pencil className="h-3 w-3" aria-hidden="true" />
                          Classificar
                        </Button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {totalPages > 1 && (
          <div className="flex items-center justify-between border-t border-border-subtle bg-surface/40 px-4 py-2.5 text-xs">
            <span className="text-muted-foreground">
              Página <strong className="text-foreground">{page}</strong> de{" "}
              <strong className="text-foreground">{totalPages}</strong> · {total} registros
            </span>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  setLoading(true);
                  setPage((p) => Math.max(1, p - 1));
                }}
                disabled={page === 1}
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Anterior
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  setLoading(true);
                  setPage((p) => Math.min(totalPages, p + 1));
                }}
                disabled={page === totalPages}
              >
                Próxima
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </div>
          </div>
        )}
      </SurfaceCard>

      {modalTx && (
        <TransactionGovernanceModal
          {...modalTx}
          onClose={() => setModalTx(null)}
          onSaved={(options) => {
            refreshList();
            if (options?.closed) return;
            const path = transactionGovernancePath(modalTx.raw.provider, modalTx.raw.external_id);
            void fetchFromAPI<TransactionDetail>(path)
              .then((detail) => {
                setModalTx((current) =>
                  current &&
                  transactionGovernancePath(current.raw.provider, current.raw.external_id) === path
                    ? detail
                    : current,
                );
              })
              .catch(() => setError("Não foi possível atualizar os detalhes da transação."));
          }}
        />
      )}
    </div>
  );
}
