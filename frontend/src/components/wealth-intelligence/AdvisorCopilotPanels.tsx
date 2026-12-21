"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Compass,
  Loader2,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { LocalModelSelector } from "@/components/wealth-intelligence/LocalModelSelector";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import {
  formatBrDateTime,
  formatBrPercentDisplay,
  translateAvailability,
} from "@/lib/formatters";
import { useLocalModelPreference } from "@/lib/localAiPreference";
import { cn } from "@/lib/utils";

export type StructuredAdvisorResponse = {
  contract: string;
  month: string;
  as_of_date: string;
  generated_at: string;
  state: string;
  authorized_domains: string[];
  summary: string;
  available_facts: Array<{
    code: string;
    label: string;
    value: string;
    source: string;
    reference: string;
    coverage: string;
    href: string;
  }>;
  attention_points: Array<{
    id: string;
    code: string;
    severity: "INFORMATION" | "ATTENTION" | "OCCURRENCE";
    title: string;
    detail: string;
    source: string;
    reference: string;
    href: string;
  }>;
  next_steps: Array<{
    id: string;
    code: string;
    title: string;
    detail: string;
    href: string;
    cta_label: string;
  }>;
  limitations: string[];
  source_reference_ids: string[];
  allowed_tools: string[];
  read_only: boolean;
  llm_used: boolean;
  fallback_used?: boolean;
  fallback_reason?: string | null;
  generative_gate_state: string;
  selected_model_id?: string;
  effective_model_id?: string;
  preference_overridden_by_server?: boolean;
  audit_verified?: boolean;
  ai_narration?: {
    provider_id: string;
    model_id: string;
    model_version?: string | null;
    validation: { structure: string; factual: string };
    content: {
      resumo: string;
      pontos_de_atencao: string[];
      limitacoes: string[];
      proximos_passos: string[];
    };
    source_reference_ids: string[];
  } | null;
};

export type CopilotSubject = "HOME" | "PLANNING" | "GOAL" | "FIRE";

export type StructuredCopilotResponse = {
  contract: string;
  subject: CopilotSubject;
  as_of_date: string;
  generated_at: string;
  state: string;
  answer: string;
  minimal_context: Record<string, unknown> | null;
  owned_goal_context: Record<string, unknown> | null;
  completeness: string;
  missing_fields: string[];
  sources: Array<{
    reference_id: string;
    source_type: string;
    owner: string;
    version: string;
    as_of_timestamp: string;
  }>;
  source_reference_ids: string[];
  executed_tools: string[];
  read_only: boolean;
  llm_used: boolean;
  fallback_used?: boolean;
  fallback_reason?: string | null;
  generative_gate_state: string;
  selected_model_id?: string;
  effective_model_id?: string;
  preference_overridden_by_server?: boolean;
  audit_verified?: boolean;
  ai_narration?: {
    provider_id: string;
    model_id: string;
    model_version?: string | null;
    validation: { structure: string; factual: string };
    content: {
      resposta: string;
      fatos_verificados: string[];
      informacoes_ausentes: string[];
      limitacoes: string[];
    };
    source_reference_ids: string[];
  } | null;
};

const COPILOT_SUBJECTS: ReadonlyArray<{
  id: CopilotSubject;
  label: string;
  description: string;
  tool: string;
}> = [
  {
    id: "HOME",
    label: "Visão geral (HOME)",
    description: "Contexto mínimo de saúde financeira, metas e investimentos autorizados.",
    tool: "read_home_context",
  },
  {
    id: "PLANNING",
    label: "Planejamento (PLANNING)",
    description: "Premissas, base patrimonial e disponibilidade para projeções.",
    tool: "read_planning_context",
  },
  {
    id: "GOAL",
    label: "Metas (GOAL)",
    description: "Contexto mínimo das metas declaradas (opcionalmente filtrando uma meta por ID).",
    tool: "read_goal_context",
  },
  {
    id: "FIRE",
    label: "Independência financeira (FIRE)",
    description: "Pré-requisitos de elegibilidade, despesas de referência e base FIRE.",
    tool: "read_fire_context",
  },
];

