"use client";

import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  History,
  KeyRound,
  Link2,
  Loader2,
  Lock,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import { formatBrDate, formatBrDateTime, formatBrDecimal } from "@/lib/formatters";

export interface DataHubAccountLink {
  link_id: string;
  installation_id: string;
  canonical_account_id: string;
  source_namespace: "OFX" | "CSV" | string;
  institution_code: string;
  external_account_id: string;
  currency_code: string;
  capabilities: string[];
  can_confirm: boolean;
  ownership_evidence_kind: string;
  ownership_evidence_note: string | null;
  revision: number;
  valid_until: string;
  state: "ACTIVE" | "REVOKED" | "EXPIRED" | string;
  revoked_at: string | null;
  revocation_reason: string | null;
  created_at: string;
  updated_at: string;
  reuses_pierre_certificate: boolean;
  reuses_wealth_d3_certificate: boolean;
}

export interface DataHubRunSummary {
  run_id: string;
  state: "STAGED" | "CONFIRMED" | "CANCELLED" | string;
  revision: number;
  file_format: string;
  source_namespace: string;
  institution_code: string;
  external_account_id: string;
  declared_currency: string;
  canonical_account_id: string | null;
  account_link_id: string | null;
  document_sha256: string;
  total_rows_seen: number;
  valid_rows_parsed: number;
  invalid_rows_count: number;
  created_at: string;
  updated_at: string;
  confirmed_at: string | null;
  admitted_count: number;
  skipped_count: number;
}

export interface DataHubDecisionRecord {
  decision_id: string;
  run_revision: number;
  preview_digest: string;
  matches_current_preview: boolean;
  row_fingerprint: string;
  row_number: number;
  effect_at_decision: string;
  action: "ADMIT_NEW" | "SKIP_SOURCE" | "KEEP_EXISTING" | string;
  reason: string;
  actor_id: string;
  decided_at: string;
}

export interface DataHubConfirmationReadiness {
  ready: boolean;
  runtime_confirmation_enabled: boolean;
  blocking_reasons: string[];
  unresolved_fingerprints: string[];
  planned_admit_count: number;
  planned_skip_count: number;
  expected_revision: number;
  preview_digest: string;
}

export interface DataHubConfirmationResult {
  contract: string;
  run_id: string;
  state: string;
  revision: number;
  preview_digest: string;
  idempotency_key: string;
  idempotent_replay: boolean;
  confirmed_at: string;
  canonical_account_id: string;
  account_link_id: string;
  admitted_count: number;
  skipped_count: number;
  admitted_entries: Array<{
    row_number: number;
    row_fingerprint: string;
    entry_id: string;
    amount: string;
    currency: string;
    effective_date: string;
    fitid: string | null;
  }>;
  skipped_items: Array<{
    row_number: number;
    row_fingerprint: string;
    effect: string;
    action: string;
    reason: string;
  }>;
  /** Always 0: Data Hub facts never enter the certified Pierre ledger. */
  ledger_writes_performed: number;
  financial_writes_performed: number;
}

export interface CanonicalAccountRef {
  account_id: string;
  name: string;
  provider: string;
  account_type: string;
  currency_code: string;
}

export interface StagedPreviewItemRef {
  row_number: number;
  effect: string;
  row_fingerprint: string;
  effective_date: string;
  amount: string;
  currency: string;
  description: string;
  fitid: string | null;
  prior_comparison: {
    origin: string;
    effective_date: string;
    amount: string;
    currency: string;
    description?: string;
    provider?: string;
  } | null;
  active_decision?: DataHubDecisionRecord | null;
}

const ACTION_LABELS: Record<string, string> = {
  ADMIT_NEW: "Admitir como novo lançamento",
  KEEP_EXISTING: "Manter registro existente",
  SKIP_SOURCE: "Ignorar linha do arquivo",
};

