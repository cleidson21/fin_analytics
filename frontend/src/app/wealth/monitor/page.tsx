"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Archive,
  ArrowUpRight,
  BellRing,
  Check,
  Edit3,
  Play,
  Power,
  ShieldCheck,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { IntegrationHealthSummary } from "@/components/ui/IntegrationHealthSummary";
import { FieldLabel, Input, Select } from "@/components/ui/Field";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";
import {
  formatBrDate,
  formatBrDateTime,
  formatBrDecimal,
  translateAvailability,
  translateMonitorKind,
  translateUnitLabel,
} from "@/lib/formatters";

type Rule = {
  id: string;
  kind: string;
  entity_key: string;
  operator: string;
  threshold: string;
  unit: string;
  currency: string | null;
  state: string;
  revision: number;
  evaluation_state?: "SUPPORTED" | "UNAVAILABLE";
};

type Occurrence = {
  id: string;
  rule_id: string;
  kind: string;
  entity_key: string;
  rule_revision: number;
  acknowledged_at: string | null;
  fact: { value: string; unit: string; effective_at: string; source: string };
};

type Macro = { key: string; concept: string; unit: string };
type BudgetCategory = { provider: string; name: string; display_name?: string };
type Form = Omit<Rule, "id" | "revision"> & { expected_revision: number };

const EMPTY_FORM: Form = {
  kind: "MACRO",
  entity_key: "",
  operator: "GT",
  threshold: "",
  unit: "",
  currency: null,
  state: "ENABLED",
  expected_revision: 0,
};

const RULE_STATE_META: Record<string, { label: string; tone: StatusTone }> = {
  ENABLED: { label: "Ativa", tone: "positive" },
  DISABLED: { label: "Inativa", tone: "warning" },
  ARCHIVED: { label: "Arquivada", tone: "neutral" },
};

type MonitorDomain = "ALL" | "MACRO" | "BUDGET";

