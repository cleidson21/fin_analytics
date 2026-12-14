"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  BookOpen,
  Check,
  Compass,
  Copy,
  FileText,
  HelpCircle,
  Loader2,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";
import { formatBrDateTime, formatBrMonth, translateAvailability } from "@/lib/formatters";
import { cn } from "@/lib/utils";

type Insight = {
  id: string;
  code: string;
  severity: "INFORMATION" | "ATTENTION" | "OCCURRENCE";
  title: string;
  detail: string;
  source: string;
  reference: string;
  href: string;
};
type Fact = {
  code: string;
  label: string;
  value: string;
  source: string;
  reference: string;
  coverage: string;
  href: string;
};
type Snapshot = {
  contract: string;
  month: string;
  generated_at: string;
  state: string;
  insights: Insight[];
  facts: Fact[];
  limitations: string[];
  historical_mode: string;
};
type Briefing = {
  kind: string;
  reference_date: string;
  month: string;
  state: string;
  content: string;
  sources: string[];
  limitations: string[];
  llm_used: boolean;
};
type Answer = {
  intent: string;
  answer: string;
  state: string;
  model_id: string;
  sources: string[];
  limitations: string[];
  llm_used: boolean;
};

type CentralTab = "insights" | "briefings" | "inquiry";

const BRIEFING_KINDS: ReadonlyArray<{ id: string; label: string; description: string }> = [
  { id: "MONTHLY", label: "Mensal", description: "Resumo consolidado da competência" },
  { id: "WEEKLY", label: "Semanal", description: "Recorte recente de orçamento e alertas" },
  { id: "DAILY", label: "Diário", description: "Panorama rápido do dia atual" },
  { id: "PORTFOLIO", label: "Carteira", description: "Resumo da carteira e proventos" },
  { id: "BUDGET", label: "Orçamento", description: "Acompanhamento de limites e desvios" },
  { id: "GOALS", label: "Metas", description: "Situação das metas declaradas" },
  { id: "MARKET", label: "Mercado", description: "Indicadores macroeconômicos BCB" },
];

const INQUIRY_INTENTS: ReadonlyArray<{ id: string; label: string; prompt: string }> = [
  { id: "BUDGET", label: "Orçamento", prompt: "Como está a execução do orçamento mensal?" },
  { id: "MONITOR", label: "Monitor", prompt: "Há ocorrências abertas nas regras do Monitor?" },
  { id: "COVERAGE", label: "Cobertura", prompt: "Qual é a cobertura atual dos dados na competência?" },
  { id: "MARKET", label: "Mercado", prompt: "Quais são os indicadores macroeconômicos mais recentes?" },
  { id: "INCOME", label: "Proventos", prompt: "Qual o resumo de proventos registrados?" },
];

const SEVERITY_META: Record<Insight["severity"], { label: string; tone: StatusTone }> = {
  INFORMATION: { label: "Informação", tone: "info" },
  ATTENTION: { label: "Atenção", tone: "warning" },
  OCCURRENCE: { label: "Ocorrência", tone: "negative" },
};

const SOURCE_LABELS: Record<string, string> = {
  BUDGET: "Orçamento",
  CASHFLOW: "Fluxo de caixa",
  MONITOR: "Monitor",
  RECURRENCES: "Recorrências",
  COMPLETENESS: "Completude",
  INCOME: "Proventos",
  MARKET: "Mercado",
  IMPORTS: "Importações",
  WEALTH_HOME: "Diagnóstico patrimonial",
  GOALS: "Metas",
};

function labelSource(source: string): string {
  return SOURCE_LABELS[source] ?? source;
}

