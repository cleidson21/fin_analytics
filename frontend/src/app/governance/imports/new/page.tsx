"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, ArrowRight, Check, ClipboardPaste, FileUp, Loader2 } from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { FieldLabel, Input, Select, Textarea } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { translateImportSource } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface ImportResponse {
  run_id: string;
  preview: Record<string, unknown>;
}

interface PreviewData {
  detected_file_type?: string;
  total_rows?: number;
  valid_rows?: number;
  invalid_rows?: number;
  period_start?: string;
  period_end?: string;
  tickers_found?: string[];
  errors?: string[];
  run_id?: string;
}

const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

const IMPORT_STEPS = [
  { id: 1, label: "Origem" },
  { id: 2, label: "Arquivo" },
  { id: 3, label: "Prévia" },
  { id: 4, label: "Revisão" },
  { id: 5, label: "Confirmação" },
] as const;

export default function GovernanceUploadPage() {
  const router = useRouter();
  const [sourceType, setSourceType] = useState<string>("MYPROFIT_PROVENTOS");
  const [rawText, setRawText] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [effectiveDate, setEffectiveDate] = useState("");
  const [exportDate, setExportDate] = useState("");
  const [exportScope, setExportScope] = useState("");
  const [custody, setCustody] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [preview, setPreview] = useState<PreviewData | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const isPasteMode = sourceType === "PIERRE";
  const currentStep = preview ? 3 : selectedFile || rawText.trim() ? 2 : 1;

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      setSelectedFile(e.dataTransfer.files[0]);
      setPreview(null);
      setErrorMsg(null);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setSelectedFile(e.target.files[0]);
      setPreview(null);
      setErrorMsg(null);
    }
  };

  async function handleSubmit(event?: React.FormEvent) {
    if (event) event.preventDefault();
    if (isSubmitting) return;
    if (isPasteMode && rawText.trim().length === 0) return;
    if (!isPasteMode && !selectedFile) return;
    if (!isPasteMode && selectedFile && selectedFile.size > MAX_UPLOAD_BYTES) {
      setErrorMsg("O arquivo excede o limite máximo de 5 MiB permitido para importação.");
      return;
    }

    setIsSubmitting(true);
    setErrorMsg(null);
    setPreview(null);

    try {
      const formData = new FormData();
      formData.append("source_type", sourceType);
      if (sourceType.startsWith("MYPROFIT_")) {
        if (sourceType === "MYPROFIT_ATIVOS" && effectiveDate) {
          formData.append("declared_effective_date", effectiveDate);
        }
        if (exportDate) formData.append("declared_export_date", exportDate);
        if (exportScope.trim()) formData.append("declared_export_scope", exportScope.trim());
        if (custody.trim()) formData.append("declared_custody", custody.trim());
      }

      if (isPasteMode) {
        formData.append("raw_text", rawText);
      } else if (selectedFile) {
        formData.append("file", selectedFile);
      }

      const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL;
      const token = typeof window !== "undefined" ? localStorage.getItem("fin_token") : null;

      const res = await fetch(`${API_BASE_URL}/governance/imports/upload`, {
        method: "POST",
        body: formData,
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });

      if (!res.ok) {
        let errText =
          res.status === 413
            ? "O arquivo excede o limite máximo de 5 MiB permitido para importação."
            : `Erro ${res.status}: ${res.statusText}`;
        try {
          const errData = await res.json();
          if (errData.detail) {
            if (
              typeof errData.detail === "object" &&
              errData.detail !== null &&
              errData.detail.code === "IMPORT_FILE_TOO_LARGE"
            ) {
              errText = "O arquivo excede o limite máximo de 5 MiB permitido para importação.";
            } else {
              errText =
                typeof errData.detail === "string"
                  ? errData.detail
                  : JSON.stringify(errData.detail);
            }
          }
        } catch {
          // Keep HTTP fallback
        }
        throw new Error(errText);
      }

      const response: ImportResponse = await res.json();
      setPreview({ ...(response.preview as PreviewData), run_id: response.run_id });

      if (isPasteMode) {
        router.push(`/governance/imports/review?run=${encodeURIComponent(response.run_id)}`);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro desconhecido ao processar arquivo");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <PageLayout title="Nova importação" hideTitle>
      <div className="mx-auto max-w-4xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/governance/imports"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Voltar para Importações
          </Link>
          <StatusBadge tone="neutral">{translateImportSource(sourceType)}</StatusBadge>
        </div>

        {/* Progressive 5-Step Flow Indicator */}
        <nav aria-label="Etapas da importação">
          <ol className="grid grid-cols-5 gap-2">
            {IMPORT_STEPS.map((step) => {
              const done = step.id < currentStep;
              const active = step.id === currentStep;
              return (
                <li
                  key={step.id}
                  className={cn(
                    "flex items-center gap-2 rounded-lg border px-2.5 py-2 text-xs transition-colors",
                    active
                      ? "border-brand/40 bg-brand-subtle/70 font-semibold text-foreground"
                      : done
                        ? "border-border bg-card text-foreground"
                        : "border-border-subtle bg-surface/40 text-muted-foreground",
                  )}
                >
                  <span
                    className={cn(
                      "flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold",
                      done
                        ? "bg-brand text-brand-foreground"
                        : active
                          ? "bg-brand/20 text-brand"
                          : "bg-muted text-muted-foreground",
                    )}
                  >
                    {done ? <Check className="h-3 w-3" aria-hidden="true" /> : step.id}
                  </span>
                  <span className="truncate">{step.label}</span>
                </li>
              );
            })}
          </ol>
        </nav>

        <SurfaceCard as="section" aria-label="Configuração e envio de arquivo" className="space-y-6 p-5 sm:p-6">
          {/* Step 1: Origin */}
          <div className="space-y-2">
            <FieldLabel htmlFor="import-source-type">1. Origem dos dados</FieldLabel>
            <Select
              id="import-source-type"
              value={sourceType}
              onChange={(e) => {
                setSourceType(e.target.value);
                setPreview(null);
                setErrorMsg(null);
                setSelectedFile(null);
                setRawText("");
              }}
              className="sm:max-w-sm"
            >
              <option value="MYPROFIT_ATIVOS">MyProfit — Ativos (CSV)</option>
              <option value="MYPROFIT_PROVENTOS">MyProfit — Proventos (CSV)</option>
              <option value="MYPROFIT_EVOLUCAO">MyProfit — Evolução (CSV)</option>
            </Select>
            <p className="text-xs leading-relaxed text-muted-foreground">
              Proventos usam a data de pagamento de cada linha e Evolução usa a competência mensal.
              Símbolos como R$ indicam moeda de apresentação, não moeda nativa do ativo nem moeda
              efetiva de pagamento.
            </p>
          </div>

          {/* Optional Owner Declarations (progressive disclosure, separated from source evidence) */}
          <CollapsibleSection
            title="Declarações opcionais do titular (separadas das evidências da fonte)"
            defaultOpen={sourceType === "MYPROFIT_ATIVOS"}
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {sourceType === "MYPROFIT_ATIVOS" && (
                <div>
                  <FieldLabel htmlFor="import-effective-date">
                    Data de referência da posição (se conhecida)
                  </FieldLabel>
                  <Input
                    id="import-effective-date"
                    type="date"
                    value={effectiveDate}
                    onChange={(event) => setEffectiveDate(event.target.value)}
                  />
                </div>
              )}
              <div>
                <FieldLabel htmlFor="import-export-date">Data da exportação (se conhecida)</FieldLabel>
                <Input
                  id="import-export-date"
                  type="date"
                  value={exportDate}
                  onChange={(event) => setExportDate(event.target.value)}
                />
              </div>
              <div>
                <FieldLabel htmlFor="import-export-scope">Escopo da exportação declarado</FieldLabel>
                <Input
                  id="import-export-scope"
                  value={exportScope}
                  maxLength={160}
                  onChange={(event) => setExportScope(event.target.value)}
                  placeholder="Carteira ou recorte incluído"
                />
              </div>
              <div>
                <FieldLabel htmlFor="import-custody">
                  Custódia única do recorte (se comprovada)
                </FieldLabel>
                <Input
                  id="import-custody"
                  value={custody}
                  maxLength={160}
                  onChange={(event) => setCustody(event.target.value)}
                  placeholder="Opcional"
                />
              </div>
            </div>
          </CollapsibleSection>

          {/* Step 2: File Upload or Paste */}
          {isPasteMode ? (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="flex items-center gap-2">
                <ClipboardPaste className="h-4 w-4 text-brand" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-foreground">2. Colar extrato</h2>
              </div>
              <Textarea
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                rows={10}
                placeholder="Cole aqui as linhas copiadas…"
              />
              <Button type="submit" disabled={isSubmitting || rawText.trim().length === 0}>
                {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
                Processar e revisar
              </Button>
            </form>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center gap-2">
                <FileUp className="h-4 w-4 text-brand" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-foreground">2. Arquivo da origem</h2>
              </div>

              {!preview && (
                <div
                  onDragOver={handleDragOver}
                  onDrop={handleDrop}
                  onClick={() => document.getElementById("fileInput")?.click()}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      document.getElementById("fileInput")?.click();
                    }
                  }}
                  className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-border bg-surface/50 px-6 py-12 text-center transition-colors hover:border-brand/50 hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <FileUp className="mb-3 h-8 w-8 text-brand/70" aria-hidden="true" />
                  <p className="text-sm font-medium text-foreground">
                    Arraste o arquivo CSV aqui ou clique para selecionar
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Formatos aceitos: .csv, .txt, .xlsx · Nenhum dado é gravado antes da revisão
                  </p>
                  <input
                    id="fileInput"
                    type="file"
                    accept=".csv,.txt,.xlsx"
                    className="hidden"
                    onChange={handleFileSelect}
                  />
                </div>
              )}

              {selectedFile && !preview && (
                <div className="flex flex-col justify-between gap-3 rounded-xl border border-brand/30 bg-brand-subtle/40 px-4 py-3.5 sm:flex-row sm:items-center">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <FileUp className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
                    <span className="truncate text-sm font-medium text-foreground">
                      {selectedFile.name}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setSelectedFile(null)}
                      disabled={isSubmitting}
                    >
                      Trocar
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => void handleSubmit()}
                      disabled={isSubmitting}
                    >
                      {isSubmitting && (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      )}
                      {isSubmitting ? "Validando…" : "Validar arquivo"}
                    </Button>
                  </div>
                </div>
              )}
            </div>
          )}

          {errorMsg && (
            <div
              role="alert"
              className="rounded-lg border border-destructive/35 bg-destructive/10 px-4 py-3 text-xs text-destructive"
            >
              {errorMsg}
            </div>
          )}

          {/* Step 3: Validation Preview */}
          {preview && !isPasteMode && (
            <div className="space-y-4 border-t border-border-subtle pt-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-foreground">
                    3. Prévia da validação do arquivo
                  </h2>
                  <p className="text-xs text-muted-foreground">
                    A etapa seguinte analisará efeitos e conflitos contra os registros existentes.
                  </p>
                </div>
                <StatusBadge tone="info">
                  {preview.detected_file_type
                    ? translateImportSource(preview.detected_file_type)
                    : "Validado"}
                </StatusBadge>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <FinancialKpiCard label="Total de linhas" value={String(preview.total_rows ?? 0)} />
                <FinancialKpiCard
                  label="Linhas válidas"
                  value={String(preview.valid_rows ?? 0)}
                  valueClassName="text-financial-positive"
                />
                <FinancialKpiCard
                  label="Inválidas / alertas"
                  value={String(preview.invalid_rows ?? preview.errors?.length ?? 0)}
                  valueClassName={
                    (preview.invalid_rows ?? preview.errors?.length ?? 0) > 0
                      ? "text-warning-foreground"
                      : undefined
                  }
                />
              </div>

              {preview.errors && preview.errors.length > 0 && (
                <div className="rounded-lg border border-destructive/30 bg-destructive/8 p-4 text-xs">
                  <p className="mb-1.5 font-semibold text-destructive">Erros e avisos encontrados</p>
                  <ul className="list-disc space-y-1 pl-4 text-foreground/90">
                    {preview.errors.map((err, i) => (
                      <li key={i}>{err}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="flex flex-col gap-2.5 pt-2 sm:flex-row sm:justify-end">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setSelectedFile(null);
                    setPreview(null);
                  }}
                >
                  Descartar arquivo
                </Button>
                <Button
                  type="button"
                  onClick={() =>
                    router.push(
                      `/governance/imports/review?run=${encodeURIComponent(preview.run_id ?? "")}`,
                    )
                  }
                >
                  Continuar para revisão
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </div>
          )}
        </SurfaceCard>
      </div>
    </PageLayout>
  );
}
