"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  BookOpen,
  Check,
  Clock,
  Compass,
  Copy,
  FileText,
  HelpCircle,
  History,
  Loader2,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { IntegrationHealthSummary } from "@/components/ui/IntegrationHealthSummary";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import {
  GuidedCopilotPanel,
  StructuredAdvisorPanel,
} from "@/components/wealth-intelligence/AdvisorCopilotPanels";
import {
  publishServerAiAuthorization,
  resetServerAiAuthorization,
} from "@/lib/localAiPreference";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import {
  formatBrDate,
  formatBrDateTime,
  formatBrDecimal,
  formatBrMonth,
  formatBrPercentDisplay,
  translateAvailability,
} from "@/lib/formatters";
import { formatBRLDecimalString } from "@/lib/planningLocale";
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
type NextStep = {
  id: string;
  code: string;
  title: string;
  detail: string;
  href: string;
  cta_label: string;
};
type Snapshot = {
  contract: string;
  month: string;
  generated_at: string;
  state: string;
  insights: Insight[];
  facts: Fact[];
  limitations: string[];
  next_steps?: NextStep[];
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
  persisted?: boolean;
  historical_mode?: string;
  run_id?: string;
  attempt?: number;
  started_at?: string;
  idempotent_replay?: boolean;
};
type BriefingRunRecoveryAudit = {
  actor_id: string | null;
  recovered_at: string | null;
  previous_state: string | null;
  new_state: string | null;
  transition: string | null;
  reason: string | null;
  abandonment_proof: string | null;
};

type BriefingRunSummary = {
  run_id: string;
  kind: string;
  month: string;
  reference_date: string;
  period_key: string;
  state: "RUNNING" | "SUCCEEDED" | "FAILED";
  attempt: number;
  started_at: string;
  finished_at: string | null;
  failure_code: string | null;
  coverage: string | null;
  sources: string[];
  limitations: string[];
  recovery?: BriefingRunRecoveryAudit | null;
  persisted: boolean;
  historical_mode: string;
};
type BriefingRunDetail = BriefingRunSummary & {
  briefing: Briefing | null;
  idempotent_replay?: boolean;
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

type CentralTab = "insights" | "briefings" | "advisor" | "copilot" | "inquiry";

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
  { id: "GOALS", label: "Metas", prompt: "Qual a situação e pendências das minhas metas?" },
  { id: "PORTFOLIO", label: "Carteira", prompt: "Quais fatos da carteira e proventos estão disponíveis?" },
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
  MONTHLY_BUDGET: "Orçamento mensal",
  CASHFLOW: "Fluxo de caixa",
  GOVERNED_CASHFLOW: "Fluxo de caixa",
  MONITOR: "Monitor",
  RECURRENCES: "Recorrências",
  RECURRING_EXPENSES: "Recorrências",
  COMPLETENESS: "Completude",
  PIERRE_COMPLETENESS: "Completude mensal",
  INCOME: "Proventos",
  INCOME_MYPROFIT: "Proventos (MyProfit)",
  MARKET: "Mercado",
  BCB_SGS: "Mercado (BCB)",
  IMPORTS: "Importações",
  IMPORT_RUN: "Importações",
  WEALTH_HOME: "Diagnóstico patrimonial",
  WEALTH_HOME_HEALTH: "Saúde financeira",
  WEALTH_HOME_INVESTMENTS: "Patrimônio informado",
  OBSERVED_COMPOSITION: "Composição informada",
  GOALS: "Metas",
  OWNED_GOALS: "Metas",
};