const BLOCKING_REASON_LABELS: Record<string, string> = {
  RUN_ALREADY_CONFIRMED: "Esta execução já foi confirmada.",
  DATA_HUB_CONFIRMATION_NOT_AUTHORIZED:
    "Confirmação financeira bloqueada pelo servidor no ambiente operacional.",
  DATA_HUB_CONFIRM_CAPABILITY_REQUIRED:
    "Vínculo Data Hub ativo com permissão data_hub.confirm é obrigatório.",
  DATA_HUB_AUTHORIZATION_REVOKED_OR_EXPIRED:
    "O vínculo de autorização Data Hub foi revogado ou expirou.",
  DATA_HUB_LINK_REVISION_STALE: "O vínculo foi alterado após o staging; gere novo staging.",
  DATA_HUB_BLOCKING_ERRORS_PRESENT:
    "Há linhas inválidas, moeda incompatível ou conta não vinculada bloqueando a admissão.",
  DATA_HUB_DECISIONS_INCOMPLETE:
    "Resolva todas as prováveis duplicidades e divergências antes de confirmar.",
  DATA_HUB_DIVERGENCE_OVERWRITE_FORBIDDEN:
    "Divergências não podem sobrescrever registros existentes no ledger.",
};

function formatMoney(amount: string, currency: string): string {
  const formatted = formatBrDecimal(amount);
  return currency.toUpperCase() === "BRL" ? `R$ ${formatted}` : `${formatted} ${currency.toUpperCase()}`;
}

function linkStateTone(state: string): { label: string; tone: StatusTone } {
  if (state === "ACTIVE") return { label: "Ativo", tone: "positive" };
  if (state === "REVOKED") return { label: "Revogado", tone: "negative" };
  return { label: "Expirado", tone: "warning" };
}

