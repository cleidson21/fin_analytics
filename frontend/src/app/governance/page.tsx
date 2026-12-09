"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  UploadCloud, RefreshCcw, AlertTriangle, Loader2,
  ShieldCheck, Database, History, ArrowRight,
  FileSearch,
} from "lucide-react";
import { PageLayout } from "@/components/layout/PageLayout";
import { requestLedgerFromAPI as fetchFromAPI } from "@/lib/ledgerApi";
import { Button } from "@/components/ui/button";
import { formatBrlTotal, INCOMPATIBLE_MONEY_NOTICE, PROVISIONAL_MONEY_NOTICE, type GovernanceMoneySummary } from "@/lib/ledgerMoney";

// ==========================================================================
// PAGE — Visao Geral da Governanca
// ==========================================================================

export default function GovernanceDashboardPage() {
  const [summary, setSummary] = useState<GovernanceMoneySummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadSummary() {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchFromAPI<GovernanceMoneySummary>("/governance/summary");
      setSummary(data);
    } catch (err) {
      setSummary(null);
      setError(err instanceof Error ? err.message : "Falha ao carregar governança");
    } finally { setLoading(false); }
  }

  useEffect(() => { loadSummary(); }, []);

  if (error) return <PageLayout title="Governança"><p role="alert" className="p-4 text-sm text-red-400">{error}</p>
    <div className="flex gap-4 p-4 text-sm"><Link className="underline" href="/governance/reconciliation">Reconciliação documental</Link>
      <Link className="underline" href="/governance/database">Diagnóstico do banco</Link></div></PageLayout>;

  return (
    <PageLayout title="Governança" hideTitle={true}>

      {/* Header actions */}
      <div className="mb-6 flex items-center justify-end gap-3 flex-wrap">
        <div className="flex gap-3">
          <Button variant="admin-outline" size="sm" onClick={loadSummary} disabled={loading}
            className="text-zinc-300 border-white/10 hover:bg-white/5">
            <RefreshCcw className={`h-4 w-4 mr-2 ${loading ? "animate-spin" : ""}`} /> Atualizar
          </Button>
          <Link href="/governance/imports/new">
            <Button variant="admin"><UploadCloud className="h-4 w-4 mr-2" /> Nova Importação</Button>
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      {loading ? (
        <div className="text-center py-12 text-zinc-500">
          <Loader2 className="inline animate-spin mr-2" size={16} /> Carregando...
        </div>
      ) : summary ? (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
            {[
              { label: "Entradas Classificadas", value: formatBrlTotal(summary.total_entrada), color: "text-emerald-400", bg: "border-emerald-500/20" },
              { label: "Saidas Classificadas",   value: formatBrlTotal(summary.total_saida),   color: "text-red-400",     bg: "border-red-500/20"     },
              { label: "Resultado",              value: formatBrlTotal(summary.resultado),      color: summary.resultado !== null && summary.resultado >= 0 ? "text-emerald-400" : "text-red-400", bg: "border-white/10" },
              { label: "Classificadas",          value: String(summary.classified_count), color: "text-indigo-400", bg: "border-indigo-500/20" },
              { label: "Ignoradas",              value: String(summary.ignored_count),    color: "text-amber-400",  bg: "border-amber-500/20"  },
              { label: "Pendentes",              value: String(summary.pending_count),    color: "text-zinc-400",   bg: "border-zinc-500/20"   },
            ].map(({ label, value, color, bg }) => (
              <div key={label} className={`rounded-2xl border ${bg} bg-slate-900/50 p-5`}>
                <p className="text-zinc-500 text-xs font-medium uppercase tracking-wider mb-3">{label}</p>
                <p className={`text-2xl font-semibold ${color}`}>{value}</p>
              </div>
            ))}
          </div>

          {summary.provisional && <p role="status" className="mb-4 text-sm text-muted-foreground">{PROVISIONAL_MONEY_NOTICE}</p>}
          {summary.currency_status === "INCOMPATIBLE_CURRENCY" && (
            <p role="status" className="mb-4 text-sm text-muted-foreground">{INCOMPATIBLE_MONEY_NOTICE}</p>
          )}

          {summary.pending_count > 0 && (
            <div style={{
              background: "rgba(245,158,11,0.08)", border: "1px solid rgba(245,158,11,0.2)",
              borderRadius: "12px", padding: "14px 18px", marginBottom: "24px",
              display: "flex", alignItems: "center", justifyContent: "space-between", gap: "12px",
            }}>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <AlertTriangle size={16} color="#f59e0b" />
                <span style={{ color: "#fbbf24", fontSize: "13px" }}>
                  <strong>{summary.pending_count}</strong> transações aguardam classificação manual.
                </span>
              </div>
              <Link href="/governance/classify" style={{
                display: "flex", alignItems: "center", gap: "6px",
                padding: "8px 14px", borderRadius: "8px",
                background: "rgba(245,158,11,0.15)", border: "1px solid rgba(245,158,11,0.3)",
                color: "#f59e0b", fontSize: "12px", fontWeight: 600, textDecoration: "none",
                whiteSpace: "nowrap",
              }}>
                Classificar agora <ArrowRight size={13} />
              </Link>
            </div>
          )}
        </>
      ) : (
        <div className="text-center py-12 text-zinc-500">
          Não foi possível carregar o resumo. Verifique a conexão com a API.
        </div>
      )}

      {/* Quick links */}
      <div className="grid sm:grid-cols-3 gap-4 mt-2">
        {[
          {
            href: "/governance/classify",
            icon: <ShieldCheck className="h-5 w-5 text-indigo-400" />,
            title: "Classificações",
            desc: "Classifique transações Pierre Finance como ENTRADA, SAÍDA ou IGNORAR",
          },
          {
            href: "/governance/imports",
            icon: <UploadCloud className="h-5 w-5 text-emerald-400" />,
            title: "Importações MyProfit",
            desc: "Importe dados da plataforma MyProfit",
          },
          {
            href: "/governance/audit",
            icon: <History className="h-5 w-5 text-rose-400" />,
            title: "Auditoria",
            desc: "Histórico de alterações e rollbacks de governança",
          },
          {
            href: "/governance/data",
            icon: <Database className="h-5 w-5 text-blue-400" />,
            title: "MyProfit",
            desc: "Consulte os dados brutos da plataforma MyProfit (somente leitura)",
          },
          {
            href: "/governance/reconciliation",
            icon: <FileSearch className="h-5 w-5 text-amber-400" />,
            title: "Reconciliação documental",
            desc: "Consulte execuções, cobertura declarada e divergências sem alterar registros",
          },
          {
            href: "/governance/database",
            icon: <Database className="h-5 w-5 text-slate-400" />,
            title: "Diagnóstico do banco",
            desc: "Verifique revisão, integridade e WAL em modo somente leitura",
          },
        ].map(({ href, icon, title, desc }) => (
          <Link key={href} href={href} className="group rounded-2xl border border-slate-800 bg-slate-900/50 p-5 hover:border-slate-700 hover:bg-slate-800/50 transition-colors">
            <div className="flex items-center gap-3 mb-3">
              {icon}
              <span className="text-white font-medium text-sm">{title}</span>
            </div>
            <p className="text-zinc-500 text-xs leading-relaxed">{desc}</p>
          </Link>
        ))}
      </div>

    </PageLayout>
  );
}