const LIMITATION_LABELS: Record<string, string> = {
  GOVERNED_CASHFLOW_UNAVAILABLE: "Fluxo de caixa indisponível",
  CASHFLOW_CLASS_ABSENT_NOT_ZERO: "Receita ou despesa ausente na competência",
  MONTHLY_BUDGET_UNAVAILABLE: "Orçamento mensal indisponível",
  MONITOR_UNAVAILABLE: "Monitor indisponível",
  RECURRING_EXPENSES_UNAVAILABLE: "Recorrências indisponíveis",
  MONTHLY_COMPLETENESS_UNAVAILABLE: "Completude mensal indisponível",
  INCOME_UNAVAILABLE: "Proventos indisponíveis",
  MARKET_UNAVAILABLE: "Indicadores de mercado indisponíveis",
  IMPORT_STATUS_UNAVAILABLE: "Estado de importações indisponível",
  WEALTH_HOME_UNAVAILABLE: "Resumo patrimonial indisponível",
  OWNED_GOALS_UNAVAILABLE: "Metas indisponíveis",
  WEALTH_HOME_HEALTH_UNAVAILABLE: "Fluxo da Saúde Financeira indisponível",
  WEALTH_HOME_INVESTMENTS_UNAVAILABLE: "Patrimônio agregado indisponível",
  NO_ELIGIBLE_FACTS_FOR_KIND: "Sem fatos elegíveis para este recorte",
};

const COVERAGE_TOKEN_LABELS: Record<string, string> = {
  GOVERNED_RECORDS_ONLY: "Somente lançamentos governados",
  PROVISIONAL: "Período provisório",
  DECLARED_LIMITS_ONLY: "Limites declarados",
  PARTIAL_MONTH: "Mês em andamento",
  GOVERNED_EXPENSE_READ: "Despesas governadas",
  RECORDED_OCCURRENCES_ONLY: "Ocorrências registradas",
  CONFIRMED_DECISIONS_ONLY: "Decisões confirmadas",
  ESTIMATE_NOT_EFFECTIVE_EXPENSE: "Estimativa (não é despesa efetiva)",
  CERTIFICATE_ACCOUNT_SCOPE_ONLY: "Escopo das contas autorizadas",
  RECORDED_EVENTS_NOT_MONTH_COMPLETE: "Eventos registrados (mês pode estar parcial)",
  SOURCE_PRESENTATION: "Moeda de apresentação da fonte",
  GROSS_NET_UNCERTIFIED: "Bruto/líquido não informado pela fonte",
  LAST_KNOWN: "Última observação disponível",
  DECLARED_GOALS_MONITORING: "Metas declaradas",
  SOURCE_OBSERVED: "Informado pelo MyProfit",
  PARTIAL: "Parcial",
  COVERED: "Coberto",
};

function labelSource(source: string): string {
  return SOURCE_LABELS[source] ?? LIMITATION_LABELS[source] ?? source;
}

function labelBriefingKind(kindId: string): string {
  return BRIEFING_KINDS.find((item) => item.id === kindId)?.label ?? kindId;
}

function formatReferenceLabel(reference: string): string {
  if (/^\d{4}-\d{2}-\d{2}$/.test(reference)) return formatBrDate(reference);
  if (/^\d{4}-\d{2}$/.test(reference)) return formatBrMonth(reference);
  return reference;
}

function formatFactValue(raw: string): string {
  const moneyMatch = /^(-?\d+(?:\.\d+)?)\s+(BRL|USD|EUR)$/i.exec(raw.trim());
  if (moneyMatch) {
    const [, amount, currency] = moneyMatch;
    const upper = currency.toUpperCase();
    if (upper === "BRL") return formatBRLDecimalString(amount);
    const formatted = formatBrDecimal(amount);
    if (upper === "USD") return `US$ ${formatted}`;
    if (upper === "EUR") return `€ ${formatted}`;
    return `${upper} ${formatted}`;
  }
  const pctMatch = /^(-?\d+(?:\.\d+)?)%$/.exec(raw.trim());
  if (pctMatch) {
    return formatBrPercentDisplay(raw.trim(), 2);
  }
  return raw;
}

function formatCoverageLabel(coverage: string): string {
  if (!coverage) return "";
  const parts = coverage
    .split(";")
    .map((part) => part.trim())
    .filter(Boolean)
    .map((part) => {
      if (part.startsWith("freshness=")) {
        return `atualidade ${translateAvailability(part.slice("freshness=".length)).toLowerCase()}`;
      }
      if (part.startsWith("coverage=")) {
        return `cobertura ${translateAvailability(part.slice("coverage=".length)).toLowerCase()}`;
      }
      if (COVERAGE_TOKEN_LABELS[part]) return COVERAGE_TOKEN_LABELS[part];
      const translated = translateAvailability(part);
      return translated !== part ? translated : part;
    });
  return parts.join(" · ");
}

