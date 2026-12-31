"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertCircle,
  ArrowUpRight,
  ChevronDown,
  ChevronUp,
  Database,
  RefreshCw,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";
import { formatBrDateTime } from "@/lib/formatters";
import { cn } from "@/lib/utils";

export type MarketSourceQuota = {
  locally_observed_used: number;
  locally_observed_limit: number;
  locally_observed_window_seconds: number;
  provider_reported_remaining: number | null;
  provider_reported_limit: number | null;
  provider_reported_reset_at: string | null;
  provider_reported_note: string;
};

export type MarketSourceRetention = {
  rights_state: string;
  persistence_allowed: boolean;
  verified_datasets?: string[];
  persisted_entries: number;
  notes: string;
};

export type MarketEffectiveComposition = {
  cache_store_attached: boolean;
  active_consumers: string[];
  first_eligible_dataset: string;
  storage?: {
    total_bytes: number;
    max_store_bytes: number;
    usage_ratio: number;
    warning_active: boolean;
  } | null;
};

export type MarketSourceManualAction = {
  action: string;
  label: string;
  target_route: string;
  enabled: boolean;
} | null;

export type MarketIntegrationSourceHealth = {
  source_id: string;
  label: string;
  semantic_categories: string[];
  last_updated_at: string | null;
  freshness_state: "FRESH" | "STALE" | "UNAVAILABLE" | "BLOCKED" | "NOT_PROBED" | string;
  availability_state: string;
  coverage_summary: string;
  quota: MarketSourceQuota;
  retention: MarketSourceRetention;
  circuit_state: "OPEN" | "CLOSED" | string;
  impediments: string[];
  allowed_manual_action: MarketSourceManualAction;
};

export type MarketIntegrationsHealthResponse = {
  as_of: string;
  persistent_cache_mode: string;
  semantic_policy_version: string;
  effective_composition?: MarketEffectiveComposition;
  summary: {
    total_sources: number;
    fresh_count: number;
    stale_count: number;
    unavailable_count: number;
    blocked_count: number;
    on_demand_count: number;
  };
  sources: MarketIntegrationSourceHealth[];
};

const FRESHNESS_META: Record<string, { label: string; tone: StatusTone; dot?: boolean }> = {
  FRESH: { label: "Atualizado", tone: "positive", dot: true },
  STALE: { label: "Defasado", tone: "warning", dot: true },
  UNAVAILABLE: { label: "Indisponível", tone: "negative" },
  BLOCKED: { label: "Bloqueado", tone: "negative" },
  NOT_PROBED: { label: "Sob demanda", tone: "neutral" },
};

const AVAILABILITY_LABELS: Record<string, string> = {
  AVAILABLE: "Disponível",
  PARTIAL: "Parcial",
  ON_DEMAND: "Sob demanda",
  DEGRADED: "Degradado",
  QUOTA_LIMITED: "Limite local atingido",
  AUXILIARY_ONLY: "Uso auxiliar",
  UNAVAILABLE: "Indisponível",
  BLOCKED: "Bloqueado",
};

const RETENTION_LABELS: Record<string, { label: string; tone: StatusTone }> = {
  AUTHORIZED_PUBLIC_OFFICIAL: { label: "Persistência autorizada", tone: "positive" },
  PENDING_TERMS_VERIFICATION: { label: "Somente memória · termos pendentes", tone: "warning" },
  PROHIBITED_BY_POLICY: { label: "Persistência proibida", tone: "neutral" },
  REVOKED: { label: "Direitos revogados", tone: "negative" },
  NOT_ADMITTED: { label: "Não admitida", tone: "negative" },
};

const CATEGORY_LABELS: Record<string, string> = {
  NOMINAL_QUOTE: "Cotação nominal",
  ADJUSTED_QUOTE: "Cotação ajustada",
  CORPORATE_EVENT: "Evento corporativo",
  ANNOUNCED_DIVIDEND: "Provento anunciado",
  MACRO_INDICATOR: "Indicador macro",
  MARKET_OBSERVATION: "Observação de mercado",
};

function formatWindowLabel(seconds: number): string {
  if (seconds >= 86400) return `${Math.round(seconds / 86400)}d`;
  if (seconds >= 3600) return `${Math.round(seconds / 3600)}h`;
  return `${Math.max(1, Math.round(seconds / 60))}min`;
}

