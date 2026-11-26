"use client";

import { use } from "react";
import { useAuditRunDetail } from "@/hooks/useAudit";
import { FileSearch, Clock, ArrowLeft, CheckCircle2, AlertCircle, History, RotateCw } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";

function StatusBadge({ status }: { status: string }) {
  if (status === 'CONFIRMED' || status === 'SUCCESS') {
    return <span className="flex items-center gap-1.5 px-2.5 py-1 bg-emerald-500/10 text-emerald-400 text-xs font-medium rounded-full"><CheckCircle2 className="w-3.5 h-3.5"/> Confirmado</span>;
  }
  if (status === 'PENDING' || status.includes('AWAITING') || status.includes('PROCESSING')) {
    return <span className="flex items-center gap-1.5 px-2.5 py-1 bg-amber-500/10 text-amber-400 text-xs font-medium rounded-full"><Clock className="w-3.5 h-3.5"/> Pendente</span>;
  }
  if (status === 'CANCELLED') {
    return <span className="flex items-center gap-1.5 px-2.5 py-1 bg-slate-500/10 text-slate-400 text-xs font-medium rounded-full"><History className="w-3.5 h-3.5"/> Rollback</span>;
  }
  return <span className="flex items-center gap-1.5 px-2.5 py-1 bg-rose-500/10 text-rose-400 text-xs font-medium rounded-full"><AlertCircle className="w-3.5 h-3.5"/> Erro</span>;
}

import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";

export default function AuditRunPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const { data: run, isLoading, isUnauthorized, error } = useAuditRunDetail(resolvedParams.id);

  if (isUnauthorized) {
    return <AuthRequiredCard title="Auditoria" />;
  }
  if (error) return <p role="alert" className="p-4 text-sm text-red-400">{error}</p>;

  const handleReprocess = async () => {
    // Reprocess is currently not supported for all import types natively.
    // The user should upload the file again instead.
    alert("Para reprocessar, inicie uma nova importação.");
  };

  if (isLoading) return <div className="flex h-screen items-center justify-center text-slate-400">Carregando...</div>;
  if (!run) return <div className="flex h-screen items-center justify-center text-rose-400">Run não encontrado</div>;

  return (
    <div className="min-h-screen bg-slate-950 pb-20">

      <div className="max-w-4xl mx-auto px-4 py-8 space-y-8">
        
        <Link href="/governance/imports" className="inline-flex items-center gap-2 text-sm text-slate-400 hover:text-slate-200 transition-colors">
          <ArrowLeft className="w-4 h-4" />
          Voltar para Importações
        </Link>

        <section className="bg-slate-900/50 border border-slate-800 rounded-xl p-6">
          <div className="flex items-start justify-between mb-8 pb-6 border-b border-slate-800/50">
            <div>
              <h1 className="text-2xl font-semibold text-slate-100 flex items-center gap-3 mb-2">
                <FileSearch className="w-6 h-6 text-indigo-400" />
                Detalhamento da Importação
              </h1>
              <div className="text-sm text-slate-500 font-mono">ID: {run.id}</div>
            </div>
            <div className="flex flex-col items-end gap-3">
              <StatusBadge status={run.status} />
              {(run.status === "FAILED" || run.status === "PARTIAL") && (
                <Button 
                  variant="admin"
                  onClick={handleReprocess} 
                  className="bg-emerald-600 hover:bg-emerald-500 text-white shadow-md text-sm h-8"
                >
                  <RotateCw className="w-4 h-4 mr-2" />
                  Nova Importação
                </Button>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-4">
              <div>
                <div className="text-sm text-slate-500 mb-1">Arquivo</div>
                <div className="font-medium text-slate-200">{run.file_name || "Sem nome"}</div>
              </div>
              <div>
                <div className="text-sm text-slate-500 mb-1">Início da importação</div>
                <div className="font-medium text-slate-200">{run.started_at ? new Date(run.started_at).toLocaleString('pt-BR') : "—"}</div>
              </div>
              <div>
                <div className="text-sm text-slate-500 mb-1">Usuário</div>
                <div className="font-medium text-slate-200">{run.created_by || "Sistema"}</div>
              </div>
              <div>
                <div className="text-sm text-slate-500 mb-1">Tipo de Fonte</div>
                <div className="font-medium text-slate-200">{run.source_type}</div>
              </div>
            </div>

            <div className="space-y-4">
              <div>
                <div className="text-sm text-slate-500 mb-1">Linhas Lidas</div>
                <div className="font-medium text-slate-200">{run.rows_read}</div>
              </div>
              <div>
                <div className="text-sm text-slate-500 mb-1">Linhas Inseridas</div>
                <div className="font-medium text-emerald-400">{run.rows_inserted ?? "—"}</div>
              </div>
              <div>
                <div className="text-sm text-slate-500 mb-1">Linhas Atualizadas</div>
                <div className="font-medium text-blue-400">{run.rows_updated ?? "—"}</div>
              </div>
              <div>
                <div className="text-sm text-slate-500 mb-1">Linhas Falhas</div>
                <div className="font-medium text-rose-400">{run.rows_failed ?? "—"}</div>
              </div>
            </div>
          </div>

          {(run.source_type === "MYPROFIT_ATIVOS" || run.source_type === "MYPROFIT_EVOLUCAO") && (
            <div className="mt-6 rounded-lg border border-border bg-surface p-4 text-sm text-muted-foreground">
              <h2 className="font-semibold text-foreground">Referência dos dados</h2>
              {run.source_type === "MYPROFIT_ATIVOS" ? (
                <p className="mt-2">Data de referência informada na confirmação: {run.reference_date ?? "Sem dado governado"}. Cada linha aplicada registra uma posição do arquivo nessa data.</p>
              ) : (
                <p className="mt-2">O arquivo informa as competências mensais e os valores agregados da carteira. Consulte a evolução para ver os meses disponíveis.</p>
              )}
              {run.account_id && <p className="mt-1 break-all">Escopo: {run.account_id}</p>}
              <p className="mt-2">Os dados têm a cobertura do arquivo. O histórico de importações registra o processamento e as linhas recebidas.</p>
            </div>
          )}
        </section>

      </div>
    </div>
  );
}