export default function MonitorPage() {
  const { user, token } = useAuth();
  const [domain, setDomain] = useState<MonitorDomain>("ALL");
  const [pierreScopeUnavailable, setPierreScopeUnavailable] = useState(false);
  const [rules, setRules] = useState<Rule[]>([]);
  const [occurrences, setOccurrences] = useState<Occurrence[]>([]);
  const [macros, setMacros] = useState<Macro[]>([]);
  const [categories, setCategories] = useState<BudgetCategory[]>([]);
  const [assets, setAssets] = useState<{ market: string; symbol: string }[]>([]);
  const [form, setForm] = useState<Form>(EMPTY_FORM);
  const [editing, setEditing] = useState<string | null>(null);
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7));
  const [schemaPending, setSchemaPending] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [evaluation, setEvaluation] = useState<Record<string, string>>({});
  const [ruleFilter, setRuleFilter] = useState("ALL");
  const [occurrenceFilter, setOccurrenceFilter] = useState("PENDING");

  const load = useCallback(async (selectedDomain: MonitorDomain = domain) => {
    setLoading(true);
    setPierreScopeUnavailable(false);
    setError("");
    try {
      const qs = selectedDomain === "ALL" ? "" : `?domain=${selectedDomain}`;
      const response = await requestFromAPI<{ rules: Rule[] }>(`/monitor/rules${qs}`);
      setRules(response.rules);
      setSchemaPending(false);
      setOccurrences(await requestFromAPI<Occurrence[]>(`/monitor/occurrences${qs}`));
    } catch (failure) {
      if (failure instanceof APIRequestError && failure.code === "MONITOR_SCHEMA_PENDING") {
        setSchemaPending(true);
      } else if (
        failure instanceof APIRequestError &&
        failure.code === "MONITOR_PIERRE_SCOPE_UNAVAILABLE"
      ) {
        setSchemaPending(false);
        setPierreScopeUnavailable(true);
        setRules([]);
        setOccurrences([]);
      } else {
        setSchemaPending(false);
        setError("Monitor indisponível. Verifique sessão e autorização.");
      }
    } finally {
      setLoading(false);
    }
  }, [domain]);

  useEffect(() => {
    if (!user || !token) {
      setRules([]);
      setOccurrences([]);
      return;
    }
    void load();
    void requestFromAPI<Macro[]>("/market/indicators")
      .then(setMacros)
      .catch(() => setMacros([]));
    void requestFromAPI<BudgetCategory[]>("/budget/monthly/categories")
      .then(setCategories)
      .catch(() => setCategories([]));
    void requestFromAPI<{ market: string; symbol: string }[]>("/market/catalog")
      .then(setAssets)
      .catch(() => setAssets([]));
  }, [user, token, load]);

  function chooseKind(kind: string) {
    setForm((old) => ({
      ...EMPTY_FORM,
      expected_revision: old.expected_revision,
      state: old.state,
      kind,
      unit:
        kind === "RSI14"
          ? "RSI"
          : kind === "BUDGET_PERCENT"
            ? "PERCENT"
            : kind === "ASSET_PRICE"
              ? "PRICE"
              : "",
      currency: kind === "ASSET_PRICE" ? "BRL" : null,
    }));
  }

  function chooseEntity(value: string) {
    const macro = macros.find((item) => item.key === value);
    setForm((old) => ({ ...old, entity_key: value, unit: macro?.unit ?? old.unit }));
  }

  async function save() {
    if (!form.entity_key || !form.threshold || busy) return;
    setBusy(true);
    setError("");
    try {
      await requestFromAPI(editing ? `/monitor/rules/${editing}` : "/monitor/rules", {
        method: editing ? "PUT" : "POST",
        body: JSON.stringify(form),
      });
      setEditing(null);
      setForm(EMPTY_FORM);
      await load();
    } catch (caught) {
      if (caught instanceof APIRequestError && caught.code === "MONITOR_EVALUATOR_UNAVAILABLE") {
        setError("Avaliador indisponível para este tipo de regra. Utilize Indicador macro ou Utilização do orçamento.");
      } else {
        setError("Regra não salva. Verifique limite, identidade, permissão e revisão.");
      }
    } finally {
      setBusy(false);
    }
  }

  async function changeState(rule: Rule, state: string) {
    setBusy(true);
    setError("");
    try {
      await requestFromAPI(`/monitor/rules/${rule.id}`, {
        method: "PUT",
        body: JSON.stringify({
          kind: rule.kind,
          entity_key: rule.entity_key,
          operator: rule.operator,
          threshold: rule.threshold,
          unit: rule.unit,
          currency: rule.currency,
          state,
          expected_revision: rule.revision,
        }),
      });
      await load();
    } catch {
      setError("Alteração não concluída. Recarregue para revisar a regra.");
    } finally {
      setBusy(false);
    }
  }

  async function evaluate(rule: Rule) {
    setBusy(true);
    setError("");
    try {
      const result = await requestFromAPI<{ state: string; reason?: string }>(
        `/monitor/rules/${rule.id}/evaluate`,
        { method: "POST" },
      );
      setEvaluation((old) => ({
        ...old,
        [rule.id]: `${translateAvailability(result.state)}${result.reason ? ` · ${result.reason}` : ""}`,
      }));
      await load();
    } catch {
      setError("Avaliação indisponível. Nenhuma ocorrência foi presumida.");
    } finally {
      setBusy(false);
    }
  }

  async function acknowledge(id: string) {
    try {
      await requestFromAPI(`/monitor/occurrences/${id}/ack`, { method: "POST" });
      await load();
    } catch {
      setError("Reconhecimento não concluído.");
    }
  }

  const visibleRules = rules.filter((rule) => ruleFilter === "ALL" || rule.state === ruleFilter);
  const visibleOccurrences = occurrences.filter(
    (item) =>
      occurrenceFilter === "ALL" ||
      (occurrenceFilter === "ACKNOWLEDGED" ? Boolean(item.acknowledged_at) : !item.acknowledged_at),
  );

  return (
    <div className="space-y-5">
      <h1 className="sr-only">Monitor</h1>

      {/* Domain selector: separates Macro (Wealth) from Budget (Pierre + Wealth) */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <SegmentedTabs
          activeId={domain}
          onChange={(id) => {
            const next = id as MonitorDomain;
            setDomain(next);
            if (next === "MACRO") chooseKind("MACRO");
            else if (next === "BUDGET") chooseKind("BUDGET_PERCENT");
          }}
          ariaLabel="Filtrar Monitor por domínio"
          items={[
            { id: "ALL", label: "Todos domínios" },
            { id: "MACRO", label: "Indicadores macro" },
            { id: "BUDGET", label: "Orçamento" },
          ]}
        />
        <span className="text-xs text-muted-foreground">
          {domain === "MACRO"
            ? "Regras e ocorrências sobre séries públicas (BCB)"
            : domain === "BUDGET"
              ? "Regras e ocorrências de utilização do orçamento mensal"
              : "Regras manuais sobre indicadores macro e orçamento"}
        </span>
      </div>

      {loading ? (
        <div role="status" className="space-y-4">
          <p className="sr-only">Verificando disponibilidade do Monitor…</p>
          <div className="h-36 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <div className="h-44 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
            <div className="h-44 animate-pulse rounded-xl border border-border bg-card motion-reduce:animate-none" />
          </div>
        </div>
      ) : pierreScopeUnavailable ? (
        <StatePanel
          kind="blocked"
          title="Escopo de orçamento indisponível nesta sessão"
          description="Regras de utilização do orçamento exigem a autorização financeira local (Pierre). Você pode consultar normalmente as regras de indicadores macroeconômicos."
          action={
            <Button
              type="button"
              size="sm"
              onClick={() => {
                setDomain("MACRO");
                chooseKind("MACRO");
              }}
            >
              Ver apenas indicadores macro
            </Button>
          }
        />
      ) : schemaPending ? (
        <StatePanel
          kind="unavailable"
          title="Persistência aguardando ativação"
          description="A migration do Monitor foi preparada em isolamento. Regras e ocorrências permanecem indisponíveis no banco real até autorização específica."
        />
      ) : (
        <>
          {/* Create / Edit Rule Card */}
          <SurfaceCard as="section" aria-label="Definir regra">
            <SurfaceCardHeader>
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-brand" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-foreground">
                  {editing ? "Revisar regra" : "Criar regra"}
                </h2>
                <ContextualHelp
                  variant="popover"
                  icon="info"
                  label="Sobre as regras do Monitor"
                  title="Avaliação manual e elegibilidade"
                >
                  <p>
                    Regras manuais sobre fatos elegíveis, sem notificações externas ou sinais de
                    compra/venda. Atualmente apenas indicadores macroeconômicos (BCB) e utilização do
                    orçamento mensal possuem avaliador ativo.
                  </p>
                </ContextualHelp>
              </div>
              {form.unit && (
                <StatusBadge tone="neutral">
                  Unidade: {translateUnitLabel(form.unit)}
                  {form.currency ? ` · ${form.currency}` : ""}
                </StatusBadge>
              )}
            </SurfaceCardHeader>

            <SurfaceCardContent className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <FieldLabel htmlFor="monitor-kind">Tipo</FieldLabel>
                  <Select
                    id="monitor-kind"
                    value={form.kind}
                    onChange={(event) => chooseKind(event.target.value)}
                  >
                    <option value="MACRO">Indicador macro</option>
                    <option value="BUDGET_PERCENT">Utilização do orçamento</option>
                  </Select>
                </div>

                {form.kind === "MACRO" && (
                  <div>
                    <FieldLabel htmlFor="monitor-macro">Série</FieldLabel>
                    <Select
                      id="monitor-macro"
                      value={form.entity_key}
                      onChange={(event) => chooseEntity(event.target.value)}
                    >
                      <option value="">Selecione</option>
                      {macros.map((item) => (
                        <option key={item.key} value={item.key}>
                          {item.concept} ({translateUnitLabel(item.unit)})
                        </option>
                      ))}
                    </Select>
                  </div>
                )}

                {(form.kind === "ASSET_PRICE" || form.kind === "RSI14") && (
                  <div>
                    <FieldLabel htmlFor="monitor-asset">Ativo</FieldLabel>
                    <Select
                      id="monitor-asset"
                      value={form.entity_key}
                      onChange={(event) => chooseEntity(`${event.target.value}`)}
                    >
                      <option value="">Selecione</option>
                      {assets
                        .filter((asset) => asset.market === "B3")
                        .map((asset) => (
                          <option key={asset.symbol} value={`B3:${asset.symbol}`}>
                            {asset.symbol}
                          </option>
                        ))}
                    </Select>
                  </div>
                )}

                {form.kind === "BUDGET_PERCENT" && (
                  <>
                    <div>
                      <FieldLabel htmlFor="monitor-month">Competência</FieldLabel>
                      <Input
                        id="monitor-month"
                        type="month"
                        value={month}
                        onChange={(event) => {
                          setMonth(event.target.value);
                          setForm((old) => ({
                            ...old,
                            entity_key: old.entity_key
                              ? `${event.target.value}|${old.entity_key.slice(old.entity_key.indexOf("|") + 1)}`
                              : "",
                          }));
                        }}
                      />
                    </div>
                    <div>
                      <FieldLabel htmlFor="monitor-category">Categoria</FieldLabel>
                      <Select
                        id="monitor-category"
                        value={form.entity_key}
                        onChange={(event) => chooseEntity(event.target.value)}
                      >
                        <option value="">Selecione</option>
                        {categories.map((item) => (
                          <option
                            key={`${item.provider}:${item.name}`}
                            value={`${month}|${item.provider}|${item.name}`}
                          >
                            {item.display_name ?? item.name}
                          </option>
                        ))}
                      </Select>
                    </div>
                  </>
                )}

                <div>
                  <FieldLabel htmlFor="monitor-operator">Condição</FieldLabel>
                  <Select
                    id="monitor-operator"
                    value={form.operator}
                    onChange={(event) => setForm({ ...form, operator: event.target.value })}
                  >
                    <option value="GT">Maior que</option>
                    <option value="LT">Menor que</option>
                  </Select>
                </div>

                <div>
                  <FieldLabel htmlFor="monitor-threshold">Limite declarado</FieldLabel>
                  <Input
                    id="monitor-threshold"
                    inputMode="decimal"
                    placeholder="Ex.: 14,50"
                    value={form.threshold}
                    onChange={(event) => setForm({ ...form, threshold: event.target.value })}
                  />
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Button
                  size="sm"
                  disabled={busy || !form.entity_key || !form.threshold}
                  onClick={() => void save()}
                >
                  {editing ? "Salvar revisão" : "Criar regra"}
                </Button>
                {editing && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setEditing(null);
                      setForm(EMPTY_FORM);
                    }}
                  >
                    Cancelar edição
                  </Button>
                )}
              </div>
            </SurfaceCardContent>
          </SurfaceCard>

          {error && (
            <p role="alert" className="text-xs font-medium text-destructive">
              {error}
            </p>
          )}

          {/* Rules & Occurrences Side-by-Side */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <SurfaceCard as="section" aria-label="Regras do Monitor">
              <SurfaceCardHeader>
                <div className="flex items-center gap-2">
                  <SurfaceCardEyebrow>Regras</SurfaceCardEyebrow>
                  <StatusBadge tone="neutral">{visibleRules.length}</StatusBadge>
                </div>
                <Select
                  aria-label="Estado das regras"
                  value={ruleFilter}
                  onChange={(event) => setRuleFilter(event.target.value)}
                  className="h-8 w-32 text-xs"
                >
                  <option value="ALL">Todos</option>
                  <option value="ENABLED">Ativas</option>
                  <option value="DISABLED">Inativas</option>
                  <option value="ARCHIVED">Arquivadas</option>
                </Select>
              </SurfaceCardHeader>

              <SurfaceCardContent>
                {visibleRules.length === 0 ? (
                  <p role="status" className="py-4 text-center text-xs text-muted-foreground">
                    Nenhuma regra cadastrada.
                  </p>
                ) : (
                  <ul className="divide-y divide-border-subtle">
                    {visibleRules.map((rule) => {
                      const stateMeta = RULE_STATE_META[rule.state] ?? {
                        label: rule.state,
                        tone: "neutral" as StatusTone,
                      };
                      const evaluatorUnavailable =
                        rule.evaluation_state === "UNAVAILABLE" ||
                        rule.kind === "ASSET_PRICE" ||
                        rule.kind === "RSI14";
                      return (
                        <li key={rule.id} className="space-y-2 py-3.5 first:pt-0 last:pb-0">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <p className="text-xs font-semibold text-foreground">
                              {translateMonitorKind(rule.kind)} · {rule.entity_key}{" "}
                              {rule.operator === "GT" ? ">" : "<"} {formatBrDecimal(rule.threshold)}{" "}
                              {translateUnitLabel(rule.unit)}
                            </p>
                            <div className="flex items-center gap-1.5">
                              {evaluatorUnavailable && (
                                <StatusBadge tone="warning">Avaliador indisponível</StatusBadge>
                              )}
                              <StatusBadge tone={stateMeta.tone}>{stateMeta.label}</StatusBadge>
                              <span className="text-[11px] text-muted-foreground">
                                rev. {rule.revision}
                              </span>
                            </div>
                          </div>

                          {evaluation[rule.id] && (
                            <p role="status" className="text-xs font-medium text-brand">
                              Última avaliação: {evaluation[rule.id]}
                            </p>
                          )}

                          <div className="flex flex-wrap items-center gap-2 pt-1">
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={busy || rule.state === "ARCHIVED" || evaluatorUnavailable}
                              onClick={() => void evaluate(rule)}
                            >
                              <Play className="h-3 w-3" aria-hidden="true" />
                              Avaliar agora
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={busy || rule.state === "ARCHIVED" || evaluatorUnavailable}
                              onClick={() => {
                                setEditing(rule.id);
                                if (rule.kind === "BUDGET_PERCENT") {
                                  setMonth(rule.entity_key.slice(0, 7));
                                }
                                setForm({
                                  kind: rule.kind,
                                  entity_key: rule.entity_key,
                                  operator: rule.operator,
                                  threshold: rule.threshold,
                                  unit: rule.unit,
                                  currency: rule.currency,
                                  state: rule.state,
                                  expected_revision: rule.revision,
                                });
                              }}
                            >
                              <Edit3 className="h-3 w-3" aria-hidden="true" />
                              Editar
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={busy || rule.state === "ARCHIVED"}
                              onClick={() =>
                                void changeState(
                                  rule,
                                  rule.state === "ENABLED" ? "DISABLED" : "ENABLED",
                                )
                              }
                            >
                              <Power className="h-3 w-3" aria-hidden="true" />
                              {rule.state === "ENABLED" ? "Desabilitar" : "Habilitar"}
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              disabled={busy || rule.state === "ARCHIVED"}
                              onClick={() => void changeState(rule, "ARCHIVED")}
                            >
                              <Archive className="h-3 w-3" aria-hidden="true" />
                              Arquivar
                            </Button>
                            <Link
                              className="ml-auto inline-flex items-center gap-0.5 text-xs font-medium text-brand hover:underline"
                              href={rule.kind === "BUDGET_PERCENT" ? "/budget" : "/wealth/market"}
                            >
                              Ver fonte
                              <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                            </Link>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </SurfaceCardContent>
            </SurfaceCard>

            <SurfaceCard as="section" aria-label="Ocorrências">
              <SurfaceCardHeader>
                <div className="flex items-center gap-2">
                  <BellRing className="h-4 w-4 text-warning-foreground" aria-hidden="true" />
                  <SurfaceCardEyebrow>Ocorrências</SurfaceCardEyebrow>
                  <StatusBadge tone="neutral">{visibleOccurrences.length}</StatusBadge>
                </div>
                <Select
                  aria-label="Situação das ocorrências"
                  value={occurrenceFilter}
                  onChange={(event) => setOccurrenceFilter(event.target.value)}
                  className="h-8 w-48 text-xs"
                >
                  <option value="PENDING">Não reconhecidas</option>
                  <option value="ACKNOWLEDGED">Reconhecidas</option>
                  <option value="ALL">Todas</option>
                </Select>
              </SurfaceCardHeader>

              <SurfaceCardContent>
                {visibleOccurrences.length === 0 ? (
                  <p role="status" className="py-4 text-center text-xs text-muted-foreground">
                    Nenhuma condição satisfeita foi registrada.
                  </p>
                ) : (
                  <ul className="divide-y divide-border-subtle">
                    {visibleOccurrences.map((item) => (
                      <li key={item.id} className="space-y-2 py-3.5 first:pt-0 last:pb-0 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-foreground">
                            {translateMonitorKind(item.kind)} · {item.entity_key}
                          </span>
                          <StatusBadge tone={item.acknowledged_at ? "positive" : "warning"}>
                            {item.acknowledged_at ? "Reconhecida" : "Pendente"}
                          </StatusBadge>
                        </div>
                        <p className="text-muted-foreground">
                          Observado{" "}
                          <strong className="financial-figure text-foreground">
                            {formatBrDecimal(item.fact.value)} {translateUnitLabel(item.fact.unit)}
                          </strong>{" "}
                          em {formatBrDate(item.fact.effective_at)} · {item.fact.source}
                        </p>
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                          {item.acknowledged_at ? (
                            <span className="text-[11px] text-muted-foreground">
                              Reconhecida em {formatBrDateTime(item.acknowledged_at)}
                            </span>
                          ) : (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => void acknowledge(item.id)}
                            >
                              <Check className="h-3 w-3" aria-hidden="true" />
                              Reconhecer
                            </Button>
                          )}
                          <Link
                            className="inline-flex items-center gap-0.5 text-xs font-medium text-brand hover:underline"
                            href={item.kind === "BUDGET_PERCENT" ? "/budget" : "/wealth/market"}
                          >
                            Ver fato relacionado
                            <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                          </Link>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </SurfaceCardContent>
            </SurfaceCard>
          </div>
        </>
      )}

      <IntegrationHealthSummary
        variant="compact"
        sourceIds={["BCB_SGS", "BRAPI"]}
        title="Saúde das fontes monitoradas"
      />
    </div>
  );
}