export function DataHubLinksPanel({
  links,
  canonicalAccounts,
  schemaPending,
  loading,
  onLinksChanged,
  translateError,
}: {
  links: DataHubAccountLink[];
  canonicalAccounts: CanonicalAccountRef[];
  schemaPending: boolean;
  loading: boolean;
  onLinksChanged: () => void;
  translateError: (err: unknown) => string;
}) {
  const [canonicalAccountId, setCanonicalAccountId] = useState(
    canonicalAccounts[0]?.account_id ?? "",
  );
  const [namespace, setNamespace] = useState<"OFX" | "CSV">("OFX");
  const [institutionCode, setInstitutionCode] = useState("");
  const [externalAccountId, setExternalAccountId] = useState("");
  const [currencyCode, setCurrencyCode] = useState("BRL");
  const [validDays, setValidDays] = useState("30");
  const [grantConfirm, setGrantConfirm] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [revokeTargetId, setRevokeTargetId] = useState<string | null>(null);
  const [revokeReason, setRevokeReason] = useState("");

  async function handleCreateLink(event: React.FormEvent) {
    event.preventDefault();
    if (busy || !canonicalAccountId) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      await requestFromAPI<DataHubAccountLink>("/governance/data-hub/links", {
        method: "POST",
        body: JSON.stringify({
          canonical_account_id: canonicalAccountId,
          source_namespace: namespace,
          institution_code: institutionCode.trim(),
          external_account_id: externalAccountId.trim(),
          currency_code: currencyCode.trim().toUpperCase(),
          grant_confirm_capability: grantConfirm,
          valid_days: Number(validDays) || 30,
          ownership_evidence_note: note.trim() || null,
        }),
      });
      setInstitutionCode("");
      setExternalAccountId("");
      setNote("");
      setGrantConfirm(false);
      onLinksChanged();
    } catch (err) {
      setErrorMsg(translateError(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleRevoke(linkId: string) {
    if (busy || revokeReason.trim().length < 3) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      await requestFromAPI<DataHubAccountLink>(`/governance/data-hub/links/${linkId}/revoke`, {
        method: "POST",
        body: JSON.stringify({ reason: revokeReason.trim() }),
      });
      setRevokeTargetId(null);
      setRevokeReason("");
      onLinksChanged();
    } catch (err) {
      setErrorMsg(translateError(err));
    } finally {
      setBusy(false);
    }
  }

  if (schemaPending) {
    return (
      <StatePanel
        kind="unavailable"
        title="Persistência de vínculos Data Hub aguardando migration"
        description="O banco conectado ainda não possui as tabelas do Data Hub 01.2.1. A prévia stateless continua totalmente disponível."
      />
    );
  }

  return (
    <div className="space-y-5">
      <SurfaceCard as="section" aria-label="Criar vínculo Data Hub dedicado" className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-brand" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-foreground">
              Novo vínculo autorizado (independente de Pierre e Wealth D3)
            </h2>
          </div>
          <StatusBadge tone="neutral">Revogável a qualquer momento</StatusBadge>
        </div>

        <form onSubmit={(e) => void handleCreateLink(e)} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <FieldLabel htmlFor="dh-link-canonical">Conta canônica *</FieldLabel>
              <Select
                id="dh-link-canonical"
                required
                value={canonicalAccountId}
                onChange={(e) => {
                  setCanonicalAccountId(e.target.value);
                  const acct = canonicalAccounts.find((a) => a.account_id === e.target.value);
                  if (acct) setCurrencyCode(acct.currency_code);
                }}
                className="h-9 text-xs"
              >
                <option value="">Selecione uma conta</option>
                {canonicalAccounts.map((a) => (
                  <option key={a.account_id} value={a.account_id}>
                    {a.name} ({a.currency_code})
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <FieldLabel htmlFor="dh-link-ns">Namespace da fonte *</FieldLabel>
              <Select
                id="dh-link-ns"
                value={namespace}
                onChange={(e) => setNamespace(e.target.value as "OFX" | "CSV")}
                className="h-9 text-xs"
              >
                <option value="OFX">OFX (XML / SGML)</option>
                <option value="CSV">CSV versionado</option>
              </Select>
            </div>

            <div>
              <FieldLabel htmlFor="dh-link-inst">Instituição externa *</FieldLabel>
              <Input
                id="dh-link-inst"
                required
                placeholder="Ex.: 0341"
                value={institutionCode}
                onChange={(e) => setInstitutionCode(e.target.value)}
                className="h-9 text-xs"
              />
            </div>

            <div>
              <FieldLabel htmlFor="dh-link-ext">Conta externa (ACCTID) *</FieldLabel>
              <Input
                id="dh-link-ext"
                required
                placeholder="Ex.: 12345-6"
                value={externalAccountId}
                onChange={(e) => setExternalAccountId(e.target.value)}
                className="h-9 text-xs"
              />
            </div>

            <div>
              <FieldLabel htmlFor="dh-link-currency">Moeda *</FieldLabel>
              <Select
                id="dh-link-currency"
                value={currencyCode}
                onChange={(e) => setCurrencyCode(e.target.value)}
                className="h-9 text-xs"
              >
                <option value="BRL">BRL</option>
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
              </Select>
            </div>

            <div>
              <FieldLabel htmlFor="dh-link-days">Validade (dias)</FieldLabel>
              <Input
                id="dh-link-days"
                type="number"
                min={1}
                max={365}
                value={validDays}
                onChange={(e) => setValidDays(e.target.value)}
                className="h-9 text-xs"
              />
            </div>
          </div>

          <div>
            <FieldLabel htmlFor="dh-link-note">Nota de evidência de titularidade (opcional)</FieldLabel>
            <Input
              id="dh-link-note"
              placeholder="Ex.: Extrato mensal conferido pelo titular"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="h-9 text-xs"
            />
          </div>

          <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border-subtle bg-surface/50 p-3 text-xs">
            <input
              type="checkbox"
              checked={grantConfirm}
              onChange={(e) => setGrantConfirm(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-border accent-brand"
            />
            <span>
              <strong className="font-medium text-foreground">
                Conceder capability <code>data_hub.confirm</code> neste vínculo
              </strong>
              <span className="mt-0.5 block text-[11px] text-muted-foreground">
                A ativação operacional ainda depende do gate de servidor; sem este item o vínculo
                autoriza apenas prévia/staging.
              </span>
            </span>
          </label>

          {errorMsg && <StatePanel kind="error" compact title="Erro no vínculo" description={errorMsg} />}

          <div className="flex justify-end">
            <Button
              type="submit"
              size="sm"
              disabled={busy || !canonicalAccountId || !institutionCode.trim() || !externalAccountId.trim()}
            >
              {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : <Link2 className="h-3.5 w-3.5" aria-hidden="true" />}
              Registrar vínculo dedicado
            </Button>
          </div>
        </form>
      </SurfaceCard>

      <SurfaceCard as="section" aria-label="Vínculos registrados" className="space-y-3 p-5">
        <h2 className="text-sm font-semibold text-foreground">
          Vínculos Data Hub registrados ({links.length})
        </h2>

        {loading ? (
          <div className="h-20 animate-pulse rounded-lg bg-surface" />
        ) : links.length === 0 ? (
          <p className="text-xs text-muted-foreground">
            Nenhum vínculo dedicado criado ainda. Crie um vínculo acima para associar explicitamente
            uma conta externa a uma conta canônica FinAnalytics.
          </p>
        ) : (
          <div className="divide-y divide-border-subtle">
            {links.map((link) => {
              const badge = linkStateTone(link.state);
              const acctName =
                canonicalAccounts.find((a) => a.account_id === link.canonical_account_id)?.name ??
                link.canonical_account_id;
              return (
                <div key={link.link_id} className="space-y-2 py-3 first:pt-0 last:pb-0 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-foreground">
                        {link.source_namespace} · {link.institution_code} / {link.external_account_id}
                      </span>
                      <StatusBadge tone={badge.tone}>{badge.label}</StatusBadge>
                      <StatusBadge tone={link.can_confirm ? "info" : "neutral"}>
                        {link.can_confirm ? "Prévia + Confirmação" : "Somente prévia"}
                      </StatusBadge>
                    </div>
                    {link.state === "ACTIVE" && revokeTargetId !== link.link_id && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          setRevokeTargetId(link.link_id);
                          setRevokeReason("");
                        }}
                      >
                        <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                        Revogar vínculo
                      </Button>
                    )}
                  </div>

                  <p className="text-muted-foreground">
                    Conta canônica: <strong className="text-foreground">{acctName}</strong> ({link.currency_code}) ·
                    Válido até {formatBrDateTime(link.valid_until)} · rev. #{link.revision}
                  </p>
                  {link.revocation_reason && (
                    <p className="text-destructive">
                      Motivo da revogação: {link.revocation_reason}
                    </p>
                  )}

                  {revokeTargetId === link.link_id && (
                    <div className="flex flex-wrap items-end gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3">
                      <div className="min-w-[220px] flex-1">
                        <FieldLabel htmlFor={`revoke-reason-${link.link_id}`}>
                          Motivo obrigatório da revogação
                        </FieldLabel>
                        <Input
                          id={`revoke-reason-${link.link_id}`}
                          value={revokeReason}
                          onChange={(e) => setRevokeReason(e.target.value)}
                          placeholder="Ex.: Conta encerrada ou troca de instituição"
                          className="h-8 text-xs"
                        />
                      </div>
                      <Button
                        type="button"
                        variant="destructive"
                        size="sm"
                        disabled={busy || revokeReason.trim().length < 3}
                        onClick={() => void handleRevoke(link.link_id)}
                      >
                        Confirmar revogação
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setRevokeTargetId(null)}
                      >
                        Cancelar
                      </Button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </SurfaceCard>
    </div>
  );
}

export function DataHubRunsHistoryPanel({
  runs,
  schemaPending,
  loading,
  onSelectRun,
}: {
  runs: DataHubRunSummary[];
  schemaPending: boolean;
  loading: boolean;
  onSelectRun: (runId: string) => void;
}) {
  if (schemaPending) {
    return (
      <StatePanel
        kind="unavailable"
        title="Histórico persistido aguardando migration"
        description="O histórico de execuções de staging e confirmação será exibido após a aplicação autorizada da migration linear do Data Hub."
      />
    );
  }

  return (
    <SurfaceCard as="section" aria-label="Histórico de execuções Data Hub" className="space-y-3 p-5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-brand" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-foreground">
            Histórico de execuções ({runs.length})
          </h2>
        </div>
      </div>

      {loading ? (
        <div className="h-24 animate-pulse rounded-lg bg-surface" />
      ) : runs.length === 0 ? (
        <p className="text-xs text-muted-foreground">
          Nenhuma execução persistida em staging ainda.
        </p>
      ) : (
        <div className="divide-y divide-border-subtle">
          {runs.map((run) => (
            <div
              key={run.run_id}
              className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0 text-xs"
            >
              <div className="space-y-0.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-foreground">
                    {run.file_format} · {run.institution_code} / {run.external_account_id}
                  </span>
                  <StatusBadge tone={run.state === "CONFIRMED" ? "positive" : "warning"}>
                    {run.state === "CONFIRMED" ? "Confirmada · fatos observados registrados" : "Em revisão (staging)"}
                  </StatusBadge>
                  <StatusBadge tone="neutral">rev. #{run.revision}</StatusBadge>
                </div>
                <p className="text-muted-foreground">
                  {run.valid_rows_parsed} válidas · {run.invalid_rows_count} inválidas
                  {run.state === "CONFIRMED"
                    ? ` · ${run.admitted_count} admitidas · ${run.skipped_count} ignoradas · confirmada em ${formatBrDateTime(run.confirmed_at ?? run.updated_at)}`
                    : ` · criada em ${formatBrDateTime(run.created_at)}`}
                </p>
              </div>
              <Button type="button" variant="outline" size="sm" onClick={() => onSelectRun(run.run_id)}>
                Abrir revisão
              </Button>
            </div>
          ))}
        </div>
      )}
    </SurfaceCard>
  );
}

export function DataHubConflictAndConfirmSection({
  runId,
  runState,
  revision,
  previewDigest,
  items,
  decisionHistory,
  readiness,
  confirmationResult,
  onRunUpdated,
  translateError,
}: {
  runId: string;
  runState: string;
  revision: number;
  previewDigest: string;
  items: StagedPreviewItemRef[];
  decisionHistory: DataHubDecisionRecord[];
  readiness: DataHubConfirmationReadiness;
  confirmationResult: DataHubConfirmationResult | null;
  onRunUpdated: (updated: unknown) => void;
  translateError: (err: unknown) => string;
}) {
  const [draftActions, setDraftActions] = useState<Record<string, string>>({});
  const [draftReasons, setDraftReasons] = useState<Record<string, string>>({});
  const [holderConfirmed, setHolderConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [localResult, setLocalResult] = useState<DataHubConfirmationResult | null>(
    confirmationResult,
  );

  const effectiveResult = confirmationResult ?? localResult;
  const reviewableItems = items.filter(
    (item) =>
      item.effect === "PROBABLE_DUPLICATE" ||
      item.effect === "AMOUNT_DIVERGENCE" ||
      item.effect === "DATE_DIVERGENCE" ||
      item.effect === "IDENTITY_DIVERGENCE",
  );

  async function submitDecisions() {
    if (busy) return;
    const payload = reviewableItems
      .map((item) => {
        const action = draftActions[item.row_fingerprint] || item.active_decision?.action || "";
        const reason = (draftReasons[item.row_fingerprint] ?? item.active_decision?.reason ?? "").trim();
        if (!action || reason.length < 3) return null;
        return { row_fingerprint: item.row_fingerprint, action, reason };
      })
      .filter((x): x is { row_fingerprint: string; action: string; reason: string } => x !== null);

    if (payload.length === 0) {
      setActionError("Selecione uma ação e informe um motivo (mínimo 3 caracteres) para ao menos um conflito.");
      return;
    }
    setBusy(true);
    setActionError(null);
    try {
      const updated = await requestFromAPI(`/governance/data-hub/runs/${runId}/decisions`, {
        method: "PUT",
        body: JSON.stringify({
          expected_revision: revision,
          preview_digest: previewDigest,
          decisions: payload,
        }),
      });
      onRunUpdated(updated);
    } catch (err) {
      setActionError(translateError(err));
    } finally {
      setBusy(false);
    }
  }

  async function executeConfirmation() {
    if (busy || !holderConfirmed || !readiness.runtime_confirmation_enabled || !readiness.ready) {
      return;
    }
    setBusy(true);
    setActionError(null);
    try {
      const idemKey = `dh-ui-${runId.slice(0, 12)}-r${revision}-${previewDigest.slice(0, 12)}`;
      const res = await requestFromAPI<DataHubConfirmationResult>(
        `/governance/data-hub/runs/${runId}/confirm`,
        {
          method: "POST",
          body: JSON.stringify({
            expected_revision: revision,
            preview_digest: previewDigest,
            idempotency_key: idemKey,
            confirmed_by_holder: true,
          }),
        },
      );
      setLocalResult(res);
      const refreshed = await requestFromAPI(`/governance/data-hub/runs/${runId}/preview`);
      onRunUpdated(refreshed);
    } catch (err) {
      if (err instanceof APIRequestError && err.code === "DATA_HUB_PREVIEW_STALE") {
        setActionError("O ledger foi alterado após esta prévia. Recarregue a prévia antes de confirmar.");
      } else {
        setActionError(translateError(err));
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      {/* Explicit Conflict Resolution */}
      {runState === "STAGED" && reviewableItems.length > 0 && (
        <SurfaceCard as="section" aria-label="Resolução explícita de conflitos" className="space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-warning-foreground" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-foreground">
                Resolução explícita de conflitos ({reviewableItems.length})
              </h3>
            </div>
            <StatusBadge tone="warning">
              {readiness.unresolved_fingerprints.length} pendente(s)
            </StatusBadge>
          </div>

          <div className="divide-y divide-border-subtle">
            {reviewableItems.map((item) => {
              const isProbable = item.effect === "PROBABLE_DUPLICATE";
              const selectedAction =
                draftActions[item.row_fingerprint] ?? item.active_decision?.action ?? "";
              const reasonVal =
                draftReasons[item.row_fingerprint] ?? item.active_decision?.reason ?? "";

              return (
                <div key={item.row_fingerprint} className="space-y-2.5 py-3.5 first:pt-0 last:pb-0 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-foreground">
                      Linha #{item.row_number} · {item.description || "Sem descrição"} ·{" "}
                      <span className="financial-figure">{formatMoney(item.amount, item.currency)}</span> em{" "}
                      {formatBrDate(item.effective_date)}
                    </span>
                    <StatusBadge tone={item.active_decision ? "positive" : "warning"}>
                      {item.active_decision
                        ? ACTION_LABELS[item.active_decision.action] ?? item.active_decision.action
                        : "Aguardando decisão"}
                    </StatusBadge>
                  </div>

                  {item.prior_comparison && (
                    <div className="grid grid-cols-1 gap-2 rounded-lg border border-border-subtle bg-surface/50 p-2.5 sm:grid-cols-2">
                      <div>
                        <span className="block text-[10px] uppercase tracking-wider text-muted-foreground">
                          Anterior ({item.prior_comparison.origin})
                        </span>
                        <span className="font-medium text-foreground">
                          {formatBrDate(item.prior_comparison.effective_date)} ·{" "}
                          {formatMoney(item.prior_comparison.amount, item.prior_comparison.currency)}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[10px] uppercase tracking-wider text-muted-foreground">
                          Importado do arquivo
                        </span>
                        <span className="font-medium text-foreground">
                          {formatBrDate(item.effective_date)} ·{" "}
                          {formatMoney(item.amount, item.currency)}
                        </span>
                      </div>
                    </div>
                  )}

                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                    <div>
                      <FieldLabel htmlFor={`dec-action-${item.row_fingerprint}`}>Decisão</FieldLabel>
                      <Select
                        id={`dec-action-${item.row_fingerprint}`}
                        value={selectedAction}
                        onChange={(e) =>
                          setDraftActions((prev) => ({ ...prev, [item.row_fingerprint]: e.target.value }))
                        }
                        className="h-8 text-xs"
                      >
                        <option value="">Escolha uma ação…</option>
                        {isProbable && <option value="ADMIT_NEW">Admitir como novo lançamento</option>}
                        <option value="KEEP_EXISTING">Manter registro existente</option>
                        <option value="SKIP_SOURCE">Ignorar linha do arquivo</option>
                      </Select>
                    </div>
                    <div className="sm:col-span-2">
                      <FieldLabel htmlFor={`dec-reason-${item.row_fingerprint}`}>
                        Motivo auditável *
                      </FieldLabel>
                      <Input
                        id={`dec-reason-${item.row_fingerprint}`}
                        value={reasonVal}
                        onChange={(e) =>
                          setDraftReasons((prev) => ({ ...prev, [item.row_fingerprint]: e.target.value }))
                        }
                        placeholder="Explique objetivamente a decisão do titular"
                        className="h-8 text-xs"
                      />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="flex justify-end">
            <Button type="button" variant="outline" size="sm" disabled={busy} onClick={() => void submitDecisions()}>
              {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />}
              Registrar decisões (rev. #{revision} → #{revision + 1})
            </Button>
          </div>
        </SurfaceCard>
      )}

      {/* Confirmation Summary & Server-Gated Action */}
      <SurfaceCard as="section" aria-label="Resumo de efeitos e confirmação governada" className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-foreground">
            Resumo dos efeitos e confirmação governada
          </h3>
          {runState === "CONFIRMED" ? (
            <StatusBadge tone="positive">
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
              Confirmada · fatos observados registrados
            </StatusBadge>
          ) : !readiness.runtime_confirmation_enabled ? (
            <StatusBadge tone="warning">
              <Lock className="h-3 w-3" aria-hidden="true" />
              Bloqueada pelo servidor (operacional)
            </StatusBadge>
          ) : readiness.ready ? (
            <StatusBadge tone="positive">Pronta para confirmação explícita</StatusBadge>
          ) : (
            <StatusBadge tone="warning">Requisitos pendentes</StatusBadge>
          )}
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
          <div className="rounded-lg border border-border-subtle bg-surface/50 p-3">
            <span className="block text-[11px] text-muted-foreground">A admitir</span>
            <strong className="financial-figure text-base text-positive-foreground">
              {effectiveResult ? effectiveResult.admitted_count : readiness.planned_admit_count}
            </strong>
          </div>
          <div className="rounded-lg border border-border-subtle bg-surface/50 p-3">
            <span className="block text-[11px] text-muted-foreground">A ignorar / manter</span>
            <strong className="financial-figure text-base text-foreground">
              {effectiveResult ? effectiveResult.skipped_count : readiness.planned_skip_count}
            </strong>
          </div>
          <div className="rounded-lg border border-border-subtle bg-surface/50 p-3">
            <span className="block text-[11px] text-muted-foreground">Conflitos pendentes</span>
            <strong className="financial-figure text-base text-warning-foreground">
              {readiness.unresolved_fingerprints.length}
            </strong>
          </div>
          <div className="rounded-lg border border-border-subtle bg-surface/50 p-3">
            <span className="block text-[11px] text-muted-foreground">Revisão da execução</span>
            <strong className="financial-figure text-base text-foreground">#{revision}</strong>
          </div>
        </div>

        {effectiveResult && (
          <div
            role="status"
            className="space-y-1.5 rounded-xl border border-positive/30 bg-positive/10 p-3.5 text-xs text-foreground"
          >
            <p className="font-semibold">
              Importação confirmada com sucesso · {effectiveResult.admitted_count} lançamento(s)
              admitido(s) · {effectiveResult.skipped_count} ignorado(s)
            </p>
            <p className="text-muted-foreground">
              Confirmada em {formatBrDateTime(effectiveResult.confirmed_at)} · chave de idempotência{" "}
              <code>{effectiveResult.idempotency_key}</code>
            </p>
          </div>
        )}

        {runState !== "CONFIRMED" && readiness.blocking_reasons.length > 0 && (
          <ul className="space-y-1 rounded-xl border border-warning/30 bg-warning/10 p-3.5 text-xs text-foreground">
            {readiness.blocking_reasons.map((code) => (
              <li key={code} className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning-foreground" aria-hidden="true" />
                <span>{BLOCKING_REASON_LABELS[code] ?? code}</span>
              </li>
            ))}
          </ul>
        )}

        {actionError && <StatePanel kind="error" compact title="Ação bloqueada" description={actionError} />}

        {runState !== "CONFIRMED" && (
          <div className="space-y-3 border-t border-border-subtle pt-3">
            <label className="flex cursor-pointer items-start gap-2.5 text-xs">
              <input
                type="checkbox"
                checked={holderConfirmed}
                disabled={!readiness.runtime_confirmation_enabled || !readiness.ready}
                onChange={(e) => setHolderConfirmed(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-border accent-brand"
              />
              <span className="text-muted-foreground">
                Confirmo explicitamente que revisei o resumo de efeitos, a conta vinculada e as
                decisões registradas para o digest atual.
              </span>
            </label>

            <div className="flex justify-end">
              <Button
                type="button"
                disabled={
                  busy ||
                  !holderConfirmed ||
                  !readiness.runtime_confirmation_enabled ||
                  !readiness.ready
                }
                onClick={() => void executeConfirmation()}
              >
                {busy ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : !readiness.runtime_confirmation_enabled ? (
                  <Lock className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                )}
                {readiness.runtime_confirmation_enabled
                  ? "Confirmar importação governada"
                  : "Confirmação bloqueada pelo servidor"}
              </Button>
            </div>
          </div>
        )}

        {decisionHistory.length > 0 && (
          <CollapsibleSection
            title="Histórico auditável de decisões"
            subtitle={`${decisionHistory.length} registro(s) append-only`}
            defaultOpen={false}
          >
            <ul className="divide-y divide-border-subtle text-xs">
              {decisionHistory.map((ev) => (
                <li key={ev.decision_id} className="py-2 first:pt-0 last:pb-0">
                  <span className="font-medium text-foreground">
                    Linha #{ev.row_number} · {ACTION_LABELS[ev.action] ?? ev.action}
                  </span>{" "}
                  <span className="text-muted-foreground">
                    (rev. #{ev.run_revision} · {formatBrDateTime(ev.decided_at)})
                  </span>
                  <p className="text-muted-foreground">Motivo: {ev.reason}</p>
                </li>
              ))}
            </ul>
          </CollapsibleSection>
        )}
      </SurfaceCard>
    </div>
  );
}
