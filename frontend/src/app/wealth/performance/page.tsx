"use client";

import Link from "next/link";
import { usePerformanceData } from "@/hooks/usePerformanceData";
import { WealthKpiCard } from "@/components/wealth/ui/WealthKpiCard";
import { formatCurrency } from "@/lib/utils";
import { Coins, Wallet } from "lucide-react";

export default function PerformancePage() {
  const { data, isLoading, isError } = usePerformanceData();
  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-border p-5 space-y-2">
        <h1 className="text-xl font-semibold">Performance da carteira</h1>
        <p className="text-sm text-muted-foreground">
          A performance certificada e os ganhos realizados ou não realizados dependem de valoração
          e fluxos conciliados (10.5-B). A evolução informada pelo MyProfit pode ser consultada
          separadamente; não representa retorno certificado.
        </p>
        <Link className="text-sm underline" href="/wealth/evolution">Ver evolução reportada pela fonte</Link>
      </div>
      {isError && <p role="alert" className="text-sm text-red-400">Não foi possível consultar o resumo observado.</p>}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <WealthKpiCard title="Carteira observada na fonte"
          value={isLoading ? "..." : data?.market_value == null ? "Sem dado governado" : formatCurrency(data.market_value)}
          icon={Wallet} iconBgColor="bg-[#7F77DD]/10" iconColor="text-[#7F77DD]"
          sub={data?.reference_month ? `MyProfit · ${data.reference_month}` : ""} />
        <WealthKpiCard title="Proventos na evolução da fonte"
          value={isLoading ? "..." : data?.metrics.dividends_received == null ? "Sem dado governado" : formatCurrency(data.metrics.dividends_received)}
          icon={Coins} iconBgColor="bg-[#7EB8F7]/10" iconColor="text-[#7EB8F7]"
          sub="Medida reportada; natureza e cobertura não certificadas" />
      </div>
      <p className="text-sm text-muted-foreground">
        Custo de aquisição, ganho não realizado, retorno total, CAGR, TWR e MWR: indisponíveis
        até a certificação patrimonial e a metodologia aplicável.
      </p>
    </div>
  );
}
