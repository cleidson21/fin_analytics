"use client";

import { useRef, useState } from "react";
import { BookOpenCheck, Loader2, ShieldAlert, Sparkles, XCircle } from "lucide-react";

import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { LocalModelSelector } from "@/components/wealth-intelligence/LocalModelSelector";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import {
  useCachedServerAiAuthorization,
  useLocalModelPreference,
} from "@/lib/localAiPreference";
import { formatBRLDecimalString } from "@/lib/planningLocale";
import type { ProjectionAssumptions, UserProvidedInitialWealthSelector } from "@/lib/planning";

export type ExplainProjectionResponse = {
  state: "BLOCKED" | "APPROVED" | "FALLBACK_DETERMINISTIC";
  code?: string;
  llm_used: boolean;
  fallback_used?: boolean;
  fallback_reason?: string | null;
  provider_id?: string;
  model_id?: string;
  selected_model_id?: string;
  effective_model_id?: string;
  preference_overridden_by_server?: boolean;
  audit_verified?: boolean;
  reason?: string;
  gate: {
    runtime_authorized: boolean;
    durable_audit_ready: boolean;
    r4_gate_open: boolean;
    inference_allowed: boolean;
  };
  validation?: {
    structure: string;
    factual: string;
  };
  explanation: {
    summary?: string;
    financial_meaning?: string;
    important_assumptions?: string[];
    limitations?: string[];
    source_reference_ids?: string[];
  };
  calculated_result?: {
    initial_wealth: string;
    final_wealth: string;
    total_contributions: string;
    total_projected_growth: string;
    horizon_months: number;
  };
  sources: Array<{
    reference_id: string;
    source_type: string;
    owner: string;
    version: string;
  }>;
};

type Props = {
  scenarioId: string;
  initialWealth: UserProvidedInitialWealthSelector;
  assumptions: ProjectionAssumptions;
  contextLabel?: string;
  inferenceAuthorized?: boolean;
};

