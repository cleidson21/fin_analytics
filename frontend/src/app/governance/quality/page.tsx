"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Eye, ShieldCheck } from "lucide-react";

import { GovernanceSubNav } from "@/components/governance/GovernanceSubNav";
import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { SlideOverDrawer } from "@/components/ui/SlideOverDrawer";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { formatBrDate, formatBrDateTime, formatBrDecimal } from "@/lib/formatters";
import { requestLedgerFromAPI } from "@/lib/ledgerApi";

type State = "VALID" | "ATTENTION" | "INCONSISTENT" | "INDETERMINATE" | "NOT_APPLICABLE";
type Rule = { state: State; evidence: string };
type Metric = {
  rule_id: string;
  eligible: number;
  evaluable: number;
  valid: number;
  attention: number;
  inconsistent: number;
  indeterminate: number;
  not_applicable: number;
  issue_occurrences: number;
  affected_transactions: number;
  quality_percent: string | null;
  coverage_percent: string | null;
  numerator: number;
  denominator: number;
  eligibility: string;
};
type Row = {
  provider: string;
  external_id: string;
  date: string | null;
  type: string;
  description: string;
  category: string | null;
  rules: Record<string, Rule>;
};
type Quality = {
  month: string;
  source: string | null;
  mode: string;
  transactions_analyzed: number;
  issue_occurrences: number;
  affected_transactions: number;
  current_month_partial: boolean;
  available_sources: string[];
  available_types: string[];
  rules: Metric[];
  filtered_transactions: number;
  rows: Row[];
  offset: number;
  limit: number;
  global_score: {
    method_version: string;
    status: "UNAVAILABLE" | "PARTIAL" | "COMPLETE";
    score_percent: string | null;
    applicable_rules: number;
    evaluable_rules: number;
    indeterminate_occurrences: number;
    included_rules: string[];
    excluded_rules: { rule_id: string; reason: string }[];
    population: string;
  };
};
type Completeness = {
  state: "COMPLETE" | "PARTIAL" | "INDETERMINATE" | "OPEN";
  contract_version: string;
  mode: string;
  purpose: string;
  accounts: string[];
  reasons: string[];
  evidence: string[];
  receipt_count: number;
  transaction_count: number;
  evaluated_at: string;
};

const STATES: State[] = ["VALID", "ATTENTION", "INCONSISTENT", "INDETERMINATE", "NOT_APPLICABLE"];
const STATE_META: Record<State, { label: string; tone: StatusTone }> = {
  VALID: { label: "Válido", tone: "positive" },
  ATTENTION: { label: "Atenção", tone: "warning" },
  INCONSISTENT: { label: "Inconsistente", tone: "negative" },
  INDETERMINATE: { label: "Indeterminado", tone: "neutral" },
  NOT_APPLICABLE: { label: "Não aplicável", tone: "neutral" },
};

const COVERAGE_META: Record<Completeness["state"], { label: string; tone: StatusTone }> = {
  COMPLETE: { label: "Completa no escopo avaliado", tone: "positive" },
  PARTIAL: { label: "Parcial", tone: "warning" },
  INDETERMINATE: { label: "Indeterminada", tone: "neutral" },
  OPEN: { label: "Competência aberta", tone: "info" },
};

const REASON_LABELS: Record<string, string> = {
  CALENDAR_MONTH_NOT_CLOSED: "competência ainda aberta",
  NO_CERTIFIED_ACCOUNT_SCOPE: "escopo de contas não certificado",
  NO_FULL_MONTH_SOURCE_RECEIPT: "sem recibo de consulta para o mês integral",
  SOURCE_OR_PAGINATION_INCOMPLETE: "importação ou paginação incompleta",
  NO_SINGLE_COMPLETE_SOURCE_ATTESTATION: "fonte e contas não atestadas em um único recibo",
  MONETARY_COVERAGE_GAP: "cobertura monetária insuficiente",
  CLASSIFICATION_GAP: "classificação econômica pendente",
  DUPLICATE_REVIEW_REQUIRED: "duplicidade exige revisão",
  PROVISIONAL_TRANSACTION: "há transação provisória",
  STATUS_UNDETERMINED: "status de transação indeterminado",
};

