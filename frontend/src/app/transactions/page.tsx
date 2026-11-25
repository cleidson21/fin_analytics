"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import {
  ArrowDownRight,
  ArrowRightLeft,
  ArrowUpRight,
  Building2,
  CalendarRange,
  ChevronLeft,
  ChevronRight,
  Filter,
  Pencil,
  Scale,
  Search,
  SlidersHorizontal,
  TrendingUp,
  TrendingDown,
  AlertTriangle,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import { Button } from "@/components/ui/button";
import { PageLayout } from "@/components/layout/PageLayout";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import { formatBrlTotal, formatLedgerTransaction, formatNativeTransaction, INCOMPATIBLE_MONEY_NOTICE, PROVISIONAL_MONEY_NOTICE, type GovernanceMoneySummary, type LedgerMoney } from "@/lib/ledgerMoney";
import { getCurrentMonth, getMonthBounds } from "@/lib/period";
import { TransactionGovernanceModal, transactionGovernancePath, type GovernedTransaction, type TransactionDetail } from "@/components/governance/TransactionGovernanceModal";
import type { CategoryIdentity } from "@/components/governance/TransactionCustomizationFields";

interface Transaction {
  id: string;
  provider: string;
  externalId: string;
  date: string;
  description: string;
  category: string;
  natureza: string;
  subnatureza: string;
  account: string;
  amount: number | string | null;
  currency: string | null;
  monetary?: LedgerMoney;
  economic_classification?: string | null;
  governance_status?: string;
}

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

