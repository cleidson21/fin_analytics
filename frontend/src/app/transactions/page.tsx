"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Pencil,
  RotateCcw,
  Scale,
  Search,
  SlidersHorizontal,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { Input, Select } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import {
  TransactionGovernanceModal,
  transactionGovernancePath,
  type TransactionDetail,
} from "@/components/governance/TransactionGovernanceModal";
import type { CategoryIdentity } from "@/components/governance/TransactionCustomizationFields";
import {
  mapTransactionWireItem,
  type MappedTransactionRow,
  type TransactionListWireItem,
} from "@/lib/operationalTransaction";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import {
  formatBrlTotal,
  formatLedgerTransaction,
  formatNativeTransaction,
  INCOMPATIBLE_MONEY_NOTICE,
  PROVISIONAL_MONEY_NOTICE,
  type GovernanceMoneySummary,
} from "@/lib/ledgerMoney";
import { getCurrentMonth, getMonthBounds } from "@/lib/period";
import { colorForValue, cn } from "@/lib/utils";

type Transaction = MappedTransactionRow;

interface LedgerAccount {
  name: string;
  provider: string;
  external_id: string;
}

function accountKey(account: LedgerAccount) {
  return JSON.stringify([account.provider, account.external_id]);
}

interface CatalogResponse {
  categories?: CategoryIdentity[];
  accounts: LedgerAccount[];
}

function formatDateShort(rawDate: string) {
  const dateParts = (rawDate ?? "").split("-");
  if (dateParts.length === 3) {
    return `${dateParts[2]}/${dateParts[1]}/${dateParts[0].slice(2)}`;
  }
  return rawDate || "—";
}

