"use client";

import { AlertTriangle, Cpu } from "lucide-react";

import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Select } from "@/components/ui/Field";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  useLocalModelPreference,
  type HomologatedLocalModelId,
} from "@/lib/localAiPreference";

type Props = {
  id: string;
  variant?: "inline" | "card";
  inferenceAuthorized?: boolean | null;
  detectedModels?: string[];
  hideStatusBadge?: boolean;
};

export function LocalModelSelector({
  id,
  variant = "inline",
  inferenceAuthorized = false,
  detectedModels,
  hideStatusBadge = false,
}: Props) {
  const { modelId, setModelId, modelMeta, options } = useLocalModelPreference();
  const isDetected =
    detectedModels && detectedModels.length > 0 ? detectedModels.includes(modelId) : null;

  if (variant === "inline") {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <label htmlFor={id} className="sr-only">
          Modelo local padrão
        </label>
        <Select
          id={id}
          value={modelId}
          onChange={(e) => setModelId(e.target.value as HomologatedLocalModelId)}
          className="h-8 w-52 text-xs"
          aria-label="Modelo local padrão"
        >
          {options.map((opt) => (
            <option key={opt.id} value={opt.id}>
              {opt.shortLabel}
            </option>
          ))}
        </Select>
        {!hideStatusBadge && (
          <StatusBadge tone={inferenceAuthorized === true ? "positive" : "neutral"}>
            {inferenceAuthorized === true
              ? "IA local ativa"
              : inferenceAuthorized === null
                ? "Política controlada pelo servidor"
                : "Inferência local bloqueada (R4)"}
          </StatusBadge>
        )}
        <ContextualHelp
          label="Sobre a seleção de modelo local"
          variant="popover"
          icon="info"
          title="Modelo local preparado (LOCAL_ONLY)"
        >
          <p>
            Preferência aplicada em Configurações, Advisor, Copilot e explicações de
            Planejamento/FIRE: <strong className="text-foreground">{modelMeta.label}</strong> (
            {modelMeta.vramProfile}).
          </p>
          <p>
            {inferenceAuthorized
              ? "A inferência local está autorizada no servidor em modo LOCAL_ONLY."
              : "A seleção prepara o perfil local sem ativar inferência sobre dados financeiros reais enquanto o gate R4 e a auditoria durável estiverem fechados."}
          </p>
          {modelMeta.warning && <p className="text-warning-foreground">{modelMeta.warning}</p>}
        </ContextualHelp>
      </div>
    );
  }

  return (
    <div className="space-y-3 py-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <Cpu className="h-4 w-4 text-brand" aria-hidden="true" />
            <p className="text-sm font-medium text-foreground">Modelo local padrão (Ollama)</p>
            <StatusBadge tone={modelMeta.recommended ? "positive" : "warning"}>
              {modelMeta.recommended ? "Homologado · Padrão" : "Experimental · Limite VRAM"}
            </StatusBadge>
            {isDetected !== null && (
              <StatusBadge tone={isDetected ? "info" : "neutral"}>
                {isDetected ? "Presente na sonda local" : "Não encontrado na última sonda"}
              </StatusBadge>
            )}
          </div>
          <p className="text-xs text-muted-foreground">{modelMeta.summary}</p>
        </div>

        <div className="w-full sm:w-72">
          <FieldLabel htmlFor={id}>Modelo selecionado</FieldLabel>
          <Select
            id={id}
            value={modelId}
            onChange={(e) => setModelId(e.target.value as HomologatedLocalModelId)}
            className="h-9"
          >
            {options.map((opt) => (
              <option key={opt.id} value={opt.id}>
                {opt.label}
              </option>
            ))}
          </Select>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface/50 px-3 py-2 text-xs text-muted-foreground">
        <span>
          Disponibilidade do modelo:{" "}
          <strong className="text-foreground">
            {isDetected === null
              ? "Não sondada sob demanda"
              : isDetected
                ? "Presente na sonda local"
                : "Não detectado na sonda"}
          </strong>{" "}
          · {modelMeta.vramProfile}
        </span>
        <span>
          Autorização de execução:{" "}
          <strong className="text-foreground">
            {inferenceAuthorized
              ? "Autorizada no servidor (LOCAL_ONLY)"
              : "Bloqueada (gate R4 e auditoria durável pendentes)"}
          </strong>
        </span>
      </div>

      {modelMeta.warning && (
        <div
          role="note"
          className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-foreground"
        >
          <AlertTriangle
            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning-foreground"
            aria-hidden="true"
          />
          <span>{modelMeta.warning}</span>
        </div>
      )}
    </div>
  );
}
