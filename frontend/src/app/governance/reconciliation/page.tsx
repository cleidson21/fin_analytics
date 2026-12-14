"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, FileSearch, ShieldCheck } from "lucide-react";

import { GovernanceSubNav } from "@/components/governance/GovernanceSubNav";
import { PageLayout } from "@/components/layout/PageLayout";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { Button } from "@/components/ui/button";
import { ContextualHelp } from "@/components/ui/ContextualHelp";
import { FieldLabel, Select } from "@/components/ui/Field";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import { SurfaceCard } from "@/components/ui/SurfaceCard";
import { useAuth } from "@/contexts/AuthContext";
import { requestFromAPI } from "@/lib/api";
import {
  formatBrDateTime,
  translateCrossSourceMatching,
  translateDivergenceState,
  translateImportSource,
  translateImportStatus,
} from "@/lib/formatters";

type Run = {
  run_id: string;
  source: string;
  status: string;
  started_at: string;
  rows_reported: number | null;
  parse_warning_count: number;
  documentary_divergence_count: number | null;
  divergence_state: string;
  has_source_hash: boolean;
};

type Diagnostic = {
  contract: string;
  items: Run[];
  scope: string;
  cross_source_matching: string;
  limitations: string[];
  evaluated_at: string;
};

function runTone(status: string): StatusTone {
  const s = status.toUpperCase();
  if (s === "CONFIRMED" || s === "SUCCESS") return "positive";
  if (s === "RUNNING" || s === "AWAITING_CONFIRMATION") return "warning";
  if (s === "PARTIAL") return "info";
  return "neutral";
}

export default function ReconciliationPage() {
  const { user, token } = useAuth();
  const [data, setData] = useState<Diagnostic | null>(null);
  const [error, setError] = useState("");
  const [source, setSource] = useState("ALL");

  useEffect(() => {
    if (!user || !token) return;
    const controller = new AbortController();
    requestFromAPI<Diagnostic>("/governance/reconciliation/diagnostics", {
      signal: controller.signal,
    })
      .then((result) => {
        if (!controller.signal.aborted) {
          setData(result);
          setError("");
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setError("Diagnóstico indisponível neste escopo ou certificado.");
        }
      });
    return () => controller.abort();
  }, [user, token]);

  if (!user) return <AuthRequiredCard title="Reconciliação" />;

  const sources = [...new Set(data?.items.map((item) => item.source) ?? [])];
  const visible = data?.items.filter((item) => source === "ALL" || item.source === source) ?? [];

  return (
    <PageLayout title="Reconciliação documental" hideTitle>
      <h1 className="sr-only">Reconciliação documental</h1>
      <GovernanceSubNav group="review" />

      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted-foreground">
              Evidências documentais e estados de importação, sem vinculação automática
            </span>
            <ContextualHelp
              label="Sobre reconciliação documental"
              variant="popover"
              icon="info"
              title="Escopo da reconciliação"
            >
              <p>
                Esta visão apresenta evidências por execução de importação sem realizar correções
                financeiras automáticas. Divergências sem avaliação não representam ausência de
                conflitos.
              </p>
              {data && (
                <p>
                  Correspondência entre fontes:{" "}
                  <strong className="text-foreground">
                    {translateCrossSourceMatching(data.cross_source_matching)}
                  </strong>
                  .
                </p>
              )}
            </ContextualHelp>
          </div>

          {data && (
            <div className="flex items-center gap-2">
              <FieldLabel htmlFor="reconciliation-source" className="mb-0">
                Origem
              </FieldLabel>
              <Select
                id="reconciliation-source"
                value={source}
                onChange={(e) => setSource(e.target.value)}
                className="w-48"
              >
                <option value="ALL">Todas as origens</option>
                {sources.map((val) => (
                  <option key={val} value={val}>
                    {translateImportSource(val)}
                  </option>
                ))}
              </Select>
            </div>
          )}
        </div>

        {!data && !error && (
          <SurfaceCard className="h-40 animate-pulse motion-reduce:animate-none" />
        )}

        {error && (
          <StatePanel
            kind="blocked"
            title="Diagnóstico de reconciliação indisponível"
            description={error}
          />
        )}

        {data && (
          <>
            <SurfaceCard className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-xs">
              <span className="inline-flex items-center gap-2 text-muted-foreground">
                <ShieldCheck className="h-4 w-4 text-brand" aria-hidden="true" />
                <span>
                  <strong className="text-foreground">{data.items.length}</strong> execuções
                  avaliadas · {translateCrossSourceMatching(data.cross_source_matching)}
                </span>
              </span>
              <span className="financial-figure text-muted-foreground">
                Avaliado em {formatBrDateTime(data.evaluated_at)}
              </span>
            </SurfaceCard>

            {visible.length === 0 ? (
              <StatePanel
                kind="empty"
                title="Nenhuma execução neste recorte"
                description="A ausência de execuções neste filtro não comprova cobertura da fonte."
              />
            ) : (
              <div className="space-y-3">
                {visible.map((item) => (
                  <SurfaceCard
                    key={item.run_id}
                    as="article"
                    className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between sm:px-5"
                  >
                    <div className="min-w-0 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <FileSearch className="h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
                        <span className="text-sm font-semibold text-foreground">
                          {translateImportSource(item.source)}
                        </span>
                        <StatusBadge tone={runTone(item.status)}>
                          {translateImportStatus(item.status)}
                        </StatusBadge>
                        <StatusBadge tone="neutral">
                          {translateDivergenceState(item.divergence_state)}
                        </StatusBadge>
                      </div>

                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                        <span className="financial-figure">{formatBrDateTime(item.started_at)}</span>
                        <span aria-hidden="true">·</span>
                        <span>
                          Linhas reportadas:{" "}
                          <strong className="text-foreground">
                            {item.rows_reported ?? "indeterminadas"}
                          </strong>
                        </span>
                        <span aria-hidden="true">·</span>
                        <span>
                          Avisos de leitura:{" "}
                          <strong className="text-foreground">{item.parse_warning_count}</strong>
                        </span>
                        <span aria-hidden="true">·</span>
                        <span>
                          Divergências:{" "}
                          <strong className="text-foreground">
                            {item.documentary_divergence_count ?? "não avaliadas"}
                          </strong>
                        </span>
                        <span aria-hidden="true">·</span>
                        <span>
                          Hash de origem:{" "}
                          <strong className="text-foreground">
                            {item.has_source_hash ? "presente" : "não registrado"}
                          </strong>
                        </span>
                      </div>
                    </div>

                    <Button asChild variant="outline" size="sm" className="shrink-0">
                      <Link
                        href={`/governance/imports/review?run=${encodeURIComponent(item.run_id)}`}
                      >
                        Consultar execução
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </Button>
                  </SurfaceCard>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </PageLayout>
  );
}