function formatCategoryDisplay(raw: string) {
  return (raw ?? "")
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function TransactionsPageBody() {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();

  const fallbackMonth = getCurrentMonth();
  const fallbackMonthBounds = getMonthBounds(fallbackMonth);

  const [startDate, setStartDate] = useState(
    () => searchParams.get("startDate") ?? fallbackMonthBounds.startDate,
  );
  const [endDate, setEndDate] = useState(
    () => searchParams.get("endDate") ?? fallbackMonthBounds.endDate,
  );
  const [account, setAccount] = useState(() => searchParams.get("account") ?? "all");
  const [category, setCategory] = useState(() => searchParams.get("category") ?? "all");
  const [natureza, setNatureza] = useState(() => {
    const v = searchParams.get("natureza") ?? "all";
    return ["ENTRADA", "SAIDA", "all"].includes(v) ? v : "all";
  });
  const [filtersOpen, setFiltersOpen] = useState(
    () =>
      Boolean(searchParams.get("account") && searchParams.get("account") !== "all") ||
      Boolean(searchParams.get("category") && searchParams.get("category") !== "all"),
  );
  const [limit] = useState(50);
  const [offset, setOffset] = useState(0);

  const [catalog, setCatalog] = useState<CatalogResponse>({ accounts: [] });
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [querySearch, setQuerySearch] = useState("");
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(0);
  const [detail, setDetail] = useState<TransactionDetail | null>(null);
  const [openingDetail, setOpeningDetail] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [govSummary, setGovSummary] = useState<GovernanceMoneySummary | null>(null);

  useEffect(() => {
    const timeout = setTimeout(() => {
      setQuerySearch(searchTerm.trim());
      setOffset(0);
    }, 220);
    return () => clearTimeout(timeout);
  }, [searchTerm]);

  const currentPage = Math.floor(offset / limit) + 1;
  const hasPreviousPage = offset > 0;
  const hasNextPage = totalPages > 0 && currentPage < totalPages;
  const rangeStart = total > 0 ? offset + 1 : 0;
  const rangeEnd = total > 0 ? Math.min(offset + transactions.length, total) : 0;

  useEffect(() => {
    const nextParams = new URLSearchParams();
    nextParams.set("startDate", startDate);
    nextParams.set("endDate", endDate);
    if (account !== "all") nextParams.set("account", account);
    if (category !== "all") nextParams.set("category", category);
    if (natureza !== "all") nextParams.set("natureza", natureza);

    const nextQuery = nextParams.toString();
    if (nextQuery !== searchParams.toString()) {
      router.replace(nextQuery ? `${pathname}?${nextQuery}` : pathname, { scroll: false });
    }
  }, [account, category, endDate, natureza, pathname, router, searchParams, startDate]);

  useEffect(() => {
    let active = true;

    async function loadCatalog() {
      try {
        const [categoriesResponse, accountsResponse] = await Promise.allSettled([
          fetchFromAPI<CategoryIdentity[]>("/categories"),
          fetchFromAPI<LedgerAccount[]>("/accounts"),
        ]);
        if (!active) return;

        const cats =
          categoriesResponse.status === "fulfilled" ? categoriesResponse.value : undefined;
        const accs =
          accountsResponse.status === "fulfilled" && accountsResponse.value
            ? accountsResponse.value
            : [];
        setCatalog({ categories: cats, accounts: accs });
      } catch (err) {
        console.warn("[catalog fallback] Failed to load catalog data.", err);
      }
    }

    void loadCatalog();
    return () => {
      active = false;
    };
  }, []);

  const exactAccount = catalog.accounts.find((item) => accountKey(item) === account);
  const legacyMatches = catalog.accounts.filter((item) => item.name === account);
  const selectedAccount =
    account !== "all"
      ? exactAccount ?? (legacyMatches.length === 1 ? legacyMatches[0] : undefined)
      : undefined;
  const accountId = selectedAccount?.external_id;
  const accountProvider = selectedAccount?.provider;

  useEffect(() => {
    let active = true;

    async function loadData() {
      setLoading(true);
      setError(null);
      setGovSummary(null);

      try {
        if (startDate > endDate || (account !== "all" && !accountId)) {
          setTransactions([]);
          setTotal(0);
          setTotalPages(0);
          return;
        }

        const query = new URLSearchParams({
          start_date: startDate,
          end_date: endDate,
          page: String(Math.floor(offset / limit) + 1),
          page_size: String(limit),
          view: "operational",
        });

        if (accountId && accountProvider) {
          query.set("account_external_id", accountId);
          query.set("account_provider", accountProvider);
        }
        if (category !== "all") query.set("effective_category", category);
        if (querySearch) query.set("q", querySearch);
        if (natureza !== "all") query.set("economic_classification", natureza);

        const data = await fetchFromAPI<{ items: TransactionListWireItem[]; total: number }>(
          `/governance/transactions?${query.toString()}`,
        );

        if (!active) return;

        const items = data?.items || [];
        const mappedItems = items.map(mapTransactionWireItem);

        setTransactions(mappedItems);
        setTotal(data?.total ?? mappedItems.length);
        setTotalPages(Math.ceil((data?.total ?? mappedItems.length) / limit));

        const summaryParams = new URLSearchParams(query);
        summaryParams.delete("page");
        summaryParams.delete("page_size");
        summaryParams.delete("view");
        const summaryData = await fetchFromAPI<GovernanceMoneySummary>(
          `/governance/summary?${summaryParams.toString()}`,
        );
        if (active) setGovSummary(summaryData);

        if (!data) {
          setError("Não foi possível carregar o extrato.");
        }
      } catch (err) {
        if (!active) return;
        setTransactions([]);
        setTotal(0);
        setTotalPages(0);
        setGovSummary(null);
        setError(err instanceof Error ? err.message : "Falha ao carregar extrato.");
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadData();
    return () => {
      active = false;
    };
  }, [
    account,
    accountId,
    accountProvider,
    category,
    endDate,
    limit,
    natureza,
    offset,
    querySearch,
    refresh,
    startDate,
  ]);

  const categoryOptions = useMemo(() => {
    const byKey = new Map<string, { key: string; value: string; label: string }>();
    for (const item of catalog.categories ?? []) {
      const key = `${item.provider}:${item.name}`;
      const baseLabel = item.display_name ?? formatCategoryDisplay(item.name);
      const isOwn = item.provider === "finanalytics";
      byKey.set(key, {
        key,
        value: item.name,
        label: isOwn ? `${baseLabel} (Própria)` : baseLabel,
      });
    }
    const existingValues = new Set([...byKey.values()].map((entry) => entry.value));
    for (const tx of transactions) {
      if (tx.category && !existingValues.has(tx.category)) {
        existingValues.add(tx.category);
        byKey.set(`observed:${tx.category}`, {
          key: `observed:${tx.category}`,
          value: tx.category,
          label: formatCategoryDisplay(tx.category),
        });
      }
    }
    if (category !== "all" && !existingValues.has(category)) {
      byKey.set(`selected:${category}`, {
        key: `selected:${category}`,
        value: category,
        label: formatCategoryDisplay(category),
      });
    }
    return [...byKey.values()].sort((a, b) => a.label.localeCompare(b.label, "pt-BR"));
  }, [catalog.categories, category, transactions]);

  const activeExtraFilters = useMemo(() => {
    let count = 0;
    if (account !== "all") count += 1;
    if (category !== "all") count += 1;
    if (
      startDate !== fallbackMonthBounds.startDate ||
      endDate !== fallbackMonthBounds.endDate
    ) {
      count += 1;
    }
    return count;
  }, [account, category, endDate, fallbackMonthBounds.endDate, fallbackMonthBounds.startDate, startDate]);

  const hasAnyFilter = activeExtraFilters > 0 || natureza !== "all" || searchTerm.trim().length > 0;

  function resetFilters() {
    setStartDate(fallbackMonthBounds.startDate);
    setEndDate(fallbackMonthBounds.endDate);
    setAccount("all");
    setCategory("all");
    setNatureza("all");
    setSearchTerm("");
    setOffset(0);
  }

  async function openDetails(tx: Transaction) {
    setOpeningDetail(true);
    setDetailError("");
    try {
      setDetail(
        await fetchFromAPI<TransactionDetail>(transactionGovernancePath(tx.provider, tx.externalId)),
      );
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : "Não foi possível abrir a transação.");
    } finally {
      setOpeningDetail(false);
    }
  }

  function reloadAfterEdit(options?: { closed?: boolean }) {
    setRefresh((value) => value + 1);
    if (options?.closed || !detail) return;
    const path = transactionGovernancePath(detail.raw.provider, detail.raw.external_id);
    void fetchFromAPI<TransactionDetail>(path)
      .then((next) => {
        setDetail((current) =>
          current && transactionGovernancePath(current.raw.provider, current.raw.external_id) === path
            ? next
            : current,
        );
      })
      .catch(() =>
        setDetailError(
          "Não foi possível atualizar os detalhes. Reabra a transação para consultar o histórico.",
        ),
      );
  }

  if (error) {
    return (
      <PageLayout title="Transações" hideTitle>
        <div className="space-y-4">
          <header>
            <h1 className="text-xl font-semibold tracking-tight text-foreground sm:text-2xl">
              Transações
            </h1>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Extrato consolidado com filtros, classificação e personalização.
            </p>
          </header>
          <StatePanel
            kind="error"
            title="Extrato indisponível"
            description={error}
            action={
              <Button type="button" variant="outline" size="sm" onClick={() => setRefresh((v) => v + 1)}>
                Tentar novamente
              </Button>
            }
          />
        </div>
      </PageLayout>
    );
  }

  const pendingCount = govSummary?.pending_count ?? 0;

  return (
    <PageLayout title="Transações" hideTitle>
      <div className="min-w-0 space-y-5">
        {/* Compact Header */}
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="sr-only">Transações</h1>
              <StatusBadge tone="neutral" className="financial-figure">
                {total} movimentaç{total === 1 ? "ão" : "ões"}
              </StatusBadge>
              <span className="text-xs text-muted-foreground">
                {formatDateShort(startDate)} a {formatDateShort(endDate)}
                {selectedAccount ? ` · ${selectedAccount.name}` : ""}
                {category !== "all"
                  ? ` · ${catalog.categories?.find((c) => c.name === category)?.display_name ?? formatCategoryDisplay(category)}`
                  : ""}
              </span>
              <ContextualHelp
                variant="tooltip"
                label="Sobre a listagem de transações"
              >
                <p>
                  Clique em qualquer transação para inspecionar os dados originais, editar categoria
                  ou consultar a trilha de auditoria.
                </p>
              </ContextualHelp>
            </div>
          </div>

          {pendingCount > 0 && (
            <Button asChild variant="outline" size="sm" className="border-warning/35 bg-warning/10 text-warning-foreground hover:bg-warning/15">
              <Link href="/governance/classify">
                <AlertTriangle aria-hidden="true" className="h-3.5 w-3.5" />
                {pendingCount} pendente{pendingCount !== 1 ? "s" : ""} em Governança
                <ArrowUpRight aria-hidden="true" className="h-3.5 w-3.5" />
              </Link>
            </Button>
          )}
        </header>

        {/* Compact 4-KPI Bar */}
        <section aria-label="Resumo do extrato filtrado" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <FinancialKpiCard
            label="Entradas"
            loading={loading && !govSummary}
            value={govSummary ? formatBrlTotal(govSummary.total_entrada) : "Indisponível"}
            unavailable={!govSummary || govSummary.total_entrada === null}
            valueClassName={
              govSummary && govSummary.total_entrada !== null ? "text-financial-positive" : undefined
            }
            icon={TrendingUp}
            iconClassName="border-financial-positive/20 bg-financial-positive/10 text-financial-positive"
          />

          <FinancialKpiCard
            label="Saídas"
            loading={loading && !govSummary}
            value={govSummary ? formatBrlTotal(govSummary.total_saida) : "Indisponível"}
            unavailable={!govSummary || govSummary.total_saida === null}
            valueClassName={
              govSummary && govSummary.total_saida !== null ? "text-financial-negative" : undefined
            }
            icon={TrendingDown}
            iconClassName="border-financial-negative/20 bg-financial-negative/10 text-financial-negative"
          />

          <FinancialKpiCard
            label="Resultado"
            loading={loading && !govSummary}
            value={govSummary ? formatBrlTotal(govSummary.resultado) : "Indisponível"}
            unavailable={!govSummary || govSummary.resultado === null}
            valueClassName={
              govSummary && govSummary.resultado !== null
                ? colorForValue(govSummary.resultado)
                : undefined
            }
            icon={Scale}
          />

          <FinancialKpiCard
            label="Pendentes"
            loading={loading && !govSummary}
            value={pendingCount}
            valueClassName={pendingCount > 0 ? "text-warning-foreground" : "text-foreground"}
            icon={AlertTriangle}
            iconClassName={
              pendingCount > 0
                ? "border-warning/30 bg-warning/12 text-warning-foreground"
                : undefined
            }
            note={pendingCount > 0 ? "Aguardam classificação" : "Extrato classificado"}
          />
        </section>

        {/* Governance notices */}
        {!loading && (govSummary?.provisional || govSummary?.currency_status === "INCOMPATIBLE_CURRENCY") && (
          <div className="flex flex-wrap items-center gap-2">
            {govSummary?.provisional && (
              <p role="status">
                <StatusBadge tone="warning" dot>{PROVISIONAL_MONEY_NOTICE}</StatusBadge>
              </p>
            )}
            {govSummary?.currency_status === "INCOMPATIBLE_CURRENCY" && (
              <p role="status">
                <StatusBadge tone="unavailable" dot>{INCOMPATIBLE_MONEY_NOTICE}</StatusBadge>
              </p>
            )}
          </div>
        )}

        {/* Unified Single-Row Toolbar + Collapsible Advanced Filters */}
        <div className="space-y-3">
          <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center">
            <div className="relative flex-1">
              <Search
                aria-hidden="true"
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              />
              <Input
                value={searchTerm}
                maxLength={200}
                onChange={(event) => setSearchTerm(event.target.value)}
                placeholder="Pesquisar por descrição, categoria ou conta…"
                aria-label="Pesquisar transações"
                className="pl-9"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <SegmentedTabs
                activeId={natureza}
                onChange={(id) => {
                  setNatureza(id);
                  setOffset(0);
                }}
                ariaLabel="Filtrar por tipo de transação"
                items={[
                  { id: "all", label: "Todos" },
                  { id: "ENTRADA", label: "Entradas" },
                  { id: "SAIDA", label: "Saídas" },
                ]}
              />

              <Button
                type="button"
                variant={filtersOpen || activeExtraFilters > 0 ? "secondary" : "outline"}
                size="default"
                onClick={() => setFiltersOpen((prev) => !prev)}
                aria-expanded={filtersOpen}
              >
                <SlidersHorizontal aria-hidden="true" className="h-3.5 w-3.5" />
                Filtros
                {activeExtraFilters > 0 && (
                  <span className="financial-figure rounded-full bg-brand-subtle px-1.5 py-0.2 text-[10px] font-semibold text-brand-subtle-foreground">
                    {activeExtraFilters}
                  </span>
                )}
              </Button>

              {hasAnyFilter && (
                <Button type="button" variant="ghost" size="default" onClick={resetFilters}>
                  <RotateCcw aria-hidden="true" className="h-3.5 w-3.5" />
                  Limpar
                </Button>
              )}
            </div>
          </div>

          {filtersOpen && (
            <div className="grid gap-3 rounded-xl border border-border bg-card p-3.5 shadow-xs sm:grid-cols-2 lg:grid-cols-4">
              <label className="space-y-1 text-xs font-medium text-muted-foreground">
                <span>Período inicial</span>
                <Input
                  type="date"
                  value={startDate}
                  onChange={(event) => {
                    setStartDate(event.target.value);
                    setOffset(0);
                  }}
                />
              </label>

              <label className="space-y-1 text-xs font-medium text-muted-foreground">
                <span>Período final</span>
                <Input
                  type="date"
                  value={endDate}
                  onChange={(event) => {
                    setEndDate(event.target.value);
                    setOffset(0);
                  }}
                />
              </label>

              <label className="space-y-1 text-xs font-medium text-muted-foreground">
                <span>Conta</span>
                <Select
                  value={selectedAccount ? accountKey(selectedAccount) : account}
                  onChange={(event) => {
                    setAccount(event.target.value);
                    setOffset(0);
                  }}
                >
                  <option value="all">Todas as contas</option>
                  {account !== "all" && !selectedAccount && (
                    <option value={account} disabled>
                      Conta indisponível
                    </option>
                  )}
                  {catalog.accounts.map((option) => (
                    <option key={accountKey(option)} value={accountKey(option)}>
                      {option.name} ({option.provider})
                    </option>
                  ))}
                </Select>
              </label>

              <label className="space-y-1 text-xs font-medium text-muted-foreground">
                <span>Categoria</span>
                <Select
                  value={category}
                  onChange={(event) => {
                    setCategory(event.target.value);
                    setOffset(0);
                  }}
                >
                  <option value="all">Todas as categorias</option>
                  {categoryOptions.map((cat) => (
                    <option key={cat.key} value={cat.value}>
                      {cat.label}
                    </option>
                  ))}
                </Select>
              </label>
            </div>
          )}
        </div>

        {detailError && (
          <StatePanel kind="error" compact description={detailError} />
        )}

        {/* Transactions Table */}
        <SurfaceCard as="section" aria-label="Tabela de transações" className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="border-b border-border bg-surface/75 text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                <tr>
                  <th className="px-4 py-2.5">Descrição</th>
                  <th className="hidden px-3 py-2.5 sm:table-cell">Categoria</th>
                  <th className="hidden px-3 py-2.5 sm:table-cell">Tipo</th>
                  <th className="hidden px-3 py-2.5 md:table-cell">Conta</th>
                  <th className="hidden px-3 py-2.5 sm:table-cell">Data</th>
                  <th className="px-4 py-2.5 text-right">Valor</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {loading ? (
                  <tr>
                    <td className="px-4 py-8 text-center text-sm text-muted-foreground" colSpan={6}>
                      Carregando extrato…
                    </td>
                  </tr>
                ) : transactions.length === 0 ? (
                  <tr>
                    <td className="px-4 py-8 text-center text-sm text-muted-foreground" colSpan={6}>
                      Nenhuma transação encontrada para os filtros selecionados.
                    </td>
                  </tr>
                ) : (
                  transactions.map((tx) => {
                    const categoryLabel =
                      tx.categoryDisplayName && tx.categoryDisplayName !== tx.category
                        ? tx.categoryDisplayName
                        : formatCategoryDisplay(tx.category);
                    const formattedDate = formatDateShort(tx.date);
                    const ec = tx.economic_classification;
                    const isPending = tx.governance_status === "PENDING";
                    const isEntrada = ec === "ENTRADA";
                    const isSaida = ec === "SAIDA";
                    const isIgnorar = ec === "IGNORAR";

                    const valueColorClass = isEntrada
                      ? "text-financial-positive"
                      : isSaida
                        ? "text-financial-negative"
                        : isPending
                          ? "text-warning-foreground"
                          : "text-muted-foreground";

                    const badgeTone = isEntrada
                      ? "positive"
                      : isSaida
                        ? "negative"
                        : isIgnorar
                          ? "neutral"
                          : "warning";

                    const badgeLabel = isEntrada
                      ? "Entrada"
                      : isSaida
                        ? "Saída"
                        : isIgnorar
                          ? "Ignorar"
                          : isPending
                            ? "Pendente"
                            : "—";

                    return (
                      <tr
                        key={tx.id}
                        className="group transition-colors hover:bg-surface/65"
                      >
                        <td className="max-w-[220px] px-4 py-3 sm:max-w-[260px]">
                          <button
                            type="button"
                            onClick={() => void openDetails(tx)}
                            disabled={openingDetail}
                            aria-label={`Editar transação ${tx.description}`}
                            className="flex max-w-full cursor-pointer items-center gap-2 rounded-sm text-left text-sm font-medium text-foreground transition-colors hover:text-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                          >
                            <span className="truncate">{tx.description}</span>
                            <Pencil
                              aria-hidden="true"
                              className="h-3 w-3 shrink-0 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100"
                            />
                          </button>
                          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground sm:hidden">
                            {categoryLabel && (
                              <span className="rounded border border-border-subtle bg-surface px-1.5 py-0.5 text-[10px] font-medium text-foreground/85">
                                {categoryLabel}
                              </span>
                            )}
                            <span className="financial-figure">{formattedDate}</span>
                            {isPending && <StatusBadge tone="warning">Pendente</StatusBadge>}
                          </div>
                          <p className="mt-0.5 hidden truncate text-xs text-muted-foreground sm:block md:hidden">
                            {tx.account}
                          </p>
                        </td>

                        <td className="hidden px-3 py-3 sm:table-cell">
                          {categoryLabel ? (
                            <span className="inline-flex rounded-md border border-border-subtle bg-surface px-2 py-0.5 text-xs font-medium text-foreground/85">
                              {categoryLabel}
                            </span>
                          ) : (
                            <span className="text-xs text-muted-foreground">—</span>
                          )}
                        </td>

                        <td className="hidden whitespace-nowrap px-3 py-3 sm:table-cell">
                          <StatusBadge tone={badgeTone}>{badgeLabel}</StatusBadge>
                        </td>

                        <td className="hidden whitespace-nowrap px-3 py-3 text-xs text-muted-foreground md:table-cell">
                          {tx.account}
                        </td>

                        <td className="financial-figure hidden whitespace-nowrap px-3 py-3 text-xs text-muted-foreground sm:table-cell">
                          {formattedDate}
                        </td>

                        <td className="px-4 py-3 text-right">
                          <div className={cn("financial-figure text-sm font-semibold", valueColorClass)}>
                            <span className="whitespace-nowrap">
                              {formatLedgerTransaction(tx.amount, tx.currency, tx.monetary)}
                            </span>
                            {tx.monetary?.source === "PIERRE_ACCOUNT_AMOUNT" && (
                              <details className="mt-1 min-w-28 text-left text-xs font-normal text-muted-foreground">
                                <summary className="cursor-pointer text-right">Origem do valor</summary>
                                <div>
                                  Original ({tx.monetary.original_currency}):{" "}
                                  {formatNativeTransaction(
                                    tx.monetary.original_amount,
                                    tx.monetary.original_currency,
                                  )}
                                </div>
                                <div>BRL informado pelo Pierre na moeda da conta</div>
                              </details>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* Clean Pagination Footer */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border bg-surface/50 px-4 py-3 text-xs text-muted-foreground">
            <span className="financial-figure">
              {total > 0
                ? `Mostrando ${rangeStart}–${rangeEnd} de ${total} · Página ${currentPage}${totalPages > 0 ? ` de ${totalPages}` : ""}`
                : "0 movimentações"}
            </span>

            <div className="flex items-center gap-1.5">
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  if (hasPreviousPage) setOffset((current) => Math.max(current - limit, 0));
                }}
                disabled={!hasPreviousPage || loading}
              >
                <ChevronLeft aria-hidden="true" className="h-3.5 w-3.5" />
                Anterior
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  if (hasNextPage) setOffset((current) => current + limit);
                }}
                disabled={!hasNextPage || loading}
              >
                Próxima
                <ChevronRight aria-hidden="true" className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        </SurfaceCard>
      </div>

      {detail && (
        <TransactionGovernanceModal
          key={`${detail.raw.provider}/${detail.raw.external_id}`}
          {...detail}
          catalog={catalog.categories}
          onClose={() => setDetail(null)}
          onSaved={reloadAfterEdit}
        />
      )}
    </PageLayout>
  );
}

export default function TransactionsPage() {
  return (
    <Suspense
      fallback={
        <div className="p-6 text-sm text-muted-foreground">Carregando extrato…</div>
      }
    >
      <TransactionsPageBody />
    </Suspense>
  );
}