const SOURCE_LABELS: Record<string, string> = {
  MONTHLY_BUDGET: "Orçamento mensal",
  OBSERVED_COMPOSITION: "Composição observada",
  INCOME_MYPROFIT: "Proventos MyProfit",
  OWNED_GOALS: "Metas declaradas",
  MONITOR: "Monitor",
  GOVERNED_CASHFLOW: "Fluxo de caixa",
  RECURRING_EXPENSES: "Despesas recorrentes",
  PIERRE_COMPLETENESS: "Cobertura mensal",
  WEALTH_HOME_HEALTH: "Saúde financeira",
  WEALTH_HOME_INVESTMENTS: "Carteira",
  IMPORT_RUN: "Importação MyProfit",
};

const MISSING_FIELD_LABELS: Record<string, string> = {
  declared_income: "Renda declarada ausente",
  declared_monthly_expenses: "Despesas mensais declaradas ausentes",
  eligible_portfolio: "Carteira elegível indisponível",
  goals: "Metas não cadastradas",
};

function formatSourceLabel(code: string): string {
  return SOURCE_LABELS[code] ?? code;
}

function formatMissingFieldLabel(field: string): string {
  return MISSING_FIELD_LABELS[field] ?? field;
}

function translateScopeError(err: unknown): string {
  if (err instanceof APIRequestError) {
    if (err.status === 401) return "Sessão expirada. Entre novamente para continuar.";
    if (err.code === "INTELLIGENCE_BANKING_SCOPE_DENIED") {
      return "Autorização bancária (Pierre) ausente ou expirada para este recorte.";
    }
    if (err.code === "WEALTH_SCOPE_UNAVAILABLE" || err.code === "INTELLIGENCE_WEALTH_SCOPE_DENIED") {
      return "Autorização de Investimentos (wealth.read) ausente ou expirada para este recorte.";
    }
    if (err.code === "TOOL_DENIED") {
      return "Ferramenta recusada pela política somente leitura R4-B.";
    }
    if (err.status === 403) {
      return "Acesso negado pela autorização do domínio selecionado.";
    }
  }
  return "Não foi possível concluir a análise estruturada no momento.";
}

function formatAdvisorFactDisplay(raw: string): string {
  if (/^-?\d+(?:\.\d+)?%$/.test(raw.trim())) {
    return formatBrPercentDisplay(raw, 2);
  }
  return raw;
}

