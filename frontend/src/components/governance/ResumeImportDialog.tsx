"use client";

import { useEffect, useRef, useState } from "react";
import { Loader2, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { translateImportSource } from "@/lib/formatters";
import {
  resumeImportRun,
  translateRecoveryReason,
  translateResumeError,
  type ImportRecoveryInfo,
} from "@/lib/importGovernance";

interface ResumeImportDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  runId: string;
  fileName: string;
  sourceType: string;
  checksum: string;
  recovery: ImportRecoveryInfo | null | undefined;
  onResumed: () => void;
}

export function ResumeImportDialog({
  open,
  onOpenChange,
  runId,
  fileName,
  sourceType,
  checksum,
  recovery,
  onResumed,
}: ResumeImportDialogProps) {
  const [acknowledged, setAcknowledged] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inFlightRef = useRef(false);

  useEffect(() => {
    if (!open) {
      setAcknowledged(false);
      setError(null);
    }
  }, [open]);

  async function handleConfirmResume() {
    if (!acknowledged || inFlightRef.current) return;
    inFlightRef.current = true;
    setSubmitting(true);
    setError(null);
    try {
      await resumeImportRun(runId, checksum);
      onOpenChange(false);
      onResumed();
    } catch (e: unknown) {
      setError(translateResumeError(e));
    } finally {
      inFlightRef.current = false;
      setSubmitting(false);
    }
  }

  return (
    <ModalDialog
      open={open}
      onOpenChange={(next) => {
        if (!submitting) onOpenChange(next);
      }}
      title="Retomar revisão da importação"
      description="Esta ação devolve o arquivo preservado em staging para revisão. A importação não será confirmada automaticamente."
    >
      <div className="space-y-4 text-xs">
        <div className="rounded-lg border border-border-subtle bg-surface/60 p-3.5 space-y-1.5">
          <p className="font-medium text-foreground">
            {fileName || "Arquivo sem nome"} · {translateImportSource(sourceType)}
          </p>
          <p className="text-muted-foreground">{translateRecoveryReason(recovery?.reason)}</p>
          <p className="text-muted-foreground">
            Após retomar, será necessário executar uma nova análise de efeitos na conta de destino
            antes de decidir pela confirmação.
          </p>
        </div>

        <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border bg-card p-3 text-foreground">
          <input
            type="checkbox"
            checked={acknowledged}
            onChange={(e) => setAcknowledged(e.target.checked)}
            disabled={submitting}
            className="mt-0.5"
          />
          <span>
            Confirmo que desejo retomar a revisão desta importação usando os dados preservados em
            staging, sabendo que nenhuma gravação será confirmada automaticamente.
          </span>
        </label>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-destructive/35 bg-destructive/10 px-3 py-2 text-destructive"
          >
            {error}
          </div>
        )}

        <CollapsibleSection title="Detalhes técnicos de verificação">
          <dl className="space-y-1.5 text-[11px]">
            <div>
              <dt className="text-muted-foreground">Execução</dt>
              <dd className="break-all font-mono text-foreground">{runId}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Assinatura do arquivo (SHA-256)</dt>
              <dd className="break-all font-mono text-foreground">{checksum || "Indisponível"}</dd>
            </div>
            {recovery?.reason && (
              <div>
                <dt className="text-muted-foreground">Código de elegibilidade</dt>
                <dd className="font-mono text-foreground">
                  {recovery.state} · {recovery.reason}
                </dd>
              </div>
            )}
          </dl>
        </CollapsibleSection>

        <div className="flex flex-wrap justify-end gap-2 pt-1">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => onOpenChange(false)}
            disabled={submitting}
          >
            Cancelar
          </Button>
          <Button
            type="button"
            size="sm"
            onClick={() => void handleConfirmResume()}
            disabled={!acknowledged || submitting || !checksum}
          >
            {submitting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {submitting ? "Retomando…" : "Confirmar retomada"}
          </Button>
        </div>
      </div>
    </ModalDialog>
  );
}
