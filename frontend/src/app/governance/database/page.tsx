"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Database, ShieldCheck } from "lucide-react";
import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

type Diagnostic = {
  schema_version: string | null;
  available_revisions: string[];
  database_file_bytes: number | null;
  wal_file_bytes: number | null;
  journal_mode: string;
  quick_check: string | null;
  foreign_key_issues: number;
  owned_import_runs: number;
  backups: { state: string; paths_disclosed: boolean };
  evaluated_at: string;
};

export default function DatabaseAdminPage() {
  const { user, token } = useAuth();
  const [data, setData] = useState<Diagnostic | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    requestFromAPI<Diagnostic>("/operations/database", { signal: controller.signal })
      .then(result => { if (!controller.signal.aborted) { setData(result); setError(""); } })
      .catch(() => { if (!controller.signal.aborted) setError("Diagnóstico indisponível para esta sessão ou certificado."); });
    return () => controller.abort();
  }, [user, token]);
  if (!user) return <AuthRequiredCard title="Banco de Dados" />;
  return <PageLayout title="Banco de Dados" subtitle="Diagnóstico local somente leitura">
    <div className="space-y-5 pb-8">
      <Link className="text-sm underline" href="/governance">Voltar para Governança</Link>
      {!data && !error && <p role="status">Verificando integridade e revisão…</p>}
      {error && <p role="alert">{error}</p>}
      {data && <>
        <section className="rounded-xl border border-border bg-card p-5" aria-label="Estado do banco">
          <h2 className="flex items-center gap-2 font-semibold"><Database className="h-5 w-5" /> Revisão e armazenamento</h2>
          <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
            <div><dt className="text-muted-foreground">Schema instalado</dt><dd>{data.schema_version ?? "Indisponível"}</dd></div>
            <div><dt className="text-muted-foreground">Revisões Alembic conhecidas</dt><dd>{data.available_revisions.length}</dd></div>
            <div><dt className="text-muted-foreground">Arquivo SQLite</dt><dd>{data.database_file_bytes === null ? "Indisponível" : `${data.database_file_bytes.toLocaleString("pt-BR")} bytes`}</dd></div>
            <div><dt className="text-muted-foreground">WAL atual</dt><dd>{data.wal_file_bytes === null ? "Não presente ou indisponível" : `${data.wal_file_bytes.toLocaleString("pt-BR")} bytes`}</dd></div>
            <div><dt className="text-muted-foreground">Journal mode</dt><dd>{data.journal_mode}</dd></div>
            <div><dt className="text-muted-foreground">Importações do titular</dt><dd>{data.owned_import_runs.toLocaleString("pt-BR")}</dd></div>
          </dl>
        </section>
        <section className="rounded-xl border border-border bg-card p-5" aria-label="Verificações somente leitura">
          <h2 className="flex items-center gap-2 font-semibold"><ShieldCheck className="h-5 w-5" /> Verificações</h2>
          <p className="mt-2 text-sm">quick_check: {data.quick_check ?? "Indisponível"}. Não equivale a auditoria integral.</p>
          <p className="text-sm">Violações de chaves estrangeiras detectadas: {data.foreign_key_issues}.</p>
          <p className="text-sm">Inventário central de backups: {data.backups.state}. Caminhos privados não são expostos.</p>
          <p className="mt-2 text-xs text-muted-foreground">Avaliado em {data.evaluated_at}. Esta tela não executa manutenção nem altera o banco.</p>
        </section>
      </>}
    </div>
  </PageLayout>;
}
