"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { FileText, RefreshCcw, Search, UploadCloud } from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { Input } from "@/components/ui/Field";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import {
  formatBrDateTime,
  translateImportSource,
  translateImportStatus,
} from "@/lib/formatters";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";

const PAGE_SIZE = 20;

interface ImportItem {
  id: string;
  source_type: string;
  file_name: string;
  started_at: string;
  status: string;
  rows_read: number | null;
  rows_inserted: number | null;
  rows_updated?: number | null;
  rows_failed: number | null;
}

type StatusFilter = "ALL" | "PENDING" | "CONFIRMED" | "PARTIAL" | "DISCARDED" | "FAILED";

function statusTone(status: string): StatusTone {
  const s = status.toUpperCase();
  if (s === "CONFIRMED" || s === "SUCCESS") return "positive";
  if (s === "RUNNING" || s === "AWAITING_CONFIRMATION" || s === "PENDING") return "warning";
  if (s === "PARTIAL") return "info";
  if (s === "CANCELLED" || s === "CANCELED") return "neutral";
  return "negative";
}

function matchesStatusFilter(status: string, filter: StatusFilter): boolean {
  if (filter === "ALL") return true;
  const s = status.toUpperCase();
  if (filter === "PENDING") return s === "RUNNING" || s === "AWAITING_CONFIRMATION" || s === "PENDING";
  if (filter === "CONFIRMED") return s === "CONFIRMED" || s === "SUCCESS";
  if (filter === "PARTIAL") return s === "PARTIAL";
  if (filter === "DISCARDED") return s === "CANCELLED" || s === "CANCELED";
  return s === "FAILED" || s === "REJECTED";
}

function formatNullableCount(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return value.toLocaleString("pt-BR");
}