function TransactionsPageBody() {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();

  const fallbackMonth = getCurrentMonth();
  const fallbackMonthBounds = getMonthBounds(fallbackMonth);

  const [startDate, setStartDate] = useState(() => searchParams.get("startDate") ?? fallbackMonthBounds.startDate);
  const [endDate, setEndDate] = useState(() => searchParams.get("endDate") ?? fallbackMonthBounds.endDate);
  const [account, setAccount] = useState(() => searchParams.get("account") ?? "all");
  const [category, setCategory] = useState(() => searchParams.get("category") ?? "all");
  // Sanitiza o valor da URL: aceita apenas ENTRADA | SAIDA (rejeita valores legados como CREDIT/DEBIT)
  const [natureza, setNatureza] = useState(() => {
    const v = searchParams.get("natureza") ?? "all";
    return ["ENTRADA", "SAIDA", "all"].includes(v) ? v : "all";
  });
  const [limit] = useState(50);
  const [offset, setOffset] = useState(0);

  const [catalog, setCatalog] = useState<CatalogResponse>({
    accounts: [],
  });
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

  useEffect(() => {
    const timeout = setTimeout(() => {
      setQuerySearch(searchTerm.trim());
      setOffset(0);
    }, 220);
    return () => clearTimeout(timeout);
  }, [searchTerm]);

  // Governance KPIs — atualizados junto com loadData (período-preciso)
  const [govSummary, setGovSummary] = useState<GovernanceMoneySummary | null>(null);

  const currentPage = Math.floor(offset / limit) + 1;
  const hasPreviousPage = offset > 0;
  const hasNextPage = totalPages > 0 && currentPage < totalPages;
  const rangeStart = total > 0 ? offset + 1 : 0;
  const rangeEnd = total > 0 ? Math.min(offset + transactions.length, total) : 0;

  useEffect(() => {
    const nextParams = new URLSearchParams();

    nextParams.set("startDate", startDate);
    nextParams.set("endDate", endDate);

    if (account !== "all") {
      nextParams.set("account", account);
    }

    if (category !== "all") {
      nextParams.set("category", category);
    }

    if (natureza !== "all") {
      nextParams.set("natureza", natureza);
    }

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
          fetchFromAPI<LedgerAccount[]>("/accounts")
        ]);

        if (!active) {
          return;
        }

        const cats = categoriesResponse.status === "fulfilled" ? categoriesResponse.value : undefined;
          
        const accs = accountsResponse.status === "fulfilled" && accountsResponse.value 
          ? accountsResponse.value
          : [];

        setCatalog({
          categories: cats,
          accounts: accs,
        });
      } catch (err) {
        console.warn("[catalog fallback] Failed to load catalog data.", err);
      }
    }

    loadCatalog();

    return () => {
      active = false;
    };
  }, []);

  const exactAccount = catalog.accounts.find(item => accountKey(item) === account);
  const legacyMatches = catalog.accounts.filter(item => item.name === account);
  const selectedAccount = account !== "all"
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

        // Usa /governance/transactions que suporta todos os filtros
        const query = new URLSearchParams({
          start_date: startDate,
          end_date: endDate,
          page: String(Math.floor(offset / limit) + 1),
          page_size: String(limit),
        });

        if (accountId && accountProvider) {
          query.set("account_external_id", accountId);
          query.set("account_provider", accountProvider);
        }

        if (category !== "all") {
          query.set("effective_category", category);
        }
        if (querySearch) query.set("q", querySearch);

        // Filtro de tipo: ENTRADA | SAIDA mapeados para economic_classification
        if (natureza !== "all") {
          query.set("economic_classification", natureza);
        }

        const data = await fetchFromAPI<{ items: GovernedTransaction[]; total: number }>(
          `/governance/transactions?${query.toString()}`
        );

        if (!active) return;

        const items = data?.items || [];

        // Mapeia do formato { raw: {...}, governance: {...} } para Transaction
        const mappedItems = items.map((t) => ({
          id: `${t.raw?.provider}::${t.raw?.external_id}`,
          provider: t.raw.provider,
          externalId: t.raw.external_id,
          // Trunca para YYYY-MM-DD (descarta componente de hora se vier como DateTime)
          date: (t.raw?.date ?? "").slice(0, 10),
          description: t.customization?.effective_description ?? t.raw.description,
          category: t.customization ? t.customization.effective_category ?? "" : t.raw.category ?? "",
          natureza: t.governance?.economic_classification ?? "",
          subnatureza: t.raw?.type ?? "",
          // Preferência: account_name (nome legível), fallback para account_external_id
          account: t.raw?.account_name || t.raw?.account_external_id || "—",
          amount: t.raw?.amount ?? null,
          currency: t.raw?.currency ?? null,
          monetary: t.raw?.monetary,
          // campos extras para cor/filtro
          economic_classification: t.governance?.economic_classification ?? "",
          governance_status: t.governance?.governance_status ?? "PENDING",
        }));

        setTransactions(mappedItems);
        setTotal(data?.total ?? mappedItems.length);
        setTotalPages(Math.ceil((data?.total ?? mappedItems.length) / limit));

        // KPIs com os mesmos filtros da tabela — refletem exatamente o que está visível
        const summaryParams = new URLSearchParams(query);
        summaryParams.delete("page");
        summaryParams.delete("page_size");
        const summaryData = await fetchFromAPI<GovernanceMoneySummary>(
          `/governance/summary?${summaryParams.toString()}`
        );
        if (active) setGovSummary(summaryData);

        if (!data) {
          setError("Não foi possível carregar o extrato.");
        }
      } catch (err) {
        if (!active) return;
        console.error("[transactions] loadData error:", err);
        setTransactions([]);
        setTotal(0);
        setTotalPages(0);
        setGovSummary(null);
        setError(err instanceof Error ? err.message : "Falha ao carregar extrato");
      } finally {
        if (active) setLoading(false);
      }
    }

    loadData();

    return () => {
      active = false;
    };
  }, [account, accountId, accountProvider, category, endDate, limit, natureza, offset, querySearch, refresh, startDate]);

  const categoryOptions = useMemo(() => {
    const cats = [...(catalog.categories ?? []).map((item) => item.name), ...transactions.map((item) => item.category)];
    if (category !== "all") cats.push(category);
    return [...new Set(cats.filter(Boolean))].sort();
  }, [catalog.categories, category, transactions]);

  async function openDetails(tx: Transaction) {
    setOpeningDetail(true);
    setDetailError("");
    try {
      setDetail(await fetchFromAPI<TransactionDetail>(transactionGovernancePath(tx.provider, tx.externalId)));
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : "Não foi possível abrir a transação.");
    } finally {
      setOpeningDetail(false);
    }
  }

  function reloadAfterEdit() {
    setRefresh((value) => value + 1);
    if (!detail) return;
    const path = transactionGovernancePath(detail.raw.provider, detail.raw.external_id);
    void fetchFromAPI<TransactionDetail>(path).then((next) => {
      setDetail((current) => current && transactionGovernancePath(current.raw.provider, current.raw.external_id) === path ? next : current);
    }).catch(() => setDetailError("Não foi possível atualizar os detalhes. Reabra a transação para consultar o histórico."));
  }

  // Tipos simplificados: ENTRADA / SAIDA (mapeados de economic_classification)
  const DIRECTION_OPTIONS = [
    { value: "ENTRADA", label: "Entrada" },
    { value: "SAIDA",   label: "Saída"  },
  ];

  const goToPreviousPage = () => {
    if (!hasPreviousPage) {
      return;
    }

    setOffset((current) => Math.max(current - limit, 0));
  };

  const goToNextPage = () => {
    if (!hasNextPage) {
      return;
    }

    setOffset((current) => current + limit);
  };

  const handleStartDateChange = (value: string) => {
    setStartDate(value);
    setOffset(0);
  };

  const handleEndDateChange = (value: string) => {
    setEndDate(value);
    setOffset(0);
  };

  const handleAccountChange = (value: string) => {
    setAccount(value);
    setOffset(0);
  };

  const handleCategoryChange = (value: string) => {
    setCategory(value);
    setOffset(0);
  };

  const handleNaturezaChange = (value: string) => {
    setNatureza(value);
    setOffset(0);
  };

  if (error) return <PageLayout title="Transações"><p role="alert" className="p-4 text-sm text-red-400">{error}</p></PageLayout>;

  return (
    <PageLayout title="Transacoes" subtitle="Extrato classificado com filtros e indicadores de governanca." hideTitle={true}>

      {/* KPI strip — valores refletem o filtro ativo */}
      <div className="mb-6 rounded-3xl border border-white/10 bg-white/5 p-5 shadow-2xl shadow-black/20 backdrop-blur">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4 mb-4">
          <article className="rounded-3xl border border-emerald-500/20 bg-black/20 p-4">
            <p className="text-xs uppercase tracking-[0.2em] text-zinc-500">Entradas</p>
            <div className="mt-3 flex items-end justify-between gap-3">
              <p className="text-2xl font-semibold tracking-tight text-emerald-300">
                {loading || !govSummary ? "—" : formatBrlTotal(govSummary.total_entrada)}
              </p>
              <TrendingUp className="size-5 text-emerald-300" />
            </div>
          </article>
          <article className="rounded-3xl border border-rose-500/20 bg-black/20 p-4">
            <p className="text-xs uppercase tracking-[0.2em] text-zinc-500">Saídas</p>
            <div className="mt-3 flex items-end justify-between gap-3">
              <p className="text-2xl font-semibold tracking-tight text-rose-300">
                {loading || !govSummary ? "—" : formatBrlTotal(govSummary.total_saida)}
              </p>
              <TrendingDown className="size-5 text-rose-300" />
            </div>
          </article>
          <article className={`rounded-3xl border ${(govSummary?.resultado ?? 0) < 0 ? "border-rose-500/20" : "border-cyan-500/20"} bg-black/20 p-4`}>
            <p className="text-xs uppercase tracking-[0.2em] text-zinc-500">Resultado</p>
            <div className="mt-3 flex items-end justify-between gap-3">
              <p className={`text-2xl font-semibold tracking-tight ${(govSummary?.resultado ?? 0) < 0 ? "text-rose-300" : "text-cyan-300"}`}>
                {loading || !govSummary ? "—" : formatBrlTotal(govSummary.resultado)}
              </p>
              <Scale className="size-5 text-cyan-300" />
            </div>
          </article>
          <article className="rounded-3xl border border-amber-500/20 bg-black/20 p-4">
            <p className="text-xs uppercase tracking-[0.2em] text-zinc-500">Pendentes</p>
            <div className="mt-3 flex items-end justify-between gap-3">
              <p className="text-2xl font-semibold tracking-tight text-amber-300">
                {govSummary?.pending_count ?? 0}
              </p>
              <AlertTriangle className="size-5 text-amber-300" />
            </div>
          </article>
        </div>
        {!loading && govSummary?.provisional && <p role="status">{PROVISIONAL_MONEY_NOTICE}</p>}
        {!loading && govSummary?.currency_status === "INCOMPATIBLE_CURRENCY" && (
          <p role="status" className="mt-2 text-sm text-muted-foreground">{INCOMPATIBLE_MONEY_NOTICE}</p>
        )}
        {(govSummary?.pending_count ?? 0) > 0 && (
          <div className="flex items-center justify-between rounded-2xl border border-amber-500/20 bg-amber-500/5 px-4 py-3">
            <span className="text-xs text-amber-300">
              <strong>{govSummary!.pending_count}</strong> transações aguardam classificação em Governança
            </span>
            <Link href="/governance/classify" className="text-xs font-semibold text-amber-400 hover:text-amber-300 transition-colors">
              Classificar agora &rarr;
            </Link>
          </div>
        )}
      </div>

      <section className="rounded-3xl border border-white/10 bg-white/5 p-5 shadow-2xl shadow-black/20 backdrop-blur">
        {/* Linha de contagem + pesquisa */}
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between mb-5">
          <label className="flex flex-1 items-center gap-3 rounded-2xl border border-white/10 bg-black/20 px-4 py-3 text-zinc-400">
            <Search className="size-4" />
            <input
              value={searchTerm}
              maxLength={200}
              onChange={(event) => setSearchTerm(event.target.value)}
              placeholder="Pesquisar por descrição, categoria, conta..."
              className="w-full bg-transparent text-sm text-zinc-100 outline-none placeholder:text-zinc-500"
            />
          </label>
          <div className="flex items-center gap-3 rounded-2xl border border-white/10 bg-black/20 px-4 py-3 text-sm text-zinc-300 whitespace-nowrap">
            <ArrowRightLeft className="size-4 text-cyan-300" />
            <span>{transactions.length} movimentações</span>
          </div>
        </div>

        <div className="mt-3 grid gap-3 lg:grid-cols-2 xl:grid-cols-4">
          <label className="space-y-2 rounded-2xl border border-white/10 bg-black/20 px-4 py-3 text-sm text-zinc-400">
            <span className="flex items-center gap-2 text-xs uppercase tracking-[0.2em] text-zinc-500">
              <CalendarRange className="size-4" />
              Período inicial
            </span>
            <input
              type="date"
              value={startDate}
              onChange={(event) => handleStartDateChange(event.target.value)}
              className="w-full bg-transparent text-zinc-100 outline-none"
            />
          </label>

          <label className="space-y-2 rounded-2xl border border-white/10 bg-black/20 px-4 py-3 text-sm text-zinc-400">
            <span className="flex items-center gap-2 text-xs uppercase tracking-[0.2em] text-zinc-500">
              <CalendarRange className="size-4" />
              Período final
            </span>
            <input
              type="date"
              value={endDate}
              onChange={(event) => handleEndDateChange(event.target.value)}
              className="w-full bg-transparent text-zinc-100 outline-none"
            />
          </label>

          <label className="space-y-2 rounded-2xl border border-white/10 bg-black/20 px-4 py-3 text-sm text-zinc-400">
            <span className="text-xs uppercase tracking-[0.2em] text-zinc-500">Conta</span>
            <select
              value={selectedAccount ? accountKey(selectedAccount) : account}
              onChange={(event) => handleAccountChange(event.target.value)}
              className="w-full bg-transparent text-zinc-100 outline-none [&>option]:bg-zinc-950 [&>option]:text-zinc-100"
            >
              <option value="all">Todas as contas</option>
              {account !== "all" && !selectedAccount && <option value={account} disabled>Conta indisponível</option>}
              {catalog.accounts.map((option) => (
                <option key={accountKey(option)} value={accountKey(option)}>
                  {option.name} ({option.provider})
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-2 rounded-2xl border border-white/10 bg-black/20 px-4 py-3 text-sm text-zinc-400">
            <span className="text-xs uppercase tracking-[0.2em] text-zinc-500">Categoria</span>
            <select
              value={category}
              onChange={(event) => handleCategoryChange(event.target.value)}
              className="w-full bg-transparent text-zinc-100 outline-none [&>option]:bg-zinc-950 [&>option]:text-zinc-100"
            >
              <option value="all">Todas as categorias</option>
              {categoryOptions.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
          </label>
        </div>

        {/* Filtro Tipo - simplificado: Entrada / Saida */}
        <div className="mt-3 flex flex-wrap items-center gap-3 rounded-2xl border border-white/10 bg-black/20 px-4 py-3 text-sm text-zinc-400">
          <span className="text-xs uppercase tracking-[0.2em] text-zinc-500">Tipo</span>
          <button
            onClick={() => handleNaturezaChange("all")}
            className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
              natureza === "all" ? "bg-zinc-700 text-white" : "text-zinc-400 hover:text-zinc-200"
            }`}
          >
            Todos
          </button>
          <button
            onClick={() => handleNaturezaChange("ENTRADA")}
            className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
              natureza === "ENTRADA" ? "bg-emerald-900 text-emerald-300 border border-emerald-700" : "text-zinc-400 hover:text-emerald-400"
            }`}
          >
            Entrada
          </button>
          <button
            onClick={() => handleNaturezaChange("SAIDA")}
            className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
              natureza === "SAIDA" ? "bg-rose-900 text-rose-300 border border-rose-700" : "text-zinc-400 hover:text-rose-400"
            }`}
          >
            Saída
          </button>
          <div className="ml-auto flex items-center gap-2 text-xs text-zinc-500">
            <Filter className="size-3" />
            {transactions.length} resultado{transactions.length !== 1 ? "s" : ""}
          </div>
        </div>

        {detailError && <p role="alert" className="mt-3 text-sm text-destructive">{detailError}</p>}

        <div className="mt-4 overflow-hidden rounded-3xl border border-white/10">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-white/10 text-sm">
              <thead className="bg-black/25 text-left text-xs uppercase tracking-[0.18em] text-zinc-500">
                <tr>
                  <th className="px-4 py-3 w-[35%]">Descrição</th>
                  <th className="px-4 py-3 w-[20%]">Categoria</th>
                  <th className="px-4 py-3 w-[8%]">Tipo</th>
                  <th className="px-4 py-3 w-[15%]">Conta</th>
                  <th className="px-4 py-3 w-[12%]">Data</th>
                  <th className="px-4 py-3 w-[10%] text-right">Valor</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/10 bg-white/5">
                {loading ? (
                  <tr>
                    <td className="px-4 py-6 text-zinc-400" colSpan={5}>
                      A carregar extrato...
                    </td>
                  </tr>
                ) : transactions.length === 0 ? (
                  <tr>
                    <td className="px-4 py-6 text-zinc-400" colSpan={5}>
                      Nenhuma transação encontrada.
                    </td>
                  </tr>
                ) : (
                  transactions.map((tx) => {
                    // categoryLabel — formata para display
                    const categoryLabel = (tx.category ?? "")
                      .replace(/_/g, " ")
                      .toLowerCase()
                      .replace(/\b\w/g, (c) => c.toUpperCase());

                    // Formata data DD/MM/YY — guarda contra null/undefined
                    const rawDate = tx.date ?? "";
                    const dateParts = rawDate.split("-");
                    const formattedDate =
                      dateParts.length === 3
                        ? `${dateParts[2]}/${dateParts[1]}/${dateParts[0].slice(2)}`
                        : rawDate || "—";

                    // Cor/badge pela classification de governança
                    const ec = tx.economic_classification;
                    const isPending = tx.governance_status === "PENDING";
                    const isEntrada = ec === "ENTRADA";
                    const isSaida   = ec === "SAIDA";
                    const isIgnorar = ec === "IGNORAR";

                    const valueColorClass = isEntrada ? "text-[#4ecf98]"
                      : isSaida            ? "text-[#e97070]"
                      : isPending          ? "text-amber-400"
                      : "text-zinc-400";
                    const typeBadgeLabel = isEntrada ? "Entrada"
                      : isSaida  ? "Saída"
                      : isIgnorar ? "Ignorar"
                      : isPending ? "Pendente" : "—";
                    const typeBadgeCls = isEntrada
                      ? "bg-emerald-500/10 text-emerald-400 border border-emerald-700/30"
                      : isSaida
                      ? "bg-rose-500/10 text-rose-400 border border-rose-700/30"
                      : isIgnorar
                      ? "bg-zinc-500/10 text-zinc-400 border border-zinc-700/30"
                      : "bg-amber-500/10 text-amber-400 border border-amber-700/30";

                    return (
                      <tr key={tx.id} className="group transition-colors hover:bg-white/5">
                        {/* Descrição */}
                        <td className="px-4 py-4">
                          <button type="button" onClick={() => openDetails(tx)} disabled={openingDetail}
                            aria-label={`Editar transação ${tx.description}`}
                            className="flex max-w-xs items-center gap-2 rounded-sm text-left text-sm text-white hover:underline focus-visible:outline-2 focus-visible:outline-offset-2">
                            <Pencil aria-hidden="true" className="size-3 shrink-0" />
                            <span className="truncate">{tx.description}</span>
                          </button>
                          <p className="text-[11px] text-zinc-600 mt-0.5 truncate">{tx.subnatureza}</p>
                        </td>
                        {/* Categoria */}
                        <td className="px-4 py-4">
                          <span className="text-sm text-zinc-300">{categoryLabel || "—"}</span>
                        </td>
                        {/* Tipo badge compacto */}
                        <td className="px-4 py-4">
                          <span className={`inline-flex items-center text-[10px] font-semibold px-2 py-0.5 rounded-full ${typeBadgeCls}`}>
                            {typeBadgeLabel}
                          </span>
                        </td>
                        {/* Conta */}
                        <td className="px-4 py-4 text-sm text-neutral-500">{tx.account}</td>
                        {/* Data */}
                        <td className="px-4 py-4 text-sm text-neutral-500 whitespace-nowrap">{formattedDate}</td>
                        {/* Valor */}
                        <td className="px-4 py-4 text-right">
                          <span className={`text-sm font-medium ${valueColorClass}`}>
                            <span className="whitespace-nowrap">
                              {formatLedgerTransaction(tx.amount, tx.currency, tx.monetary)}
                            </span>
                            {tx.monetary?.source === "PIERRE_ACCOUNT_AMOUNT" && (
                              <details className="mt-1 min-w-28 text-xs font-normal text-muted-foreground">
                                <summary className="cursor-pointer">Origem do valor</summary>
                                <div>Original ({tx.monetary.original_currency}): {formatNativeTransaction(tx.monetary.original_amount, tx.monetary.original_currency)}</div>
                                <div>BRL informado pelo Pierre na moeda da conta</div>
                              </details>
                            )}
                          </span>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="mt-4 flex flex-col gap-3 rounded-3xl border border-white/10 bg-black/20 px-4 py-4 text-sm text-zinc-400 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-3">
            <span>{transactions.length} transações nesta página</span>
            <span className="text-zinc-600">|</span>
            <span>Página {currentPage}</span>
            <span className="text-zinc-600">|</span>
            <span>
              {rangeStart} a {rangeEnd}
            </span>
            <span className="text-zinc-600">|</span>
            <span>{total} no total</span>
          </div>

          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={goToPreviousPage} disabled={!hasPreviousPage || loading}>
              <ChevronLeft className="mr-2 size-4" />
              Anterior
            </Button>
            <Button variant="ghost" size="sm" onClick={goToNextPage} disabled={!hasNextPage || loading}>
              Próxima
              <ChevronRight className="ml-2 size-4" />
            </Button>
          </div>
        </div>
      </section>
      {detail && <TransactionGovernanceModal key={`${detail.raw.provider}/${detail.raw.external_id}`} {...detail}
        catalog={catalog.categories} onClose={() => setDetail(null)} onSaved={reloadAfterEdit} />}
    </PageLayout>
  );
}

export default function TransactionsPage() {
  return (
    <Suspense fallback={<div className="p-6 text-sm text-zinc-400">A carregar extrato...</div>}>
      <TransactionsPageBody />
    </Suspense>
  );
}
