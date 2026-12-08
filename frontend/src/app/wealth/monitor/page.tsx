"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";
import { APIRequestError, requestFromAPI } from "@/lib/api";

type Rule = { id: string; kind: string; entity_key: string; operator: string; threshold: string;
  unit: string; currency: string | null; state: string; revision: number };
type Occurrence = { id: string; rule_id: string; kind: string; entity_key: string; rule_revision: number;
  acknowledged_at: string | null; fact: { value: string; unit: string; effective_at: string; source: string } };
type Macro = { key: string; concept: string; unit: string };
type BudgetCategory = { provider: string; name: string; display_name?: string };
type Form = Omit<Rule, "id" | "revision"> & { expected_revision: number };
const emptyForm: Form = { kind: "MACRO", entity_key: "", operator: "GT", threshold: "",
  unit: "", currency: null, state: "ENABLED", expected_revision: 0 };
const inputClass = "rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground";

export default function MonitorPage() {
  const { user, token } = useAuth();
  const [rules, setRules] = useState<Rule[]>([]);
  const [occurrences, setOccurrences] = useState<Occurrence[]>([]);
  const [macros, setMacros] = useState<Macro[]>([]);
  const [categories, setCategories] = useState<BudgetCategory[]>([]);
  const [assets, setAssets] = useState<{ market: string; symbol: string }[]>([]);
  const [form, setForm] = useState<Form>(emptyForm);
  const [editing, setEditing] = useState<string | null>(null);
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7));
  const [schemaPending, setSchemaPending] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [evaluation, setEvaluation] = useState<Record<string, string>>({});
  const [ruleFilter, setRuleFilter] = useState("ALL");
  const [occurrenceFilter, setOccurrenceFilter] = useState("PENDING");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await requestFromAPI<{ rules: Rule[] }>("/monitor/rules");
      setRules(response.rules); setSchemaPending(false);
      setOccurrences(await requestFromAPI<Occurrence[]>("/monitor/occurrences"));
    } catch (failure) {
      if (failure instanceof APIRequestError && failure.code === "MONITOR_SCHEMA_PENDING") {
        setSchemaPending(true);
      } else {
        setSchemaPending(false);
        setError("Monitor indisponível. Verifique sessão e autorização.");
      }
    } finally { setLoading(false); }
  }, []);

  useEffect(() => {
    if (!user || !token) { setRules([]); setOccurrences([]); return; }
    void load();
    void requestFromAPI<Macro[]>("/market/indicators").then(setMacros).catch(() => setMacros([]));
    void requestFromAPI<BudgetCategory[]>("/budget/monthly/categories").then(setCategories).catch(() => setCategories([]));
    void requestFromAPI<{ market: string; symbol: string }[]>("/market/catalog").then(setAssets).catch(() => setAssets([]));
  }, [user, token, load]);

  function chooseKind(kind: string) {
    setForm((old) => ({ ...emptyForm, expected_revision: old.expected_revision,
      state: old.state, kind, unit: kind === "RSI14" ? "RSI" : kind === "BUDGET_PERCENT" ? "PERCENT" :
      kind === "ASSET_PRICE" ? "PRICE" : "", currency: kind === "ASSET_PRICE" ? "BRL" : null }));
  }

  function chooseEntity(value: string) {
    const macro = macros.find((item) => item.key === value);
    setForm((old) => ({ ...old, entity_key: value, unit: macro?.unit ?? old.unit }));
  }

  async function save() {
    if (!form.entity_key || !form.threshold || busy) return;
    setBusy(true); setError("");
    try {
      await requestFromAPI(editing ? `/monitor/rules/${editing}` : "/monitor/rules", {
        method: editing ? "PUT" : "POST", body: JSON.stringify(form),
      });
      setEditing(null); setForm(emptyForm); await load();
    } catch { setError("Regra não salva. Verifique limite, identidade, permissão e revisão."); }
    finally { setBusy(false); }
  }

  async function changeState(rule: Rule, state: string) {
    setBusy(true); setError("");
    try {
      await requestFromAPI(`/monitor/rules/${rule.id}`, { method: "PUT", body: JSON.stringify({
        kind: rule.kind, entity_key: rule.entity_key, operator: rule.operator, threshold: rule.threshold,
        unit: rule.unit, currency: rule.currency, state, expected_revision: rule.revision,
      }) });
      await load();
    } catch { setError("Alteração não concluída. Recarregue para revisar a regra."); }
    finally { setBusy(false); }
  }

  async function evaluate(rule: Rule) {
    setBusy(true); setError("");
    try {
      const result = await requestFromAPI<{ state: string; reason?: string }>(`/monitor/rules/${rule.id}/evaluate`, { method: "POST" });
      setEvaluation((old) => ({ ...old, [rule.id]: `${result.state}${result.reason ? ` · ${result.reason}` : ""}` }));
      await load();
    } catch { setError("Avaliação indisponível. Nenhuma ocorrência foi presumida."); }
    finally { setBusy(false); }
  }

  async function acknowledge(id: string) {
    try { await requestFromAPI(`/monitor/occurrences/${id}/ack`, { method: "POST" }); await load(); }
    catch { setError("Reconhecimento não concluído."); }
  }

  return <PageLayout title="Monitor" subtitle="Regras manuais, fatos elegíveis e ocorrências com evidência. Sem notificações externas.">
    <div className="space-y-6">
      <Button asChild variant="outline"><Link href="/wealth/market">Market</Link></Button>
      {loading ? <p role="status">Verificando disponibilidade do Monitor…</p> : schemaPending ? <section className="rounded-xl border border-border bg-card p-4" role="status">
        <h2 className="font-semibold">Persistência aguardando ativação</h2>
        <p>A migration do Monitor foi preparada em isolamento. Regras e ocorrências permanecem indisponíveis no banco real até autorização específica.</p>
      </section> : <>
        <section className="rounded-xl border border-border bg-card p-4" aria-label="Definir regra">
          <h2 className="text-lg font-semibold">{editing ? "Revisar regra" : "Criar regra"}</h2>
          <div className="mt-3 flex flex-wrap gap-3">
            <label className="flex flex-col gap-1 text-sm">Tipo<select className={inputClass} value={form.kind} onChange={(event) => chooseKind(event.target.value)}>
              <option value="MACRO">Indicador macro</option><option value="BUDGET_PERCENT">Utilização do orçamento</option>
              <option value="ASSET_PRICE">Preço de ativo</option><option value="RSI14">RSI 14</option>
            </select></label>
            {form.kind === "MACRO" && <label className="flex flex-col gap-1 text-sm">Série<select className={inputClass} value={form.entity_key} onChange={(event) => chooseEntity(event.target.value)}><option value="">Selecione</option>
              {macros.map((item) => <option key={item.key} value={item.key}>{item.concept} · {item.unit}</option>)}</select></label>}
            {(form.kind === "ASSET_PRICE" || form.kind === "RSI14") && <label className="flex flex-col gap-1 text-sm">Ativo<select className={inputClass} value={form.entity_key} onChange={(event) => chooseEntity(`${event.target.value}`)}><option value="">Selecione</option>
              {assets.filter((asset) => asset.market === "B3").map((asset) => <option key={asset.symbol} value={`B3:${asset.symbol}`}>{asset.symbol}</option>)}</select></label>}
            {form.kind === "BUDGET_PERCENT" && <><label className="flex flex-col gap-1 text-sm">Competência<input className={inputClass} type="month" value={month} onChange={(event) => {
              setMonth(event.target.value); setForm((old) => ({ ...old,
                entity_key: old.entity_key ? `${event.target.value}|${old.entity_key.slice(old.entity_key.indexOf("|") + 1)}` : "",
              }));
            }} /></label>
              <label className="flex flex-col gap-1 text-sm">Categoria<select className={inputClass} value={form.entity_key} onChange={(event) => chooseEntity(event.target.value)}><option value="">Selecione</option>
                {categories.map((item) => <option key={`${item.provider}:${item.name}`} value={`${month}|${item.provider}|${item.name}`}>{item.display_name ?? item.name}</option>)}</select></label></>}
            <label className="flex flex-col gap-1 text-sm">Condição<select className={inputClass} value={form.operator} onChange={(event) => setForm({ ...form, operator: event.target.value })}>
              <option value="GT">Maior que</option><option value="LT">Menor que</option></select></label>
            <label className="flex flex-col gap-1 text-sm">Limite declarado<input className={inputClass} inputMode="decimal" value={form.threshold} onChange={(event) => setForm({ ...form, threshold: event.target.value })} /></label>
          </div>
          <p className="mt-2 text-sm text-muted-foreground">Unidade: {form.unit || "selecione a série"}{form.currency ? ` · Moeda: ${form.currency}` : ""}. Preços e RSI não geram ocorrências enquanto a elegibilidade temporal da fonte não estiver comprovada.</p>
          <Button className="mt-3" disabled={busy || !form.entity_key || !form.threshold} onClick={() => void save()}>{editing ? "Salvar revisão" : "Criar regra"}</Button>
          {editing && <Button className="ml-2" variant="outline" onClick={() => { setEditing(null); setForm(emptyForm); }}>Cancelar edição</Button>}
        </section>
        {error && <p role="alert">{error}</p>}
        <section className="rounded-xl border border-border bg-card p-4" aria-label="Regras do Monitor"><h2 className="text-lg font-semibold">Regras</h2>
          <label className="mt-2 block text-sm">Estado <select className={inputClass} value={ruleFilter} onChange={event => setRuleFilter(event.target.value)}>
            <option value="ALL">Todos</option><option value="ENABLED">Ativos</option><option value="DISABLED">Inativos</option><option value="ARCHIVED">Arquivados</option>
          </select></label>
          {rules.length === 0 && <p role="status">Nenhuma regra cadastrada.</p>}
          <ul className="mt-2 space-y-3">{rules.filter(rule => ruleFilter === "ALL" || rule.state === ruleFilter).map((rule) => <li key={rule.id} className="border-t border-border pt-2">
            <p>{rule.kind} · {rule.entity_key} · {rule.operator} {rule.threshold} {rule.unit} · {rule.state} · revisão {rule.revision}</p>
            {evaluation[rule.id] && <p role="status">Última avaliação manual: {evaluation[rule.id]}</p>}
            {!evaluation[rule.id] && <p className="text-muted-foreground">Avaliação mais recente desta sessão indisponível; o histórico preserva somente ocorrências satisfeitas.</p>}
            <Link className="text-sm underline" href={rule.kind === "BUDGET_PERCENT" ? "/budget" : "/wealth/market"}>Ver fonte relacionada</Link>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button variant="outline" disabled={busy || rule.state === "ARCHIVED"} onClick={() => void evaluate(rule)}>Avaliar agora</Button>
              <Button variant="outline" disabled={busy || rule.state === "ARCHIVED"} onClick={() => { setEditing(rule.id); if (rule.kind === "BUDGET_PERCENT") setMonth(rule.entity_key.slice(0, 7)); setForm({ kind: rule.kind, entity_key: rule.entity_key, operator: rule.operator, threshold: rule.threshold, unit: rule.unit, currency: rule.currency, state: rule.state, expected_revision: rule.revision }); }}>Editar</Button>
              <Button variant="outline" disabled={busy || rule.state === "ARCHIVED"} onClick={() => void changeState(rule, rule.state === "ENABLED" ? "DISABLED" : "ENABLED")}>{rule.state === "ENABLED" ? "Desabilitar" : "Habilitar"}</Button>
              <Button variant="outline" disabled={busy || rule.state === "ARCHIVED"} onClick={() => void changeState(rule, "ARCHIVED")}>Arquivar</Button>
            </div>
          </li>)}</ul>
        </section>
        <section className="rounded-xl border border-border bg-card p-4" aria-label="Ocorrências"><h2 className="text-lg font-semibold">Ocorrências</h2>
          <label className="mt-2 block text-sm">Situação <select className={inputClass} value={occurrenceFilter} onChange={event => setOccurrenceFilter(event.target.value)}>
            <option value="PENDING">Não reconhecidas</option><option value="ACKNOWLEDGED">Reconhecidas</option><option value="ALL">Todas</option>
          </select></label>
          {occurrences.length === 0 && <p role="status">Nenhuma condição satisfeita foi registrada.</p>}
          <ul className="mt-2 space-y-3">{occurrences.filter(item => occurrenceFilter === "ALL" || (occurrenceFilter === "ACKNOWLEDGED" ? Boolean(item.acknowledged_at) : !item.acknowledged_at)).map((item) => <li key={item.id} className="border-t border-border pt-2">
            <p>{item.kind} · {item.entity_key} · observado {item.fact.value} {item.fact.unit} em {item.fact.effective_at} · {item.fact.source} · revisão {item.rule_revision}</p>
            <Link className="text-sm underline" href={item.kind === "BUDGET_PERCENT" ? "/budget" : "/wealth/market"}>Ver fato relacionado</Link>
            {item.acknowledged_at ? <p>Reconhecida em {item.acknowledged_at}</p> : <Button variant="outline" onClick={() => void acknowledge(item.id)}>Reconhecer</Button>}
          </li>)}</ul>
        </section>
      </>}
    </div>
  </PageLayout>;
}