export default function IntelligencePage() {
  const { user, token } = useAuth();
  const [activeTab, setActiveTab] = useState<CentralTab>("insights");
  const [month, setMonth] = useState("");
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [filter, setFilter] = useState("ALL");
  const [sourceFilter, setSourceFilter] = useState("ALL");
  const [kind, setKind] = useState<string>("MONTHLY");
  const [briefing, setBriefing] = useState<Briefing | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [intent, setIntent] = useState("BUDGET");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const requestEpoch = useRef(0);
  const loadedMonthRef = useRef<string | null>(null);

  useEffect(() => {
    if (!user || !token) {
      loadedMonthRef.current = null;
      setSnapshot(null);
      setBriefing(null);
      setAnswer(null);
      return;
    }
    if (month && loadedMonthRef.current === month) {
      return;
    }
    requestEpoch.current += 1;
    setSnapshot(null);
    setBriefing(null);
    setAnswer(null);
    const controller = new AbortController();
    requestFromAPI<Snapshot>(`/intelligence/insights${month ? `?month=${month}` : ""}`, {
      signal: controller.signal,
    })
      .then((data) => {
        if (controller.signal.aborted) return;
        loadedMonthRef.current = data.month;
        setSnapshot(data);
        setMonth(data.month);
        setError("");
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          loadedMonthRef.current = null;
          setSnapshot(null);
          setError("Central indisponível neste escopo ou certificado.");
        }
      });
    return () => controller.abort();
  }, [user, token, month]);

  async function generate(selectedKind = kind) {
    if (!user || busy || !snapshot) return;
    const epoch = ++requestEpoch.current;
    setBusy(true);
    setError("");
    setBriefing(null);
    setCopied(false);
    try {
      const result = await requestFromAPI<Briefing>(
        `/intelligence/briefings/${selectedKind}?month=${month}`,
      );
      if (requestEpoch.current === epoch) setBriefing(result);
    } catch {
      if (requestEpoch.current === epoch) {
        setError("Briefing indisponível. Nenhum conteúdo foi presumido.");
      }
    } finally {
      if (requestEpoch.current === epoch) setBusy(false);
    }
  }

  async function ask(selectedIntent = intent) {
    if (!snapshot || busy) return;
    const epoch = ++requestEpoch.current;
    setBusy(true);
    setAnswer(null);
    setError("");
    try {
      const result = await requestFromAPI<Answer>(
        `/intelligence/ask?intent=${selectedIntent}&month=${month}`,
      );
      if (requestEpoch.current === epoch) setAnswer(result);
    } catch {
      if (requestEpoch.current === epoch) setError("Consulta determinística indisponível.");
    } finally {
      if (requestEpoch.current === epoch) setBusy(false);
    }
  }

  async function copyBriefing() {
    if (!briefing) return;
    try {
      await navigator.clipboard.writeText(briefing.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard unavailable
    }
  }

  const sources = snapshot
    ? [
        ...new Set([
          ...snapshot.facts.map((item) => item.source),
          ...snapshot.insights.map((item) => item.source),
        ]),
      ].sort()
    : [];
  const visibleFacts =
    snapshot?.facts.filter((item) => sourceFilter === "ALL" || item.source === sourceFilter) ?? [];
  const visibleInsights =
    snapshot?.insights.filter(
      (item) =>
        (sourceFilter === "ALL" || item.source === sourceFilter) &&
        (filter === "ALL" || item.severity === filter),
    ) ?? [];

  if (!user) {
    return (
      <PageLayout title="Central de Inteligência" hideTitle>
        <AuthRequiredCard title="Central de Inteligência" />
      </PageLayout>
    );
  }

  return (
    <PageLayout title="Central de Inteligência" hideTitle>
      <div className="space-y-5 pb-6">
        <h1 className="sr-only">Central de Inteligência</h1>

        {/* Executive toolbar */}
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="positive" dot>
              Análise determinística
            </StatusBadge>
            <StatusBadge tone="neutral">IA generativa desativada</StatusBadge>
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre a Central de Inteligência"
              title="Análises determinísticas vs. IA generativa"
            >
              <p>
                Insights, briefings e consultas estruturadas são produzidos diretamente sobre os
                Read Models governados do backend, sem envio de dados a modelos externos ou
                inferência generativa.
              </p>
              <p>
                Recursos de IA generativa (Advisor/Copilot) permanecem desativados nesta versão.
              </p>
            </ContextualHelp>
          </div>

          <label className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
            <span>Competência</span>
            <Input
              aria-label="Competência da Central"
              type="month"
              value={month}
              onChange={(e) => {
                requestEpoch.current += 1;
                loadedMonthRef.current = null;
                setBusy(false);
                setMonth(e.target.value);
                setSnapshot(null);
                setBriefing(null);
                setAnswer(null);
              }}
              className="h-9 w-40"
            />
          </label>
        </header>

        {/* Structured 3-mode navigation */}
        <SegmentedTabs
          activeId={activeTab}
          onChange={(id) => setActiveTab(id as CentralTab)}
          ariaLabel="Ferramentas da Central de Inteligência"
          items={[
            {
              id: "insights",
              label: "Insights e fatos",
              count: snapshot ? snapshot.insights.length : undefined,
              icon: Sparkles,
            },
            { id: "briefings", label: "Briefings", icon: BookOpen },
            { id: "inquiry", label: "Consulta estruturada", icon: Compass },
          ]}
        />

        {error && (
          <StatePanel kind="error" compact title="Central indisponível" description={error} />
        )}

        {!snapshot && !error && (
          <div role="status" className="space-y-4 animate-pulse motion-reduce:animate-none">
            <span className="sr-only">Carregando fatos autorizados…</span>
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-24 rounded-xl border border-border bg-card" />
              ))}
            </div>
            <div className="h-56 rounded-xl border border-border bg-card" />
          </div>
        )}

        {/* TAB 1: INSIGHTS & FACTS */}
        {snapshot && activeTab === "insights" && (
          <div className="space-y-5">
            {/* Compact Filter Bar */}
            <SurfaceCard as="section" aria-label="Filtros de insights" className="p-4">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <FieldLabel htmlFor="intel-severity">Severidade</FieldLabel>
                    <Select
                      id="intel-severity"
                      value={filter}
                      onChange={(e) => setFilter(e.target.value)}
                      className="h-9 sm:w-44"
                    >
                      <option value="ALL">Todas</option>
                      <option value="OCCURRENCE">Ocorrência</option>
                      <option value="ATTENTION">Atenção</option>
                      <option value="INFORMATION">Informação</option>
                    </Select>
                  </div>
                  <div>
                    <FieldLabel htmlFor="intel-source">Fonte</FieldLabel>
                    <Select
                      id="intel-source"
                      aria-label="Filtrar fonte"
                      value={sourceFilter}
                      onChange={(e) => setSourceFilter(e.target.value)}
                      className="h-9 sm:w-48"
                    >
                      <option value="ALL">Todas</option>
                      {sources.map((source) => (
                        <option key={source} value={source}>
                          {labelSource(source)}
                        </option>
                      ))}
                    </Select>
                  </div>
                </div>

                <p className="text-[11px] text-muted-foreground">
                  Referência {formatBrMonth(snapshot.month)} ·{" "}
                  {translateAvailability(snapshot.state)} · avaliado em{" "}
                  {formatBrDateTime(snapshot.generated_at)}
                </p>
              </div>
            </SurfaceCard>

            {/* Fatos disponíveis */}
            {visibleFacts.length > 0 && (
              <section aria-label="Fatos disponíveis" className="space-y-2.5">
                <h2 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                  Fatos disponíveis ({visibleFacts.length})
                </h2>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {visibleFacts.map((fact, index) => (
                    <SurfaceCard
                      key={`${fact.code}:${fact.reference}:${index}`}
                      as="article"
                      className="flex flex-col justify-between gap-3 p-4"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[11px] font-medium text-muted-foreground">
                            {fact.label}
                          </span>
                          <StatusBadge tone="neutral">{labelSource(fact.source)}</StatusBadge>
                        </div>
                        <p className="financial-figure text-lg font-semibold text-foreground">
                          {fact.value}
                        </p>
                      </div>
                      <div className="flex items-center justify-between gap-2 border-t border-border-subtle pt-2.5 text-[11px] text-muted-foreground">
                        <span>
                          Ref.{" "}
                          {/^\d{4}-\d{2}$/.test(fact.reference)
                            ? formatBrMonth(fact.reference)
                            : fact.reference}{" "}
                          · {translateAvailability(fact.coverage)}
                        </span>
                        <Link
                          href={fact.href}
                          className="inline-flex items-center gap-0.5 font-medium text-brand hover:underline"
                        >
                          Abrir origem
                          <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                        </Link>
                      </div>
                    </SurfaceCard>
                  ))}
                </div>
              </section>
            )}

            {/* Insights list */}
            <SurfaceCard
              as="section"
              aria-label="Insights determinísticos"
              className="space-y-4 p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-foreground">
                  Insights determinísticos ({visibleInsights.length})
                </h2>
                {snapshot.limitations.length > 0 && (
                  <StatusBadge tone="warning">
                    {snapshot.limitations.length}{" "}
                    {snapshot.limitations.length === 1 ? "fonte indisponível" : "fontes indisponíveis"}
                  </StatusBadge>
                )}
              </div>

              {visibleInsights.length === 0 ? (
                <StatePanel
                  kind="empty"
                  compact
                  title="Nenhum insight neste filtro"
                  description="Isso não comprova ausência de eventos ou risco fora do recorte filtrado."
                />
              ) : (
                <ul className="divide-y divide-border-subtle">
                  {visibleInsights.map((item) => {
                    const sev = SEVERITY_META[item.severity] ?? {
                      label: item.severity,
                      tone: "neutral" as StatusTone,
                    };
                    return (
                      <li key={item.id} className="space-y-1.5 py-3.5 first:pt-0 last:pb-0">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <StatusBadge tone={sev.tone}>{sev.label}</StatusBadge>
                            <h3 className="text-sm font-semibold text-foreground">{item.title}</h3>
                          </div>
                          <Link
                            href={item.href}
                            className="inline-flex items-center gap-1 text-xs font-medium text-brand hover:underline"
                          >
                            Ver fato relacionado
                            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                          </Link>
                        </div>
                        <p className="text-xs leading-relaxed text-muted-foreground">{item.detail}</p>
                        <p className="text-[11px] text-muted-foreground">
                          {labelSource(item.source)} · referência{" "}
                          {/^\d{4}-\d{2}$/.test(item.reference)
                            ? formatBrMonth(item.reference)
                            : item.reference}
                        </p>
                      </li>
                    );
                  })}
                </ul>
              )}

              {snapshot.limitations.length > 0 && (
                <CollapsibleSection title={`Fontes indisponíveis neste recorte (${snapshot.limitations.length})`}>
                  <p role="status" className="text-xs text-muted-foreground">
                    Fontes indisponíveis:{" "}
                    {snapshot.limitations.map((item) => labelSource(item)).join(", ")}. Competências
                    anteriores são recalculadas sobre as evidências atuais.
                  </p>
                </CollapsibleSection>
              )}
            </SurfaceCard>
          </div>
        )}

        {/* TAB 2: BRIEFINGS SOB DEMANDA */}
        {snapshot && activeTab === "briefings" && (
          <SurfaceCard as="section" aria-label="Briefings sob demanda" className="space-y-5 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-foreground">Briefings sob demanda</h2>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  Gere um resumo estruturado em texto sobre o recorte escolhido, sem IA generativa.
                </p>
              </div>
              {briefing && (
                <Button type="button" variant="outline" size="sm" onClick={() => void copyBriefing()}>
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                      Copiado
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                      Copiar conteúdo
                    </>
                  )}
                </Button>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7">
              {BRIEFING_KINDS.map((item) => {
                const selected = kind === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => {
                      requestEpoch.current += 1;
                      setBusy(false);
                      setKind(item.id);
                      setBriefing(null);
                    }}
                    className={cn(
                      "rounded-xl border p-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      selected
                        ? "border-brand/40 bg-brand-subtle/70 text-foreground"
                        : "border-border bg-surface/40 text-muted-foreground hover:bg-accent hover:text-foreground",
                    )}
                  >
                    <span className="block text-xs font-semibold text-foreground">{item.label}</span>
                    <span className="mt-0.5 block text-[11px] leading-snug text-muted-foreground">
                      {item.description}
                    </span>
                  </button>
                );
              })}
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Button
                type="button"
                size="sm"
                disabled={busy || !snapshot}
                onClick={() => void generate()}
              >
                {busy ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Gerando…
                  </>
                ) : (
                  <>
                    <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                    Gerar briefing
                  </>
                )}
              </Button>
            </div>

            {briefing && (
              <div className="space-y-3 border-t border-border-subtle pt-4">
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <StatusBadge tone="neutral">{translateAvailability(briefing.state)}</StatusBadge>
                  <span>
                    Fontes:{" "}
                    {briefing.sources.length
                      ? briefing.sources.map(labelSource).join(", ")
                      : "nenhuma elegível"}
                  </span>
                  {briefing.limitations.length > 0 && (
                    <span>
                      · Limitações: {briefing.limitations.map(labelSource).join(", ")}
                    </span>
                  )}
                </div>
                <pre className="whitespace-pre-wrap rounded-xl border border-border-subtle bg-surface/60 p-4 font-sans text-xs leading-relaxed text-foreground">
                  {briefing.content}
                </pre>
              </div>
            )}
          </SurfaceCard>
        )}

        {/* TAB 3: CONSULTA ESTRUTURADA */}
        {snapshot && activeTab === "inquiry" && (
          <SurfaceCard as="section" aria-label="Consulta determinística" className="space-y-5 p-5">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-foreground">
                  Consulta estruturada por assunto
                </h2>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  Selecione uma pergunta reconhecida para consultar diretamente os Read Models
                  governados, sem LLM nem envio a provedores externos.
                </p>
              </div>
              <StatusBadge tone="neutral">Sem IA generativa</StatusBadge>
            </div>

            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {INQUIRY_INTENTS.map((item) => {
                const selected = intent === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => {
                      requestEpoch.current += 1;
                      setBusy(false);
                      setIntent(item.id);
                      setAnswer(null);
                    }}
                    className={cn(
                      "rounded-xl border p-3.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      selected
                        ? "border-brand/40 bg-brand-subtle/70 text-foreground"
                        : "border-border bg-surface/40 text-muted-foreground hover:bg-accent hover:text-foreground",
                    )}
                  >
                    <span className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
                      <HelpCircle
                        className={cn("h-3.5 w-3.5", selected ? "text-brand" : "text-muted-foreground")}
                        aria-hidden="true"
                      />
                      {item.label}
                    </span>
                    <span className="mt-1 block text-xs leading-snug text-muted-foreground">
                      {item.prompt}
                    </span>
                  </button>
                );
              })}
            </div>

            <div>
              <Button
                type="button"
                size="sm"
                disabled={busy || !snapshot}
                onClick={() => void ask()}
              >
                {busy ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Consultando…
                  </>
                ) : (
                  <>
                    <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    Consultar
                  </>
                )}
              </Button>
            </div>

            {answer && (
              <div className="space-y-3 border-t border-border-subtle pt-4">
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <StatusBadge tone="neutral">{translateAvailability(answer.state)}</StatusBadge>
                  <span>
                    Fontes:{" "}
                    {answer.sources.length
                      ? answer.sources.map(labelSource).join(", ")
                      : "nenhuma elegível"}
                  </span>
                  <span className="font-mono text-[11px]">{answer.model_id}</span>
                </div>
                <pre className="whitespace-pre-wrap rounded-xl border border-border-subtle bg-surface/60 p-4 font-sans text-xs leading-relaxed text-foreground">
                  {answer.answer}
                </pre>
              </div>
            )}
          </SurfaceCard>
        )}
      </div>
    </PageLayout>
  );
}
