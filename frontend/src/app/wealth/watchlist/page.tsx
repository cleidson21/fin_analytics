"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Plus, Star, Trash2 } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";

const markets = { B3: "B3", NASDAQ: "Nasdaq", NYSE: "NYSE", NYSE_ARCA: "NYSE Arca" };
type Market = keyof typeof markets;
type Entry = { market: Market; symbol: string };
type ListState =
  | { status: "loading" | "pending" | "error" }
  | { status: "ready"; entries: Entry[] };

const inputClass = "w-full rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50";

export default function WatchlistPage() {
  const { user, token, isLoading } = useAuth();
  return (
    <section className="mx-auto max-w-3xl space-y-5">
      <h1 className="flex items-center gap-2 text-2xl font-semibold">
        <Star className="size-5" aria-hidden="true" /> Watchlist
      </h1>
      {isLoading && <p role="status">Aguardando sessão…</p>}
      {user && token && <OwnedWatchlist key={token} />}
      {!isLoading && (!user || !token) && (
        <Button asChild><Link href="/login">Entrar para acessar a watchlist</Link></Button>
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
    const endpoint = adding ? "/watchlist" : `/watchlist/${entry.market}/${encodeURIComponent(entry.symbol)}`;
    try {
      await requestFromAPI<void>(endpoint, {
        method,
        signal,
        body: adding ? JSON.stringify(entry) : undefined,
      });
      if (adding) setSymbol("");
      setFeedback(adding ? "Ativo na lista." : "Ativo removido.");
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
      setMutationError("Informe um código de até 24 caracteres com letras, números, ponto ou hífen.");
      return;
    }
    void change({ market, symbol: normalized }, "PUT");
  }

  const visible = list.status === "ready" ? list.entries.filter(
    (entry) => (!filter || entry.market === filter) && entry.symbol.includes(search.trim().toUpperCase()),
  ) : [];

  return (
    <>
      {feedback && <p role="status" className="text-sm text-foreground">{feedback}</p>}
      {mutationError && <p role="alert" className="text-sm text-destructive">{mutationError}</p>}
      {list.status === "loading" && <p role="status" className="text-sm text-muted-foreground">Carregando watchlist…</p>}
      {(list.status === "pending" || list.status === "error") && (
        <div role="status" className="space-y-3 rounded-xl border border-border bg-card p-4">
          <p>{list.status === "pending" ? "A watchlist aguarda a atualização do banco desta instalação." : "Não foi possível carregar a watchlist."}</p>
          <Button variant="outline" onClick={reload}>Tentar novamente</Button>
        </div>
      )}
      {list.status === "ready" && (
        <>
          <form onSubmit={add} className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
            <label className="space-y-1.5 text-sm">
              <span>Código do ativo</span>
              <input className={inputClass} autoComplete="off" maxLength={24} required value={symbol} disabled={saving} onChange={(event) => setSymbol(event.target.value)} />
            </label>
            <label className="space-y-1.5 text-sm">
              <span>Mercado do ativo</span>
              <select className={inputClass} value={market} disabled={saving} onChange={(event) => setMarket(event.target.value as Market)}>
                {Object.entries(markets).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
              </select>
            </label>
            <Button type="submit" size="lg" disabled={saving}><Plus aria-hidden="true" /> Adicionar</Button>
          </form>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="space-y-1.5 text-sm">
              <span>Buscar código</span>
              <input type="search" className={inputClass} value={search} onChange={(event) => setSearch(event.target.value)} />
            </label>
            <label className="space-y-1.5 text-sm">
              <span>Filtrar mercado</span>
              <select className={inputClass} value={filter} onChange={(event) => setFilter(event.target.value as Market | "")}>
                <option value="">Todos os mercados</option>
                {Object.entries(markets).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
              </select>
            </label>
          </div>
          {visible.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {list.entries.length ? "Nenhum ativo corresponde à busca." : "Sua watchlist está vazia."}
            </p>
          ) : (
            <ul className="divide-y divide-border rounded-xl border border-border bg-card">
              {visible.map((entry) => (
                <li key={`${entry.market}:${entry.symbol}`} className="flex items-center justify-between gap-3 p-3">
                  <div className="min-w-0">
                    <p className="break-all font-medium">{entry.symbol}</p>
                    <p className="text-sm text-muted-foreground">{markets[entry.market]}</p>
                  </div>
                  <Button variant="outline" aria-label={`Remover ${entry.symbol} de ${markets[entry.market]}`} disabled={saving} onClick={() => void change(entry, "DELETE")}>
                    <Trash2 aria-hidden="true" /> Remover
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </>
  );
}
