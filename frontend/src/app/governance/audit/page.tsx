"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Clock, Eye, History, RefreshCcw, Search, X } from "lucide-react";

import { GovernanceSubNav } from "@/components/governance/GovernanceSubNav";
import { customizationSummary } from "@/components/governance/TransactionGovernanceModal";
import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { Input } from "@/components/ui/Field";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { SlideOverDrawer } from "@/components/ui/SlideOverDrawer";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { formatBrDateTime } from "@/lib/formatters";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";

interface AuditEvent {
  id: number;
  provider: string;
  external_id: string;
  transaction_description?: string | null;
  action: string;
  changed_at: string;
  reason: string | null;
  before_json: Record<string, unknown> | null;
  after_json: Record<string, unknown> | null;
}

const AUDIT_PAGE_SIZE = 50;

type ActionFilter =
  | "ALL"
  | "CREATE_CLASSIFICATION"
  | "UPDATE_CLASSIFICATION"
  | "ROLLBACK"
  | "UPDATE_CUSTOMIZATION";

const ACTION_META: Record<string, { label: string; tone: StatusTone }> = {
  CREATE_CLASSIFICATION: { label: "Classificado", tone: "positive" },
  UPDATE_CLASSIFICATION: { label: "Atualizado", tone: "info" },
  ROLLBACK: { label: "Rollback", tone: "warning" },
  UPDATE_CUSTOMIZATION: { label: "Personalização", tone: "neutral" },
};

