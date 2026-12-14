"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Archive,
  Database,
  HardDrive,
  Layers,
  RefreshCcw,
  ShieldCheck,
  ShieldQuestion,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FinancialKpiCard } from "@/components/ui/FinancialKpiCard";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";
import { formatBrDateTime, translateBackupState } from "@/lib/formatters";

export type DatabaseDiagnostic = {
  schema_version: string | null;
  available_revisions: string[];
  database_file_bytes: number | null;
  wal_file_bytes: number | null;
  journal_mode: string;
  quick_check: string | null;
  foreign_key_issues: number | null;
  check_kind?: string | null;
  owned_import_runs: number;
  backups: { state: string; paths_disclosed: boolean };
  evaluated_at: string;
};

type BackupEntry = {
  name?: string;
  size_bytes?: number | null;
  modified_at?: string | null;
};

type BackupsInventory = {
  state: string;
  paths_disclosed?: boolean;
  recognized_count?: number;
  backups?: BackupEntry[];
  evaluated_at?: string;
};

function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return "Indisponível";
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} MB`;
  }
  if (bytes >= 1024) {
    return `${(bytes / 1024).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} KB`;
  }
  return `${bytes.toLocaleString("pt-BR")} bytes`;
}

interface OperationsDiagnosticsPanelProps {
  /** Optional heading shown when embedded in Settings. */
  compactHeader?: boolean;
}

export function OperationsDiagnosticsPanel({
  compactHeader = false,
}: OperationsDiagnosticsPanelProps) {
  const { user, token } = useAuth();
  const [data, setData] = useState<DatabaseDiagnostic | null>(null);
  const [loading, setLoading] = useState(false);
  const [deepRunning, setDeepRunning] = useState(false);
  const [error, setError] = useState("");

  const [backups, setBackups] = useState<BackupsInventory | null>(null);
  const [backupsLoading, setBackupsLoading] = useState(false);
  const [backupsError, setBackupsError] = useState("");

  const fetchDiagnostic = useCallback(
    async (deep: boolean, signal?: AbortSignal) => {
      if (!user || !token) return;
      if (deep) {
        setDeepRunning(true);
      } else {
        setLoading(true);
      }
      setError("");
      try {
        const endpoint = deep ? "/operations/database?deep=true" : "/operations/database";
        const result = await requestFromAPI<DatabaseDiagnostic>(endpoint, { signal });
        if (!signal?.aborted) {
          setData(result);
        }
      } catch (caught: unknown) {
        if (
          signal?.aborted ||
          (caught instanceof DOMException && caught.name === "AbortError")
        ) {
          return;
        }
        setError("Diagnóstico indisponível para esta sessão ou autorização.");
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
          setDeepRunning(false);
        }
      }
    },
    [user, token],
  );

  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    void fetchDiagnostic(false, controller.signal);
    return () => controller.abort();
  }, [user, token, fetchDiagnostic]);

  async function handleInspectBackups() {
    if (backupsLoading) return;
    setBackupsLoading(true);
    setBackupsError("");
    try {
      const result = await requestFromAPI<BackupsInventory>("/operations/backups");
      setBackups(result);
    } catch {
      setBackupsError("Não foi possível consultar o inventário de backups agora.");
    } finally {
      setBackupsLoading(false);
    }
  }

  const isLightOnly =
    data !== null &&
    (data.check_kind === "NOT_RUN_LIGHT_DIAGNOSTIC" ||
      (data.quick_check === null && data.foreign_key_issues === null));
  const quickCheckPassed = data?.quick_check?.toLowerCase() === "ok";

  return (
    <div className="space-y-4">
      {/* Header & On-Demand Deep Check Trigger */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted-foreground">
            {compactHeader
              ? "Estado do banco local, revisão de schema e integridade sob demanda"
              : "Diagnóstico local somente leitura de integridade e versão do schema"}
          </span>
          {data && (
            <StatusBadge tone={isLightOnly ? "neutral" : quickCheckPassed ? "positive" : "warning"}>
              {isLightOnly
                ? "Diagnóstico leve (integridade não executada)"
                : quickCheckPassed
                  ? "Verificação profunda concluída"
                  : "Verificação profunda com atenção"}
            </StatusBadge>
          )}
          <ContextualHelp
            label="Sobre o diagnóstico leve e verificação profunda"
            variant="popover"
            icon="info"
            title="Diagnóstico leve vs. verificação profunda"
            technicalNote={data?.check_kind ?? undefined}
          >
            <p>
              Por padrão, esta tela executa um <strong>diagnóstico leve</strong> que consulta apenas
              revisão do schema, tamanho e contagem de importações sem varrer todas as páginas do
              SQLite.
            </p>
            <p>
              Um diagnóstico leve <strong>não comprova integridade</strong>. Acione{" "}
              <strong>Executar verificação profunda</strong> para rodar <code>quick_check</code> e
              verificação de chaves estrangeiras em modo somente leitura.
            </p>
          </ContextualHelp>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {data && (
            <span className="financial-figure text-[11px] text-muted-foreground">
              Atualizado em {formatBrDateTime(data.evaluated_at)}
            </span>
          )}
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={loading || deepRunning}
            onClick={() => void fetchDiagnostic(true)}
          >
            <RefreshCcw
              aria-hidden="true"
              className={`h-3.5 w-3.5 ${deepRunning ? "animate-spin" : ""}`}
            />
            {deepRunning ? "Verificando integridade…" : "Executar verificação profunda"}
          </Button>
        </div>
      </div>

      {loading && !data && (
        <SurfaceCard className="h-40 animate-pulse motion-reduce:animate-none" />
      )}

      {error && (
        <StatePanel kind="blocked" compact title="Diagnóstico indisponível" description={error} />
      )}

      {data && (
        <>
          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            <FinancialKpiCard
              label="Schema instalado"
              value={data.schema_version ?? "Indisponível"}
              note={`${data.available_revisions.length} revisões conhecidas`}
              icon={Layers}
              unavailable={!data.schema_version}
            />

            <FinancialKpiCard
              label="Integridade (quick_check)"
              value={
                data.quick_check === null
                  ? "Não executada"
                  : quickCheckPassed
                    ? "OK"
                    : data.quick_check.toUpperCase()
              }
              valueClassName={
                data.quick_check === null
                  ? "text-unavailable-foreground"
                  : quickCheckPassed
                    ? "text-financial-positive"
                    : "text-warning-foreground"
              }
              note={
                data.quick_check === null
                  ? "Diagnóstico leve · clique em verificação profunda"
                  : "Verificação somente leitura executada"
              }
              icon={data.quick_check === null ? ShieldQuestion : ShieldCheck}
              unavailable={data.quick_check === null}
            />

            <FinancialKpiCard
              label="Chaves estrangeiras"
              value={
                data.foreign_key_issues === null
                  ? "Não verificada"
                  : String(data.foreign_key_issues)
              }
              valueClassName={
                data.foreign_key_issues === null
                  ? "text-unavailable-foreground"
                  : data.foreign_key_issues === 0
                    ? "text-financial-positive"
                    : "text-financial-negative"
              }
              note={
                data.foreign_key_issues === null
                  ? "Verificada apenas na checagem profunda"
                  : data.foreign_key_issues === 0
                    ? "Sem violações detectadas"
                    : "Violações detectadas"
              }
              icon={Database}
              unavailable={data.foreign_key_issues === null}
            />

            <FinancialKpiCard
              label="Importações registradas"
              value={data.owned_import_runs.toLocaleString("pt-BR")}
              note={`Journal: ${data.journal_mode}`}
              icon={HardDrive}
            />
          </div>

          <SurfaceCard as="section" aria-label="Armazenamento e inventário de backups" className="p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Archive className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                <h3 className="text-sm font-semibold text-foreground">
                  Armazenamento e inventário de backups
                </h3>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge tone="neutral">Somente leitura</StatusBadge>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={backupsLoading}
                  onClick={() => void handleInspectBackups()}
                >
                  {backupsLoading ? "Consultando…" : "Consultar backups"}
                </Button>
              </div>
            </div>

            <dl className="divide-y divide-border-subtle text-xs">
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Arquivo principal</dt>
                <dd className="financial-figure font-medium text-foreground">
                  {formatBytes(data.database_file_bytes)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Arquivo WAL atual</dt>
                <dd className="financial-figure font-medium text-foreground">
                  {data.wal_file_bytes === null
                    ? "Não presente ou indisponível"
                    : formatBytes(data.wal_file_bytes)}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Modo de journal</dt>
                <dd className="font-mono font-medium text-foreground">{data.journal_mode}</dd>
              </div>
              <div className="flex items-center justify-between gap-3 py-2.5">
                <dt className="text-muted-foreground">Estado de backups</dt>
                <dd className="font-medium text-foreground">
                  {translateBackupState(backups?.state ?? data.backups.state)}
                </dd>
              </div>
            </dl>

            {backupsError && (
              <p role="alert" className="mt-3 text-xs text-destructive">
                {backupsError}
              </p>
            )}

            {backups && (
              <div className="mt-3 rounded-lg border border-border-subtle bg-surface/50 p-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-foreground">
                    Resultado do inventário sob consulta
                  </span>
                  <StatusBadge tone="neutral">{translateBackupState(backups.state)}</StatusBadge>
                </div>
                {backups.backups && backups.backups.length > 0 ? (
                  <ul className="mt-2 divide-y divide-border-subtle">
                    {backups.backups.slice(0, 6).map((item, idx) => (
                      <li
                        key={item.name ?? idx}
                        className="flex flex-wrap items-center justify-between gap-2 py-1.5"
                      >
                        <span className="font-mono text-[11px] text-foreground">
                          {item.name ?? `Backup #${idx + 1}`}
                        </span>
                        <span className="text-muted-foreground">
                          {formatBytes(item.size_bytes)}
                          {item.modified_at ? ` · ${formatBrDateTime(item.modified_at)}` : ""}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-1.5 text-muted-foreground">
                    Nenhum arquivo de backup reconhecido foi listado no inventário local.
                  </p>
                )}
              </div>
            )}

            <p className="mt-3 text-[11px] text-muted-foreground">
              Caminhos privados do sistema de arquivos não são expostos. Nenhuma restauração,
              exclusão ou migração é executada por esta interface.
            </p>
          </SurfaceCard>
        </>
      )}
    </div>
  );
}
