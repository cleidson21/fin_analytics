"use client";

import { useCallback, useEffect, useState } from "react";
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

type StatusFilter = "ALL" | "RUNNING" | "SUCCESS" | "PARTIAL" | "FAILED";
type SourceDomainFilter = "ALL" | "MYPROFIT" | "PIERRE";

function statusTone(status: string): StatusTone {
  const s = status.toUpperCase();
  if (s === "CONFIRMED" || s === "SUCCESS") return "positive";
  if (s === "RUNNING" || s === "AWAITING_CONFIRMATION" || s === "PENDING") return "warning";
  if (s === "PARTIAL") return "info";
  if (s === "CANCELLED" || s === "CANCELED") return "neutral";
  return "negative";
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
  const [sourceDomain, setSourceDomain] = useState<SourceDomainFilter>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchQuery.trim());
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchQuery]);

  const loadData = useCallback(
    async (
      pageOffset: number,
      activeStatus: StatusFilter,
      activeDomain: SourceDomainFilter,
      activeQuery: string,
      signal?: AbortSignal,
    ) => {
      setLoading(true);
      setIsUnauthorized(false);
      setError(null);
      try {
        const params = new URLSearchParams();
        params.set("limit", String(PAGE_SIZE));
        params.set("offset", String(pageOffset));
        params.set("source_domain", activeDomain);
        if (activeStatus !== "ALL") {
          params.set("status", activeStatus);
        }
        if (activeQuery) {
          params.set("q", activeQuery);
        }
        const data = await fetchFromAPI<{
          items: ImportItem[];
          total: number;
          limit?: number;
          offset?: number;
        }>(`/governance/imports?${params.toString()}`, { signal });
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
    },
    [],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadData(offset, statusFilter, sourceDomain, debouncedQuery, controller.signal);
    return () => controller.abort();
  }, [loadData, offset, statusFilter, sourceDomain, debouncedQuery]);

  const handleStatusChange = (next: StatusFilter) => {
    setOffset(0);
    setStatusFilter(next);
  };

  const handleDomainChange = (next: SourceDomainFilter) => {
    setOffset(0);
    setSourceDomain(next);
  };

  const handleSearchChange = (value: string) => {
    setOffset(0);
    setSearchQuery(value);
  };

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
              onClick={() => void loadData(offset, statusFilter, sourceDomain, debouncedQuery)}
              disabled={loading}
            >
              <RefreshCcw
                aria-hidden="true"
                className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              />
              Atualizar
            </Button>
            <Button asChild variant="outline" size="sm">
              <Link href="/governance/imports/universal">
                <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                Prévia OFX / CSV
              </Link>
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
                onClick={() => void loadData(offset, statusFilter, sourceDomain, debouncedQuery)}
              >
                Tentar novamente
              </Button>
            }
          />
        )}

        {!error && (
          <>
            {/* Filter Controls (server-side over full filtered slice) */}
            <div className="space-y-3">
              <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
                <div className="flex flex-wrap items-center gap-2.5">
                  <SegmentedTabs
                    activeId={sourceDomain}
                    onChange={(id) => handleDomainChange(id as SourceDomainFilter)}
                    ariaLabel="Filtrar importações por domínio de origem"
                    items={[
                      { id: "ALL", label: "Todas origens" },
                      { id: "MYPROFIT", label: "MyProfit" },
                      { id: "PIERRE", label: "Pierre Finance" },
                    ]}
                  />
                  <SegmentedTabs
                    activeId={statusFilter}
                    onChange={(id) => handleStatusChange(id as StatusFilter)}
                    ariaLabel="Filtrar importações por status"
                    items={[
                      { id: "ALL", label: "Todos status" },
                      { id: "RUNNING", label: "Aguardando revisão" },
                      { id: "SUCCESS", label: "Concluídas" },
                      { id: "PARTIAL", label: "Parciais" },
                      { id: "FAILED", label: "Interrompidas / Falha" },
                    ]}
                  />
                </div>

                <div className="relative min-w-[220px] sm:w-64">
                  <Search
                    aria-hidden="true"
                    className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
                  />
                  <Input
                    type="search"
                    value={searchQuery}
                    onChange={(e) => handleSearchChange(e.target.value)}
                    placeholder="Buscar por nome do arquivo…"
                    aria-label="Buscar importações pelo nome do arquivo"
                    className="pl-8"
                  />
                </div>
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
                    ) : items.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="px-4 py-10 text-center text-muted-foreground">
                          Nenhuma importação encontrada para os filtros selecionados.
                        </td>
                      </tr>
                    ) : (
                      items.map((item) => {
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
