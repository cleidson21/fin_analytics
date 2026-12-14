"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Archive, History, Pencil, Plus, RotateCcw, Tag } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError } from "@/lib/api";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";
import { formatBRDate } from "@/lib/planningLocale";

type OwnedCategory = {
  provider: string;
  name: string;
  display_name: string;
  archived: boolean;
  revision: number;
};

type RevisionEvent = {
  action: string;
  revision: number;
  display_name: string;
  archived: boolean;
  changed_at: string;
};

function safeDate(iso: string) {
  try {
    return formatBRDate(iso.slice(0, 10));
  } catch {
    return iso;
  }
}

export function OwnCategoriesManager() {
  const { user, token, isLoading } = useAuth();
  const [rows, setRows] = useState<OwnedCategory[]>([]);
  const [name, setName] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [history, setHistory] = useState<Record<string, RevisionEvent[]>>({});
  const [status, setStatus] = useState<{ tone: "neutral" | "positive" | "negative"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [pendingSchema, setPendingSchema] = useState(false);

  const load = useCallback(async () => {
    try {
      setRows(await requestLedgerFromAPI<OwnedCategory[]>("/categories/own"));
      setPendingSchema(false);
    } catch (error) {
      const is503 = error instanceof APIRequestError && error.status === 503;
      setPendingSchema(is503);
      setStatus({
        tone: "negative",
        text: is503
          ? "Categorias próprias aguardam a migration desta instalação."
          : "Não foi possível consultar categorias próprias.",
      });
    }
  }, []);

  useEffect(() => {
    if (user && token) void load();
  }, [load, user, token]);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setStatus(null);
    try {
      await requestLedgerFromAPI("/categories/own", {
        method: "POST",
        body: JSON.stringify({ display_name: name }),
      });
      setName("");
      setStatus({ tone: "positive", text: "Categoria criada." });
      await load();
    } catch (error) {
      setStatus({
        tone: "negative",
        text:
          error instanceof APIRequestError && error.status === 409
            ? "Já existe categoria própria com esse nome."
            : "Não foi possível criar a categoria.",
      });
    } finally {
      setBusy(false);
    }
  }

  async function change(row: OwnedCategory, action: "rename" | "archive") {
    if (busy) return;
    setBusy(true);
    setStatus(null);
    try {
      const archived = !row.archived;
      await requestLedgerFromAPI(
        `/categories/own/${row.name}${action === "archive" ? "/archive" : ""}`,
        {
          method: "PUT",
          body: JSON.stringify(
            action === "archive"
              ? { archived, expected_revision: row.revision }
              : { display_name: draft, expected_revision: row.revision },
          ),
        },
      );
      setEditing(null);
      setStatus({
        tone: "positive",
        text:
          action === "rename"
            ? "Categoria renomeada."
            : archived
              ? "Categoria arquivada."
              : "Categoria reativada.",
      });
      await load();
    } catch (error) {
      setStatus({
        tone: "negative",
        text:
          error instanceof APIRequestError && error.status === 409
            ? "A categoria mudou em outra sessão ou o nome já existe. Recarregue."
            : "Não foi possível alterar a categoria.",
      });
    } finally {
      setBusy(false);
    }
  }

  async function toggleHistory(key: string) {
    if (history[key]) {
      setHistory((old) => {
        const next = { ...old };
        delete next[key];
        return next;
      });
      return;
    }
    try {
      const events = await requestLedgerFromAPI<RevisionEvent[]>(`/categories/own/${key}/history`);
      setHistory((old) => ({ ...old, [key]: events }));
    } catch {
      setStatus({ tone: "negative", text: "Não foi possível consultar as revisões." });
    }
  }

  if (isLoading) {
    return <StatePanel kind="loading" description="Carregando categorias próprias…" />;
  }

  if (!user || !token) {
    return (
      <StatePanel
        kind="blocked"
        title="Categorias próprias"
        description="Faça login para criar, renomear ou arquivar suas categorias."
        action={
          <Button asChild variant="outline">
            <Link href="/login">Entrar para gerir categorias</Link>
          </Button>
        }
      />
    );
  }

  return (
    <section aria-label="Categorias próprias" className="space-y-4">
      {/* Create bar */}
      <SurfaceCard as="div" className="p-4 sm:p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
              <Tag aria-hidden="true" className="h-4 w-4 text-brand" />
              Categorias próprias
            </h2>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Renomear mantém vínculos existentes; arquivar impede novos vínculos sem apagar o histórico.
            </p>
          </div>
          {status && (
            <div role="status">
              <StatusBadge tone={status.tone === "positive" ? "positive" : status.tone === "negative" ? "negative" : "neutral"}>
                {status.text}
              </StatusBadge>
            </div>
          )}
        </div>

        {!pendingSchema && (
          <form onSubmit={create} className="flex flex-col gap-2 sm:flex-row">
            <Input
              aria-label="Nome da categoria própria"
              required
              maxLength={120}
              placeholder="Ex.: Educação continuada, Viagens…"
              value={name}
              onChange={(event) => setName(event.target.value)}
              className="flex-1"
            />
            <Button type="submit" disabled={busy}>
              <Plus aria-hidden="true" className="h-4 w-4" />
              Criar categoria
            </Button>
          </form>
        )}
      </SurfaceCard>

      {/* Category list */}
      {rows.length === 0 ? (
        <StatePanel
          kind="empty"
          title="Nenhuma categoria própria cadastrada"
          description="Crie categorias personalizadas acima para organizar suas despesas e limites."
        />
      ) : (
        <SurfaceCard as="div" className="overflow-hidden">
          <ul className="divide-y divide-border-subtle">
            {rows.map((row) => (
              <li key={row.name} className="px-4 py-3.5 sm:px-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span className="truncate text-sm font-semibold text-foreground">
                      {row.display_name}
                    </span>
                    <StatusBadge tone={row.archived ? "neutral" : "brand"}>
                      {row.archived ? "Arquivada" : "Ativa"}
                    </StatusBadge>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setEditing(editing === row.name ? null : row.name);
                        setDraft(row.display_name);
                      }}
                    >
                      <Pencil aria-hidden="true" className="h-3.5 w-3.5" />
                      Renomear
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={busy}
                      onClick={() => void change(row, "archive")}
                    >
                      {row.archived ? (
                        <>
                          <RotateCcw aria-hidden="true" className="h-3.5 w-3.5" />
                          Reativar
                        </>
                      ) : (
                        <>
                          <Archive aria-hidden="true" className="h-3.5 w-3.5" />
                          Arquivar
                        </>
                      )}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => void toggleHistory(row.name)}
                    >
                      <History aria-hidden="true" className="h-3.5 w-3.5" />
                      Revisões
                    </Button>
                  </div>
                </div>

                {editing === row.name && (
                  <form
                    onSubmit={(event) => {
                      event.preventDefault();
                      void change(row, "rename");
                    }}
                    className="mt-3 flex flex-col gap-2 sm:flex-row"
                  >
                    <Input
                      aria-label="Novo nome"
                      required
                      maxLength={120}
                      value={draft}
                      onChange={(event) => setDraft(event.target.value)}
                      className="flex-1"
                    />
                    <div className="flex items-center gap-2">
                      <Button type="submit" size="sm" disabled={busy}>
                        Salvar
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => setEditing(null)}
                      >
                        Cancelar
                      </Button>
                    </div>
                  </form>
                )}

                {history[row.name] && (
                  <div className="mt-3 rounded-lg border border-border-subtle bg-surface/65 p-3">
                    <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                      Histórico de revisões
                    </p>
                    <ul className="space-y-1 text-xs text-muted-foreground">
                      {history[row.name].map((ev) => (
                        <li key={ev.revision} className="financial-figure">
                          #{ev.revision} · {ev.action} · {ev.display_name} · {safeDate(ev.changed_at)}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </SurfaceCard>
      )}
    </section>
  );
}
