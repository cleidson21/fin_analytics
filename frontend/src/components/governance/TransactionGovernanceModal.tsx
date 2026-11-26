"use client";

import { useState } from "react";
import { Dialog } from "radix-ui";
import { formatLedgerTransaction, formatNativeTransaction, type LedgerMoney } from "@/lib/ledgerMoney";
import { X, RotateCcw, Save, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import { TransactionCustomizationFields, type CategoryIdentity, type TransactionCustomization } from "./TransactionCustomizationFields";

// ==========================================================================
// TYPES
// ==========================================================================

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
}

interface Props extends TransactionDetail {
  catalog?: CategoryIdentity[];
  onClose: () => void;
  onSaved: () => void;
}

export function transactionGovernancePath(provider: string, externalId: string) {
  return `/governance/transactions/${encodeURIComponent(provider)}/${encodeURIComponent(externalId)}`;
}

// ==========================================================================
// HELPERS
// ==========================================================================

const ACTION_LABELS: Record<string, string> = {
  CREATE_CLASSIFICATION: "Classificado",
  UPDATE_CLASSIFICATION: "Alterado",
  ROLLBACK: "Rollback",
  UPDATE_CUSTOMIZATION: "Personalização",
};

const ACTION_COLORS: Record<string, string> = {
  CREATE_CLASSIFICATION: "var(--financial-positive)",
  UPDATE_CLASSIFICATION: "var(--warning-foreground)",
  ROLLBACK: "var(--primary)",
};

function formatDate(iso: string) {
  try {
    return new Date(iso).toLocaleString("pt-BR", {
      day: "2-digit", month: "2-digit", year: "2-digit",
      hour: "2-digit", minute: "2-digit",
    });
  } catch { return iso; }
}

function classificationSummary(json: Record<string, unknown> | null | undefined) {
  if (!json) return "—";
  const cls = json.economic_classification as string | null;
  const inv = json.investment_name as string | null;
  const st = json.governance_status as string;
  if (st === "PENDING") return "Pendente";
  if (!cls) return "—";
  return inv ? `${cls} / ${inv}` : cls;
}

// ==========================================================================
// BADGE COMPONENT
// ==========================================================================

export function customizationSummary(state: Record<string, unknown> | null | undefined) {
  if (!state) return "—";
  const category = state.custom_category as CategoryIdentity | null | undefined;
  return [
    "custom_description" in state && `Descrição: ${state.custom_description ?? "valor da fonte"}`,
    "custom_category" in state && `Categoria: ${category ? `${category.name} (${category.provider})` : "valor da fonte"}`,
  ].filter(Boolean).join(" · ");
}

function ClassificationBadge({ value }: { value?: string | null }) {
  const styles: Record<string, string> = {
    ENTRADA: "background:rgba(34,197,94,0.15);color:var(--financial-positive);border:1px solid rgba(34,197,94,0.3)",
    SAIDA: "background:rgba(239,68,68,0.15);color:var(--financial-negative);border:1px solid rgba(239,68,68,0.3)",
    IGNORAR: "background:rgba(245,158,11,0.15);color:var(--warning-foreground);border:1px solid rgba(245,158,11,0.3)",
  };
  const style = value ? styles[value] : "background:rgba(100,116,139,0.15);color:var(--muted-foreground);border:1px solid rgba(100,116,139,0.3)";
  return (
    <span style={{
      display: "inline-block",
      padding: "2px 10px",
      borderRadius: "99px",
      fontSize: "11px",
      fontWeight: 600,
      letterSpacing: "0.05em",
      cssText: style,
    } as React.CSSProperties}>
      {value || "PENDENTE"}
    </span>
  );
}

// ==========================================================================
// MAIN MODAL
// ==========================================================================

