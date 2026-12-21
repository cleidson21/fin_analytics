"use client";

import { useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  FileCheck2,
  History,
  Loader2,
  ShieldAlert,
  Upload,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { formatBrMonth } from "@/lib/formatters";
import {
  EVOLUTION_FIELD_META,
  formatEvolutionFieldValue,
  translateD7Error,
  type D7BaselineConfirmResponse,
  type D7BaselinePreviewResponse,
  type D7EvidencePreviewResponse,
} from "@/lib/importGovernance";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";

type D7Path = "EVIDENCE" | "BASELINE";

interface EvolutionRegularizationD7PanelProps {
  runId: string;
  runStatus: string;
  accountId: string;
  onConfirmed?: () => void;
}

export function EvolutionRegularizationD7Panel({
  runId,
  runStatus,
  accountId,
  onConfirmed,
}: EvolutionRegularizationD7PanelProps) {
  const canEstablishBaseline = runStatus === "RUNNING";
  const [activePath, setActivePath] = useState<D7Path>(
    canEstablishBaseline ? "BASELINE" : "EVIDENCE",
  );
  const [exportScope, setExportScope] = useState("");
  const [currency, setCurrency] = useState("");
  const [reason, setReason] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [ackNoEquivalence, setAckNoEquivalence] = useState(false);

  const [evidencePreview, setEvidencePreview] = useState<D7EvidencePreviewResponse | null>(null);
  const [baselinePreview, setBaselinePreview] = useState<D7BaselinePreviewResponse | null>(null);
  const [confirmReceipt, setConfirmReceipt] = useState<{
    kind: D7Path;
    message: string;
    transitionId?: string;
  } | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [effectsFilter, setEffectsFilter] = useState<"CHANGED" | "ALL">("CHANGED");
  const [expandedMonths, setExpandedMonths] = useState<Record<string, boolean>>({});

  function invalidatePreviews() {
    setEvidencePreview(null);
    setBaselinePreview(null);
    setAckNoEquivalence(false);
    setErrorMessage(null);
  }

  function validateCommonFields(): string | null {
    if (!accountId.trim()) return "Selecione a conta de destino antes de iniciar a regularização.";
    if (!exportScope.trim()) {
      return "Informe explicitamente o escopo da exportação MyProfit (não presumido automaticamente).";
    }
    if (!currency) {
      return "Selecione explicitamente a moeda de apresentação do arquivo (BRL, USD ou EUR).";
    }
    if (!file) return "Selecione o arquivo original correspondente a esta execução.";
    if (activePath === "BASELINE" && !reason.trim()) {
      return "Informe o motivo objetivo para estabelecer a nova base de referência observada.";
    }
    return null;
  }

  function buildFormData(extra?: Record<string, string>): FormData {
    const fd = new FormData();
    fd.append("account_id", accountId.trim());
    fd.append("export_scope", exportScope.trim());
    fd.append("presentation_currency", currency);
    if (activePath === "BASELINE") {
      fd.append("reason", reason.trim());
    }
    if (extra) {
      for (const [k, v] of Object.entries(extra)) {
        fd.append(k, v);
      }
    }
    if (file) {
      fd.append("file", file);
    }
    return fd;
  }

  async function handlePreview() {
    const validationErr = validateCommonFields();
    if (validationErr) {
      setErrorMessage(validationErr);
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    setConfirmReceipt(null);
    try {
      if (activePath === "EVIDENCE") {
        const res = await requestLedgerFromAPI<D7EvidencePreviewResponse>(
          `/governance/imports/${encodeURIComponent(runId)}/evolution-evidence/preview`,
          { method: "POST", body: buildFormData() },
        );
        setEvidencePreview(res);
        setBaselinePreview(null);
      } else {
        const res = await requestLedgerFromAPI<D7BaselinePreviewResponse>(
          `/governance/imports/${encodeURIComponent(runId)}/observed-baseline/preview`,
          { method: "POST", body: buildFormData() },
        );
        setBaselinePreview(res);
        setEvidencePreview(null);
        setAckNoEquivalence(false);
        setEffectsFilter(res.changed_months > 0 && res.changed_months < res.source_rows ? "CHANGED" : "ALL");
        setExpandedMonths({});
      }
    } catch (caught) {
      const translated = translateD7Error(caught);
      if (translated.invalidatePreview) {
        setEvidencePreview(null);
        setBaselinePreview(null);
      }
      setErrorMessage(translated.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm() {
    if (activePath === "EVIDENCE") {
      if (!evidencePreview?.digest) {
        setErrorMessage("Gere a prévia documental antes de confirmar.");
        return;
      }
      setBusy(true);
      setErrorMessage(null);
      try {
        const res = await requestLedgerFromAPI<D7EvidencePreviewResponse>(
          `/governance/imports/${encodeURIComponent(runId)}/evolution-evidence/confirm`,
          {
            method: "POST",
            body: buildFormData({ expected_digest: evidencePreview.digest }),
          },
        );
        setConfirmReceipt({
          kind: "EVIDENCE",
          message: res.already_bound
            ? "Evidência documental já estava vinculada com a mesma assinatura."
            : "Evidência documental vinculada com sucesso ao histórico deste run.",
        });
        onConfirmed?.();
      } catch (caught) {
        const translated = translateD7Error(caught);
        if (translated.invalidatePreview) setEvidencePreview(null);
        setErrorMessage(translated.message);
      } finally {
        setBusy(false);
      }
      return;
    }

    if (!baselinePreview?.digest) {
      setErrorMessage("Gere a prévia da nova base observada antes de confirmar.");
      return;
    }
    if (!ackNoEquivalence) {
      setErrorMessage(
        "Marque o aceite explícito de que a nova base não certifica equivalência histórica nem 10.5-B.",
      );
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const res = await requestLedgerFromAPI<D7BaselineConfirmResponse>(
        `/governance/imports/${encodeURIComponent(runId)}/observed-baseline/confirm`,
        {
          method: "POST",
          body: buildFormData({
            expected_digest: baselinePreview.digest,
            acknowledge_no_equivalence: "true",
          }),
        },
      );
      setConfirmReceipt({
        kind: "BASELINE",
        transitionId: res.transition_id,
        message: res.already_confirmed
          ? "Nova base de referência já confirmada anteriormente com a mesma assinatura."
          : "Nova base de referência observada estabelecida. As observações anteriores foram preservadas em histórico append-only.",
      });
      onConfirmed?.();
    } catch (caught) {
      const translated = translateD7Error(caught);
      if (translated.invalidatePreview) {
        setBaselinePreview(null);
        setAckNoEquivalence(false);
      }
      setErrorMessage(translated.message);
    } finally {
      setBusy(false);
    }
  }

  const visibleEffects = useMemo(() => {
    if (!baselinePreview) return [];
    if (effectsFilter === "CHANGED") {
      return baselinePreview.effects.filter((row) => row.changed_fields.length > 0);
    }
    return baselinePreview.effects;
  }, [baselinePreview, effectsFilter]);

  function toggleMonth(month: string) {
    setExpandedMonths((prev) => ({ ...prev, [month]: !prev[month] }));
  }

  return (
    <SurfaceCard as="section" aria-label="Regularização de Evolução MyProfit (D7)">
      <SurfaceCardHeader>
        <div className="flex flex-wrap items-center gap-2">
          <History className="h-4 w-4 text-brand" aria-hidden="true" />
          <SurfaceCardEyebrow>Regularização de dados legados (D7)</SurfaceCardEyebrow>
          <ContextualHelp
            label="Quando usar cada caminho D7"
            variant="popover"
            icon="info"
            title="Caminhos de regularização de Evolução"
          >
            <p>
              <strong>A. Recuperar evidência documental:</strong> use quando você possui o arquivo
              original de um run histórico que não teve hash/escopo/moeda registrados. Não altera
              valores financeiros.
            </p>
            <p>
              <strong>B. Estabelecer nova base observada:</strong> use em uma importação aguardando
              revisão que cobre todas as competências ativas da conta quando não é possível
              comprovar equivalência do arquivo legado. Preserva todas as linhas anteriores em
              histórico append-only, sem certificar 10.5-B.
            </p>
          </ContextualHelp>
        </div>
        <StatusBadge tone="neutral">Requer arquivo original</StatusBadge>
      </SurfaceCardHeader>

      <SurfaceCardContent className="space-y-4">
        <SegmentedTabs
          activeId={activePath}
          onChange={(id) => {
            setActivePath(id as D7Path);
            invalidatePreviews();
            setConfirmReceipt(null);
          }}
          ariaLabel="Escolher caminho de regularização D7"
          items={[
            {
              id: "EVIDENCE",
              label: "A. Recuperar evidência documental",
            },
            ...(canEstablishBaseline
              ? [{ id: "BASELINE", label: "B. Nova base observada" }]
              : []),
          ]}
        />

        <p className="rounded-lg border border-border-subtle bg-surface/60 px-3.5 py-2.5 text-xs text-muted-foreground">
          {activePath === "EVIDENCE" ? (
            <>
              <strong className="text-foreground">Aplicável quando:</strong> você tem o arquivo
              original deste run e deseja registrar a assinatura SHA-256, o escopo declarado e a
              moeda observada sem alterar os valores já gravados.
            </>
          ) : (
            <>
              <strong className="text-foreground">Aplicável quando:</strong> o histórico legado não
              possui evidência equivalente e você deseja substituir toda a série ativa por este
              arquivo completo. As competências anteriores permanecem em histórico append-only.
            </>
          )}
        </p>

        {/* Explicit inputs — zero silent defaults */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <FieldLabel htmlFor="d7-export-scope">Escopo declarado da exportação</FieldLabel>
            <Input
              id="d7-export-scope"
              value={exportScope}
              onChange={(e) => {
                setExportScope(e.target.value);
                invalidatePreviews();
              }}
              placeholder="Ex.: Carteira Principal"
            />
          </div>

          <div>
            <FieldLabel htmlFor="d7-currency">Moeda de apresentação</FieldLabel>
            <Select
              id="d7-currency"
              value={currency}
              onChange={(e) => {
                setCurrency(e.target.value);
                invalidatePreviews();
              }}
            >
              <option value="">Selecione explicitamente…</option>
              <option value="BRL">BRL (Real brasileiro)</option>
              <option value="USD">USD (Dólar americano)</option>
              <option value="EUR">EUR (Euro)</option>
            </Select>
          </div>

          <div>
            <FieldLabel htmlFor="d7-file">Arquivo original do run</FieldLabel>
            <Input
              id="d7-file"
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                invalidatePreviews();
              }}
            />
          </div>
        </div>

        {activePath === "BASELINE" && (
          <div>
            <FieldLabel htmlFor="d7-reason">
              Motivo para estabelecer nova base de referência observada
            </FieldLabel>
            <Input
              id="d7-reason"
              value={reason}
              onChange={(e) => {
                setReason(e.target.value);
                invalidatePreviews();
              }}
              placeholder="Ex.: Série legada sem arquivo original; substituindo pela exportação integral auditada"
              maxLength={500}
            />
          </div>
        )}

        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-3.5 py-2.5 text-xs text-destructive"
          >
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}

        {confirmReceipt && (
          <div
            role="status"
            className="flex items-start gap-2 rounded-lg border border-financial-positive/30 bg-financial-positive/10 px-3.5 py-2.5 text-xs text-foreground"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-financial-positive" aria-hidden="true" />
            <div className="space-y-0.5">
              <p className="font-medium">{confirmReceipt.message}</p>
              {confirmReceipt.transitionId && (
                <p className="font-mono text-[11px] text-muted-foreground">
                  Transição: {confirmReceipt.transitionId}
                </p>
              )}
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" variant="outline" size="sm" disabled={busy} onClick={() => void handlePreview()}>
            {busy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {activePath === "EVIDENCE" ? "Analisar evidência documental" : "Analisar efeitos da nova base"}
          </Button>
        </div>

        {/* PATH A PREVIEW RESULT */}
        {evidencePreview && (
          <div className="space-y-3 rounded-xl border border-border-subtle bg-surface/50 p-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FileCheck2 className="h-4 w-4 text-brand" aria-hidden="true" />
                <span className="font-semibold text-foreground">
                  Evidência documental pronta para vínculo
                </span>
              </div>
              <StatusBadge tone="positive">{evidencePreview.source_rows} competências verificadas</StatusBadge>
            </div>
            <dl className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              <div>
                <dt className="text-[11px] text-muted-foreground">Escopo declarado</dt>
                <dd className="font-medium text-foreground">{evidencePreview.export_scope.value}</dd>
              </div>
              <div>
                <dt className="text-[11px] text-muted-foreground">Moeda observada</dt>
                <dd className="font-medium text-foreground">
                  {evidencePreview.presentation_currency.value}
                </dd>
              </div>
              <div>
                <dt className="text-[11px] text-muted-foreground">Alteração financeira</dt>
                <dd className="font-medium text-foreground">Nenhuma (somente vínculo documental)</dd>
              </div>
            </dl>
            <CollapsibleSection title="Detalhes técnicos (SHA-256 e digest)">
              <p className="break-all font-mono text-[11px] text-muted-foreground">
                SHA-256 recalculado: {evidencePreview.independently_recalculated_sha256} · Digest:{" "}
                {evidencePreview.digest}
              </p>
            </CollapsibleSection>
            <Button type="button" size="sm" disabled={busy} onClick={() => void handleConfirm()}>
              Confirmar vínculo documental
            </Button>
          </div>
        )}

        {/* PATH B PREVIEW RESULT — Compact summary table designed for 52 competences + N changed */}
        {baselinePreview && (
          <div className="space-y-4 rounded-xl border border-border-subtle bg-surface/50 p-4 text-xs">
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              <div className="rounded-lg border border-border-subtle bg-card p-3">
                <p className="text-[11px] text-muted-foreground">Competências cobertas</p>
                <p className="financial-figure mt-0.5 text-base font-semibold text-foreground">
                  {baselinePreview.source_rows}
                </p>
              </div>
              <div className="rounded-lg border border-border-subtle bg-card p-3">
                <p className="text-[11px] text-muted-foreground">Competências alteradas</p>
                <p className="financial-figure mt-0.5 text-base font-semibold text-warning-foreground">
                  {baselinePreview.changed_months}
                </p>
              </div>
              <div className="rounded-lg border border-border-subtle bg-card p-3">
                <p className="text-[11px] text-muted-foreground">Origem e moeda</p>
                <p className="mt-0.5 truncate font-semibold text-foreground">
                  {baselinePreview.export_scope.value} · {baselinePreview.presentation_currency.value}
                </p>
              </div>
              <div className="rounded-lg border border-border-subtle bg-card p-3">
                <p className="text-[11px] text-muted-foreground">Histórico anterior</p>
                <p className="mt-0.5 font-semibold text-financial-positive">
                  Preservado (append-only)
                </p>
              </div>
            </div>

            <div className="flex items-start gap-2 rounded-lg border border-warning/35 bg-warning/10 p-3 text-xs text-foreground">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning-foreground" aria-hidden="true" />
              <p className="leading-relaxed">
                <strong>Limitações da nova base:</strong> autoridade{" "}
                <strong>observada pela fonte</strong>; não certifica equivalência com o arquivo
                legado anterior nem libera reconciliação 10.5-B. Competências sem diferença não
                precisam ser abertas individualmente.
              </p>
            </div>

            {/* Filter toggle: changed only vs all (avoids forcing 52 manual clicks) */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <SegmentedTabs
                activeId={effectsFilter}
                onChange={(id) => setEffectsFilter(id as "CHANGED" | "ALL")}
                ariaLabel="Filtrar competências da prévia da nova base"
                items={[
                  {
                    id: "CHANGED",
                    label: "Somente alteradas",
                    count: baselinePreview.changed_months,
                  },
                  {
                    id: "ALL",
                    label: "Todas as competências",
                    count: baselinePreview.source_rows,
                  },
                ]}
              />
              <span className="text-[11px] text-muted-foreground">
                {baselinePreview.source_rows - baselinePreview.changed_months} sem alteração de valor
              </span>
            </div>

            <div className="max-h-80 overflow-y-auto rounded-lg border border-border-subtle bg-card">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 border-b border-border bg-surface text-[11px] uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 font-semibold">Competência</th>
                    <th className="px-3 py-2 font-semibold">Situação</th>
                    <th className="px-3 py-2 font-semibold">Campos alterados</th>
                    <th className="px-3 py-2 text-right font-semibold">Detalhe</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle">
                  {visibleEffects.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="px-3 py-6 text-center text-muted-foreground">
                        Nenhuma competência alterada nesta visualização.
                      </td>
                    </tr>
                  ) : (
                    visibleEffects.map((row) => {
                      const hasChanges = row.changed_fields.length > 0;
                      const expanded = Boolean(expandedMonths[row.reference_month]);
                      return (
                        <tr key={row.reference_month} className="align-top">
                          <td className="financial-figure whitespace-nowrap px-3 py-2.5 font-medium text-foreground">
                            {formatBrMonth(row.reference_month)}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2.5">
                            <StatusBadge tone={hasChanges ? "warning" : "neutral"}>
                              {hasChanges ? "Alterada" : "Sem diferença"}
                            </StatusBadge>
                          </td>
                          <td className="px-3 py-2.5 text-muted-foreground">
                            {hasChanges
                              ? row.changed_fields
                                  .map((f) => EVOLUTION_FIELD_META[f]?.label ?? f)
                                  .join(", ")
                              : "Valores equivalentes"}
                            {expanded && hasChanges && (
                              <div className="mt-2.5 space-y-1.5 rounded-lg border border-border-subtle bg-surface/60 p-2.5">
                                {row.changed_fields.map((field) => (
                                  <div
                                    key={field}
                                    className="grid grid-cols-3 gap-2 text-[11px]"
                                  >
                                    <span className="font-medium text-foreground">
                                      {EVOLUTION_FIELD_META[field]?.label ?? field}
                                    </span>
                                    <span className="financial-figure text-muted-foreground">
                                      Ant.:{" "}
                                      {formatEvolutionFieldValue(
                                        field,
                                        row.before[field],
                                        baselinePreview.presentation_currency.value,
                                      )}
                                    </span>
                                    <span className="financial-figure font-medium text-foreground">
                                      Novo:{" "}
                                      {formatEvolutionFieldValue(
                                        field,
                                        row.after[field],
                                        baselinePreview.presentation_currency.value,
                                      )}
                                    </span>
                                  </div>
                                ))}
                              </div>
                            )}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2.5 text-right">
                            {hasChanges ? (
                              <button
                                type="button"
                                aria-expanded={expanded}
                                onClick={() => toggleMonth(row.reference_month)}
                                className="inline-flex items-center gap-1 font-medium text-brand hover:underline"
                              >
                                {expanded ? (
                                  <>
                                    <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                                    Ocultar
                                  </>
                                ) : (
                                  <>
                                    <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                                    Comparar
                                  </>
                                )}
                              </button>
                            ) : (
                              <span className="text-muted-foreground">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            <CollapsibleSection title="Detalhes técnicos (SHA-256 e digest da prévia)">
              <p className="break-all font-mono text-[11px] text-muted-foreground">
                SHA-256 recalculado: {baselinePreview.independently_recalculated_sha256} · Digest:{" "}
                {baselinePreview.digest}
              </p>
            </CollapsibleSection>

            <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border bg-card p-3 text-xs text-foreground">
              <input
                type="checkbox"
                checked={ackNoEquivalence}
                onChange={(e) => setAckNoEquivalence(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-border accent-brand"
              />
              <span>
                Reconheço explicitamente que esta nova base observada não certifica equivalência
                financeira com o histórico legado nem reconciliação 10.5-B, e autorizo preservar o
                histórico anterior em modo append-only.
              </span>
            </label>

            <Button
              type="button"
              size="sm"
              disabled={busy || !ackNoEquivalence}
              onClick={() => void handleConfirm()}
            >
              {busy ? "Confirmando…" : "Confirmar nova base observada"}
            </Button>
          </div>
        )}
      </SurfaceCardContent>
    </SurfaceCard>
  );
}
