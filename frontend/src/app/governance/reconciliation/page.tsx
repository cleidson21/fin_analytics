"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

type Run = { run_id: string; source: string; status: string; started_at: string;
  rows_reported: number | null; parse_warning_count: number;
  documentary_divergence_count: number | null; divergence_state: string;
  has_source_hash: boolean };
type Diagnostic = { contract: string; items: Run[]; scope: string;
  cross_source_matching: string; limitations: string[]; evaluated_at: string };

export default function ReconciliationPage() {
  const { user, token } = useAuth();
  const [data, setData] = useState<Diagnostic | null>(null);
  const [error, setError] = useState("");
  const [source, setSource] = useState("ALL");
  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    requestFromAPI<Diagnostic>("/governance/reconciliation/diagnostics", { signal: controller.signal })
      .then(result => { if (!controller.signal.aborted) { setData(result); setError(""); } })
      .catch(() => { if (!controller.signal.aborted) setError("Diagnóstico indisponível neste escopo ou certificado."); });
    return () => controller.abort();
  }, [user, token]);
  if (!user) return <AuthRequiredCard title="Reconciliação" />;
  const sources = [...new Set(data?.items.map(item => item.source) ?? [])];
  const visible = data?.items.filter(item => source === "ALL" || item.source === source) ?? [];
  return <PageLayout title="Reconciliação" subtitle="Evidências documentais e estados de importação, sem vinculação automática">
    <div className="space-y-5 pb-8">
      <div className="flex flex-wrap gap-3 text-sm"><Link className="underline" href="/governance/imports">Importações</Link>
        <Link className="underline" href="/governance/quality">Qualidade e cobertura</Link>
        <Link className="underline" href="/governance/database">Banco de dados</Link></div>
      {!data && !error && <p role="status">Lendo evidências governadas…</p>}
      {error && <p role="alert">{error}</p>}
      {data && <>
        <p className="text-sm text-muted-foreground">Últimas {data.items.length} importações do titular. Correspondência Pierre–MyProfit: {data.cross_source_matching}. Divergências sem avaliação não representam zero conflito.</p>
        <label className="text-sm">Origem <select className="ml-2 rounded border border-input bg-background p-2" value={source} onChange={event => setSource(event.target.value)}>
          <option value="ALL">Todas</option>{sources.map(value => <option key={value} value={value}>{value}</option>)}
        </select></label>
        {visible.length === 0 && <p role="status">Nenhuma execução neste recorte. Ausência não comprova cobertura da fonte.</p>}
        <ul className="space-y-3">{visible.map(item => <li key={item.run_id} className="rounded-xl border border-border bg-card p-4 text-sm">
          <p className="font-medium">{item.source} · {item.status} · {item.started_at}</p>
          <p>Linhas reportadas: {item.rows_reported ?? "indeterminadas"}; avisos de parsing: {item.parse_warning_count}; divergências documentadas: {item.documentary_divergence_count ?? "não avaliadas"}.</p>
          <p>Estado: {item.divergence_state}; hash da origem: {item.has_source_hash ? "presente" : "não registrado"}.</p>
          <Link className="underline" href={`/governance/imports/review?run=${encodeURIComponent(item.run_id)}`}>Consultar execução e divergências</Link>
        </li>)}</ul>
        <p className="text-xs text-muted-foreground">Avaliado em {data.evaluated_at}. Não há correção financeira nesta consulta.</p>
      </>}
    </div>
  </PageLayout>;
}
