"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";

type Status = { session: string; certificate: { state: string; expires_at: string | null;
  days_remaining: number | null; expiry_attention?: boolean }; database: { schema_version: string | null;
  quick_check: string | null; check_kind: string }; services: Record<string, string>;
  providers: Record<string, string>; backups: { state: string }; evaluated_at: string };
type BackupInventory = { state: string; verification?: string; items: Array<{
  id: string; created_at_from_ops_name: string; size_bytes: number | null;
  sha256: string | null; hash_status?: string; schema_version: string | null; quick_check: string | null;
  state: string }> };

export function OperationsStatus() {
  const { user, token } = useAuth();
  const [status, setStatus] = useState<Status | null>(null);
  const [error, setError] = useState("");
  const [backups, setBackups] = useState<BackupInventory | null>(null);
  const [backupError, setBackupError] = useState("");
  const [checkingBackups, setCheckingBackups] = useState(false);
  useEffect(() => {
    if (!user || !token) { setStatus(null); setBackups(null); return; }
    const controller = new AbortController();
    requestFromAPI<Status>("/operations/status", { signal: controller.signal })
      .then(data => { if (!controller.signal.aborted) { setStatus(data); setError(""); } })
      .catch(() => { if (!controller.signal.aborted) setError("Diagnóstico local indisponível."); });
    return () => controller.abort();
  }, [user, token]);
  async function inspectBackups() {
    setCheckingBackups(true); setBackupError("");
    try { setBackups(await requestFromAPI<BackupInventory>("/operations/backups")); }
    catch { setBackups(null); setBackupError("Inventário privado indisponível neste escopo."); }
    finally { setCheckingBackups(false); }
  }
  return <section className="rounded-2xl border border-border bg-muted/30 p-5" aria-label="Diagnóstico operacional">
    <h2 className="font-semibold">Diagnóstico operacional</h2>
    {!user && <p className="text-sm">Entre na sua conta para consultar o estado local.</p>}
    {user && !status && !error && <p role="status" className="text-sm">Verificando instalação…</p>}
    {error && <p role="alert" className="text-sm">{error}</p>}
    {status && <div className="mt-3 space-y-2 text-sm">
      <p>Sessão: requisição autenticada. Isso não representa inventário de dispositivos ou revogação adicional.</p>
      <p>Certificado: {status.certificate.state}; validade {status.certificate.expires_at ?? "indisponível"}
        {status.certificate.expiry_attention ? " · vencimento próximo" : ""}.</p>
      <p>Banco: revisão {status.database.schema_version ?? "indisponível"}; quick_check {status.database.quick_check ?? "indisponível"}. Checagem somente leitura, sem auditoria integral.</p>
      <p>Serviços: backend {status.services.backend}; frontend {status.services.frontend}.</p>
      <p>Provedores: {Object.entries(status.providers).map(([name, state]) => `${name}: ${state}`).join(" · ")}. Estados sem teste de rede.</p>
      <p>Backups: {status.backups.state}. Os caminhos privados não são publicados pela API.</p>
      <button type="button" onClick={() => void inspectBackups()} disabled={checkingBackups}
        className="rounded border border-border px-3 py-1 text-sm disabled:opacity-50">
        {checkingBackups ? "Verificando…" : "Verificar backups OPS"}
      </button>
      {backupError && <p role="alert">{backupError}</p>}
      {backups && <div className="space-y-2">
        <p>Inventário {backups.state}; {backups.items.length} backup(s) reconhecido(s). SHA-256 calculado sem comparação com digest registrado; quick_check não comprova restauração.</p>
        <ul className="space-y-2">{backups.items.map(item => <li key={item.id} className="break-all rounded border border-border p-2">
          <p>{item.created_at_from_ops_name} · {item.state} · schema {item.schema_version ?? "indisponível"} · {item.size_bytes ?? "?"} bytes</p>
          <p>SHA-256: {item.sha256 ?? "indisponível"} ({item.hash_status ?? "sem confronto"}); quick_check: {item.quick_check ?? "indisponível"}.</p>
        </li>)}</ul>
      </div>}
      <p className="text-muted-foreground">Avaliado em {status.evaluated_at}.</p>
    </div>}
  </section>;
}
