"use client";

import { useCallback, useEffect, useState } from "react";
import { Tag } from "lucide-react";
import { Button } from "@/components/ui/button";
import Link from "next/link";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError } from "@/lib/api";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";

type OwnedCategory = {
  provider: string; name: string; display_name: string; archived: boolean; revision: number;
};
type Event = { action: string; revision: number; display_name: string; archived: boolean; changed_at: string };

export function OwnCategoriesManager() {
  const { user, token, isLoading } = useAuth();
  const [rows, setRows] = useState<OwnedCategory[]>([]);
  const [name, setName] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [history, setHistory] = useState<Record<string, Event[]>>({});
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [pendingSchema, setPendingSchema] = useState(false);

  const load = useCallback(async () => {
    try {
      setRows(await requestLedgerFromAPI<OwnedCategory[]>("/categories/own"));
      setPendingSchema(false);
    } catch (error) {
      setPendingSchema(error instanceof APIRequestError && error.status === 503);
      setStatus(error instanceof APIRequestError && error.status === 503
        ? "Categorias próprias aguardam a migration desta instalação."
        : "Não foi possível consultar categorias próprias.");
    }
  }, []);
  useEffect(() => { if (user && token) void load(); }, [load, user, token]);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    try {
      await requestLedgerFromAPI("/categories/own", { method: "POST", body: JSON.stringify({ display_name: name }) });
      setName(""); setStatus("Categoria criada."); await load();
    } catch (error) {
      setStatus(error instanceof APIRequestError && error.status === 409
        ? "Já existe categoria própria com esse nome." : "Não foi possível criar a categoria.");
    } finally { setBusy(false); }
  }

  async function change(row: OwnedCategory, action: "rename" | "archive") {
    if (busy) return;
    setBusy(true);
    try {
      const archived = !row.archived;
      await requestLedgerFromAPI(`/categories/own/${row.name}${action === "archive" ? "/archive" : ""}`, {
        method: "PUT", body: JSON.stringify(action === "archive"
          ? { archived, expected_revision: row.revision }
          : { display_name: draft, expected_revision: row.revision }),
      });
      setEditing(null); setStatus(action === "rename" ? "Categoria renomeada." : archived ? "Categoria arquivada." : "Categoria reativada.");
      await load();
    } catch (error) {
      setStatus(error instanceof APIRequestError && error.status === 409
        ? "A categoria mudou em outra sessão ou o nome já existe. Recarregue."
        : "Não foi possível alterar a categoria.");
    } finally { setBusy(false); }
  }

  async function toggleHistory(key: string) {
    if (history[key]) { setHistory((old) => { const next = { ...old }; delete next[key]; return next; }); return; }
    try {
      const events = await requestLedgerFromAPI<Event[]>(`/categories/own/${key}/history`);
      setHistory((old) => ({ ...old, [key]: events }));
    } catch { setStatus("Não foi possível consultar as revisões."); }
  }

  if (isLoading) return <p role="status">Carregando categorias próprias…</p>;
  if (!user || !token) return <section className="rounded-xl border border-border bg-card p-4" aria-label="Categorias próprias">
    <h2 className="font-semibold">Categorias próprias</h2>
    <Button asChild variant="outline" className="mt-3"><Link href="/login">Entrar para gerir categorias</Link></Button>
  </section>;
  return <section className="space-y-4 rounded-xl border border-border bg-card p-4" aria-label="Categorias próprias">
    <h2 className="flex items-center gap-2 font-semibold"><Tag className="size-4" />Categorias próprias</h2>
    <p className="text-sm text-muted-foreground">Nomes podem mudar sem alterar os vínculos. Arquivar impede novos vínculos.</p>
    {status && <p role="status" className="text-sm text-muted-foreground">{status}</p>}
    {!pendingSchema && <form onSubmit={create} className="flex flex-wrap gap-2">
      <input aria-label="Nome da categoria própria" required maxLength={120} value={name}
        onChange={(event) => setName(event.target.value)} className="min-w-48 flex-1 rounded-lg border border-input bg-background px-3 py-2" />
      <Button type="submit" disabled={busy}>Criar categoria</Button>
    </form>}
    <ul className="space-y-2">{rows.map((row) => <li key={row.name} className="rounded-lg border border-border p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span>{row.display_name}{row.archived ? " · arquivada" : ""}</span>
        <div className="flex gap-2">
          <Button type="button" size="sm" variant="outline" onClick={() => { setEditing(row.name); setDraft(row.display_name); }}>Renomear</Button>
          <Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => void change(row, "archive")}>{row.archived ? "Reativar" : "Arquivar"}</Button>
          <Button type="button" size="sm" variant="outline" onClick={() => void toggleHistory(row.name)}>Revisões</Button>
        </div>
      </div>
      {editing === row.name && <form onSubmit={(event) => { event.preventDefault(); void change(row, "rename"); }} className="mt-2 flex gap-2">
        <input aria-label="Novo nome" required maxLength={120} value={draft} onChange={(event) => setDraft(event.target.value)}
          className="flex-1 rounded-lg border border-input bg-background px-3 py-2" />
        <Button type="submit" size="sm" disabled={busy}>Salvar</Button>
      </form>}
      {history[row.name] && <ul className="mt-2 border-t border-border pt-2 text-muted-foreground">
        {history[row.name].map((event) => <li key={event.revision}>#{event.revision} · {event.action} · {event.display_name} · {event.changed_at}</li>)}
      </ul>}
    </li>)}</ul>
  </section>;
}
