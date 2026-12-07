"use client";

import { useCallback, useEffect, useState } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import Link from "next/link";
import { Suspense } from "react";
import { 
  CheckCircle, 
  AlertTriangle, 
  XCircle, 
  ChevronRight,
  DatabaseBackup,
  Trash2,
  Loader2,
  FileText
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { PageLayout } from "@/components/layout/PageLayout";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";

interface ImportRunDetail {
  id: string;
  source_type: string;
  file_name: string;
  checksum: string;
  started_at: string;
  finished_at: string | null;
  status: string;
  rows_read: number;
  rows_inserted: number;
  rows_updated: number;
  rows_failed: number;
  created_by: string;
  error_log: string | null;
  preview_summary?: string | null;
  canonical_account_id?: string | null;
}

interface StagingItem {
  source_line_no: number;
  ticker: string | null;
  validation_status: string;
  validation_message: string | null;
}

interface StagingData {
  run_id: string;
  file_type: string;
  items: StagingItem[];
}

interface DestinationPreview {
  state: "READY" | "BLOCKED";
  revision?: string;
  decision_digest?: string;
  excluded_conflicts?: number;
  unresolved_conflicts?: number;
  source_sha256: string;
  source_headers: string[];
  declarations: Record<string, string>;
  declaration_warnings?: string[];
  new: number;
  existing_new_evidence: number;
  existing_limited_evidence: number;
  conflicts: number;
  items: { source_line_no: number; label: string; status: string; reason: string | null;
    decision_fingerprint?: string;
    comparison?: { account_id: string; asset: string; event_type: string; payment_date: string; ex_date: string | null;
      existing_amount: string | null; source_amount: string | null; difference: string | null;
      existing_currency: string | null; source_presentation_currency: string | null; payment_currency: string | null;
      existing_quantity: string | null; source_quantity: string | null;
      existing_value_per_unit: string | null; source_value_per_unit: string | null } }[];
}

type SavedDivergence = { source_line_no: number; reason: string;
  conflict_reason: string; actor_id: string; decided_at: string; revision: string;
  state: string; comparison: { asset: string; existing_amount: string; source_amount: string;
    source_presentation_currency: string | null } };

function ReviewContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const runId = searchParams?.get("run");

  const [runData, setRunData] = useState<ImportRunDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [confirmMessage, setConfirmMessage] = useState<string | null>(null);
  const [stagingData, setStagingData] = useState<StagingData | null>(null);
  const [parsedLog, setParsedLog] = useState<{ warnings: string[], errors: string[], missing_columns?: string[], ignored_columns?: string[], required_columns?: string[], optional_columns?: string[] } | null>(null);
  const [filter, setFilter] = useState<string>("ALL");
  const [isUnauthorized, setIsUnauthorized] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  
  // MyProfit Ativos specific states
  const [accountId, setAccountId] = useState<string>("");
  const [referenceDate, setReferenceDate] = useState<string>("");
  const [destinationPreview, setDestinationPreview] = useState<DestinationPreview | null>(null);
  const [assessedFor, setAssessedFor] = useState("");
  const [exclusionReasons, setExclusionReasons] = useState<Record<number, string>>({});
  const [acknowledgePartial, setAcknowledgePartial] = useState(false);
  const [decisionPreviewed, setDecisionPreviewed] = useState(false);
  const [savedDivergences, setSavedDivergences] = useState<SavedDivergence[]>([]);

  const isMyProfitAtivos = runData?.source_type === "MYPROFIT_ATIVOS";
  const isMyProfitEvolucao = runData?.source_type === "MYPROFIT_EVOLUCAO";
  const isMyProfitProventos = runData?.source_type === "MYPROFIT_PROVENTOS";


  const loadRunDetails = useCallback(async (id: string) => {
    setLoading(true);
    setIsUnauthorized(false);
    setLoadError(null);
    try {
      const data = await fetchFromAPI<ImportRunDetail>(`/governance/imports/${id}`);
      setRunData(data);
      if (!data) return;
      setAccountId(data.canonical_account_id ?? "");
      if (data.source_type === "MYPROFIT_PROVENTOS" && data.status === "SUCCESS") {
        try {
          const audit = await fetchFromAPI<{ divergences: SavedDivergence[] }>(`/governance/imports/${id}/divergences`);
          setSavedDivergences(audit.divergences ?? []);
        } catch { setSavedDivergences([]); }
      } else setSavedDivergences([]);

      if (data.error_log) {
        try {
          const parsed = JSON.parse(data.error_log);
          setParsedLog(parsed);
        } catch {
          setParsedLog({ warnings: [], errors: [data.error_log] });
        }
      }

      const sData = await fetchFromAPI<StagingData>(`/governance/imports/${id}/staging-items`);
      setStagingData(sData);
    } catch (e: unknown) {
      setRunData(null); setStagingData(null); setParsedLog(null);
      if (e instanceof Error && e.name === "AuthError") {
        setIsUnauthorized(true);
      } else {
        setLoadError(e instanceof Error ? e.message : "Falha ao carregar importação");
      }
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    if (runId) void loadRunDetails(runId);
  }, [runId, loadRunDetails]);

  async function handleAssess(clearDecisions = false) {
    if (!runData || !accountId.trim() || (isMyProfitAtivos && !referenceDate)) return;
    const selected = clearDecisions ? {} : exclusionReasons;
    const exclusions = Object.entries(selected).map(([line, reason]) => {
      const item = destinationPreview?.items.find(row => row.source_line_no === Number(line));
      return { source_line_no: Number(line), decision_fingerprint: item?.decision_fingerprint ?? "", reason: reason.trim() };
    });
    if (exclusions.length && (!acknowledgePartial || exclusions.some(item => !item.reason || !item.decision_fingerprint))) {
      setConfirmMessage("Informe o motivo de cada exclusão e confirme que deseja uma importação parcial.");
      return;
    }
    setConfirmMessage(null);
    setDecisionPreviewed(false);
    setFilter("ALL");
    try {
      const result = await fetchFromAPI<DestinationPreview>(`/governance/imports/${runData.id}/preview`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ account_id: accountId.trim(), reference_date: isMyProfitAtivos ? referenceDate : null,
          expected_revision: exclusions.length ? destinationPreview?.revision : null,
          conflict_exclusions: exclusions, acknowledge_partial: exclusions.length > 0 && acknowledgePartial }),
      });
      setDestinationPreview(result);
      setDecisionPreviewed(Boolean(result.decision_digest));
      if (clearDecisions) { setExclusionReasons({}); setAcknowledgePartial(false); }
      setAssessedFor(`${accountId.trim()}|${isMyProfitAtivos ? referenceDate : ""}`);
    } catch (error) {
      setConfirmMessage("Erro na análise de efeitos: " + (error instanceof Error ? error.message : "Falha na prévia"));
    }
  }

  async function handleConfirm() {
    if (!runData) return;
    if (!destinationPreview || destinationPreview.state !== "READY" ||
        (destinationPreview.conflicts > 0 && (!decisionPreviewed || !destinationPreview.decision_digest)) ||
        assessedFor !== `${accountId.trim()}|${isMyProfitAtivos ? referenceDate : ""}`) {
      setConfirmMessage("Erro: analise os efeitos da importação nesta conta antes de confirmar.");
      return;
    }
    if (isMyProfitAtivos && (!accountId || !referenceDate)) {
      setConfirmMessage("Erro: Selecione a Conta e a Data de Referência.");
      return;
    }
    if ((isMyProfitEvolucao || isMyProfitProventos) && !accountId) {
      setConfirmMessage("Erro: Selecione a Conta origem.");
      return;
    }
    
    setConfirming(true);
    setConfirmMessage(null);
    try {
      const payload: Record<string, string> = {
        account_id: accountId
      };
      if (isMyProfitAtivos) {
        payload.reference_date = referenceDate;
      }
      const decisions = Object.entries(exclusionReasons).map(([line, reason]) => {
        const item = destinationPreview.items.find(row => row.source_line_no === Number(line));
        return { source_line_no: Number(line), decision_fingerprint: item?.decision_fingerprint ?? "", reason: reason.trim() };
      });
      
      const res = await fetchFromAPI(`/governance/imports/${runData.id}/confirm`, { 
        method: "POST",
        body: JSON.stringify({ ...payload, expected_revision: destinationPreview.revision,
          conflict_exclusions: decisions, acknowledge_partial: decisions.length > 0 && acknowledgePartial,
          expected_decision_digest: destinationPreview.decision_digest ?? null }),
        headers: Object.keys(payload).length > 0 ? { "Content-Type": "application/json" } : undefined
      });
      
      if (!res) {
        throw new Error("Erro desconhecido na API ou falha de rede.");
      }
      
      setConfirmMessage("Importação confirmada com sucesso!");
      
      // Delay curto para mostrar a mensagem de sucesso e redirecionar
      setTimeout(() => {
        router.push('/governance/imports');
      }, 1500);
    } catch (e: unknown) {
      setConfirmMessage("Erro ao confirmar: " + (e instanceof Error ? e.message : "Falha na confirmação"));
    } finally {
      setConfirming(false);
    }
  }

  async function handleCancel() {
    if (!runData) return;
    if (!confirm("Tem certeza que deseja cancelar e descartar esta importação?")) return;
    
    setConfirming(true);
    setConfirmMessage(null);
    try {
      await fetchFromAPI(`/governance/imports/${runData.id}/rollback`, { method: "POST" });
      router.push('/governance');
    } catch (e: unknown) {
      setConfirmMessage("Erro ao cancelar: " + (e instanceof Error ? e.message : "Falha no cancelamento"));
      setConfirming(false);
    }
  }

  function renderStatusBadge(status: string) {
    if (status === "SUCCESS") return <span className="rounded bg-emerald-500/20 px-2 py-1 text-sm text-emerald-300">Sucesso</span>;
    if (status === "PARTIAL") return <span className="rounded bg-amber-500/20 px-2 py-1 text-sm text-amber-300">Parcial</span>;
    if (status === "FAILED") return <span className="rounded bg-red-500/20 px-2 py-1 text-sm text-red-300">Falha</span>;
    if (status === "CONFIRMED") return <span className="rounded bg-blue-500/20 px-2 py-1 text-sm text-blue-300">Efetivado</span>;
    if (status === "AWAITING_CONFIRMATION") return <span className="rounded bg-yellow-500/20 px-2 py-1 text-sm text-yellow-300">Aguardando</span>;
    return <span className="rounded bg-zinc-500/20 px-2 py-1 text-sm text-zinc-300">{status}</span>;
  }

  const getCounters = () => {
    if (destinationPreview) return { valid: destinationPreview.new, update: destinationPreview.existing_new_evidence,
      unchanged: destinationPreview.existing_limited_evidence, error: destinationPreview.conflicts };
    if (!stagingData) return { valid: 0, update: 0, unchanged: 0, error: 0 };
    return {
      valid: 0, update: 0, unchanged: 0,
      error: stagingData.items.filter(i => i.validation_status === 'ERROR' || i.validation_status === 'CONFLICT').length,
    };
  };
  const counters = getCounters();
  const displayItems = destinationPreview
    ? destinationPreview.items.map(item => ({ line: item.source_line_no, label: item.label,
        status: item.status, reason: item.reason, comparison: item.comparison,
        decision_fingerprint: item.decision_fingerprint }))
    : (stagingData?.items ?? []).map(item => ({ line: item.source_line_no, label: item.ticker ?? "-",
        status: item.validation_status === "ERROR" ? "CONFLICT" : "SOURCE_VALID",
        reason: item.validation_message, comparison: undefined, decision_fingerprint: undefined }));
  const filteredItems = displayItems.filter(item => filter === "ALL" || item.status === filter);

  if (isUnauthorized) {
    return <AuthRequiredCard title="Revisão de Importação" />;
  }

  if (loadError) return <PageLayout title="Importação"><p role="alert" className="p-4 text-sm text-red-400">{loadError}</p></PageLayout>;

  return (
    <PageLayout title="Revisão de Importação" subtitle="" hideTitle={true}>
      {/* Breadcrumb TopBar */}
      <div className="mb-6 flex items-center justify-between border-b border-white/10 pb-4">
        <nav className="flex items-center text-sm text-zinc-400">
          <Link href="/governance" className="hover:text-emerald-400 transition-colors flex items-center">
            <DatabaseBackup className="mr-2 h-4 w-4" />
            Dashboard
          </Link>
          <ChevronRight className="mx-2 h-4 w-4" />
          <Link href="/governance/imports" className="hover:text-emerald-400 transition-colors">
            Importações
          </Link>
          <ChevronRight className="mx-2 h-4 w-4" />
          <span className="text-zinc-200 font-medium">Revisar Run</span>
        </nav>
      </div>

      {!runId && (
        <div className="flex h-64 flex-col items-center justify-center rounded-xl border border-dashed border-white/10 bg-black/20 text-center">
          <p className="text-sm font-medium text-zinc-400">Nenhum Run ID fornecido.</p>
        </div>
      )}

      {loading && runId && (
        <div className="flex h-64 flex-col items-center justify-center rounded-xl border border-dashed border-white/10 bg-black/20 text-center">
          <Loader2 className="h-6 w-6 animate-spin text-emerald-500" />
          <p className="mt-4 text-sm font-medium text-zinc-400">Carregando detalhes da execução...</p>
        </div>
      )}

      {!loading && runData && (
        <div className="space-y-6">
          {/* Main Info Header */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 rounded-3xl border border-slate-800 bg-slate-900/50 p-6 shadow-xl">
            <div>
              <h1 className="text-2xl font-bold text-white mb-1">Revisão: {runData.file_name}</h1>
              <p className="text-sm text-zinc-400 font-mono">ID: {runData.id} • Data: {new Date(runData.started_at).toLocaleString()}</p>
            </div>
            <div className="flex items-center gap-4">
              {renderStatusBadge(runData.status)}
              {(runData.status === 'AWAITING_CONFIRMATION' || runData.status === 'RUNNING') && (
                <div className="flex items-center gap-3 ml-4 border-l border-white/10 pl-4">
                  <Button variant="admin-outline" onClick={handleCancel} disabled={confirming} className="border-red-500/20 text-red-400 hover:bg-red-500/10">
                    <Trash2 className="h-4 w-4 mr-2" />
                    Cancelar
                  </Button>
                  <Button variant="admin" onClick={handleConfirm} disabled={confirming || !destinationPreview || destinationPreview.state !== "READY" || (destinationPreview.conflicts > 0 && !decisionPreviewed) || assessedFor !== `${accountId.trim()}|${isMyProfitAtivos ? referenceDate : ""}`} className="bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50">
                    {confirming ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <CheckCircle className="h-4 w-4 mr-2" />}
                    {destinationPreview?.excluded_conflicts ? "Confirmar importação parcial" : "Confirmar Importação"}
                  </Button>
                </div>
              )}
            </div>
          </div>
          
          {confirmMessage && (
            <div className={`p-4 rounded-xl border ${confirmMessage.includes('Erro') ? 'border-red-500/30 bg-red-500/10 text-red-400' : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400'}`}>
              {confirmMessage}
            </div>
          )}

          {/* Resumo Counters */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/5 p-5 flex flex-col items-center justify-center">
              <span className="text-sm font-medium text-emerald-400/70 uppercase tracking-wider mb-2">Registros novos</span>
              <span className="text-4xl font-bold text-emerald-400">{counters.valid}</span>
            </div>
            <div className="rounded-2xl border border-sky-500/20 bg-sky-500/5 p-5 flex flex-col items-center justify-center">
              <span className="text-sm font-medium text-sky-400/70 uppercase tracking-wider mb-2">Evidências vinculáveis</span>
              <span className="text-4xl font-bold text-sky-400">{counters.update}</span>
            </div>
            <div className="rounded-2xl border border-zinc-500/20 bg-zinc-500/5 p-5 flex flex-col items-center justify-center">
              <span className="text-sm font-medium text-zinc-400/70 uppercase tracking-wider mb-2">Evidências com limite</span>
              <span className="text-4xl font-bold text-zinc-400">{counters.unchanged}</span>
            </div>
            <div className="rounded-2xl border border-red-500/20 bg-red-500/5 p-5 flex flex-col items-center justify-center">
              <span className="text-sm font-medium text-red-400/70 uppercase tracking-wider mb-2">Conflitos</span>
              <span className="text-4xl font-bold text-red-400">{counters.error}</span>
            </div>
          </div>

          {/* Staging Parameters (Account & Date) for MYPROFIT */}
          {(isMyProfitAtivos || isMyProfitEvolucao || isMyProfitProventos) && (runData.status === 'AWAITING_CONFIRMATION' || runData.status === 'RUNNING') && (
            <div className="rounded-3xl border border-indigo-500/20 bg-indigo-500/5 p-6 shadow-xl mb-6">
              <h3 className="text-lg font-semibold text-white mb-4">Parâmetros de Importação</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <label className="text-sm font-medium text-slate-300">ID da Conta / Carteira</label>
                  <input
                    type="text"
                    value={accountId}
                    onChange={(e) => { setAccountId(e.target.value); setDestinationPreview(null); setExclusionReasons({}); setDecisionPreviewed(false); setFilter("ALL"); }}
                    placeholder="Ex: Minha Carteira Principal"
                    className="w-full bg-slate-900 border border-slate-700 rounded-md py-2 px-3 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-indigo-500"
                  />
                </div>
                {isMyProfitAtivos && (
                  <div>
                    <label className="block text-sm font-medium text-zinc-400 mb-2">Data de Referência (Snapshot) <span className="text-rose-400">*</span></label>
                    <input 
                      type="date"
                      value={referenceDate}
                      onChange={(e) => { setReferenceDate(e.target.value); setDestinationPreview(null); setExclusionReasons({}); setDecisionPreviewed(false); setFilter("ALL"); }}
                      className="w-full rounded-md border border-slate-800 bg-slate-900 p-3 text-sm text-zinc-100 outline-none transition focus:border-indigo-400/50"
                    />
                  </div>
                )}
              </div>
              <Button type="button" variant="admin-outline" onClick={() => void handleAssess()}
                disabled={!accountId.trim() || (isMyProfitAtivos && !referenceDate) || confirming} className="mt-4">
                {Object.keys(exclusionReasons).length ? "Recalcular efeitos da decisão parcial" : "Analisar efeitos nesta conta"}
              </Button>
              {Object.keys(exclusionReasons).length > 0 && <Button type="button" variant="admin-outline"
                onClick={() => void handleAssess(true)} disabled={confirming} className="mt-4 ml-2">
                Descartar decisões e reanalisar
              </Button>}
              {!destinationPreview && <p role="status" className="mt-3 text-sm text-amber-300">Análise do destino pendente. A validação do arquivo não identifica registros novos.</p>}
              {destinationPreview && <div className="mt-3 space-y-1 text-sm text-zinc-300" role="status">
                <p>Resultado: {destinationPreview.state === "READY" ? "pronto para confirmação" : "bloqueado por conflito"}. A confirmação recalcula esta análise.</p>
                {destinationPreview.excluded_conflicts ? <p className="text-amber-300">Prévia parcial: {destinationPreview.excluded_conflicts} conflito(s) excluído(s) desta confirmação, {destinationPreview.unresolved_conflicts} não resolvido(s). O registro anterior e a divergência permanecem; não há correção financeira.</p> : null}
                <p>SHA-256 do arquivo: <code className="break-all">{destinationPreview.source_sha256}</code></p>
                <p>Colunas da fonte: {destinationPreview.source_headers.join(", ") || "indeterminadas"}</p>
                <p>Declarações do titular: {Object.entries(destinationPreview.declarations).map(([key, value]) => `${key}: ${value}`).join("; ") || "nenhuma"}</p>
                {destinationPreview.declaration_warnings?.map(warning => <p key={warning} className="text-amber-300">{warning}</p>)}
                <p>Evidências com limite preservam o registro anterior; confira campos ausentes ou precisão legada antes de prosseguir.</p>
              </div>}
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Table of items */}
            <div className="lg:col-span-2">
              <section className="rounded-3xl border border-slate-800 bg-slate-900/50 shadow-xl overflow-hidden flex flex-col h-full">
                <div className="p-5 border-b border-white/10 flex flex-wrap justify-between items-center gap-4">
                  <h2 className="text-lg font-semibold text-white">Linhas do Arquivo</h2>
                  <div className="flex gap-2">
                    {(destinationPreview ? [
                      { val: "ALL", label: "TUDO" },
                      { val: "NEW", label: "NOVOS" },
                      { val: "EXISTING_NEW_EVIDENCE", label: "EVIDÊNCIA NOVA" },
                      { val: "EXISTING_LIMITED_EVIDENCE", label: "EVIDÊNCIA LIMITADA" },
                      { val: "CONFLICT", label: "CONFLITOS" },
                    ] : [{ val: "ALL", label: "FONTE" }]).map(f => (
                      <button 
                        key={f.val} 
                        onClick={() => setFilter(f.val)} 
                        className={`px-4 py-1.5 rounded-lg text-xs font-semibold uppercase tracking-wider transition-colors ${filter === f.val ? 'bg-white text-black' : 'bg-black/30 border border-white/10 text-zinc-400 hover:bg-white/10'}`}>
                        {f.label}
                      </button>
                    ))}
                  </div>
                </div>
                
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm text-zinc-400">
                    <thead className="bg-black/20 text-xs uppercase text-zinc-500">
                      <tr>
                        <th className="px-6 py-4 font-medium">Linha</th>
                        <th className="px-6 py-4 font-medium">Ativo/Referência</th>
                        <th className="px-6 py-4 font-medium">Status</th>
                        <th className="px-6 py-4 font-medium">Observação</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5 bg-transparent">
                      {filteredItems.map(item => {
                        return (
                          <tr key={item.line} className="hover:bg-white/5 transition-colors">
                            <td className="px-6 py-4 font-mono text-zinc-500">{item.line}</td>
                            <td className="px-6 py-4 font-medium text-zinc-200">{item.label || '-'}</td>
                            <td className="px-6 py-4">
                              {(() => {
                                const map: Record<string, string> = {
                                  "SOURCE_VALID": "bg-zinc-500/20 text-zinc-400 border border-zinc-500/30",
                                  "NEW": "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30",
                                  "EXISTING_NEW_EVIDENCE": "bg-sky-500/20 text-sky-400 border border-sky-500/30",
                                  "EXISTING_LIMITED_EVIDENCE": "bg-amber-500/20 text-amber-400 border border-amber-500/30",
                                  "CONFLICT": "bg-red-500/20 text-red-400 border border-red-500/30",
                                };
                                const ptLabels: Record<string, string> = {
                                  "SOURCE_VALID": "FONTE VÁLIDA",
                                  "NEW": "NOVO",
                                  "EXISTING_NEW_EVIDENCE": "EVIDÊNCIA NOVA",
                                  "EXISTING_LIMITED_EVIDENCE": "EVIDÊNCIA LIMITADA",
                                  "CONFLICT": "CONFLITO",
                                };
                                const badgeClass = map[item.status] || map["SOURCE_VALID"];
                                const label = ptLabels[item.status] || item.status;
                                return <span className={`px-2.5 py-1 rounded-md text-xs font-semibold ${badgeClass}`}>{label}</span>;
                              })()}
                            </td>
                            <td className="px-6 py-4 text-zinc-400">
                              <span>{item.reason || '-'}</span>
                              {item.comparison && <div className="mt-2 space-y-1 text-xs whitespace-normal" role="note">
                                <p>Conta {item.comparison.account_id} · {item.comparison.asset} · {item.comparison.event_type} · pagamento {item.comparison.payment_date} · data COM {item.comparison.ex_date ?? "ausente"}</p>
                                <p>Persistido: {item.comparison.existing_amount ?? "indisponível"} ({item.comparison.existing_currency ?? "moeda anterior não comprovada"}); arquivo: {item.comparison.source_amount ?? "indisponível"} {item.comparison.source_presentation_currency ?? "moeda de apresentação indeterminada"}; diferença numérica: {item.comparison.difference ?? "indisponível"}. A moeda do pagamento não é comprovada pelo arquivo.</p>
                                <p>Quantidade: {item.comparison.existing_quantity ?? "?"} → {item.comparison.source_quantity ?? "?"}; valor por cota: {item.comparison.existing_value_per_unit ?? "?"} → {item.comparison.source_value_per_unit ?? "?"}.</p>
                                <p>Confirmação bloqueada: alteração monetária requer resolução individual governada.</p>
                              </div>}
                              {isMyProfitProventos && item.decision_fingerprint && runData.status === "RUNNING" &&
                                <div className="mt-3 space-y-2 text-xs">
                                  <label className="flex items-start gap-2"><input type="checkbox"
                                    checked={Object.hasOwn(exclusionReasons, item.line)}
                                    onChange={(event) => { setDecisionPreviewed(false); setAcknowledgePartial(false); setExclusionReasons(previous => {
                                      const next = { ...previous };
                                      if (event.target.checked) next[item.line] = ""; else delete next[item.line];
                                      return next;
                                    }); }} />Excluir somente esta linha da confirmação atual</label>
                                  {Object.hasOwn(exclusionReasons, item.line) && <label className="block">Motivo individual obrigatório
                                    <textarea className="mt-1 w-full rounded border border-slate-700 bg-slate-900 p-2"
                                      maxLength={500} value={exclusionReasons[item.line] ?? ""}
                                      onChange={event => { setDecisionPreviewed(false); setExclusionReasons(previous => ({ ...previous, [item.line]: event.target.value })); }} />
                                  </label>}
                                </div>}
                            </td>
                          </tr>
                        )
                      })}
                      {filteredItems.length === 0 && (
                        <tr>
                          <td colSpan={4} className="py-12 text-center text-zinc-500">Nenhum registro para exibir.</td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
                {Object.keys(exclusionReasons).length > 0 && <label className="m-4 flex items-start gap-2 text-xs text-amber-300">
                  <input type="checkbox" checked={acknowledgePartial} onChange={event => { setAcknowledgePartial(event.target.checked); setDecisionPreviewed(false); }} />
                  Confirmo que estes conflitos individuais ficarão fora desta importação, os registros anteriores serão mantidos e a divergência continuará aberta para eventual correção financeira separada.
                </label>}
              </section>
            </div>

            {/* Logs Column */}
            <div className="space-y-6">
              <section className="rounded-3xl border border-slate-800 bg-slate-900/50 p-6 shadow-xl h-full">
                <div className="mb-4 flex items-center gap-2 border-b border-white/10 pb-4">
                  <FileText className="h-5 w-5 text-zinc-400" />
                  <h2 className="text-lg font-semibold text-white">Log de Detalhes</h2>
                </div>

                {!parsedLog && !runData.error_log && counters.error === 0 && (
                  <p className="text-sm text-zinc-500 text-center py-8">Nenhum erro ou aviso registrado.</p>
                )}

                {parsedLog?.errors && parsedLog.errors.length > 0 && (
                  <div className="mb-6">
                    <div className="flex items-center gap-2 mb-3">
                      <XCircle className="h-5 w-5 text-red-400" />
                      <span className="text-sm font-medium text-red-300">Erros Bloqueantes ({parsedLog.errors.length})</span>
                    </div>
                    <ul className="space-y-2">
                      {parsedLog.errors.map((err, i) => (
                        <li key={i} className="text-sm text-red-200/80 bg-red-500/10 p-3 rounded-lg border border-red-500/20">
                          {err}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Relatório de Colunas (Obrigatórias, Opcionais, Ausentes, Ignoradas) */}
                {parsedLog?.missing_columns && parsedLog.missing_columns.length > 0 && (
                  <div className="mb-6">
                    <div className="flex items-center gap-2 mb-3">
                      <AlertTriangle className="h-5 w-5 text-rose-400" />
                      <span className="text-sm font-medium text-rose-300">Colunas Obrigatórias Ausentes ({parsedLog.missing_columns.length})</span>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {parsedLog.missing_columns.map((col, i) => (
                        <span key={i} className="text-xs text-rose-300 bg-rose-500/10 px-2 py-1 rounded-md border border-rose-500/20">{col}</span>
                      ))}
                    </div>
                  </div>
                )}

                {parsedLog?.required_columns && parsedLog.required_columns.length > 0 && (
                  <div className="mb-6">
                    <div className="flex items-center gap-2 mb-3">
                      <CheckCircle className="h-5 w-5 text-emerald-400" />
                      <span className="text-sm font-medium text-emerald-300">Colunas Obrigatórias Reconhecidas ({parsedLog.required_columns.length})</span>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {parsedLog.required_columns.map((col, i) => (
                        <span key={i} className="text-xs text-emerald-300 bg-emerald-500/10 px-2 py-1 rounded-md border border-emerald-500/20">{col}</span>
                      ))}
                    </div>
                  </div>
                )}

                {parsedLog?.optional_columns && parsedLog.optional_columns.length > 0 && (
                  <div className="mb-6">
                    <div className="flex items-center gap-2 mb-3">
                      <CheckCircle className="h-5 w-5 text-blue-400" />
                      <span className="text-sm font-medium text-blue-300">Colunas Opcionais Reconhecidas ({parsedLog.optional_columns.length})</span>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {parsedLog.optional_columns.map((col, i) => (
                        <span key={i} className="text-xs text-blue-300 bg-blue-500/10 px-2 py-1 rounded-md border border-blue-500/20">{col}</span>
                      ))}
                    </div>
                  </div>
                )}

                {parsedLog?.ignored_columns && parsedLog.ignored_columns.length > 0 && (
                  <div className="mb-6">
                    <div className="flex items-center gap-2 mb-3">
                      <AlertTriangle className="h-5 w-5 text-zinc-400" />
                      <span className="text-sm font-medium text-zinc-300">Colunas Ignoradas ({parsedLog.ignored_columns.length})</span>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {parsedLog.ignored_columns.map((col, i) => (
                        <span key={i} className="text-xs text-zinc-400 bg-zinc-500/10 px-2 py-1 rounded-md border border-zinc-500/20">{col}</span>
                      ))}
                    </div>
                  </div>
                )}

                {parsedLog?.warnings && parsedLog.warnings.length > 0 && (
                  <div>
                    <div className="flex items-center gap-2 mb-3">
                      <AlertTriangle className="h-5 w-5 text-amber-400" />
                      <span className="text-sm font-medium text-amber-300">Avisos ({parsedLog.warnings.length})</span>
                    </div>
                    <ul className="space-y-2">
                      {parsedLog.warnings.map((warn, i) => (
                        <li key={i} className="text-sm text-amber-200/80 bg-amber-500/10 p-3 rounded-lg border border-amber-500/20">
                          {warn}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {runData.error_log && !parsedLog && (
                  <div className="mt-4 rounded-xl bg-black/40 p-4 text-xs font-mono text-red-300 whitespace-pre-wrap overflow-x-auto border border-red-500/10">
                    {runData.error_log}
                  </div>
                )}
              </section>
            </div>
          </div>
          {savedDivergences.length > 0 && <section className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 text-sm">
            <h2 className="font-semibold">Divergências preservadas</h2>
            <p>Exclusão da confirmação não é correção financeira. Registro anterior mantido.</p>
            <ul className="mt-2 space-y-2">{savedDivergences.map(item => <li key={item.source_line_no}>
              Linha {item.source_line_no} · {item.comparison.asset} · {item.conflict_reason} · anterior {item.comparison.existing_amount} (moeda não comprovada) · arquivo {item.comparison.source_amount} {item.comparison.source_presentation_currency ?? "moeda indeterminada"} · decisão {item.state} por {item.actor_id} em {item.decided_at} · revisão {item.revision.slice(0, 12)} · motivo: {item.reason}
            </li>)}</ul>
          </section>}
        </div>
      )}
    </PageLayout>
  );
}

export default function GovernanceReviewPage() {
  return (
    <Suspense fallback={<div className="flex h-screen items-center justify-center text-slate-400"><Loader2 className="h-6 w-6 animate-spin mr-2" />Carregando...</div>}>
      <ReviewContent />
    </Suspense>
  );
}