export function TransactionGovernanceModal({ raw, governance, history, customization, catalog, onClose, onSaved }: Props) {
  const [classification, setClassification] = useState<"ENTRADA" | "SAIDA" | "IGNORAR" | "">(
    governance.economic_classification || ""
  );
  const [investmentName, setInvestmentName] = useState(governance.investment_name || "");
  const [notes, setNotes] = useState(governance.notes || "");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [rollingBack, setRollingBack] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const path = transactionGovernancePath(raw.provider, raw.external_id);

  function confirmClassification(data: GovernedTransaction, message: string) {
    setClassification(data.governance.economic_classification ?? "");
    setInvestmentName(data.governance.investment_name ?? "");
    setNotes(data.governance.notes ?? "");
    setReason("");
    setNotice(message);
    onSaved();
  }

  async function handleSave() {
    if (!classification) {
      setError("Selecione uma classificação antes de salvar.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const data = await fetchFromAPI<GovernedTransaction>(
        `${path}/classify`,
        {
          method: "PATCH",
          body: JSON.stringify({
            economic_classification: classification,
            investment_name: investmentName || null,
            notes: notes || null,
            reason: reason || null,
          }),
        }
      );
      confirmClassification(data, "Classificação salva.");
    } catch {
      setError("Não foi possível salvar a classificação. Tente novamente.");
    } finally {
      setSaving(false);
    }
  }

  async function handleRollback(auditId: number) {
    setRollingBack(auditId);
    setError(null);
    try {
      const data = await fetchFromAPI<GovernedTransaction>(
        `${path}/rollback/${auditId}?reason=Rollback+manual`,
        { method: "POST" }
      );
      confirmClassification(data, "Classificação restaurada.");
    } catch {
      setError("Não foi possível restaurar a classificação. Tente novamente.");
    } finally {
      setRollingBack(null);
    }
  }

  return (
    <Dialog.Root open onOpenChange={(open) => { if (!open) onClose(); }}>
      <Dialog.Portal>
      <Dialog.Overlay className="fixed inset-0 z-[1000] bg-black/75 backdrop-blur-sm" />
      <Dialog.Content aria-describedby={undefined} className="border border-border bg-surface-raised text-foreground shadow-2xl" style={{
        position: "fixed", top: "50%", left: "50%", transform: "translate(-50%, -50%)", zIndex: 1001,
        borderRadius: "16px",
        width: "calc(100% - 24px)", maxWidth: "620px",
        maxHeight: "90dvh",
        overflow: "hidden",
        display: "flex", flexDirection: "column",
      }}>
        {/* Header */}
        <div style={{
          display: "flex", alignItems: "center", justifyContent: "space-between",
          padding: "20px 24px 16px",
          borderBottom: "1px solid var(--border)",
        }}>
          <div>
            <Dialog.Title style={{ color: "var(--foreground)", fontWeight: 700, fontSize: "15px" }}>
              Governança de Transação
            </Dialog.Title>
            <div style={{ color: "var(--muted-foreground)", fontSize: "11px", fontFamily: "monospace", marginTop: "2px" }}>
              {raw.provider} / {raw.external_id.slice(0, 16)}...
            </div>
          </div>
          <button aria-label="Fechar detalhes da transação" onClick={onClose} style={{
            background: "var(--muted)", border: "none", borderRadius: "8px",
            width: "32px", height: "32px", cursor: "pointer", color: "var(--muted-foreground)",
            display: "flex", alignItems: "center", justifyContent: "center",
          }}>
            <X size={16} />
          </button>
        </div>

        <div style={{ overflowY: "auto", flex: 1 }}>
          {/* Section 1: Dados RAW */}
          <div style={{ padding: "20px 24px 0" }}>
            <div style={{ fontSize: "10px", color: "var(--primary)", fontWeight: 700, letterSpacing: "0.1em", marginBottom: "12px" }}>
              DADOS ORIGINAIS — SOMENTE LEITURA
            </div>
            <div style={{
              background: "var(--surface)", borderRadius: "10px",
              border: "1px solid var(--border)",
              padding: "14px",
              display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px",
            }}>
              <div style={{ gridColumn: "1/-1" }}>
                <span style={{ color: "var(--muted-foreground)", fontSize: "11px" }}>Descrição</span>
                <div style={{ color: "var(--foreground)", fontSize: "13px", fontWeight: 500, marginTop: "2px" }}>
                  {raw.description}
                </div>
                {raw.original_description && raw.original_description !== raw.description && <small className="text-muted-foreground">Texto original informado: {raw.original_description}</small>}
              </div>
              <div>
                <span style={{ color: "var(--muted-foreground)", fontSize: "11px" }}>Valor</span>
                <div style={{
                  color: raw.amount >= 0 ? "var(--financial-positive)" : "var(--financial-negative)",
                  fontSize: "16px", fontWeight: 700, marginTop: "2px",
                }}>
                  {formatLedgerTransaction(raw.amount, raw.currency, raw.monetary)}
                </div>
                {raw.monetary?.source === "PIERRE_ACCOUNT_AMOUNT" && (
                  <small className="text-muted-foreground">Original: {formatNativeTransaction(raw.monetary.original_amount, raw.monetary.original_currency)}</small>
                )}
              </div>
              <div>
                <span style={{ color: "var(--muted-foreground)", fontSize: "11px" }}>Data</span>
                <div style={{ color: "var(--foreground)", fontSize: "13px", marginTop: "2px" }}>
                  {raw.date ? new Date(raw.date).toLocaleDateString("pt-BR") : "—"}
                </div>
              </div>
              <div>
                <span style={{ color: "var(--muted-foreground)", fontSize: "11px" }}>Categoria (API)</span>
                <div style={{ color: "var(--muted-foreground)", fontSize: "12px", marginTop: "2px" }}>{raw.category || "—"}</div>
                {raw.original_category && raw.original_category !== raw.category && <small className="text-muted-foreground">Original: {raw.original_category}</small>}
              </div>
              <div>
                <span style={{ color: "var(--muted-foreground)", fontSize: "11px" }}>Tipo / Status</span>
                <div style={{ color: "var(--muted-foreground)", fontSize: "12px", marginTop: "2px" }}>
                  {raw.type} / {raw.status}
                </div>
              </div>
              {raw.merchant_name && (
                <div style={{ gridColumn: "1/-1" }}>
                  <span style={{ color: "var(--muted-foreground)", fontSize: "11px" }}>Estabelecimento</span>
                  <div style={{ color: "var(--muted-foreground)", fontSize: "12px", marginTop: "2px" }}>{raw.merchant_name}</div>
                </div>
              )}
            </div>
          </div>

          {customization && <TransactionCustomizationFields path={path} initial={customization} catalog={catalog} onSaved={onSaved} />}

          {/* Section 2: Governança */}
          <div style={{ padding: "20px 24px 0" }}>
            <div style={{ fontSize: "10px", color: "var(--primary)", fontWeight: 700, letterSpacing: "0.1em", marginBottom: "12px" }}>
              GOVERNANÇA — EDITÁVEL
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              {/* Classification selector */}
              <div>
                <label style={{ color: "var(--muted-foreground)", fontSize: "12px", display: "block", marginBottom: "8px" }}>
                  Classificação Econômica
                </label>
                <div style={{ display: "flex", gap: "8px" }}>
                  {(["ENTRADA", "SAIDA", "IGNORAR"] as const).map((opt) => {
                    const colors: Record<string, { active: string; border: string }> = {
                      ENTRADA: { active: "rgba(34,197,94,0.2)", border: "var(--financial-positive)" },
                      SAIDA: { active: "rgba(239,68,68,0.2)", border: "var(--financial-negative)" },
                      IGNORAR: { active: "rgba(245,158,11,0.2)", border: "var(--warning-foreground)" },
                    };
                    const isActive = classification === opt;
                    return (
                      <button key={opt} onClick={() => setClassification(opt)} style={{
                        flex: 1, padding: "10px 8px",
                        borderRadius: "8px", cursor: "pointer", fontWeight: 600, fontSize: "12px",
                        transition: "all 0.15s",
                        background: isActive ? colors[opt].active : "var(--surface)",
                        border: isActive ? `1.5px solid ${colors[opt].border}` : "1.5px solid rgba(255,255,255,0.08)",
                        color: isActive ? colors[opt].border : "var(--muted-foreground)",
                      }}>
                        {opt}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Investment name */}
              <div>
                <label style={{ color: "var(--muted-foreground)", fontSize: "12px", display: "block", marginBottom: "6px" }}>
                  Investimento <span style={{ color: "var(--muted-foreground)", fontWeight: 400 }}>(texto livre, opcional)</span>
                </label>
                <input
                  value={investmentName}
                  onChange={(e) => setInvestmentName(e.target.value)}
                  placeholder="Ex: KNCR11, RDB 120% CDI, CDB XP..."
                  style={{
                    width: "100%", padding: "10px 12px", borderRadius: "8px",
                    background: "var(--background)", border: "1px solid var(--input)",
                    color: "var(--foreground)", fontSize: "13px", outline: "none", boxSizing: "border-box",
                  }}
                />
              </div>

              {/* Notes */}
              <div>
                <label style={{ color: "var(--muted-foreground)", fontSize: "12px", display: "block", marginBottom: "6px" }}>
                  Observação
                </label>
                <textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Observação livre..."
                  rows={2}
                  style={{
                    width: "100%", padding: "10px 12px", borderRadius: "8px",
                    background: "var(--background)", border: "1px solid var(--input)",
                    color: "var(--foreground)", fontSize: "13px", outline: "none", resize: "none",
                    boxSizing: "border-box", fontFamily: "inherit",
                  }}
                />
              </div>

              {/* Reason */}
              <div>
                <label style={{ color: "var(--muted-foreground)", fontSize: "12px", display: "block", marginBottom: "6px" }}>
                  Motivo da alteração <span style={{ color: "var(--muted-foreground)", fontWeight: 400 }}>(opcional)</span>
                </label>
                <input
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Ex: Confirmado extrato Nubank..."
                  style={{
                    width: "100%", padding: "10px 12px", borderRadius: "8px",
                    background: "var(--background)", border: "1px solid var(--input)",
                    color: "var(--foreground)", fontSize: "13px", outline: "none", boxSizing: "border-box",
                  }}
                />
              </div>

              {error && (
                <div style={{ color: "var(--destructive)", fontSize: "12px", padding: "8px 12px", background: "rgba(239,68,68,0.1)", borderRadius: "6px" }}>
                  {error}
                </div>
              )}
            </div>
          </div>

          {/* Section 3: History */}
          {history.length > 0 && (
            <div style={{ padding: "20px 24px 0" }}>
              <div style={{ fontSize: "10px", color: "var(--primary)", fontWeight: 700, letterSpacing: "0.1em", marginBottom: "12px" }}>
                HISTÓRICO DE EVENTOS DE GOVERNANÇA
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                {history.map((ev) => (
                  <div key={ev.id} style={{
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    borderRadius: "8px", padding: "10px 12px",
                    display: "flex", alignItems: "center", justifyContent: "space-between", gap: "10px",
                  }}>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "6px", marginBottom: "2px" }}>
                        <span style={{
                          fontSize: "10px", fontWeight: 700, letterSpacing: "0.05em",
                          color: ACTION_COLORS[ev.action] || "var(--muted-foreground)",
                        }}>
                          {ACTION_LABELS[ev.action] || ev.action}
                </span>
                {raw.monetary?.source === "PIERRE_ACCOUNT_AMOUNT" && (
                  <small>
                    Original ({raw.monetary.original_currency}): {formatNativeTransaction(raw.monetary.original_amount, raw.monetary.original_currency)}
                    {" · BRL informado pelo Pierre na moeda da conta"}
                  </small>
                )}
                        <span style={{ color: "var(--muted-foreground)", fontSize: "10px" }}>
                          {formatDate(ev.changed_at)}
                        </span>
                      </div>
                      <div style={{ color: "var(--muted-foreground)", fontSize: "11px" }}>
                        {ev.action === "UPDATE_CUSTOMIZATION"
                          ? `${customizationSummary(ev.before_json)} → ${customizationSummary(ev.after_json)}`
                          : `${classificationSummary(ev.before_json)} → ${classificationSummary(ev.after_json)}`}
                      </div>
                      {ev.reason && (
                        <div style={{ color: "var(--muted-foreground)", fontSize: "10px", marginTop: "2px", fontStyle: "italic" }}>
                          {ev.reason}
                        </div>
                      )}
                    </div>
                    {ev.action !== "UPDATE_CUSTOMIZATION" && <button
                      onClick={() => handleRollback(ev.id)}
                      disabled={rollingBack === ev.id}
                      title="Restaurar estado ANTES desta mudança"
                      style={{
                        flexShrink: 0,
                        background: "rgba(139,92,246,0.1)", border: "1px solid rgba(139,92,246,0.2)",
                        borderRadius: "6px", color: "var(--primary)",
                        padding: "5px 10px", fontSize: "11px", cursor: "pointer",
                        display: "flex", alignItems: "center", gap: "4px", whiteSpace: "nowrap",
                      }}
                    >
                      {rollingBack === ev.id ? <Loader2 size={11} className="animate-spin" /> : <RotateCcw size={11} />}
                      Restaurar antes
                    </button>}
                  </div>
                ))}
              </div>
              <p style={{ color: "var(--muted-foreground)", fontSize: "10px", marginTop: "8px", fontStyle: "italic" }}>
                &quot;Restaurar antes&quot; reverte ao estado que existia ANTES de cada evento. O rollback também é registrado no histórico.
              </p>
            </div>
          )}

          <div style={{ height: "24px" }} />
        </div>

        {/* Footer */}
        <div style={{
          padding: "16px 24px",
          borderTop: "1px solid var(--border)",
          display: "flex", gap: "10px", justifyContent: "flex-end", flexWrap: "wrap",
        }}>
          <Button type="button" variant="outline" size="lg" onClick={onClose}>
            Cancelar
          </Button>
          {notice && <span role="status" className="self-center text-xs text-success-foreground">{notice}</span>}
          <Button type="button" size="lg" onClick={handleSave} disabled={saving || rollingBack !== null}>
            {saving ? <Loader2 aria-hidden className="animate-spin" /> : <Save aria-hidden />}
            {saving ? "Salvando..." : "Salvar classificação"}
          </Button>
        </div>
      </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