const SHORT_SOURCE_LABELS: Record<string, string> = {
  BCB_SGS: "BCB",
  CVM_OPEN_DATA: "CVM",
  BRAPI: "brapi",
  YFINANCE: "Yahoo",
};

function getShortSourceLabel(src: MarketIntegrationSourceHealth): string {
  return SHORT_SOURCE_LABELS[src.source_id] ?? src.label;
}

function getFreshnessMeta(state: string) {
  return FRESHNESS_META[state] ?? { label: "Indeterminado", tone: "neutral" as StatusTone };
}

function getRetentionMeta(state: string) {
  return RETENTION_LABELS[state] ?? { label: "Política restrita", tone: "neutral" as StatusTone };
}

export interface IntegrationHealthSummaryProps {
  /** Compact expandable bar for analytical pages, or detailed card for Settings. */
  variant?: "compact" | "detailed";
  /** Optional subset of source_ids to display on focused surfaces. */
  sourceIds?: string[];
  /** Optional heading override. */
  title?: string;
  /** Optional extra class name. */
  className?: string;
}

export function IntegrationHealthSummary({
  variant = "compact",
  sourceIds,
  title = "Saúde das fontes de mercado",
  className,
}: IntegrationHealthSummaryProps) {
  const { user, token } = useAuth();
  const [data, setData] = useState<MarketIntegrationsHealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [expanded, setExpanded] = useState(false);

  const loadHealth = useCallback(
    async (signal?: AbortSignal) => {
      if (!user || !token) {
        setData(null);
        setLoading(false);
        return;
      }
      setLoading(true);
      setFailed(false);
      try {
        const result = await requestFromAPI<MarketIntegrationsHealthResponse>(
          "/market/integrations/health",
          signal ? { signal } : undefined,
        );
        if (signal?.aborted) return;
        if (result && Array.isArray(result.sources)) {
          setData(result);
        } else {
          setData(null);
          setFailed(true);
        }
      } catch {
        if (!signal?.aborted) {
          setData(null);
          setFailed(true);
        }
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [user, token],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadHealth(controller.signal);
    return () => controller.abort();
  }, [loadHealth]);

  const sources = useMemo(() => {
    if (!data) return [];
    if (!sourceIds || sourceIds.length === 0) return data.sources;
    const allowed = new Set(sourceIds);
    return data.sources.filter((s) => allowed.has(s.source_id));
  }, [data, sourceIds]);

  const summaryCounts = useMemo(() => {
    let fresh = 0;
    let stale = 0;
    let unavailable = 0;
    let blocked = 0;
    let onDemand = 0;
    for (const s of sources) {
      if (s.freshness_state === "FRESH") fresh += 1;
      else if (s.freshness_state === "STALE") stale += 1;
      else if (s.freshness_state === "BLOCKED") blocked += 1;
      else if (s.freshness_state === "UNAVAILABLE") unavailable += 1;
      else onDemand += 1;
    }
    return { fresh, stale, unavailable, blocked, onDemand };
  }, [sources]);

  const latestUpdate = useMemo(() => {
    const dates = sources
      .map((s) => s.last_updated_at)
      .filter((v): v is string => typeof v === "string" && v.length > 0);
    if (dates.length === 0) return null;
    return dates.sort().at(-1) ?? null;
  }, [sources]);

  if (!user || !token) return null;

  // Compact variant: discreet expandable strip for /wealth, /wealth/allocation, /wealth/monitor, /wealth-intelligence/insights
  if (variant === "compact") {
    if (loading && !data) {
      return (
        <div
          className={cn(
            "flex items-center justify-between gap-2 rounded-xl border border-border-subtle bg-surface/60 px-3.5 py-2 text-xs text-muted-foreground",
            className,
          )}
          aria-busy="true"
        >
          <span className="inline-flex items-center gap-2">
            <Activity className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
            Verificando estado das fontes de mercado…
          </span>
        </div>
      );
    }

    if (failed || !data) {
      return (
        <div
          className={cn(
            "flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border-subtle bg-surface/60 px-3.5 py-2 text-xs text-muted-foreground",
            className,
          )}
          role="status"
        >
          <span className="inline-flex items-center gap-2">
            <AlertCircle className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
            Diagnóstico de fontes públicas indisponível nesta sessão.
          </span>
          <Link
            href="/settings?tab=integrations"
            className="inline-flex items-center gap-1 font-medium text-brand hover:underline"
          >
            Ver integrações
            <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
          </Link>
        </div>
      );
    }

    return (
      <section
        aria-label={title}
        className={cn(
          "rounded-xl border border-border-subtle bg-surface/60 text-xs transition-colors",
          className,
        )}
      >
        <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <Activity className="h-3.5 w-3.5 shrink-0 text-brand" aria-hidden="true" />
            <span className="font-medium text-foreground">{title}</span>
            <div className="flex flex-wrap items-center gap-1.5">
              {sources.map((src) => {
                const meta = getFreshnessMeta(src.freshness_state);
                return (
                  <StatusBadge key={src.source_id} tone={meta.tone} dot={meta.dot}>
                    {getShortSourceLabel(src)} · {meta.label}
                  </StatusBadge>
                );
              })}
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {latestUpdate && (
              <span className="hidden text-[11px] text-muted-foreground sm:inline">
                Última atualização: {formatBrDateTime(latestUpdate)}
              </span>
            )}
            <ContextualHelp
              label="Sobre frescor, quotas e direitos de retenção"
              variant="popover"
              icon="info"
              title="Leitura local sem consumo de quota"
            >
              <p>
                Este resumo consulta apenas o estado já conhecido no servidor (zero chamadas
                externas automáticas). Contadores locais nunca substituem a franquia oficial do
                fornecedor, e observações públicas não equivalem a patrimônio certificado.
              </p>
            </ContextualHelp>
            <button
              type="button"
              onClick={() => setExpanded((prev) => !prev)}
              aria-expanded={expanded}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {expanded ? "Ocultar detalhes" : "Detalhes"}
              {expanded ? (
                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        {expanded && (
          <div className="border-t border-border-subtle px-3.5 py-3">
            <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
              {sources.map((src) => {
                const freshMeta = getFreshnessMeta(src.freshness_state);
                const retentionMeta = getRetentionMeta(src.retention.rights_state);
                const availLabel =
                  AVAILABILITY_LABELS[src.availability_state] ?? src.availability_state;
                const providerQuotaText =
                  src.quota.provider_reported_remaining !== null &&
                  src.quota.provider_reported_limit !== null
                    ? `${src.quota.provider_reported_remaining}/${src.quota.provider_reported_limit} restantes`
                    : "Não informada pelo fornecedor";

                return (
                  <div
                    key={src.source_id}
                    className="flex flex-col justify-between gap-2 rounded-lg border border-border-subtle bg-background/70 p-3"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <span className="font-semibold text-foreground">{src.label}</span>
                        <div className="flex flex-wrap items-center gap-1">
                          <StatusBadge tone={freshMeta.tone} dot={freshMeta.dot}>
                            {freshMeta.label}
                          </StatusBadge>
                          <StatusBadge tone="neutral">{availLabel}</StatusBadge>
                        </div>
                      </div>
                      <p className="text-[11px] text-muted-foreground">{src.coverage_summary}</p>
                      <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-muted-foreground">
                        <span>
                          Última atualização:{" "}
                          <strong className="font-medium text-foreground">
                            {src.last_updated_at
                              ? formatBrDateTime(src.last_updated_at)
                              : "Sem aquisição registrada"}
                          </strong>
                        </span>
                        <span>
                          Uso local:{" "}
                          <strong className="financial-figure font-medium text-foreground">
                            {src.quota.locally_observed_used}/{src.quota.locally_observed_limit}
                          </strong>{" "}
                          ({formatWindowLabel(src.quota.locally_observed_window_seconds)})
                        </span>
                        <span>
                          Franquia fornecedor:{" "}
                          <strong className="font-medium text-foreground">{providerQuotaText}</strong>
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-2">
                      <StatusBadge tone={retentionMeta.tone}>{retentionMeta.label}</StatusBadge>
                      {src.allowed_manual_action?.enabled ? (
                        <Link
                          href={src.allowed_manual_action.target_route}
                          className="inline-flex items-center gap-1 text-[11px] font-medium text-brand hover:underline"
                        >
                          {src.allowed_manual_action.label}
                          <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                        </Link>
                      ) : (
                        <span className="text-[11px] text-muted-foreground">Somente leitura</span>
                      )}
                    </div>

                    {src.impediments.length > 0 && (
                      <p className="text-[11px] text-warning-foreground">
                        {src.impediments[0]}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>

            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted-foreground">
              <span>
                Modo de cache:{" "}
                {data.persistent_cache_mode === "GOVERNED_SQLITE_ACTIVE"
                  ? "SQLite governado ativo"
                  : "Memória limitada por processo"}
                {" · "}
                {summaryCounts.fresh} atualizadas, {summaryCounts.stale} defasadas,{" "}
                {summaryCounts.onDemand} sob demanda
              </span>
              <Link
                href="/settings?tab=integrations"
                className="inline-flex items-center gap-1 font-medium text-brand hover:underline"
              >
                Diagnóstico completo em Configurações
                <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
              </Link>
            </div>
          </div>
        )}
      </section>
    );
  }

  // Detailed variant: dedicated card in /settings -> Integrações
  return (
    <SurfaceCard as="section" aria-label={title} className={className}>
      <SurfaceCardHeader className="flex-wrap gap-2">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <Database className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
          <SurfaceCardEyebrow>{title}</SurfaceCardEyebrow>
          <ContextualHelp
            label="Sobre frescor, quotas e direitos de retenção"
            variant="popover"
            icon="info"
            title="Política de cache e inteligência de fontes"
            technicalNote={
              data
                ? `cache_mode=${data.persistent_cache_mode} · policy=${data.semantic_policy_version}`
                : undefined
            }
          >
            <p>
              Cada fonte respeita sua política de direitos de uso e separação semântica: dados
              públicos oficiais (BCB/CVM) podem ser persistidos sob regras de frescor; fontes com
              termos pendentes ou uso auxiliar permanecem estritamente em memória limitada.
            </p>
            <p>
              Contadores observados localmente protegem contra excesso de requisições e nunca são
              apresentados como saldo oficial de franquia do fornecedor.
            </p>
          </ContextualHelp>
        </div>

        <div className="flex items-center gap-2">
          {data && (
            <StatusBadge tone="neutral">
              {data.persistent_cache_mode === "GOVERNED_SQLITE_ACTIVE"
                ? "Cache SQLite governado"
                : "Cache em memória"}
            </StatusBadge>
          )}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void loadHealth()}
            disabled={loading}
          >
            <RefreshCw
              className={cn("h-3.5 w-3.5", loading && "animate-spin motion-reduce:animate-none")}
              aria-hidden="true"
            />
            Atualizar leitura
          </Button>
        </div>
      </SurfaceCardHeader>

      <SurfaceCardContent>
        {loading && !data ? (
          <div className="h-32 animate-pulse rounded-lg bg-surface motion-reduce:animate-none" />
        ) : failed || !data ? (
          <p role="status" className="text-xs text-muted-foreground">
            Não foi possível ler o diagnóstico local das integrações de mercado.
          </p>
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              <div className="rounded-lg border border-border-subtle bg-surface/60 px-3 py-2">
                <p className="text-[11px] text-muted-foreground">Atualizadas</p>
                <p className="financial-figure text-base font-semibold text-foreground">
                  {summaryCounts.fresh}
                </p>
              </div>
              <div className="rounded-lg border border-border-subtle bg-surface/60 px-3 py-2">
                <p className="text-[11px] text-muted-foreground">Defasadas</p>
                <p className="financial-figure text-base font-semibold text-foreground">
                  {summaryCounts.stale}
                </p>
              </div>
              <div className="rounded-lg border border-border-subtle bg-surface/60 px-3 py-2">
                <p className="text-[11px] text-muted-foreground">Sob demanda</p>
                <p className="financial-figure text-base font-semibold text-foreground">
                  {summaryCounts.onDemand}
                </p>
              </div>
              <div className="rounded-lg border border-border-subtle bg-surface/60 px-3 py-2">
                <p className="text-[11px] text-muted-foreground">Indisp. / Bloq.</p>
                <p className="financial-figure text-base font-semibold text-foreground">
                  {summaryCounts.unavailable + summaryCounts.blocked}
                </p>
              </div>
            </div>

            <div className="divide-y divide-border-subtle">
              {sources.map((src) => {
                const freshMeta = getFreshnessMeta(src.freshness_state);
                const retentionMeta = getRetentionMeta(src.retention.rights_state);
                const availLabel =
                  AVAILABILITY_LABELS[src.availability_state] ?? src.availability_state;
                const providerQuotaText =
                  src.quota.provider_reported_remaining !== null &&
                  src.quota.provider_reported_limit !== null
                    ? `${src.quota.provider_reported_remaining}/${src.quota.provider_reported_limit}`
                    : "Não informada pelo fornecedor";

                return (
                  <div key={src.source_id} className="space-y-2 py-3.5 first:pt-0 last:pb-0">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="space-y-0.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-sm font-semibold text-foreground">{src.label}</p>
                          <StatusBadge tone={freshMeta.tone} dot={freshMeta.dot}>
                            {freshMeta.label}
                          </StatusBadge>
                          <StatusBadge tone="neutral">{availLabel}</StatusBadge>
                          {src.circuit_state === "OPEN" && (
                            <StatusBadge tone="negative">Circuit breaker aberto</StatusBadge>
                          )}
                        </div>
                        <p className="text-xs text-muted-foreground">{src.coverage_summary}</p>
                      </div>

                      {src.allowed_manual_action?.enabled && (
                        <Button asChild variant="outline" size="sm" className="shrink-0">
                          <Link href={src.allowed_manual_action.target_route}>
                            {src.allowed_manual_action.label}
                            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                          </Link>
                        </Button>
                      )}
                    </div>

                    <div className="grid grid-cols-1 gap-2 rounded-lg border border-border-subtle bg-surface/40 p-2.5 text-xs sm:grid-cols-3">
                      <div>
                        <span className="block text-[11px] text-muted-foreground">
                          Última atualização
                        </span>
                        <span className="font-medium text-foreground">
                          {src.last_updated_at
                            ? formatBrDateTime(src.last_updated_at)
                            : "Sem aquisição registrada"}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[11px] text-muted-foreground">
                          Quota observada (local) vs. fornecedor
                        </span>
                        <span className="font-medium text-foreground">
                          <span className="financial-figure">
                            {src.quota.locally_observed_used}/{src.quota.locally_observed_limit}
                          </span>{" "}
                          ({formatWindowLabel(src.quota.locally_observed_window_seconds)}) ·{" "}
                          {providerQuotaText}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[11px] text-muted-foreground">
                          Retenção e direitos
                        </span>
                        <div className="mt-0.5 flex flex-wrap items-center gap-1.5">
                          <StatusBadge tone={retentionMeta.tone}>{retentionMeta.label}</StatusBadge>
                          {src.retention.verified_datasets &&
                            src.retention.verified_datasets.length > 0 && (
                              <span className="text-[10px] text-muted-foreground">
                                ({src.retention.verified_datasets.length}{" "}
                                {src.retention.verified_datasets.length === 1
                                  ? "conjunto verificado"
                                  : "conjuntos verificados"}
                                )
                              </span>
                            )}
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                      <span>Categorias:</span>
                      {src.semantic_categories.map((cat) => (
                        <span
                          key={cat}
                          className="rounded border border-border-subtle bg-surface px-1.5 py-0.5 text-[10px] text-foreground"
                        >
                          {CATEGORY_LABELS[cat] ?? cat}
                        </span>
                      ))}
                    </div>

                    {src.impediments.length > 0 && (
                      <ul className="space-y-0.5 text-[11px] text-warning-foreground">
                        {src.impediments.map((imp, idx) => (
                          <li key={idx}>• {imp}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                );
              })}
            </div>

            <p className="text-[11px] text-muted-foreground">
              Diagnóstico local lido em {formatBrDateTime(data.as_of)} · política{" "}
              <code>{data.semantic_policy_version}</code> · nenhuma requisição externa disparada.
            </p>
          </div>
        )}
      </SurfaceCardContent>
    </SurfaceCard>
  );
}
