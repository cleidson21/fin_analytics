"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";

import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge, type StatusTone } from "@/components/ui/StatusBadge";
import {
  SurfaceCard,
  SurfaceCardContent,
  SurfaceCardEyebrow,
  SurfaceCardHeader,
} from "@/components/ui/SurfaceCard";
import { requestFromAPI } from "@/lib/api";
import { formatBRDate, formatReferenceMonth } from "@/lib/planningLocale";
import { displayWealthAmount, type PatrimonialCompositionData } from "./PatrimonialComposition";

type Series =
  | { available: false }
  | {
      available: true;
      series: (PatrimonialCompositionData & { month: string })[];
    };

function coverageBadge(coverage: PatrimonialCompositionData["coverage"]): {
  label: string;
  tone: StatusTone;
} {
  if (coverage === "COMPLETE") return { label: "Confirmada", tone: "positive" };
  if (coverage === "PARTIAL") return { label: "Parcial", tone: "warning" };
  return { label: "Indisponível", tone: "unavailable" };
}

export function PatrimonialHistory({ period }: { period: string }) {
  const [result, setResult] = useState<{ period: string; value: Series | null }>();

  useEffect(() => {
    const abort = new AbortController();
    void requestFromAPI<Series>("/patrimonial/history?window=" + encodeURIComponent(period), {
      signal: abort.signal,
    })
      .then((value) => {
        if (!abort.signal.aborted) setResult({ period, value });
      })
      .catch(() => {
        if (!abort.signal.aborted) setResult({ period, value: null });
      });
    return () => abort.abort();
  }, [period]);

  const value = result?.period === period ? result.value : undefined;

  return (
    <SurfaceCard as="section" aria-label="Histórico da composição patrimonial">
      <SurfaceCardHeader>
        <SurfaceCardEyebrow>Histórico da composição patrimonial</SurfaceCardEyebrow>
        <Link
          className="inline-flex items-center gap-1 text-xs font-medium text-brand transition-colors hover:underline"
          href="/wealth-intelligence/position"
        >
          <span>Abrir posição patrimonial</span>
          <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </SurfaceCardHeader>

      <SurfaceCardContent>
        {value === undefined && (
          <div role="status" className="space-y-2 py-2">
            <div className="h-9 animate-pulse rounded-lg bg-muted motion-reduce:animate-none" />
            <p className="text-xs text-muted-foreground">Carregando histórico…</p>
          </div>
        )}

        {value === null && (
          <StatePanel
            kind="error"
            title="Histórico consolidado temporariamente indisponível."
            description="Não foi possível consultar a série histórica da composição patrimonial agora."
          />
        )}

        {value?.available === false && (
          <StatePanel
            kind="unavailable"
            title="Histórico patrimonial aguardando ativação"
            description="O registro patrimonial ainda aguarda a migration autorizada."
          />
        )}

        {value?.available && value.series.length === 0 && (
          <StatePanel
            kind="empty"
            title="Sem competências observadas."
            description="Nenhuma competência patrimonial consolidada encontrada para o período."
          />
        )}

        {value?.available && value.series.length > 0 && (
          <div className="overflow-x-auto rounded-lg border border-border">
            <table className="w-full min-w-[700px] text-left text-sm">
              <thead className="border-b border-border bg-surface/70 text-[11px] uppercase tracking-[0.08em] text-muted-foreground">
                <tr>
                  {[
                    "Competência",
                    "Data-base",
                    "MyProfit",
                    "Disponibilidades",
                    "Obrigações",
                    "Bruto",
                    "Líquido",
                    "Cobertura",
                  ].map((title, idx) => (
                    <th
                      key={title}
                      scope="col"
                      className={`px-3 py-2.5 font-semibold ${idx >= 2 && idx <= 6 ? "text-right" : ""}`}
                    >
                      {title}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {[...value.series].reverse().map((row) => {
                  const cov = coverageBadge(row.coverage);
                  return (
                    <tr key={row.month} className="transition-colors hover:bg-surface/60">
                      <th scope="row" className="px-3 py-2.5 font-medium text-foreground">
                        {formatReferenceMonth(row.month)}
                      </th>
                      <td className="px-3 py-2.5 text-muted-foreground">
                        {row.reference_date ? formatBRDate(row.reference_date) : "—"}
                      </td>
                      <td className="financial-figure px-3 py-2.5 text-right text-foreground">
                        {displayWealthAmount(row.investment_portfolio?.amount)}
                      </td>
                      <td className="financial-figure px-3 py-2.5 text-right text-foreground">
                        {displayWealthAmount(row.bank_availability)}
                      </td>
                      <td className="financial-figure px-3 py-2.5 text-right text-foreground">
                        {displayWealthAmount(row.recognized_liabilities)}
                      </td>
                      <td className="financial-figure px-3 py-2.5 text-right text-muted-foreground">
                        {displayWealthAmount(row.gross_wealth)}
                      </td>
                      <td className="financial-figure px-3 py-2.5 text-right text-muted-foreground">
                        {displayWealthAmount(row.net_wealth)}
                      </td>
                      <td className="px-3 py-2.5">
                        <StatusBadge tone={cov.tone}>{cov.label}</StatusBadge>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </SurfaceCardContent>
    </SurfaceCard>
  );
}