export default function GovernanceQualityPage() {
  const { user, token, isLoading } = useAuth();
  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const [source, setSource] = useState("");
  const [kind, setKind] = useState("");
  const [result, setResult] = useState("");
  const [rule, setRule] = useState("");
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<Quality | null>(null);
  const [completeness, setCompleteness] = useState<Completeness | null>(null);
  const [error, setError] = useState("");
  const [selectedRow, setSelectedRow] = useState<Row | null>(null);

  const load = useCallback(
    async (signal: AbortSignal) => {
      const params = new URLSearchParams({ offset: String(offset), limit: "100" });
      if (source) params.set("source", source);
      if (kind) params.set("transaction_type", kind);
      if (result) params.set("result", result);
      if (rule) params.set("rule_id", rule);
      try {
        const [next, coverage] = await Promise.all([
          requestLedgerFromAPI<Quality>(`/governance/data-quality/monthly/${month}?${params}`, {
            signal,
          }),
          requestLedgerFromAPI<Completeness>(
            `/governance/data-quality/completeness/${month}${source ? `?source=${encodeURIComponent(source)}` : ""}`,
            { signal },
          ),
        ]);
        if (!signal.aborted) {
          setData(next);
          setCompleteness(coverage);
          setError("");
        }
      } catch {
        if (!signal.aborted) {
          setData(null);
          setCompleteness(null);
          setError("Qualidade indisponível. Verifique a sessão e o certificado financeiro.");
        }
      }
    },
    [month, source, kind, result, rule, offset],
  );

  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [user, token, load]);

  if (!isLoading && (!user || !token)) {
    return <AuthRequiredCard title="Qualidade dos dados" />;
  }

  return (
    <PageLayout title="Qualidade dos dados" hideTitle>
      <h1 className="sr-only">Qualidade dos dados</h1>
      <GovernanceSubNav group="quality" />

      <div className="space-y-5 pb-6">
        {/* Subtitle + Contextual Methodology */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
              <ShieldCheck className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
              Diagnóstico de consistência e completude das transações
            </span>
            <ContextualHelp
              label="Sobre o cálculo de qualidade dos dados"
              variant="popover"
              icon="info"
              title="Regras determinísticas e recálculo"
            >
              <p>
                Competências anteriores são recalculadas com a classificação atual — nenhum
                resultado representa fotografia histórica imutável nem certificação financeira.
              </p>
            </ContextualHelp>
          </div>
          {data?.current_month_partial && (
            <StatusBadge tone="warning">Competência atual parcial</StatusBadge>
          )}
        </div>

        {/* Filter Bar */}
        <SurfaceCard as="section" aria-label="Filtros de qualidade" className="p-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div>
              <FieldLabel htmlFor="quality-month">Competência</FieldLabel>
              <Input
                id="quality-month"
                type="month"
                value={month}
                onChange={(event) => {
                  setMonth(event.target.value);
                  setOffset(0);
                }}
              />
            </div>
            <div>
              <FieldLabel htmlFor="quality-source">Origem</FieldLabel>
              <Select
                id="quality-source"
                value={source}
                onChange={(event) => {
                  setSource(event.target.value);
                  setOffset(0);
                }}
              >
                <option value="">Todas certificadas</option>
                {[...new Set([source, ...(data?.available_sources ?? [])])]
                  .filter(Boolean)
                  .map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
              </Select>
            </div>
            <div>
              <FieldLabel htmlFor="quality-kind">Tipo explícito</FieldLabel>
              <Select
                id="quality-kind"
                value={kind}
                onChange={(event) => {
                  setKind(event.target.value);
                  setOffset(0);
                }}
              >
                <option value="">Todos</option>
                {[...new Set([kind, ...(data?.available_types ?? [])])]
                  .filter(Boolean)
                  .map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
              </Select>
            </div>
            <div>
              <FieldLabel htmlFor="quality-rule">Regra</FieldLabel>
              <Select
                id="quality-rule"
                value={rule}
                onChange={(event) => {
                  setRule(event.target.value);
                  setOffset(0);
                }}
              >
                <option value="">Todas</option>
                {data?.rules.map((item) => (
                  <option key={item.rule_id} value={item.rule_id}>
                    {item.rule_id}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <FieldLabel htmlFor="quality-result">Resultado</FieldLabel>
              <Select
                id="quality-result"
                value={result}
                onChange={(event) => {
                  setResult(event.target.value);
                  setOffset(0);
                }}
              >
                <option value="">Todos</option>
                {STATES.map((state) => (
                  <option key={state} value={state}>
                    {STATE_META[state].label}
                  </option>
                ))}
              </Select>
            </div>
          </div>
        </SurfaceCard>

        {error && (
          <StatePanel kind="blocked" title="Qualidade indisponível" description={error} />
        )}

        {/* Executive Summary Row: Completeness + Global Quality Score */}
        {(completeness || data) && (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {completeness && (
              <SurfaceCard as="section" aria-label="Completude mensal" className="space-y-3 p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-foreground">
                    Completude mensal do fluxo financeiro
                  </h2>
                  <StatusBadge tone={COVERAGE_META[completeness.state].tone}>
                    {COVERAGE_META[completeness.state].label}
                  </StatusBadge>
                </div>

                <p className="text-xs text-muted-foreground">
                  Escopo:{" "}
                  <strong className="text-foreground">
                    {completeness.accounts.join(", ") || "nenhuma conta certificada"}
                  </strong>{" "}
                  · {completeness.receipt_count} recibo(s) · {completeness.transaction_count}{" "}
                  transações observadas.
                </p>

                <p className="text-xs text-muted-foreground">
                  Motivos:{" "}
                  {completeness.reasons
                    .map((r) => REASON_LABELS[r] ?? r)
                    .join(", ") || "nenhuma lacuna identificada"}
                  .
                </p>

                <CollapsibleSection title="Evidências e versão do contrato">
                  <div className="space-y-1 text-xs text-muted-foreground">
                    <p>
                      Recibos:{" "}
                      {completeness.evidence.join(", ") || "Nenhum recibo de cobertura integral"}
                    </p>
                    <p>
                      Contrato: <code>{completeness.contract_version}</code> · Avaliado em{" "}
                      {formatBrDateTime(completeness.evaluated_at)}
                    </p>
                  </div>
                </CollapsibleSection>
              </SurfaceCard>
            )}

            {data && (
              <SurfaceCard
                as="section"
                aria-label="Score global de qualidade"
                className="space-y-3 p-5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-foreground">
                    Score global de qualidade dos dados
                  </h2>
                  <StatusBadge
                    tone={
                      data.global_score.status === "COMPLETE"
                        ? "positive"
                        : data.global_score.status === "PARTIAL"
                          ? "warning"
                          : "unavailable"
                    }
                  >
                    {data.global_score.status === "PARTIAL"
                      ? "Cobertura parcial"
                      : data.global_score.status === "COMPLETE"
                        ? "Cobertura completa"
                        : "Indisponível"}
                  </StatusBadge>
                </div>

                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <div className="flex items-baseline gap-2.5">
                    <p
                      className={`financial-figure font-semibold ${
                        data.global_score.status === "COMPLETE"
                          ? "text-2xl text-foreground"
                          : "text-xl text-foreground"
                      }`}
                    >
                      {data.global_score.score_percent === null
                        ? "Indisponível"
                        : `${formatBrDecimal(data.global_score.score_percent)}%`}
                    </p>
                    <span className="text-xs text-muted-foreground">
                      {data.global_score.evaluable_rules} de {data.global_score.applicable_rules}{" "}
                      regras avaliáveis
                    </span>
                  </div>
                  {data.global_score.indeterminate_occurrences > 0 && (
                    <span className="text-xs font-medium text-warning-foreground">
                      {data.global_score.indeterminate_occurrences} avaliações indeterminadas
                    </span>
                  )}
                </div>

                {data.global_score.status === "PARTIAL" && (
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    Reflete apenas as regras e ocorrências avaliáveis. Itens pendentes ou
                    indeterminados não entram no denominador deste percentual e continuam visíveis
                    na tabela por regra abaixo.
                  </p>
                )}

                <CollapsibleSection title="Metodologia e regras incluídas/excluídas">
                  <div className="space-y-1.5 text-xs text-muted-foreground">
                    <p>
                      Média aritmética das qualidades válidas/avaliáveis por regra, com pesos
                      iguais. Indeterminadas não contam como válidas. Método{" "}
                      <code>{data.global_score.method_version}</code> ·{" "}
                      {data.global_score.indeterminate_occurrences} avaliações indeterminadas.
                    </p>
                    <p>
                      Incluídas: {data.global_score.included_rules.join(", ") || "nenhuma"}.
                    </p>
                    <p>
                      Excluídas:{" "}
                      {data.global_score.excluded_rules
                        .map((item) => `${item.rule_id} (${item.reason})`)
                        .join(", ") || "nenhuma"}
                      .
                    </p>
                  </div>
                </CollapsibleSection>
              </SurfaceCard>
            )}
          </div>
        )}

        {data && (
          <>
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
              <FinancialKpiCard
                label="Transações analisadas"
                value={String(data.transactions_analyzed)}
              />
              <FinancialKpiCard
                label="Ocorrências de atenção / inconsistência"
                value={String(data.issue_occurrences)}
                valueClassName={data.issue_occurrences > 0 ? "text-warning-foreground" : undefined}
              />
              <FinancialKpiCard
                label="Transações distintas afetadas"
                value={String(data.affected_transactions)}
              />
            </div>

            {data.transactions_analyzed === 0 && (
              <StatePanel
                kind="empty"
                compact
                title="Nenhuma transação encontrada nesta competência e origem"
                description="Percentuais permanecem indisponíveis até existirem transações no recorte selecionado."
              />
            )}

            {/* Rules Summary Table */}
            <SurfaceCard as="section" aria-label="Resumo por regra" className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[680px] text-left text-xs">
                  <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3 font-semibold">Regra</th>
                      <th className="px-4 py-3 text-right font-semibold">Elegíveis / avaliáveis</th>
                      <th className="px-4 py-3 text-right font-semibold">Válidas</th>
                      <th className="px-4 py-3 text-right font-semibold">Atenção</th>
                      <th className="px-4 py-3 text-right font-semibold">Inconsistentes</th>
                      <th className="px-4 py-3 text-right font-semibold">Indeterminadas</th>
                      <th className="px-4 py-3 text-right font-semibold">Qualidade / cobertura</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {data.rules.map((item) => (
                      <tr key={item.rule_id} className="hover:bg-surface/50">
                        <td className="px-4 py-3 font-mono font-medium text-foreground">
                          {item.rule_id}
                        </td>
                        <td className="financial-figure px-4 py-3 text-right text-muted-foreground">
                          {item.eligible} / {item.evaluable}
                        </td>
                        <td className="financial-figure px-4 py-3 text-right text-financial-positive">
                          {item.valid}
                        </td>
                        <td className="financial-figure px-4 py-3 text-right text-warning-foreground">
                          {item.attention}
                        </td>
                        <td className="financial-figure px-4 py-3 text-right text-financial-negative">
                          {item.inconsistent}
                        </td>
                        <td className="financial-figure px-4 py-3 text-right text-muted-foreground">
                          {item.indeterminate}
                        </td>
                        <td className="financial-figure px-4 py-3 text-right">
                          <span className="font-semibold text-foreground">
                            {item.quality_percent === null
                              ? "—"
                              : `${formatBrDecimal(item.quality_percent)}%`}
                          </span>
                          <span className="text-muted-foreground">
                            {" / "}
                            {item.coverage_percent === null
                              ? "—"
                              : `${formatBrDecimal(item.coverage_percent)}%`}
                          </span>
                          <span className="block text-[11px] text-muted-foreground">
                            {item.numerator}/{item.denominator} avaliáveis
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </SurfaceCard>

            {/* Transactions & On-Demand Evidence */}
            <SurfaceCard
              as="section"
              aria-label="Transações e evidência"
              className="overflow-hidden"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle px-5 py-3.5">
                <h2 className="text-sm font-semibold text-foreground">Transações e evidência</h2>
                <span className="text-xs text-muted-foreground">
                  {data.filtered_transactions === 0
                    ? "0 resultados"
                    : `${offset + 1}–${Math.min(offset + 100, data.filtered_transactions)} de ${data.filtered_transactions}`}
                </span>
              </div>

              {data.rows.length === 0 ? (
                <p className="px-5 py-8 text-center text-xs text-muted-foreground">
                  Nenhuma transação corresponde aos filtros selecionados.
                </p>
              ) : (
                <ul className="divide-y divide-border-subtle">
                  {data.rows.map((row) => {
                    const key = `${row.provider}/${row.external_id}`;
                    const issueCount = Object.values(row.rules).filter(
                      (r) => r.state === "ATTENTION" || r.state === "INCONSISTENT",
                    ).length;
                    return (
                      <li
                        key={key}
                        className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 hover:bg-surface/50"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="truncate text-sm font-medium text-foreground">
                              {row.description}
                            </p>
                            {issueCount > 0 && (
                              <StatusBadge tone="warning">
                                {issueCount} alerta{issueCount !== 1 ? "s" : ""}
                              </StatusBadge>
                            )}
                          </div>
                          <p className="mt-0.5 text-xs text-muted-foreground">
                            {formatBrDate(row.date)} · {row.provider} · {row.type} ·{" "}
                            {row.category ?? "Sem categoria"}
                          </p>
                        </div>

                        <div className="flex items-center gap-2">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => setSelectedRow(row)}
                          >
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                            Evidência
                          </Button>
                          <Button asChild variant="outline" size="sm">
                            <Link
                              href={`/governance/classify?provider=${encodeURIComponent(row.provider)}&external_id=${encodeURIComponent(row.external_id)}`}
                            >
                              Abrir transação
                              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                            </Link>
                          </Button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}

              {data.filtered_transactions > 100 && (
                <div className="flex items-center justify-between border-t border-border-subtle bg-surface/40 px-5 py-2.5 text-xs">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={offset === 0}
                    onClick={() => setOffset(Math.max(0, offset - 100))}
                  >
                    Anterior
                  </Button>
                  <span className="text-muted-foreground">
                    {offset + 1}–{Math.min(offset + 100, data.filtered_transactions)} de{" "}
                    {data.filtered_transactions}
                  </span>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={offset + 100 >= data.filtered_transactions}
                    onClick={() => setOffset(offset + 100)}
                  >
                    Próxima
                  </Button>
                </div>
              )}
            </SurfaceCard>
          </>
        )}
      </div>

      {/* Per-Rule Evidence Drawer */}
      <SlideOverDrawer
        open={Boolean(selectedRow)}
        onOpenChange={(open) => {
          if (!open) setSelectedRow(null);
        }}
        title={selectedRow?.description ?? "Evidências da transação"}
        subtitle={
          selectedRow
            ? `${formatBrDate(selectedRow.date)} · ${selectedRow.provider} / ${selectedRow.external_id}`
            : undefined
        }
      >
        {selectedRow && (
          <div className="space-y-3 text-xs">
            {Object.entries(selectedRow.rules).map(([id, value]) => (
              <div
                key={id}
                className="rounded-lg border border-border-subtle bg-surface/50 p-3 space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <code className="font-mono font-semibold text-foreground">{id}</code>
                  <StatusBadge tone={STATE_META[value.state].tone}>
                    {STATE_META[value.state].label}
                  </StatusBadge>
                </div>
                <p className="text-muted-foreground">{value.evidence}</p>
              </div>
            ))}
          </div>
        )}
      </SlideOverDrawer>
    </PageLayout>
  );
}
