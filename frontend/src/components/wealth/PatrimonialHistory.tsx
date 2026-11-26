"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { displayWealthAmount, type PatrimonialCompositionData } from "./PatrimonialComposition";
import { requestFromAPI } from "@/lib/api";
import { formatBRDate, formatReferenceMonth } from "@/lib/planningLocale";

type Series = { available: false } | {
  available: true;
  series: (PatrimonialCompositionData & { month: string })[];
};

export function PatrimonialHistory({ period }: { period: string }) {
  const [result, setResult] = useState<{ period: string; value: Series | null }>();
  useEffect(() => {
    const abort = new AbortController();
    void requestFromAPI<Series>("/patrimonial/history?window=" + encodeURIComponent(period), { signal: abort.signal })
      .then(value => { if (!abort.signal.aborted) setResult({ period, value }); })
      .catch(() => { if (!abort.signal.aborted) setResult({ period, value: null }); });
    return () => abort.abort();
  }, [period]);

  const value = result?.period === period ? result.value : undefined;
  return (
    <section aria-label="Histórico da composição patrimonial" className="space-y-3 rounded-xl border border-border bg-card p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-semibold">Histórico da composição patrimonial</h2>
        <Link className="text-sm text-primary underline underline-offset-4" href="/wealth-intelligence/position">Abrir posição patrimonial</Link>
      </div>
      {value === undefined && <p role="status" className="text-sm text-muted-foreground">Carregando histórico…</p>}
      {value === null && <p role="alert" className="text-sm text-muted-foreground">Histórico consolidado temporariamente indisponível.</p>}
      {value?.available === false && <p className="text-sm text-muted-foreground">O registro patrimonial ainda aguarda a migration autorizada.</p>}
      {value?.available && value.series.length === 0 && <p className="text-sm text-muted-foreground">Sem competências observadas.</p>}
      {value?.available && value.series.length > 0 && <div className="overflow-x-auto">
        <table className="w-full min-w-[700px] text-left text-sm">
          <thead className="border-b border-border text-muted-foreground">
            <tr>{["Competência", "Data-base", "MyProfit", "Disponibilidades", "Obrigações", "Bruto", "Líquido", "Cobertura"].map(title => <th key={title} scope="col" className="px-2 py-2">{title}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-border">
            {[...value.series].reverse().map(row => (
              <tr key={row.month}>
                <th scope="row" className="px-2 py-2 font-medium">{formatReferenceMonth(row.month)}</th>
                <td className="px-2 py-2">{row.reference_date ? formatBRDate(row.reference_date) : "—"}</td>
                <td className="px-2 py-2">{displayWealthAmount(row.investment_portfolio?.amount)}</td>
                <td className="px-2 py-2">{displayWealthAmount(row.bank_availability)}</td>
                <td className="px-2 py-2">{displayWealthAmount(row.recognized_liabilities)}</td>
                <td className="px-2 py-2">{displayWealthAmount(row.gross_wealth)}</td>
                <td className="px-2 py-2">{displayWealthAmount(row.net_wealth)}</td>
                <td className="px-2 py-2">{row.coverage === "COMPLETE" ? "Confirmada" : row.coverage === "PARTIAL" ? "Parcial" : "Indisponível"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>}
    </section>
  );
}
