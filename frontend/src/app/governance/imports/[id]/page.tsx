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
    <div className="min-h-screen bg-background pb-20">

      <div className="max-w-4xl mx-auto px-4 py-8 space-y-8">
        
        <Link href="/governance/imports" className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors">
          <ArrowLeft className="w-4 h-4" />
          Voltar para Importações
        </Link>

        <section className="rounded-xl border border-border bg-card p-4 text-card-foreground sm:p-6">
          <div className="mb-8 flex flex-wrap items-start justify-between gap-3 border-b border-border pb-6">
            <div>
              <h1 className="mb-2 flex items-center gap-3 text-xl font-semibold sm:text-2xl">
                <FileSearch className="w-6 h-6 text-indigo-400" />
                Detalhamento da Importação
              </h1>
              <div className="break-all font-mono text-sm text-muted-foreground">ID: {run.id}</div>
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
                <div className="text-sm text-muted-foreground mb-1">Arquivo</div>
                <div className="break-words font-medium text-card-foreground">{run.file_name || "Sem nome"}</div>
              </div>
              <div>
                <div className="text-sm text-muted-foreground mb-1">Início da importação</div>
                <div className="break-words font-medium text-card-foreground">{run.started_at ? new Date(run.started_at).toLocaleString('pt-BR') : "—"}</div>
              </div>
              <div>
                <div className="text-sm text-muted-foreground mb-1">Usuário</div>
                <div className="break-words font-medium text-card-foreground">{run.created_by || "Sistema"}</div>
              </div>
              <div>
                <div className="text-sm text-muted-foreground mb-1">Tipo de Fonte</div>
                <div className="break-words font-medium text-card-foreground">{run.source_type}</div>
              </div>
            </div>

            <div className="space-y-4">
              <div>
                <div className="text-sm text-muted-foreground mb-1">Linhas Lidas</div>
                <div className="break-words font-medium text-card-foreground">{run.rows_read}</div>
              </div>
              <div>
                <div className="text-sm text-muted-foreground mb-1">Linhas Inseridas</div>
                <div className="font-medium text-emerald-400">{run.rows_inserted ?? "—"}</div>
              </div>
              <div>
                <div className="text-sm text-muted-foreground mb-1">Linhas Atualizadas</div>
                <div className="font-medium text-blue-400">{run.rows_updated ?? "—"}</div>
              </div>
              <div>
                <div className="text-sm text-muted-foreground mb-1">Linhas Falhas</div>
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