export function ProjectionExplainerCard({
  scenarioId,
  initialWealth,
  assumptions,
  contextLabel = "projeção",
  inferenceAuthorized,
}: Props) {
  const { modelId } = useLocalModelPreference();
  const cachedServerAuth = useCachedServerAiAuthorization();
  const [data, setData] = useState<ExplainProjectionResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const effectiveInferenceAuthorized: boolean | null = data
    ? Boolean(data.gate?.inference_allowed)
    : inferenceAuthorized !== undefined
      ? inferenceAuthorized
      : cachedServerAuth;

  function cancelExplanation() {
    abortRef.current?.abort();
    abortRef.current = null;
    setBusy(false);
    setCancelled(true);
  }

  async function requestExplanation() {
    if (busy) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setBusy(true);
    setCancelled(false);
    setError(null);
    try {
      const res = await requestFromAPI<ExplainProjectionResponse>("/ai/explain-projection", {
        method: "POST",
        body: JSON.stringify({
          scenario_id: scenarioId,
          initial_wealth: initialWealth,
          assumptions,
          preferred_model_id: modelId,
        }),
        signal: controller.signal,
      });
      setData(res);
    } catch (caught) {
      if (caught instanceof DOMException && caught.name === "AbortError") {
        setCancelled(true);
        return;
      }
      if (caught instanceof APIRequestError) {
        if (caught.status === 401) {
          setError("Sessão expirada. Entre novamente para consultar a explicação.");
        } else if (caught.status === 403) {
          setError("A explicação foi bloqueada pela política de privacidade ou escopo.");
        } else {
          setError("Não foi possível validar a explicação local desta projeção.");
        }
      } else {
        setError("Não foi possível consultar o explicador financeiro local.");
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setBusy(false);
    }
  }

  return (
    <SurfaceCard as="section" aria-label="Explicador financeiro local" className="space-y-4 p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-brand" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-foreground">Explicador financeiro local</h3>
          <ContextualHelp
            label="Como funciona o explicador financeiro local"
            variant="popover"
            icon="info"
            title="Leitura explicativa sobre resultados do motor"
          >
            <p>
              O explicador consome exclusivamente o resultado já calculado pelo motor determinístico.
              Nenhum modelo recalcula patrimônio, rentabilidade, aportes ou metas.
            </p>
            <p>
              Enquanto os requisitos de R4, runtime local e auditoria durável estiverem fechados, a
              explicação permanece em modo determinístico bloqueado para inferência.
            </p>
          </ContextualHelp>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {data && (
            <StatusBadge tone={data.state === "APPROVED" && data.llm_used ? "positive" : "warning"}>
              {data.state === "APPROVED" && data.llm_used
                ? "Explicação IA local validada"
                : data.state === "FALLBACK_DETERMINISTIC"
                  ? "Fallback determinístico (sem IA)"
                  : "Inferência local bloqueada (R4)"}
            </StatusBadge>
          )}
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={busy}
            onClick={() => void requestExplanation()}
          >
            {busy ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                Preparando leitura…
              </>
            ) : (
              <>
                <BookOpenCheck className="h-3.5 w-3.5" aria-hidden="true" />
                {data ? "Atualizar explicação" : `Explicar ${contextLabel}`}
              </>
            )}
          </Button>
          {busy && (
            <Button type="button" variant="outline" size="sm" onClick={cancelExplanation}>
              <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
              Cancelar
            </Button>
          )}
        </div>
      </div>

      <LocalModelSelector
        id={`explainer-local-model-${scenarioId}`}
        variant="inline"
        inferenceAuthorized={effectiveInferenceAuthorized}
        hideStatusBadge={Boolean(data)}
      />

      {cancelled && !busy && (
        <p role="status" className="text-xs text-muted-foreground">
          Explicação interrompida na interface (cancelamento HTTP local; sem comprovação de parada
          imediata da GPU e mantendo os números determinísticos preservados).
        </p>
      )}

      {error && (
        <p role="alert" className="text-xs font-medium text-destructive">
          {error}
        </p>
      )}

      {!data && !error && (
        <p className="text-xs text-muted-foreground">
          Solicite uma leitura estruturada do resultado calculado, premissas, fatores relevantes,
          limitações e referências oficiais do motor.
        </p>
      )}

      {data && (
        <div className="space-y-4 border-t border-border-subtle pt-4">
          {!data.llm_used && data.reason && (
            <div className="flex items-start gap-2.5 rounded-lg border border-warning/30 bg-warning/10 p-3 text-xs text-foreground">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-warning-foreground" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-medium">{data.reason}</p>
                <p className="text-[11px] text-muted-foreground">
                  Origem exibida: Motor determinístico (sem IA) · Runtime autorizado:{" "}
                  {data.gate.runtime_authorized ? "Sim" : "Não"} · Auditoria durável:{" "}
                  {data.gate.durable_audit_ready ? "Ativa" : "Pendente"} · Gate R4:{" "}
                  {data.gate.r4_gate_open ? "Aberto" : "Fechado"}
                </p>
              </div>
            </div>
          )}

          {/* Resultado calculado */}
          <div className="space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
              Resultado calculado
            </p>
            {data.explanation.summary && (
              <p className="text-sm leading-relaxed text-foreground">{data.explanation.summary}</p>
            )}
            {data.calculated_result && (
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                <div className="rounded-lg border border-border-subtle bg-surface/50 p-2.5">
                  <p className="text-[11px] text-muted-foreground">Inicial</p>
                  <p className="financial-figure text-xs font-semibold text-foreground">
                    {formatBRLDecimalString(data.calculated_result.initial_wealth)}
                  </p>
                </div>
                <div className="rounded-lg border border-border-subtle bg-surface/50 p-2.5">
                  <p className="text-[11px] text-muted-foreground">Final projetado</p>
                  <p className="financial-figure text-xs font-semibold text-foreground">
                    {formatBRLDecimalString(data.calculated_result.final_wealth)}
                  </p>
                </div>
                <div className="rounded-lg border border-border-subtle bg-surface/50 p-2.5">
                  <p className="text-[11px] text-muted-foreground">Aportes</p>
                  <p className="financial-figure text-xs font-semibold text-foreground">
                    {formatBRLDecimalString(data.calculated_result.total_contributions)}
                  </p>
                </div>
                <div className="rounded-lg border border-border-subtle bg-surface/50 p-2.5">
                  <p className="text-[11px] text-muted-foreground">Crescimento</p>
                  <p className="financial-figure text-xs font-semibold text-foreground">
                    {formatBRLDecimalString(data.calculated_result.total_projected_growth)}
                  </p>
                </div>
              </div>
            )}
          </div>

          {/* Fatores relevantes */}
          {data.explanation.financial_meaning && (
            <div className="space-y-1">
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Fatores relevantes
              </p>
              <p className="text-xs leading-relaxed text-muted-foreground">
                {data.explanation.financial_meaning}
              </p>
            </div>
          )}

          {/* Premissas & Limitações */}
          <div className="grid gap-4 sm:grid-cols-2">
            {data.explanation.important_assumptions &&
              data.explanation.important_assumptions.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                    Premissas
                  </p>
                  <ul className="list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                    {data.explanation.important_assumptions.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}

            {data.explanation.limitations && data.explanation.limitations.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                  Limitações
                </p>
                <ul className="list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                  {data.explanation.limitations.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* Referências às fontes */}
          {data.sources.length > 0 && (
            <CollapsibleSection
              title={`Referências às fontes (${data.sources.length})`}
              subtitle="Origens vinculadas pelo motor de cálculo"
              defaultOpen={false}
            >
              <ul className="space-y-1.5 text-xs text-muted-foreground">
                {data.sources.map((src) => (
                  <li
                    key={src.reference_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface/40 px-3 py-2"
                  >
                    <span className="font-mono text-[11px] text-foreground">{src.reference_id}</span>
                    <span>
                      {src.source_type} · v{src.version}
                    </span>
                  </li>
                ))}
              </ul>
            </CollapsibleSection>
          )}
        </div>
      )}
    </SurfaceCard>
  );
}