const RUN_STATE_META: Record<
  BriefingRunSummary["state"],
  { label: string; tone: StatusTone }
> = {
  SUCCEEDED: { label: "Concluído", tone: "positive" },
  RUNNING: { label: "Em execução", tone: "info" },
  FAILED: { label: "Falhou", tone: "negative" },
};

export default function IntelligencePage() {
  const { user, token } = useAuth();
  const [activeTab, setActiveTab] = useState<CentralTab>("insights");
  const [month, setMonth] = useState("");
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [filter, setFilter] = useState("ALL");
  const [sourceFilter, setSourceFilter] = useState("ALL");
  const [kind, setKind] = useState<string>("MONTHLY");
  const [briefing, setBriefing] = useState<Briefing | null>(null);
  const [briefingRuns, setBriefingRuns] = useState<BriefingRunSummary[]>([]);
  const [briefingRunsLoading, setBriefingRunsLoading] = useState(false);
  const [briefingHistorySchemaPending, setBriefingHistorySchemaPending] = useState(false);
  const [briefingRunNotice, setBriefingRunNotice] = useState<string | null>(null);
  const [recoveringRunId, setRecoveringRunId] = useState<string | null>(null);
  const [recoveryReason, setRecoveryReason] = useState("");
  const [recoveryAck, setRecoveryAck] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [intent, setIntent] = useState("BUDGET");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [serverInferenceAuthorized, setServerInferenceAuthorized] = useState(false);
  const requestEpoch = useRef(0);

  useEffect(() => {
    if (!user || !token) {
      setServerInferenceAuthorized(false);
      resetServerAiAuthorization();
      return;
    }
    let active = true;
    void requestFromAPI<{ ai_governance?: { inference_authorized?: boolean } }>(
      "/operations/status",
    )
      .then((res) => {
        if (active && res && typeof res === "object") {
          const auth = Boolean(res.ai_governance?.inference_authorized);
          setServerInferenceAuthorized(auth);
          publishServerAiAuthorization(auth);
        }
      })
      .catch(() => {
        if (active) {
          setServerInferenceAuthorized(false);
          resetServerAiAuthorization();
        }
      });
    return () => {
      active = false;
    };
  }, [user, token]);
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

  async function loadBriefingHistory(targetMonth = month) {
    if (!user || !token) return;
    setBriefingRunsLoading(true);
    setBriefingHistorySchemaPending(false);
    try {
      const qs = new URLSearchParams({ limit: "10" });
      if (targetMonth) qs.set("month", targetMonth);
      const data = await requestFromAPI<{ items: BriefingRunSummary[] }>(
        `/intelligence/briefings/runs?${qs.toString()}`,
      );
      setBriefingRuns(data?.items ?? []);
    } catch (caught) {
      if (caught instanceof APIRequestError && caught.code === "BRIEFING_RUNS_SCHEMA_PENDING") {
        setBriefingHistorySchemaPending(true);
        setBriefingRuns([]);
      } else {
        setBriefingRuns([]);
      }
    } finally {
      setBriefingRunsLoading(false);
    }
  }

  useEffect(() => {
    if (activeTab === "briefings" && user && token && snapshot) {
      void loadBriefingHistory(snapshot.month);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab, user, token, snapshot?.month]);

  async function generate(selectedKind = kind) {
    if (!user || busy || !snapshot) return;
    const epoch = ++requestEpoch.current;
    setBusy(true);
    setError("");
    setBriefingRunNotice(null);
    setBriefing(null);
    setCopied(false);
    try {
      const result = await requestFromAPI<Briefing>(
        `/intelligence/briefings/${selectedKind}?month=${month}`,
      );
      if (requestEpoch.current === epoch) {
        setBriefing({
          ...result,
          persisted: false,
          historical_mode: "RECOMPUTED_CURRENT_EVIDENCE",
        });
      }
    } catch {
      if (requestEpoch.current === epoch) {
        setError("Briefing indisponível. Nenhum conteúdo foi presumido.");
      }
    } finally {
      if (requestEpoch.current === epoch) setBusy(false);
    }
  }

  async function executeAndSaveBriefing(forceRefresh = false) {
    if (!user || busy || !snapshot) return;
    const epoch = ++requestEpoch.current;
    setBusy(true);
    setError("");
    setBriefingRunNotice(null);
    setCopied(false);
    try {
      const detail = await requestFromAPI<BriefingRunDetail>("/intelligence/briefings/runs", {
        method: "POST",
        body: JSON.stringify({
          kind,
          month: snapshot.month,
          force_refresh: forceRefresh,
        }),
      });
      if (requestEpoch.current !== epoch) return;
      if (detail.briefing) {
        setBriefing({
          ...detail.briefing,
          persisted: true,
          historical_mode: "PERSISTED_SNAPSHOT",
          run_id: detail.run_id,
          attempt: detail.attempt,
          started_at: detail.started_at,
          idempotent_replay: detail.idempotent_replay,
        });
      }
      setBriefingRunNotice(
        detail.idempotent_replay
          ? `Snapshot persistido recuperado (tentativa #${detail.attempt}). Use "Nova versão" para registrar outra execução.`
          : `Briefing salvo no histórico (tentativa #${detail.attempt}).`,
      );
      void loadBriefingHistory(snapshot.month);
    } catch (caught) {
      if (requestEpoch.current !== epoch) return;
      if (caught instanceof APIRequestError && caught.code === "BRIEFING_RUNS_SCHEMA_PENDING") {
        setBriefingHistorySchemaPending(true);
        setBriefingRunNotice(
          "O histórico persistido aguarda ativação da migration no banco. Você pode usar a prévia atual sem salvar.",
        );
      } else if (
        caught instanceof APIRequestError &&
        (caught.code === "BRIEFING_RUN_OVERLAP_BLOCKED" ||
          caught.code === "BRIEFING_LOCK_CONTENTION")
      ) {
        setError(
          "Já existe uma execução ativa deste briefing para esta competência. Aguarde a conclusão ou recupere somente após encerramento comprovado.",
        );
      } else if (
        caught instanceof APIRequestError &&
        (caught.code === "BRIEFING_LOCK_PERMISSION_DENIED" ||
          caught.code === "BRIEFING_LOCK_FILESYSTEM_ERROR" ||
          caught.code === "BRIEFING_LOCK_MECHANISM_UNAVAILABLE")
      ) {
        setError(
          "Execução bloqueada por segurança: o mecanismo de lock do sistema está indisponível ou sem permissão de acesso.",
        );
      } else {
        setError("Não foi possível salvar a execução do briefing.");
      }
    } finally {
      if (requestEpoch.current === epoch) setBusy(false);
    }
  }

  async function openPersistedRun(runId: string) {
    if (!user || busy) return;
    const epoch = ++requestEpoch.current;
    setBusy(true);
    setError("");
    setBriefingRunNotice(null);
    try {
      const detail = await requestFromAPI<BriefingRunDetail>(
        `/intelligence/briefings/runs/${encodeURIComponent(runId)}`,
      );
      if (requestEpoch.current !== epoch) return;
      if (detail.briefing) {
        setBriefing({
          ...detail.briefing,
          persisted: true,
          historical_mode: "PERSISTED_SNAPSHOT",
          run_id: detail.run_id,
          attempt: detail.attempt,
          started_at: detail.started_at,
        });
      } else {
        setError(
          detail.failure_code
            ? `Esta execução falhou (${detail.failure_code}) e não gerou conteúdo.`
            : "Conteúdo indisponível para esta execução.",
        );
      }
    } catch {
      if (requestEpoch.current === epoch) {
        setError("Não foi possível carregar o detalhe da execução selecionada.");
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

  async function recoverRunningBriefing(runId: string) {
    if (!snapshot || busy) return;
    if (!recoveryAck || recoveryReason.trim().length < 5) {
      setError("Informe um motivo (mínimo 5 caracteres) e confirme o abandono antes de recuperar.");
      return;
    }
    setBusy(true);
    setError("");
    setBriefingRunNotice(null);
    try {
      await requestFromAPI(`/intelligence/briefings/runs/${encodeURIComponent(runId)}/recover`, {
        method: "POST",
        body: JSON.stringify({
          acknowledge_abandonment: true,
          reason: recoveryReason.trim(),
        }),
      });
      setRecoveringRunId(null);
      setRecoveryReason("");
      setRecoveryAck(false);
      setBriefingRunNotice(
        "Execução interrompida marcada como falha de forma auditável. Os snapshots anteriores foram preservados.",
      );
      void loadBriefingHistory(snapshot.month);
    } catch (caught) {
      if (caught instanceof APIRequestError) {
        if (
          caught.code === "BRIEFING_RUN_STILL_ACTIVE" ||
          caught.code === "BRIEFING_LOCK_CONTENTION"
        ) {
          setError("Esta execução ainda possui processo ativo e não pode ser recuperada.");
        } else if (caught.code === "BRIEFING_RUN_NOT_RUNNING") {
          setError("Esta execução não está mais em andamento; atualize o histórico.");
        } else if (
          caught.code === "BRIEFING_LOCK_PERMISSION_DENIED" ||
          caught.code === "BRIEFING_LOCK_FILESYSTEM_ERROR" ||
          caught.code === "BRIEFING_LOCK_MECHANISM_UNAVAILABLE"
        ) {
          setError(
            "Recuperação bloqueada por segurança: não foi possível verificar o lock do sistema (permissão, filesystem ou mecanismo indisponível).",
          );
        } else if (caught.status === 403) {
          setError("Autorização de escrita do domínio necessária para recuperar esta execução.");
        } else {
          setError("Não foi possível recuperar a execução interrompida.");
        }
      } else {
        setError("Não foi possível recuperar a execução interrompida.");
      }
    } finally {
      setBusy(false);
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
            <StatusBadge tone={serverInferenceAuthorized ? "info" : "neutral"} dot={serverInferenceAuthorized}>
              {serverInferenceAuthorized
                ? "IA local autorizada (LOCAL_ONLY)"
                : "IA generativa desativada"}
            </StatusBadge>
            <ContextualHelp
              variant="popover"
              icon="info"
              label="Sobre a Central de Inteligência"
              title="Análises determinísticas vs. IA generativa"
            >
              <p>
                Insights, briefings e consultas estruturadas são produzidos diretamente sobre os
                Read Models governados do backend, sem envio de dados a modelos externos.
              </p>
              <p>
                {serverInferenceAuthorized
                  ? "A narração assistida local (LOCAL_ONLY) está autorizada no servidor sob validação factual e trilha de auditoria durável, sem recalcular valores financeiros ou realizar escrita."
                  : "Recursos de IA generativa (Advisor/Copilot) permanecem desativados enquanto os gates do servidor estiverem fechados."}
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

        {/* Structured 5-mode navigation */}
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
            { id: "advisor", label: "Advisor", icon: ShieldCheck },
            { id: "copilot", label: "Copilot guiado", icon: Compass },
            { id: "inquiry", label: "Consulta estruturada", icon: HelpCircle },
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

            <IntegrationHealthSummary
              variant="compact"
              sourceIds={["BCB_SGS", "CVM_OPEN_DATA", "BRAPI"]}
              title="Saúde das fontes públicas"
            />

            {/* Actionable next steps when data is missing or requires attention */}
            {snapshot.next_steps && snapshot.next_steps.length > 0 && (
              <SurfaceCard as="section" aria-label="Próximos passos acionáveis" className="p-4">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <h2 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                    Próximos passos ({snapshot.next_steps.length})
                  </h2>
                  <StatusBadge tone="info">Ações diretas</StatusBadge>
                </div>
                <ul className="divide-y divide-border-subtle">
                  {snapshot.next_steps.map((step) => (
                    <li
                      key={step.id}
                      className="flex flex-col gap-2 py-2.5 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0 space-y-0.5">
                        <p className="text-sm font-medium text-foreground">{step.title}</p>
                        <p className="text-xs text-muted-foreground">{step.detail}</p>
                      </div>
                      <Button asChild variant="outline" size="sm" className="shrink-0">
                        <Link href={step.href}>
                          {step.cta_label}
                          <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                        </Link>
                      </Button>
                    </li>
                  ))}
                </ul>
              </SurfaceCard>
            )}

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
                        <p
                          className="financial-figure text-lg font-semibold text-foreground"
                          title={
                            formatFactValue(fact.value) !== fact.value
                              ? `Valor canônico: ${fact.value}`
                              : undefined
                          }
                        >
                          {formatFactValue(fact.value)}
                        </p>
                      </div>
                      <div className="flex items-center justify-between gap-2 border-t border-border-subtle pt-2.5 text-[11px] text-muted-foreground">
                        <span>
                          Ref. {formatReferenceLabel(fact.reference)} ·{" "}
                          {formatCoverageLabel(fact.coverage)}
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
                          {formatReferenceLabel(item.reference)}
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

            <div className="flex flex-wrap items-center gap-2.5">
              <Button
                type="button"
                size="sm"
                disabled={busy || !snapshot}
                onClick={() => void generate()}
              >
                {busy ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Processando…
                  </>
                ) : (
                  <>
                    <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                    Gerar briefing
                  </>
                )}
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={busy || !snapshot || briefingHistorySchemaPending}
                onClick={() => void executeAndSaveBriefing(false)}
              >
                <Save className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                Salvar no histórico
              </Button>
              {briefing?.persisted && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={busy || !snapshot}
                  onClick={() => void executeAndSaveBriefing(true)}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Nova versão
                </Button>
              )}
            </div>

            {briefingRunNotice && (
              <p
                role="status"
                className="rounded-lg border border-border-subtle bg-surface/60 px-3.5 py-2 text-xs text-muted-foreground"
              >
                {briefingRunNotice}
              </p>
            )}

            {briefing && (
              <div className="space-y-3 border-t border-border-subtle pt-4">
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <StatusBadge tone={briefing.persisted ? "positive" : "info"}>
                    {briefing.persisted
                      ? `Histórico persistido${briefing.attempt ? ` · #${briefing.attempt}` : ""}`
                      : "Recomputação atual (não salva)"}
                  </StatusBadge>
                  <StatusBadge tone="neutral">{translateAvailability(briefing.state)}</StatusBadge>
                  {briefing.started_at && (
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" aria-hidden="true" />
                      {formatBrDateTime(briefing.started_at)}
                    </span>
                  )}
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

            {/* Persisted briefing run history */}
            <div className="space-y-3 border-t border-border-subtle pt-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <History className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                  <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
                    Histórico salvo ({briefingRuns.length})
                  </h3>
                </div>
                {!briefingHistorySchemaPending && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={briefingRunsLoading}
                    onClick={() => void loadBriefingHistory(snapshot.month)}
                  >
                    <RefreshCw
                      className={cn("h-3 w-3", briefingRunsLoading && "animate-spin")}
                      aria-hidden="true"
                    />
                    Atualizar
                  </Button>
                )}
              </div>

              {briefingHistorySchemaPending ? (
                <p className="rounded-lg border border-dashed border-border bg-surface/40 px-3.5 py-2.5 text-xs text-muted-foreground">
                  Persistência de histórico aguardando ativação da migration coordenada no banco de
                  dados. A geração sob demanda sem salvamento continua disponível normalmente.
                </p>
              ) : briefingRunsLoading && briefingRuns.length === 0 ? (
                <p className="text-xs text-muted-foreground">Carregando execuções salvas…</p>
              ) : briefingRuns.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  Nenhum briefing salvo para {formatBrMonth(snapshot.month)}. Use &ldquo;Salvar no
                  histórico&rdquo; para registrar um snapshot auditável.
                </p>
              ) : (
                <ul className="divide-y divide-border-subtle rounded-xl border border-border-subtle bg-surface/40">
                  {briefingRuns.map((run) => {
                    const isRecovered =
                      run.state === "FAILED" &&
                      (run.failure_code === "INTERRUPTED_PROCESS_RECOVERED" ||
                        Boolean(run.recovery));
                    const stateMeta = isRecovered
                      ? { label: "Recuperada", tone: "warning" as StatusTone }
                      : run.state === "FAILED"
                        ? { label: "Falha técnica", tone: "negative" as StatusTone }
                        : (RUN_STATE_META[run.state] ?? {
                            label: run.state,
                            tone: "neutral" as StatusTone,
                          });
                    return (
                      <li
                        key={run.run_id}
                        className="space-y-2.5 px-3.5 py-2.5 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex min-w-0 flex-wrap items-center gap-2">
                            <StatusBadge tone={stateMeta.tone}>{stateMeta.label}</StatusBadge>
                            <span className="font-medium text-foreground">
                              {labelBriefingKind(run.kind)}
                            </span>
                            <span className="text-muted-foreground">
                              Ref. {formatBrMonth(run.month)} · #{run.attempt} ·{" "}
                              {formatBrDateTime(run.started_at)}
                            </span>
                          </div>
                          <div className="flex items-center gap-2">
                            {run.state === "RUNNING" && (
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                disabled={busy}
                                onClick={() => {
                                  setRecoveringRunId(
                                    recoveringRunId === run.run_id ? null : run.run_id,
                                  );
                                  setRecoveryReason("");
                                  setRecoveryAck(false);
                                }}
                              >
                                {recoveringRunId === run.run_id
                                  ? "Cancelar recuperação"
                                  : "Recuperar execução"}
                              </Button>
                            )}
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={busy || run.state !== "SUCCEEDED"}
                              onClick={() => void openPersistedRun(run.run_id)}
                            >
                              Abrir snapshot
                            </Button>
                          </div>
                        </div>

                        {run.state === "FAILED" && run.recovery && (
                          <div className="rounded-lg border border-warning/25 bg-warning/5 px-3 py-2 text-[11px] text-muted-foreground">
                            <p className="font-medium text-foreground">
                              Recuperação auditada ({run.recovery.transition ?? "RUNNING->FAILED"})
                              {run.recovery.recovered_at
                                ? ` · ${formatBrDateTime(run.recovery.recovered_at)}`
                                : ""}
                            </p>
                            {run.recovery.reason && (
                              <p className="mt-0.5 text-foreground/90">
                                Motivo: {run.recovery.reason}
                              </p>
                            )}
                          </div>
                        )}

                        {run.state === "FAILED" && !run.recovery && run.failure_code && (
                          <p className="text-[11px] text-destructive">
                            {run.failure_code === "DETERMINISTIC_RENDER_FAILED"
                              ? "Falha técnica durante a geração determinística do snapshot."
                              : `Falha registrada: ${run.failure_code}`}
                          </p>
                        )}

                        {run.state === "RUNNING" && recoveringRunId === run.run_id && (
                          <div className="space-y-2.5 rounded-lg border border-warning/30 bg-warning/10 p-3">
                            <p className="text-xs text-foreground">
                              A recuperação marca explicitamente uma execução comprovadamente
                              interrompida como falha, preservando todos os briefings anteriores.
                              Execuções com processo ativo são bloqueadas pelo servidor.
                            </p>
                            <div>
                              <FieldLabel htmlFor={`recover-reason-${run.run_id}`}>
                                Motivo auditável da recuperação
                              </FieldLabel>
                              <Input
                                id={`recover-reason-${run.run_id}`}
                                value={recoveryReason}
                                onChange={(e) => setRecoveryReason(e.target.value)}
                                placeholder="Ex.: Processo encerrado inesperadamente durante execução"
                                className="h-8 text-xs"
                              />
                            </div>
                            <label className="flex cursor-pointer items-start gap-2 text-xs text-foreground">
                              <input
                                type="checkbox"
                                checked={recoveryAck}
                                onChange={(e) => setRecoveryAck(e.target.checked)}
                                className="mt-0.5 h-3.5 w-3.5 accent-brand"
                              />
                              <span>
                                Confirmo que desejo encerrar esta execução interrompida sem alterar
                                resultados anteriores.
                              </span>
                            </label>
                            <Button
                              type="button"
                              size="sm"
                              disabled={busy || !recoveryAck || recoveryReason.trim().length < 5}
                              onClick={() => void recoverRunningBriefing(run.run_id)}
                            >
                              Confirmar recuperação
                            </Button>
                          </div>
                        )}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </SurfaceCard>
        )}

        {/* TAB 3: STRUCTURED ADVISOR */}
        {activeTab === "advisor" && (
          <StructuredAdvisorPanel
            month={month}
            inferenceAuthorized={serverInferenceAuthorized}
          />
        )}

        {/* TAB 4: GUIDED R4-B COPILOT */}
        {activeTab === "copilot" && (
          <GuidedCopilotPanel inferenceAuthorized={serverInferenceAuthorized} />
        )}

        {/* TAB 5: CONSULTA ESTRUTURADA */}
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
