"use client";

import { useEffect, useRef, useState } from "react";
import { Dialog } from "radix-ui";
import { Loader2, RotateCcw, Save, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { FieldLabel, Input, Textarea } from "@/components/ui/Field";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { APIRequestError } from "@/lib/api";
import { formatBrDate, formatBrDateTime, translateTransactionStatus } from "@/lib/formatters";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import { formatLedgerTransaction, formatNativeTransaction, type LedgerMoney } from "@/lib/ledgerMoney";
import { cn } from "@/lib/utils";
import {
  TransactionCustomizationFields,
  type CategoryIdentity,
  type TransactionCustomization,
} from "./TransactionCustomizationFields";

export interface RawData {
  monetary?: LedgerMoney;
  provider: string;
  external_id: string;
  account_external_id: string;
  account_name?: string | null;
  description: string;
  original_description?: string;
  category?: string;
  original_category?: string;
  amount: number;
  currency: string | null;
  date: string;
  status: string;
  type: string;
  merchant_name?: string;
  receiver_name?: string;
  payer_name?: string;
}

export interface GovernanceData {
  governance_status: "PENDING" | "CLASSIFIED";
  economic_classification?: "ENTRADA" | "SAIDA" | "IGNORAR" | null;
  investment_name?: string | null;
  notes?: string | null;
  governed_at?: string | null;
}

export interface AuditEvent {
  id: number;
  action: "CREATE_CLASSIFICATION" | "UPDATE_CLASSIFICATION" | "ROLLBACK" | "UPDATE_CUSTOMIZATION";
  before_json?: Record<string, unknown> | null;
  after_json?: Record<string, unknown> | null;
  changed_at: string;
  changed_by?: string | null;
  reason?: string | null;
}

export interface GovernedTransaction {
  raw: RawData;
  governance: GovernanceData;
  customization?: TransactionCustomization;
}

export interface TransactionDetail extends GovernedTransaction {
  history: AuditEvent[];
  history_available?: boolean;
}

interface Props extends TransactionDetail {
  catalog?: CategoryIdentity[];
  onClose: () => void;
  onSaved: (options?: { closed?: boolean }) => void;
}

export function transactionGovernancePath(provider: string, externalId: string) {
  return `/governance/transactions/${encodeURIComponent(provider)}/${encodeURIComponent(externalId)}`;
}

const ACTION_META: Record<string, { label: string; tone: StatusTone }> = {
  CREATE_CLASSIFICATION: { label: "Classificado", tone: "positive" },
  UPDATE_CLASSIFICATION: { label: "Alterado", tone: "warning" },
  ROLLBACK: { label: "Rollback", tone: "info" },
  UPDATE_CUSTOMIZATION: { label: "Personalização", tone: "neutral" },
};

function classificationSummary(json: Record<string, unknown> | null | undefined) {
  if (!json) return "—";
  const cls = json.economic_classification as string | null;
  const inv = json.investment_name as string | null;
  const st = json.governance_status as string;
  if (st === "PENDING") return "Pendente";
  if (!cls) return "—";
  const label = cls === "SAIDA" ? "Saída" : cls === "ENTRADA" ? "Entrada" : cls === "IGNORAR" ? "Ignorar" : cls;
  return inv ? `${label} / ${inv}` : label;
}

export function customizationSummary(state: Record<string, unknown> | null | undefined) {
  if (!state) return "—";
  const category = state.custom_category as CategoryIdentity | null | undefined;
  return [
    "custom_description" in state && `Descrição: ${state.custom_description ?? "valor da fonte"}`,
    "custom_category" in state &&
      `Categoria: ${category ? `${category.name} (${category.provider})` : "valor da fonte"}`,
  ]
    .filter(Boolean)
    .join(" · ");
}

export function TransactionGovernanceModal({
  raw,
  governance,
  history,
  history_available,
  customization,
  catalog,
  onClose,
  onSaved,
}: Props) {
  const [classification, setClassification] = useState<"ENTRADA" | "SAIDA" | "IGNORAR" | "">(
    governance.economic_classification || "",
  );
  const [investmentName, setInvestmentName] = useState(governance.investment_name || "");
  const [notes, setNotes] = useState(governance.notes || "");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [rollingBack, setRollingBack] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [resolvedHistory, setResolvedHistory] = useState<AuditEvent[]>(history);
  const [historyAccess, setHistoryAccess] = useState<"available" | "forbidden" | "checking" | "error">(
    history.length > 0
      ? "available"
      : history_available === false
        ? "forbidden"
        : history_available === true
          ? "available"
          : "checking",
  );
  const inFlightRef = useRef(false);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const path = transactionGovernancePath(raw.provider, raw.external_id);

  useEffect(() => {
    setResolvedHistory(history);
    if (history.length > 0 || history_available === true) {
      setHistoryAccess("available");
      return;
    }
    if (history_available === false) {
      setHistoryAccess("forbidden");
      return;
    }

    const controller = new AbortController();
    setHistoryAccess("checking");
    void fetchFromAPI<AuditEvent[]>(`${path}/history`, { signal: controller.signal })
      .then((events) => {
        if (controller.signal.aborted) return;
        setResolvedHistory(Array.isArray(events) ? events : []);
        setHistoryAccess("available");
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        if (err instanceof APIRequestError && err.status === 403) {
          setHistoryAccess("forbidden");
        } else {
          setHistoryAccess("error");
        }
      });

    return () => controller.abort();
  }, [history, history_available, path]);

  useEffect(() => {
    if (typeof document !== "undefined" && document.activeElement instanceof HTMLElement) {
      previousFocusRef.current = document.activeElement;
    }
  }, []);

  function closeAndRestoreFocus() {
    const target = previousFocusRef.current;
    onClose();
    if (target && typeof window !== "undefined") {
      window.requestAnimationFrame(() => {
        if (target.isConnected && !target.hasAttribute("disabled")) {
          target.focus();
        }
      });
    }
  }

  function confirmClassification(data: GovernedTransaction, message: string) {
    setClassification(data.governance.economic_classification ?? "");
    setInvestmentName(data.governance.investment_name ?? "");
    setNotes(data.governance.notes ?? "");
    setReason("");
    setNotice(message);
    onSaved();
  }

  async function handleSave() {
    if (inFlightRef.current || saving || rollingBack !== null) return;
    if (!classification) {
      setError("Selecione uma classificação antes de salvar.");
      return;
    }
    inFlightRef.current = true;
    setSaving(true);
    setError(null);
    setNotice("");
    try {
      await fetchFromAPI<GovernedTransaction>(`${path}/classify`, {
        method: "PATCH",
        body: JSON.stringify({
          economic_classification: classification,
          investment_name: investmentName || null,
          notes: notes || null,
          reason: reason || null,
        }),
      });
      onSaved({ closed: true });
      closeAndRestoreFocus();
    } catch {
      setError("Não foi possível salvar a classificação. Tente novamente.");
    } finally {
      inFlightRef.current = false;
      setSaving(false);
    }
  }

  async function handleRollback(auditId: number) {
    if (inFlightRef.current || saving || rollingBack !== null) return;
    inFlightRef.current = true;
    setRollingBack(auditId);
    setError(null);
    try {
      const data = await fetchFromAPI<GovernedTransaction>(
        `${path}/rollback/${auditId}?reason=Rollback+manual`,
        { method: "POST" },
      );
      confirmClassification(data, "Classificação restaurada.");
    } catch {
      setError("Não foi possível restaurar a classificação. Tente novamente.");
    } finally {
      inFlightRef.current = false;
      setRollingBack(null);
    }
  }

  const CLASSIFICATION_OPTIONS: {
    value: "ENTRADA" | "SAIDA" | "IGNORAR";
    label: string;
    activeClass: string;
  }[] = [
    {
      value: "ENTRADA",
      label: "Entrada",
      activeClass: "border-financial-positive bg-financial-positive/12 text-financial-positive",
    },
    {
      value: "SAIDA",
      label: "Saída",
      activeClass: "border-financial-negative bg-financial-negative/12 text-financial-negative",
    },
    {
      value: "IGNORAR",
      label: "Ignorar",
      activeClass: "border-warning-foreground bg-warning/12 text-warning-foreground",
    },
  ];

  return (
    <Dialog.Root
      open
      onOpenChange={(open) => {
        if (!open) closeAndRestoreFocus();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[2px]" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col border-l border-border bg-card text-card-foreground shadow-lg outline-none"
        >
          {/* Header */}
          <div className="flex items-start justify-between gap-3 border-b border-border px-5 py-4">
            <div className="min-w-0">
              <Dialog.Title className="text-base font-semibold tracking-tight text-foreground">
                Governança de Transação
              </Dialog.Title>
              <p className="mt-0.5 truncate font-mono text-[11px] text-muted-foreground">
                {raw.provider} · {raw.external_id}
              </p>
            </div>
            <button
              type="button"
              aria-label="Fechar detalhes da transação"
              onClick={closeAndRestoreFocus}
              className="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-border bg-surface text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          {/* Body */}
          <div className="flex-1 space-y-5 overflow-y-auto px-5 py-5">
            {/* Section 1: Read-only source facts */}
            <section aria-label="Dados originais da fonte" className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Dados originais (somente leitura)
              </p>
              <div className="grid grid-cols-2 gap-3 rounded-xl border border-border-subtle bg-surface/60 p-4 text-xs">
                <div className="col-span-2">
                  <span className="text-[11px] text-muted-foreground">Descrição</span>
                  <p className="mt-0.5 text-sm font-medium text-foreground">{raw.description}</p>
                  {raw.original_description && raw.original_description !== raw.description && (
                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                      Texto original informado: {raw.original_description}
                    </p>
                  )}
                </div>

                <div>
                  <span className="text-[11px] text-muted-foreground">Valor</span>
                  <p
                    className={cn(
                      "financial-figure mt-0.5 text-base font-semibold",
                      raw.amount >= 0 ? "text-financial-positive" : "text-financial-negative",
                    )}
                  >
                    {formatLedgerTransaction(raw.amount, raw.currency, raw.monetary)}
                  </p>
                  {raw.monetary?.source === "PIERRE_ACCOUNT_AMOUNT" && (
                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                      Original:{" "}
                      {formatNativeTransaction(
                        raw.monetary.original_amount,
                        raw.monetary.original_currency,
                      )}
                    </p>
                  )}
                </div>

                <div>
                  <span className="text-[11px] text-muted-foreground">Data</span>
                  <p className="financial-figure mt-0.5 text-sm font-medium text-foreground">
                    {formatBrDate(raw.date)}
                  </p>
                </div>

                <div>
                  <span className="text-[11px] text-muted-foreground">Categoria na origem</span>
                  <p className="mt-0.5 text-foreground">{raw.category || "—"}</p>
                  {raw.original_category && raw.original_category !== raw.category && (
                    <p className="text-[11px] text-muted-foreground">
                      Original: {raw.original_category}
                    </p>
                  )}
                </div>

                <div>
                  <span className="text-[11px] text-muted-foreground">Tipo / Situação</span>
                  <p className="mt-0.5 text-foreground">
                    {raw.type} · {translateTransactionStatus(raw.status)}
                  </p>
                </div>

                {raw.account_name && (
                  <div className="col-span-2">
                    <span className="text-[11px] text-muted-foreground">Conta</span>
                    <p className="mt-0.5 text-foreground">{raw.account_name}</p>
                  </div>
                )}

                {raw.merchant_name && (
                  <div className="col-span-2">
                    <span className="text-[11px] text-muted-foreground">Estabelecimento</span>
                    <p className="mt-0.5 text-foreground">{raw.merchant_name}</p>
                  </div>
                )}
              </div>
            </section>

            {/* Customization overlay fields (preserved intact) */}
            {customization && (
              <TransactionCustomizationFields
                path={path}
                initial={customization}
                catalog={catalog}
                onSaved={onSaved}
              />
            )}

            {/* Section 2: Editable Economic Classification */}
            <section aria-label="Classificação econômica" className="space-y-3.5">
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Decisão de governança (editável)
              </p>

              <div className="space-y-1.5">
                <FieldLabel>Classificação econômica</FieldLabel>
                <div className="grid grid-cols-3 gap-2">
                  {CLASSIFICATION_OPTIONS.map((opt) => {
                    const isActive = classification === opt.value;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        aria-pressed={isActive}
                        onClick={() => setClassification(opt.value)}
                        className={cn(
                          "cursor-pointer rounded-lg border px-3 py-2.5 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          isActive
                            ? opt.activeClass
                            : "border-border bg-surface text-muted-foreground hover:bg-accent hover:text-foreground",
                        )}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <FieldLabel htmlFor="gov-investment-name">
                  Investimento <span className="font-normal text-muted-foreground">(opcional)</span>
                </FieldLabel>
                <Input
                  id="gov-investment-name"
                  value={investmentName}
                  onChange={(e) => setInvestmentName(e.target.value)}
                  placeholder="Ex.: KNCR11, RDB 100% CDI…"
                />
              </div>

              <div>
                <FieldLabel htmlFor="gov-notes">Observação</FieldLabel>
                <Textarea
                  id="gov-notes"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Observação livre…"
                  rows={2}
                />
              </div>

              <div>
                <FieldLabel htmlFor="gov-reason">
                  Motivo da alteração{" "}
                  <span className="font-normal text-muted-foreground">(opcional)</span>
                </FieldLabel>
                <Input
                  id="gov-reason"
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Ex.: Confirmado no extrato…"
                />
              </div>

              {error && (
                <div
                  role="alert"
                  className="rounded-lg border border-destructive/35 bg-destructive/10 px-3 py-2 text-xs text-destructive"
                >
                  {error}
                </div>
              )}
            </section>

            {/* Section 3: Audit History & Explicit Rollback */}
            {historyAccess === "forbidden" ? (
              <section
                aria-label="Histórico de decisões"
                className="rounded-xl border border-border-subtle bg-surface/50 px-4 py-3 text-xs text-muted-foreground"
              >
                <p className="font-medium text-foreground">Histórico indisponível nesta sessão</p>
                <p className="mt-0.5">
                  A permissão de consulta ao histórico de auditoria não está habilitada para a
                  credencial atual.
                </p>
              </section>
            ) : historyAccess === "checking" ? (
              <section
                aria-label="Histórico de decisões"
                className="rounded-xl border border-border-subtle bg-surface/50 px-4 py-3 text-xs text-muted-foreground"
              >
                Verificando histórico de decisões…
              </section>
            ) : historyAccess === "error" ? (
              <section
                aria-label="Histórico de decisões"
                className="rounded-xl border border-border-subtle bg-surface/50 px-4 py-3 text-xs text-muted-foreground"
              >
                Não foi possível verificar o histórico de decisões desta transação.
              </section>
            ) : resolvedHistory.length === 0 ? (
              <section
                aria-label="Histórico de decisões"
                className="rounded-xl border border-border-subtle bg-surface/50 px-4 py-3 text-xs text-muted-foreground"
              >
                <p className="font-medium text-foreground">Histórico de decisões</p>
                <p className="mt-0.5">
                  Nenhuma alteração de classificação ou personalização registrada para esta
                  transação.
                </p>
              </section>
            ) : (
              <CollapsibleSection
                title={`Histórico de decisões e rollback (${resolvedHistory.length})`}
                defaultOpen={resolvedHistory.length <= 3}
              >
                <div className="space-y-2">
                  {resolvedHistory.map((ev) => {
                    const meta = ACTION_META[ev.action] ?? {
                      label: ev.action,
                      tone: "neutral" as StatusTone,
                    };
                    return (
                      <div
                        key={ev.id}
                        className="flex items-start justify-between gap-3 rounded-lg border border-border-subtle bg-surface/60 p-3 text-xs"
                      >
                        <div className="min-w-0 flex-1 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                            <span className="financial-figure text-[11px] text-muted-foreground">
                              {formatBrDateTime(ev.changed_at)}
                            </span>
                          </div>
                          <p className="text-foreground">
                            {ev.action === "UPDATE_CUSTOMIZATION"
                              ? `${customizationSummary(ev.before_json)} → ${customizationSummary(ev.after_json)}`
                              : `${classificationSummary(ev.before_json)} → ${classificationSummary(ev.after_json)}`}
                          </p>
                          {ev.reason && (
                            <p className="italic text-muted-foreground">{ev.reason}</p>
                          )}
                        </div>
                        {ev.action !== "UPDATE_CUSTOMIZATION" && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => void handleRollback(ev.id)}
                            disabled={rollingBack === ev.id}
                            title="Restaurar estado anterior a esta mudança"
                            className="shrink-0"
                          >
                            {rollingBack === ev.id ? (
                              <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
                            ) : (
                              <RotateCcw className="h-3 w-3" aria-hidden="true" />
                            )}
                            Restaurar antes
                          </Button>
                        )}
                      </div>
                    );
                  })}
                  <p className="text-[11px] text-muted-foreground">
                    “Restaurar antes” reverte ao estado anterior ao evento e registra o rollback no
                    histórico imutável.
                  </p>
                </div>
              </CollapsibleSection>
            )}
          </div>

          {/* Footer */}
          <div className="flex flex-wrap items-center justify-end gap-2.5 border-t border-border bg-surface/40 px-5 py-3.5">
            {notice && (
              <span role="status" className="mr-auto text-xs font-medium text-financial-positive">
                {notice}
              </span>
            )}
            <Button type="button" variant="outline" onClick={closeAndRestoreFocus} disabled={saving}>
              Cancelar
            </Button>
            <Button
              type="button"
              onClick={() => void handleSave()}
              disabled={saving || rollingBack !== null}
            >
              {saving ? (
                <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" />
              ) : (
                <Save aria-hidden="true" className="h-4 w-4" />
              )}
              {saving ? "Salvando…" : "Salvar classificação"}
            </Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
