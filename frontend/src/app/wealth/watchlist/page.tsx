"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowUpRight, Plus, Search, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import { buildPublicAssetHref } from "@/lib/publicAsset";

const MARKETS = { B3: "B3", NASDAQ: "Nasdaq", NYSE: "NYSE", NYSE_ARCA: "NYSE Arca" };
type Market = keyof typeof MARKETS;
type Entry = { market: Market; symbol: string };
type ListState =
  | { status: "loading" | "pending" | "error" }
  | { status: "ready"; entries: Entry[] };

export default function WatchlistPage() {
  const { user, token, isLoading } = useAuth();
  return (
    <section className="mx-auto max-w-4xl space-y-5">
      <h1 className="sr-only">Acompanhamento</h1>

      {isLoading && (
        <p role="status" className="text-sm text-muted-foreground">
          Aguardando sessão…
        </p>
      )}
      {user && token && <OwnedWatchlist key={token} />}
      {!isLoading && (!user || !token) && (
        <StatePanel
          kind="blocked"
          title="Sessão necessária"
          description="Entre na sua conta para gerenciar sua lista de acompanhamento."
          action={
            <Button asChild size="sm">
              <Link href="/login">Entrar para acessar acompanhamento</Link>
            </Button>
          }
        />
      )}
    </section>
  );
}