export default function ImportsHubPage() {
  const [items, setItems] = useState<ImportItem[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [offset, setOffset] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [isUnauthorized, setIsUnauthorized] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("ALL");
  const [searchQuery, setSearchQuery] = useState("");

  const loadData = useCallback(async (pageOffset: number, signal?: AbortSignal) => {
    setLoading(true);
    setIsUnauthorized(false);
    setError(null);
    try {
      const data = await fetchFromAPI<{
        items: ImportItem[];
        total: number;
        limit?: number;
        offset?: number;
      }>(`/governance/imports?limit=${PAGE_SIZE}&offset=${pageOffset}`, { signal });
      if (signal?.aborted) return;
      setItems(data?.items ?? []);
      setTotal(typeof data?.total === "number" ? data.total : (data?.items?.length ?? 0));
    } catch (e: unknown) {
      if (signal?.aborted || (e instanceof DOMException && e.name === "AbortError")) return;
      setItems([]);
      setTotal(0);
      if (e instanceof Error && e.name === "AuthError") setIsUnauthorized(true);
      else setError(e instanceof Error ? e.message : "Falha ao carregar importações");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadData(offset, controller.signal);
    return () => controller.abort();
  }, [loadData, offset]);

  const filteredItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return items.filter((item) => {
      if (!matchesStatusFilter(item.status, statusFilter)) return false;
      if (!q) return true;
      return (
        item.file_name.toLowerCase().includes(q) ||
        item.source_type.toLowerCase().includes(q) ||
        translateImportSource(item.source_type).toLowerCase().includes(q)
      );
    });
  }, [items, statusFilter, searchQuery]);

  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const hasPrevious = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;

  if (isUnauthorized) {
    return <AuthRequiredCard title="Importações" />;
  }

  return (
    <PageLayout title="Importações" hideTitle>
      <h1 className="sr-only">Central de Importações</h1>

      <div className="space-y-5">
        {/* Compact Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted-foreground">
              Histórico de execuções MyProfit e Pierre Finance
            </span>
            <ContextualHelp
              label="Sobre estados de importação"
              variant="popover"
              icon="info"
              title="Ciclo de vida e contadores"
            >
              <p>
                <strong>Lidas</strong> indica as linhas processadas do arquivo;{" "}
                <strong>Inseridas</strong> indica os fatos efetivamente gravados após confirmação.
                Em execuções ainda não confirmadas, descartadas ou com falha técnica, os contadores
                não comprovados aparecem como <strong>—</strong>.
              </p>
              <p>
                Execuções <strong>descartadas</strong> preservam o staging para auditoria e, quando
                elegíveis, podem ser retomadas pela tela de detalhes.
              </p>
            </ContextualHelp>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void loadData(offset)}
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

        {error && (
          <StatePanel
            kind="error"
            title="Não foi possível carregar as importações"
            description={error}
            action={
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void loadData(offset)}
              >
                Tentar novamente
              </Button>
            }
          />
        )}

        {!error && (
          <>
            {/* Filter Controls */}
            <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
              <SegmentedTabs
                activeId={statusFilter}
                onChange={(id) => setStatusFilter(id as StatusFilter)}
                ariaLabel="Filtrar importações por status"
                items={[
                  { id: "ALL", label: "Todas" },
                  { id: "PENDING", label: "Aguardando revisão" },
                  { id: "CONFIRMED", label: "Concluídas" },
                  { id: "PARTIAL", label: "Confirmação parcial" },
                  { id: "DISCARDED", label: "Descartadas" },
                  { id: "FAILED", label: "Falha técnica" },
                ]}
              />

              <div className="relative min-w-[220px] sm:w-64">
                <Search
                  aria-hidden="true"
                  className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
                />
                <Input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filtrar por arquivo ou origem…"
                  aria-label="Filtrar importações por arquivo ou origem"
                  className="pl-8"
                />
              </div>
            </div>

            <SurfaceCard as="section" aria-label="Tabela de importações" className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 font-semibold">Data</th>
                      <th className="px-4 py-3 font-semibold">Origem</th>
                      <th className="px-4 py-3 font-semibold">Arquivo</th>
                      <th className="px-4 py-3 font-semibold">Status</th>
                      <th className="px-4 py-3 text-right font-semibold">Linhas lidas</th>
                      <th className="px-4 py-3 text-right font-semibold">Fatos inseridos</th>
                      <th className="px-4 py-3 text-right font-semibold">Ação</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {loading && items.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="px-4 py-10 text-center text-muted-foreground">
                          Carregando execuções…
                        </td>
                      </tr>
                    ) : filteredItems.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="px-4 py-10 text-center text-muted-foreground">
                          Nenhuma importação encontrada para o filtro atual nesta página.
                        </td>
                      </tr>
                    ) : (
                      filteredItems.map((item) => {
                        const needsReview =
                          item.status === "RUNNING" || item.status === "AWAITING_CONFIRMATION";
                        return (
                          <tr key={item.id} className="transition-colors hover:bg-surface/60">
                            <td className="financial-figure whitespace-nowrap px-4 py-3 text-muted-foreground">
                              {formatBrDateTime(item.started_at)}
                            </td>
                            <td className="whitespace-nowrap px-4 py-3 font-medium text-foreground">
                              {translateImportSource(item.source_type)}
                            </td>
                            <td className="max-w-[260px] px-4 py-3 text-foreground" title={item.file_name}>
                              <span className="inline-flex items-center gap-1.5 truncate">
                                <FileText
                                  aria-hidden="true"
                                  className="h-3.5 w-3.5 shrink-0 text-muted-foreground"
                                />
                                <span className="truncate">{item.file_name}</span>
                              </span>
                            </td>
                            <td className="whitespace-nowrap px-4 py-3">
                              <StatusBadge tone={statusTone(item.status)}>
                                {translateImportStatus(item.status)}
                              </StatusBadge>
                            </td>
                            <td className="financial-figure px-4 py-3 text-right text-foreground">
                              {formatNullableCount(item.rows_read)}
                            </td>
                            <td className="financial-figure px-4 py-3 text-right font-medium">
                              <span
                                className={
                                  item.rows_inserted === null
                                    ? "text-muted-foreground"
                                    : "text-financial-positive"
                                }
                              >
                                {formatNullableCount(item.rows_inserted)}
                              </span>
                              {item.rows_updated !== null &&
                                item.rows_updated !== undefined &&
                                item.rows_updated > 0 && (
                                  <span className="ml-1.5 text-[10px] text-muted-foreground">
                                    (+{item.rows_updated.toLocaleString("pt-BR")} atu.)
                                  </span>
                                )}
                            </td>
                            <td className="whitespace-nowrap px-4 py-3 text-right">
                              <Button asChild variant="outline" size="sm">
                                <Link
                                  href={
                                    needsReview
                                      ? `/governance/imports/review?run=${encodeURIComponent(item.id)}`
                                      : `/governance/imports/${encodeURIComponent(item.id)}`
                                  }
                                >
                                  {needsReview ? "Revisar" : "Detalhes"}
                                </Link>
                              </Button>
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>

              {!loading && total > 0 && (
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle bg-surface/40 px-4 py-2.5 text-xs text-muted-foreground">
                  <span>
                    Página <strong className="text-foreground">{currentPage}</strong> de{" "}
                    <strong className="text-foreground">{totalPages}</strong> ·{" "}
                    <strong className="text-foreground">{total}</strong>{" "}
                    {total === 1 ? "execução registrada" : "execuções registradas"}
                  </span>
                  {total > PAGE_SIZE && (
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={!hasPrevious || loading}
                        onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                      >
                        Anterior
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={!hasNext || loading}
                        onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                      >
                        Próxima
                      </Button>
                    </div>
                  )}
                </div>
              )}
            </SurfaceCard>
          </>
        )}
      </div>
    </PageLayout>
  );
}