function renderClassificationState(json: Record<string, unknown> | null): string {
  if (!json) return "—";
  const cls = json.economic_classification as string | undefined;
  const status = json.governance_status as string | undefined;
  if (cls === "ENTRADA") return "Entrada";
  if (cls === "SAIDA") return "Saída";
  if (cls === "IGNORAR") return "Ignorar";
  if (status === "PENDING") return "Pendente";
  return cls || status || "—";
}

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<ActionFilter>("ALL");
  const [externalIdInput, setExternalIdInput] = useState("");
  const [externalIdFilter, setExternalIdFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [selectedEvent, setSelectedEvent] = useState<AuditEvent | null>(null);

  useEffect(() => {
    const request = new AbortController();
    const params = new URLSearchParams({ limit: String(AUDIT_PAGE_SIZE) });
    if (offset > 0) params.set("offset", String(offset));
    if (filter !== "ALL") params.set("action", filter);
    if (externalIdFilter) params.set("external_id", externalIdFilter);

    void fetchFromAPI<AuditEvent[]>(`/governance/audit-log?${params.toString()}`, {
      signal: request.signal,
    })
      .then((data) => {
        if (!request.signal.aborted) setEvents(data);
      })
      .catch((err) => {
        if (request.signal.aborted) return;
        setEvents([]);
        setError(err instanceof Error ? err.message : "Falha ao carregar auditoria");
      })
      .finally(() => {
        if (!request.signal.aborted) setLoading(false);
      });
    return () => request.abort();
  }, [filter, externalIdFilter, offset, reload]);

  function handleFilter(f: ActionFilter) {
    setLoading(true);
    setError(null);
    setFilter(f);
    setOffset(0);
    setReload((value) => value + 1);
  }

  function handleApplyExternalId(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setExternalIdFilter(externalIdInput.trim());
    setOffset(0);
    setReload((value) => value + 1);
  }

  function handleClearExternalId() {
    setExternalIdInput("");
    if (externalIdFilter) {
      setLoading(true);
      setError(null);
      setExternalIdFilter("");
      setOffset(0);
      setReload((value) => value + 1);
    }
  }

  return (
    <PageLayout title="Auditoria" hideTitle>
      <h1 className="sr-only">Auditoria de Governança</h1>
      <GovernanceSubNav group="quality" />

      <div className="space-y-5">
        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted-foreground">
              Histórico imutável de classificações, personalizações e rollbacks
            </span>
            <ContextualHelp
              label="Sobre a trilha de auditoria"
              variant="popover"
              icon="info"
              title="Rastreabilidade imutável"
            >
              <p>
                Cada decisão manual na fila de classificação gera um registro com estado anterior,
                novo estado, motivo e carimbo temporal. A listagem é exibida em blocos de{" "}
                {AUDIT_PAGE_SIZE} eventos por página.
              </p>
            </ContextualHelp>
          </div>

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => handleFilter(filter)}
            disabled={loading}
          >
            <RefreshCcw
              aria-hidden="true"
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            />
            Atualizar
          </Button>
        </div>

        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <SegmentedTabs
            activeId={filter}
            onChange={(id) => handleFilter(id as ActionFilter)}
            ariaLabel="Filtrar eventos de auditoria por ação"
            items={[
              { id: "ALL", label: "Todos" },
              { id: "CREATE_CLASSIFICATION", label: "Classificados" },
              { id: "UPDATE_CLASSIFICATION", label: "Atualizados" },
              { id: "ROLLBACK", label: "Rollbacks" },
              { id: "UPDATE_CUSTOMIZATION", label: "Personalizações" },
            ]}
          />

          <form onSubmit={handleApplyExternalId} className="flex items-center gap-2">
            <div className="relative min-w-[200px] sm:w-64">
              <Search
                aria-hidden="true"
                className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
              />
              <Input
                type="text"
                value={externalIdInput}
                onChange={(e) => setExternalIdInput(e.target.value)}
                placeholder="ID externo da transação…"
                aria-label="Filtrar por external_id da transação"
                className="pl-8 pr-8"
              />
              {externalIdInput && (
                <button
                  type="button"
                  onClick={handleClearExternalId}
                  aria-label="Limpar filtro de ID externo"
                  className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
            <Button type="submit" variant="outline" size="sm" disabled={loading}>
              Filtrar
            </Button>
          </form>
        </div>

        {error && (
          <StatePanel
            kind="error"
            title="Auditoria indisponível"
            description={error}
            action={
              <Button type="button" variant="outline" size="sm" onClick={() => handleFilter(filter)}>
                Tentar novamente
              </Button>
            }
          />
        )}

        {!error && (
          <SurfaceCard as="section" aria-label="Tabela de eventos de auditoria" className="overflow-hidden">
            {loading ? (
              <div className="px-5 py-12 text-center text-xs text-muted-foreground">
                Carregando eventos…
              </div>
            ) : events.length === 0 ? (
              <div className="p-5">
                <StatePanel
                  kind="empty"
                  compact
                  title="Nenhum evento de governança encontrado"
                  description="Classifique transações na fila de revisão para iniciar o registro de auditoria."
                  action={
                    <Button asChild variant="outline" size="sm">
                      <Link href="/governance/classify">Ir para Revisão</Link>
                    </Button>
                  }
                />
              </div>
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                      <tr>
                        <th className="px-4 py-3 font-semibold">Data / Hora</th>
                        <th className="px-4 py-3 font-semibold">Ação</th>
                        <th className="px-4 py-3 font-semibold">Transação</th>
                        <th className="px-4 py-3 font-semibold">Antes → Depois</th>
                        <th className="px-4 py-3 font-semibold">Motivo</th>
                        <th className="px-4 py-3 text-right font-semibold">Detalhes</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {events.map((ev) => {
                        const meta = ACTION_META[ev.action] ?? {
                          label: ev.action,
                          tone: "neutral" as StatusTone,
                        };
                        const beforeStr =
                          ev.action === "UPDATE_CUSTOMIZATION"
                            ? customizationSummary(ev.before_json)
                            : renderClassificationState(ev.before_json);
                        const afterStr =
                          ev.action === "UPDATE_CUSTOMIZATION"
                            ? customizationSummary(ev.after_json)
                            : renderClassificationState(ev.after_json);
                        const description =
                          ev.transaction_description ||
                          (ev.after_json?.description as string) ||
                          (ev.before_json?.description as string) ||
                          ev.external_id;

                        return (
                          <tr key={ev.id} className="transition-colors hover:bg-surface/60">
                            <td className="financial-figure whitespace-nowrap px-4 py-3 text-muted-foreground">
                              <span className="inline-flex items-center gap-1.5">
                                <Clock className="h-3 w-3" aria-hidden="true" />
                                {formatBrDateTime(ev.changed_at)}
                              </span>
                            </td>
                            <td className="whitespace-nowrap px-4 py-3">
                              <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                            </td>
                            <td className="max-w-[220px] px-4 py-3">
                              <p className="truncate font-medium text-foreground">{description}</p>
                              <p className="truncate font-mono text-[10px] text-muted-foreground">
                                {ev.provider}
                              </p>
                            </td>
                            <td className="max-w-[240px] px-4 py-3 text-foreground">
                              <span className="text-muted-foreground">{beforeStr}</span>
                              <span className="mx-1.5 text-muted-foreground">→</span>
                              <span className="font-medium">{afterStr}</span>
                            </td>
                            <td className="max-w-[160px] px-4 py-3 text-muted-foreground">
                              <span className="block truncate">{ev.reason || "—"}</span>
                            </td>
                            <td className="whitespace-nowrap px-4 py-3 text-right">
                              <div className="inline-flex items-center gap-1.5">
                                <Button
                                  type="button"
                                  variant="ghost"
                                  size="sm"
                                  aria-label={`Ver evidência do evento ${ev.id}`}
                                  onClick={() => setSelectedEvent(ev)}
                                >
                                  <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                                </Button>
                                <Button asChild variant="outline" size="sm">
                                  <Link
                                    href={`/governance/classify?provider=${encodeURIComponent(ev.provider)}&external_id=${encodeURIComponent(ev.external_id)}`}
                                    title="Abrir transação na revisão"
                                  >
                                    <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                                  </Link>
                                </Button>
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle bg-surface/40 px-4 py-2.5 text-xs text-muted-foreground">
                  <div className="flex items-center gap-2">
                    <History className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>
                      {events.length} evento{events.length !== 1 ? "s" : ""} nesta página
                      {offset > 0 ? ` · a partir do #${offset + 1}` : ""}
                    </span>
                  </div>
                  {(offset > 0 || events.length >= AUDIT_PAGE_SIZE) && (
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={offset === 0 || loading}
                        onClick={() => {
                          setLoading(true);
                          setOffset((prev) => Math.max(0, prev - AUDIT_PAGE_SIZE));
                        }}
                      >
                        Anterior
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={events.length < AUDIT_PAGE_SIZE || loading}
                        onClick={() => {
                          setLoading(true);
                          setOffset((prev) => prev + AUDIT_PAGE_SIZE);
                        }}
                      >
                        Próxima
                      </Button>
                    </div>
                  )}
                </div>
              </>
            )}
          </SurfaceCard>
        )}
      </div>

      {/* Technical Before/After Payload Drawer */}
      <SlideOverDrawer
        open={Boolean(selectedEvent)}
        onOpenChange={(open) => {
          if (!open) setSelectedEvent(null);
        }}
        title={selectedEvent ? `Evento #${selectedEvent.id}` : "Detalhes do evento"}
        subtitle={
          selectedEvent
            ? `${formatBrDateTime(selectedEvent.changed_at)} · ${selectedEvent.provider} / ${selectedEvent.external_id}`
            : undefined
        }
      >
        {selectedEvent && (
          <div className="space-y-4 text-xs">
            <div className="rounded-lg border border-border-subtle bg-surface/50 p-3.5 space-y-1.5">
              <p className="font-semibold text-foreground">Resumo</p>
              <p className="text-muted-foreground">
                Ação: <strong className="text-foreground">{selectedEvent.action}</strong>
              </p>
              <p className="text-muted-foreground">
                Motivo: <strong className="text-foreground">{selectedEvent.reason || "Não informado"}</strong>
              </p>
            </div>

            <div className="space-y-1.5">
              <p className="font-semibold text-foreground">Estado anterior (JSON)</p>
              <pre className="overflow-x-auto rounded-lg border border-border-subtle bg-surface p-3 font-mono text-[11px] text-foreground">
                {JSON.stringify(selectedEvent.before_json, null, 2)}
              </pre>
            </div>

            <div className="space-y-1.5">
              <p className="font-semibold text-foreground">Novo estado (JSON)</p>
              <pre className="overflow-x-auto rounded-lg border border-border-subtle bg-surface p-3 font-mono text-[11px] text-foreground">
                {JSON.stringify(selectedEvent.after_json, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </SlideOverDrawer>
    </PageLayout>
  );
}