function OwnedWatchlist() {
  const [list, setList] = useState<ListState>({ status: "loading" });
  const [revision, setRevision] = useState(0);
  const [symbol, setSymbol] = useState("");
  const [market, setMarket] = useState<Market>("B3");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<Market | "">("");
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [mutationError, setMutationError] = useState("");
  const request = useRef<AbortController | null>(null);
  const writing = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    request.current = controller;
    requestFromAPI<Entry[]>("/watchlist", { signal: controller.signal }).then(
      (entries) => setList({ status: "ready", entries }),
      (error: unknown) => {
        if (controller.signal.aborted) return;
        const pending = error instanceof APIRequestError && error.code === "WATCHLIST_SCHEMA_PENDING";
        setList({ status: pending ? "pending" : "error" });
      },
    );
    return () => controller.abort();
  }, [revision]);

  function reload() {
    setList({ status: "loading" });
    setRevision((value) => value + 1);
  }

  async function change(entry: Entry, method: "PUT" | "DELETE") {
    const signal = request.current?.signal;
    if (!signal || signal.aborted || writing.current) return;
    writing.current = true;
    setSaving(true);
    setFeedback("");
    setMutationError("");
    const adding = method === "PUT";
    const endpoint = adding
      ? "/watchlist"
      : `/watchlist/${entry.market}/${encodeURIComponent(entry.symbol)}`;
    try {
      await requestFromAPI<void>(endpoint, {
        method,
        signal,
        body: adding ? JSON.stringify(entry) : undefined,
      });
      if (adding) setSymbol("");
      setFeedback(adding ? "Ativo adicionado à lista." : "Ativo removido.");
      reload();
    } catch {
      if (!signal.aborted) setMutationError("Não foi possível atualizar a lista. Tente novamente.");
    } finally {
      writing.current = false;
      if (!signal.aborted) setSaving(false);
    }
  }

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = symbol.trim().toUpperCase();
    setFeedback("");
    if (!/^[A-Z0-9][A-Z0-9.-]{0,23}$/.test(normalized)) {
      setMutationError(
        "Informe um código de até 24 caracteres com letras, números, ponto ou hífen.",
      );
      return;
    }
    void change({ market, symbol: normalized }, "PUT");
  }

  const visible =
    list.status === "ready"
      ? list.entries.filter(
          (entry) =>
            (!filter || entry.market === filter) &&
            entry.symbol.includes(search.trim().toUpperCase()),
        )
      : [];

  return (
    <div className="space-y-5">
      {feedback && (
        <p role="status" className="text-xs font-medium text-financial-positive">
          {feedback}
        </p>
      )}
      {mutationError && (
        <p role="alert" className="text-xs font-medium text-destructive">
          {mutationError}
        </p>
      )}

      {list.status === "loading" && (
        <div role="status" className="space-y-3">
          <p className="sr-only">Carregando lista de acompanhamento…</p>
          <div className="h-24 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
          <div className="h-44 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
        </div>
      )}

      {(list.status === "pending" || list.status === "error") && (
        <StatePanel
          kind={list.status === "pending" ? "unavailable" : "error"}
          title={
            list.status === "pending"
              ? "Acompanhamento aguardando ativação"
              : "Lista de acompanhamento indisponível"
          }
          description={
            list.status === "pending"
              ? "A lista de acompanhamento aguarda a atualização do banco desta instalação."
              : "Não foi possível carregar sua lista de acompanhamento."
          }
          action={
            <Button variant="outline" size="sm" onClick={reload}>
              Tentar novamente
            </Button>
          }
        />
      )}

      {list.status === "ready" && (
        <>
          <SurfaceCard as="section" aria-label="Adicionar ativo ao acompanhamento">
            <SurfaceCardHeader>
              <div className="flex items-center gap-1.5">
                <SurfaceCardEyebrow>Adicionar ativo</SurfaceCardEyebrow>
                <ContextualHelp
                  variant="tooltip"
                  label="Sobre a lista de acompanhamento"
                >
                  <p>
                    Ativos salvos aqui ficam disponíveis para consulta sob demanda no Radar e no
                    comparador em Explorar.
                  </p>
                </ContextualHelp>
              </div>
              <StatusBadge tone="neutral">{list.entries.length} na lista</StatusBadge>
            </SurfaceCardHeader>
            <SurfaceCardContent>
              <form
                onSubmit={add}
                className="grid grid-cols-1 gap-3 sm:grid-cols-[1.2fr_1fr_auto] sm:items-end"
              >
                <div>
                  <FieldLabel htmlFor="watchlist-symbol">Código do ativo</FieldLabel>
                  <Input
                    id="watchlist-symbol"
                    autoComplete="off"
                    maxLength={24}
                    required
                    placeholder="Ex.: PETR4, AAPL"
                    value={symbol}
                    disabled={saving}
                    onChange={(event) => setSymbol(event.target.value)}
                  />
                </div>
                <div>
                  <FieldLabel htmlFor="watchlist-market">Mercado do ativo</FieldLabel>
                  <Select
                    id="watchlist-market"
                    value={market}
                    disabled={saving}
                    onChange={(event) => setMarket(event.target.value as Market)}
                  >
                    {Object.entries(MARKETS).map(([code, label]) => (
                      <option key={code} value={code}>
                        {label}
                      </option>
                    ))}
                  </Select>
                </div>
                <Button type="submit" disabled={saving} className="h-9">
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Adicionar
                </Button>
              </form>
            </SurfaceCardContent>
          </SurfaceCard>

          <SurfaceCard as="section" aria-label="Ativos acompanhados" className="overflow-hidden">
            <div className="grid grid-cols-1 gap-3 border-b border-border p-4 sm:grid-cols-2">
              <div>
                <FieldLabel htmlFor="watchlist-search">Buscar código</FieldLabel>
                <div className="relative">
                  <Search
                    aria-hidden="true"
                    className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
                  />
                  <Input
                    id="watchlist-search"
                    type="search"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Filtrar por código…"
                    className="pl-8"
                  />
                </div>
              </div>
              <div>
                <FieldLabel htmlFor="watchlist-filter-market">Filtrar mercado</FieldLabel>
                <Select
                  id="watchlist-filter-market"
                  value={filter}
                  onChange={(event) => setFilter(event.target.value as Market | "")}
                >
                  <option value="">Todos os mercados</option>
                  {Object.entries(MARKETS).map(([code, label]) => (
                    <option key={code} value={code}>
                      {label}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            {visible.length === 0 ? (
              <div className="p-6 text-center text-xs text-muted-foreground">
                {list.entries.length
                  ? "Nenhum ativo corresponde à busca."
                  : "Sua lista de acompanhamento está vazia."}
              </div>
            ) : (
              <ul className="divide-y divide-border-subtle">
                {visible.map((entry) => (
                  <li
                    key={`${entry.market}:${entry.symbol}`}
                    className="flex items-center justify-between gap-3 px-4 py-3 transition-colors hover:bg-surface/60"
                  >
                    <div className="flex min-w-0 items-center gap-2.5">
                      <span className="break-all text-sm font-semibold text-foreground">
                        {entry.symbol}
                      </span>
                      <StatusBadge tone="neutral">{MARKETS[entry.market]}</StatusBadge>
                    </div>
                    <div className="flex items-center gap-2">
                      {entry.market === "B3" && (
                        <Button asChild variant="ghost" size="sm">
                          <Link href={buildPublicAssetHref(entry.market, entry.symbol)}>
                            Ver mercado
                            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                          </Link>
                        </Button>
                      )}
                      <Button
                        variant="outline"
                        size="sm"
                        aria-label={`Remover ${entry.symbol} de ${MARKETS[entry.market]}`}
                        disabled={saving}
                        onClick={() => void change(entry, "DELETE")}
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Remover
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </SurfaceCard>
        </>
      )}
    </div>
  );
}