export function StructuredAdvisorPanel({
  month,
  inferenceAuthorized,
}: {
  month: string;
  inferenceAuthorized?: boolean;
}) {
  const { modelId } = useLocalModelPreference();
  const [domain, setDomain] = useState<"ALL" | "BANKING" | "WEALTH">("ALL");
  const [result, setResult] = useState<StructuredAdvisorResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const effectiveInferenceAuthorized = Boolean(
    inferenceAuthorized ||
      result?.llm_used ||
      result?.generative_gate_state === "APPROVED_LOCAL_AI" ||
      result?.generative_gate_state === "FALLBACK_DETERMINISTIC",
  );

  function cancelAdvisor() {
    abortRef.current?.abort();
    abortRef.current = null;
    setBusy(false);
    setCancelled(true);
  }

  async function runAdvisor() {
    if (busy) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setBusy(true);
    setCancelled(false);
    setError(null);
    try {
      const data = await requestFromAPI<StructuredAdvisorResponse>("/ai/advisor/analyze", {
        method: "POST",
        body: JSON.stringify({ month, domain, preferred_model_id: modelId }),
        signal: controller.signal,
      });
      setResult(data);
    } catch (caught) {
      if (caught instanceof DOMException && caught.name === "AbortError") {
        setCancelled(true);
        return;
      }
      setResult(null);
      setError(translateScopeError(caught));
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <SurfaceCard as="section" aria-label="Advisor financeiro estruturado" className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-brand" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-foreground">Advisor estruturado</h2>
            <StatusBadge tone="neutral">Somente leitura · R4-B</StatusBadge>
            <ContextualHelp
              label="Sobre o Advisor estruturado"
              variant="popover"
              icon="info"
              title="Diagnóstico estruturado sem escrita ou inferência livre"
            >
              <p>
                Reúne fatos disponíveis, pontos de atenção, próximos passos fundamentados e
                limitações respeitando estritamente a autorização do domínio escolhido (Bancário,
                Investimentos ou Completo).
              </p>
            </ContextualHelp>
          </div>

          <div className="flex flex-wrap items-end gap-3">
            <div>
              <FieldLabel htmlFor="advisor-domain">Domínio autorizado</FieldLabel>
              <Select
                id="advisor-domain"
                value={domain}
                onChange={(e) => setDomain(e.target.value as "ALL" | "BANKING" | "WEALTH")}
                className="h-9 w-52"
              >
                <option value="ALL">Completo (híbrido)</option>
                <option value="BANKING">Controle Financeiro</option>
                <option value="WEALTH">Investimentos</option>
              </Select>
            </div>
            <Button type="button" size="sm" disabled={busy} onClick={() => void runAdvisor()}>
              {busy ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  Analisando…
                </>
              ) : (
                <>
                  <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Gerar diagnóstico
                </>
              )}
            </Button>
            {busy && (
              <Button type="button" variant="outline" size="sm" onClick={cancelAdvisor}>
                <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                Cancelar
              </Button>
            )}
          </div>
        </div>

        <LocalModelSelector
          id="advisor-local-model"
          variant="inline"
          inferenceAuthorized={effectiveInferenceAuthorized}
        />

        {cancelled && !busy && (
          <p role="status" className="text-xs text-muted-foreground">
            Solicitação interrompida na interface (cancelamento HTTP local; sem comprovação de
            parada imediata da GPU e sem alteração de dados financeiros).
          </p>
        )}

        {error && (
          <StatePanel kind="error" compact title="Diagnóstico não autorizado ou indisponível" description={error} />
        )}

        {!result && !error && (
          <p className="text-xs text-muted-foreground">
            Selecione o domínio e execute o Advisor para consolidar fatos autorizados, pontos de
            atenção e próximos passos da competência selecionada.
          </p>
        )}

        {result && (
          <div className="space-y-5 border-t border-border-subtle pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-medium text-foreground">{result.summary}</p>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge tone="neutral">{translateAvailability(result.state)}</StatusBadge>
                <StatusBadge tone={result.llm_used ? "positive" : "info"}>
                  {result.llm_used
                    ? "Narrativa IA local validada"
                    : result.generative_gate_state === "FALLBACK_DETERMINISTIC"
                      ? "Fallback determinístico (sem IA)"
                      : "Análise determinística (sem IA)"}
                </StatusBadge>
              </div>
            </div>

            {result.llm_used && result.ai_narration && (
              <div className="space-y-2.5 rounded-xl border border-brand/30 bg-brand-subtle/30 p-3.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold text-foreground">
                    Síntese assistida ({result.ai_narration.model_id} · validação factual aprovada)
                  </p>
                  <StatusBadge tone="positive">Narrativa IA local</StatusBadge>
                </div>
                <p className="leading-relaxed text-foreground">{result.ai_narration.content.resumo}</p>
                {result.ai_narration.content.pontos_de_atencao?.length > 0 && (
                  <div className="space-y-1">
                    <p className="text-[11px] font-semibold text-foreground">Destaques de atenção</p>
                    <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                      {result.ai_narration.content.pontos_de_atencao.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {result.ai_narration.content.proximos_passos?.length > 0 && (
                  <div className="space-y-1">
                    <p className="text-[11px] font-semibold text-foreground">Sugestões de acompanhamento</p>
                    <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                      {result.ai_narration.content.proximos_passos.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {result.ai_narration.content.limitacoes?.length > 0 && (
                  <div className="space-y-1">
                    <p className="text-[11px] font-semibold text-foreground">Limitações citadas</p>
                    <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                      {result.ai_narration.content.limitacoes.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}

            {/* Pontos de atenção */}
            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Pontos de atenção ({result.attention_points.length})
              </p>
              {result.attention_points.length === 0 ? (
                <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <CheckCircle2 className="h-3.5 w-3.5 text-positive-foreground" aria-hidden="true" />
                  Nenhum ponto crítico aberto no recorte autorizado.
                </p>
              ) : (
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {result.attention_points.map((pt) => (
                    <div
                      key={pt.id}
                      className="rounded-xl border border-warning/30 bg-warning/5 p-3.5"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
                          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-warning-foreground" aria-hidden="true" />
                          {pt.title}
                        </p>
                        <StatusBadge tone={pt.severity === "OCCURRENCE" ? "negative" : "warning"}>
                          {pt.severity === "OCCURRENCE" ? "Ocorrência" : "Atenção"}
                        </StatusBadge>
                      </div>
                      <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                        {pt.detail}
                      </p>
                      <Link
                        href={pt.href}
                        className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-brand hover:underline"
                      >
                        Abrir origem <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                      </Link>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Fatos disponíveis */}
            <div className="space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Fatos disponíveis ({result.available_facts.length})
              </p>
              {result.available_facts.length === 0 ? (
                <StatePanel
                  kind="empty"
                  compact
                  title="Sem fatos elegíveis neste recorte"
                  description="Ausência de evidência não equivale a valor zero. Confira importações ou selecione outra competência."
                />
              ) : (
                <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                  {result.available_facts.map((fact, idx) => {
                    const displayValue = formatAdvisorFactDisplay(fact.value);
                    return (
                      <div
                        key={`${fact.code}:${fact.label}:${fact.reference}:${idx}`}
                        className="rounded-xl border border-border-subtle bg-surface/50 p-3"
                      >
                        <p className="text-[11px] text-muted-foreground">{fact.label}</p>
                        <p
                          className="financial-figure mt-1 text-sm font-semibold text-foreground"
                          title={displayValue !== fact.value ? `Valor canônico: ${fact.value}` : undefined}
                        >
                          {displayValue}
                        </p>
                        <p className="mt-1 text-[11px] text-muted-foreground">
                          {formatSourceLabel(fact.source)} · {fact.reference}
                        </p>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Próximos passos fundamentados */}
            {result.next_steps.length > 0 && (
              <div className="space-y-2">
                <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                  Próximos passos fundamentados ({result.next_steps.length})
                </p>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {result.next_steps.map((step) => (
                    <div
                      key={step.id}
                      className="flex flex-col justify-between gap-2 rounded-xl border border-border bg-card p-3.5"
                    >
                      <div>
                        <p className="text-xs font-semibold text-foreground">{step.title}</p>
                        <p className="mt-1 text-xs text-muted-foreground">{step.detail}</p>
                      </div>
                      <Button asChild variant="outline" size="sm" className="w-fit">
                        <Link href={step.href}>
                          {step.cta_label}
                          <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                        </Link>
                      </Button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Limitações e referências */}
            <CollapsibleSection
              title={`Limitações e referências (${result.source_reference_ids.length} fonte${result.source_reference_ids.length === 1 ? "" : "s"})`}
              subtitle={`Gerado em ${formatBrDateTime(result.generated_at)}`}
              defaultOpen={false}
            >
              <div className="space-y-3 text-xs text-muted-foreground">
                {result.limitations.length > 0 && (
                  <ul className="list-disc space-y-1 pl-4">
                    {result.limitations.map((lim, idx) => (
                      <li key={idx}>{lim}</li>
                    ))}
                  </ul>
                )}
                {result.source_reference_ids.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {result.source_reference_ids.map((ref) => (
                      <span
                        key={ref}
                        className="rounded-md border border-border-subtle bg-surface px-2 py-0.5 font-mono text-[11px]"
                      >
                        {ref}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </CollapsibleSection>
          </div>
        )}
      </SurfaceCard>
    </div>
  );
}

export function GuidedCopilotPanel({
  inferenceAuthorized,
}: {
  inferenceAuthorized?: boolean;
}) {
  const { modelId } = useLocalModelPreference();
  const [subject, setSubject] = useState<CopilotSubject>("PLANNING");
  const [goalId, setGoalId] = useState("");
  const [result, setResult] = useState<StructuredCopilotResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const effectiveInferenceAuthorized = Boolean(
    inferenceAuthorized ||
      result?.llm_used ||
      result?.generative_gate_state === "APPROVED_LOCAL_AI" ||
      result?.generative_gate_state === "FALLBACK_DETERMINISTIC",
  );

  function cancelCopilot() {
    abortRef.current?.abort();
    abortRef.current = null;
    setBusy(false);
    setCancelled(true);
  }

  async function runCopilot() {
    if (busy) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setBusy(true);
    setCancelled(false);
    setError(null);
    try {
      const payload: Record<string, string> = { subject, preferred_model_id: modelId };
      if (subject === "GOAL" && goalId.trim()) {
        payload.goal_id = goalId.trim();
      }
      const data = await requestFromAPI<StructuredCopilotResponse>("/ai/copilot/query", {
        method: "POST",
        body: JSON.stringify(payload),
        signal: controller.signal,
      });
      setResult(data);
    } catch (caught) {
      if (caught instanceof DOMException && caught.name === "AbortError") {
        setCancelled(true);
        return;
      }
      setResult(null);
      setError(translateScopeError(caught));
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setBusy(false);
    }
  }

  return (
    <SurfaceCard as="section" aria-label="Copilot guiado somente leitura" className="space-y-5 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Compass className="h-4 w-4 text-brand" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-foreground">Copilot guiado (R4-B)</h2>
          <StatusBadge tone="neutral">Somente leitura · contexto mínimo</StatusBadge>
          <ContextualHelp
            label="Sobre o Copilot guiado R4-B"
            variant="popover"
            icon="info"
            title="Consultas estruturadas com ferramentas fechadas"
          >
            <p>
              O Copilot opera exclusivamente por assunto explícito (HOME, PLANNING, GOAL ou FIRE)
              sobre as ferramentas somente leitura admitidas no contrato R4-B. Não há acesso a SQL,
              dados brutos (RAW), arquivos privados ou operações de escrita.
            </p>
          </ContextualHelp>
        </div>
        <LocalModelSelector
          id="copilot-local-model"
          variant="inline"
          inferenceAuthorized={effectiveInferenceAuthorized}
        />
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
        {COPILOT_SUBJECTS.map((item) => {
          const selected = subject === item.id;
          return (
            <button
              key={item.id}
              type="button"
              aria-pressed={selected}
              onClick={() => {
                setSubject(item.id);
                setResult(null);
                setError(null);
              }}
              className={cn(
                "rounded-xl border p-3.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                selected
                  ? "border-brand/40 bg-brand-subtle/70 text-foreground"
                  : "border-border bg-surface/40 text-muted-foreground hover:bg-accent hover:text-foreground",
              )}
            >
              <span className="block text-xs font-semibold text-foreground">{item.label}</span>
              <span className="mt-1 block text-xs leading-snug text-muted-foreground">
                {item.description}
              </span>
              <span className="mt-2 inline-block font-mono text-[10px] text-muted-foreground">
                {item.tool}
              </span>
            </button>
          );
        })}
      </div>

      {subject === "GOAL" && (
        <div className="max-w-sm">
          <FieldLabel htmlFor="copilot-goal-id">ID da meta (opcional · UUID)</FieldLabel>
          <Input
            id="copilot-goal-id"
            placeholder="Ex.: 123e4567-e89b-12d3-a456-426614174000"
            value={goalId}
            onChange={(e) => setGoalId(e.target.value)}
            className="h-9 font-mono text-xs"
          />
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" disabled={busy} onClick={() => void runCopilot()}>
          {busy ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              Consultando contexto mínimo…
            </>
          ) : (
            <>
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Consultar assunto selecionado
            </>
          )}
        </Button>
        {busy && (
          <Button type="button" variant="outline" size="sm" onClick={cancelCopilot}>
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            Cancelar
          </Button>
        )}
      </div>

      {cancelled && !busy && (
        <p role="status" className="text-xs text-muted-foreground">
          Consulta interrompida na interface (cancelamento HTTP local; sem comprovação de parada
          imediata da GPU e sem alteração de dados financeiros).
        </p>
      )}

      {error && (
        <StatePanel kind="error" compact title="Consulta guiada indisponível" description={error} />
      )}

      {result && (
        <div className="space-y-4 border-t border-border-subtle pt-4">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone={result.state === "AVAILABLE" ? "positive" : "warning"}>
              {translateAvailability(result.state)}
            </StatusBadge>
            <StatusBadge tone={result.llm_used ? "positive" : "info"}>
              {result.llm_used
                ? "Narrativa IA local validada"
                : result.generative_gate_state === "FALLBACK_DETERMINISTIC"
                  ? "Fallback determinístico (sem IA)"
                  : "Resposta determinística (sem IA)"}
            </StatusBadge>
            <StatusBadge tone="neutral">
              Completude: {translateAvailability(result.completeness)}
            </StatusBadge>
            <span className="font-mono text-[11px] text-muted-foreground">
              Ferramentas: {result.executed_tools.join(", ")}
            </span>
          </div>

          <p className="rounded-xl border border-border-subtle bg-surface/60 p-3.5 text-xs leading-relaxed text-foreground">
            {result.answer}
          </p>

          {result.llm_used && result.ai_narration && (
            <div className="space-y-2.5 rounded-xl border border-brand/30 bg-brand-subtle/30 p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold text-foreground">
                  Leitura assistida ({result.ai_narration.model_id} · somente leitura validada)
                </p>
                <StatusBadge tone="positive">Narrativa IA local</StatusBadge>
              </div>
              <p className="leading-relaxed text-foreground">{result.ai_narration.content.resposta}</p>
              {result.ai_narration.content.fatos_verificados?.length > 0 && (
                <div className="space-y-1">
                  <p className="text-[11px] font-semibold text-foreground">Fatos verificados</p>
                  <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                    {result.ai_narration.content.fatos_verificados.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
              {result.ai_narration.content.informacoes_ausentes?.length > 0 && (
                <div className="space-y-1">
                  <p className="text-[11px] font-semibold text-foreground">Ausências citadas</p>
                  <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                    {result.ai_narration.content.informacoes_ausentes.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
              {result.ai_narration.content.limitacoes?.length > 0 && (
                <div className="space-y-1">
                  <p className="text-[11px] font-semibold text-foreground">Limitações citadas</p>
                  <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                    {result.ai_narration.content.limitacoes.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {result.missing_fields.length > 0 && (
            <div className="space-y-1">
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                Informações ausentes ou indisponíveis
              </p>
              <div className="flex flex-wrap gap-1.5">
                {result.missing_fields.map((field) => (
                  <StatusBadge key={field} tone="warning">
                    {formatMissingFieldLabel(field)}
                  </StatusBadge>
                ))}
              </div>
            </div>
          )}

          <CollapsibleSection
            title={`Referências verificáveis (${result.sources.length}) e contexto mínimo`}
            subtitle="Somente leitura · sem acesso a tabelas brutas ou escrita"
            defaultOpen={false}
          >
            <div className="space-y-3 text-xs text-muted-foreground">
              {result.sources.length > 0 ? (
                <ul className="space-y-1.5">
                  {result.sources.map((src) => (
                    <li
                      key={src.reference_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface/40 px-3 py-2"
                    >
                      <span className="font-mono text-[11px] text-foreground">
                        {src.reference_id}
                      </span>
                      <span>
                        {src.source_type} · v{src.version} · {formatBrDateTime(src.as_of_timestamp)}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p>Nenhuma referência verificável encontrada para a data-base informada.</p>
              )}

              {result.minimal_context && (
                <pre className="max-h-56 overflow-auto rounded-lg border border-border-subtle bg-surface/60 p-3 font-mono text-[11px] text-foreground">
                  {JSON.stringify(result.minimal_context, null, 2)}
                </pre>
              )}
            </div>
          </CollapsibleSection>
        </div>
      )}
    </SurfaceCard>
  );
}
