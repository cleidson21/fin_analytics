"use client";

import { useState } from "react";
import { useAlphaData } from "@/hooks/useAlphaData";
import { useWealthStore } from "@/hooks/useWealthStore";
import { WealthKpiCard } from "@/components/wealth/ui/WealthKpiCard";
import { WealthChartCard } from "@/components/wealth/ui/WealthChartCard";
import { WealthPeriodToggle } from "@/components/wealth/ui/WealthPeriodToggle";
import { WealthTable } from "@/components/wealth/ui/WealthTable";
import { Activity, Target, TrendingUp, Coins } from "lucide-react";
import { formatCurrency, cn, colorForValue } from "@/lib/utils";
import { AdvancedAlphaChart } from "@/components/wealth/charts/AdvancedAlphaChart";
import { CashflowBarChart } from "@/components/wealth/charts/CashflowBarChart";

export default function EvolutionPage() {
  const { period, setPeriod } = useWealthStore();
  const { history, rawHistory, summary, isLoading, isError } = useAlphaData(period);

  const [showCarteira, setShowCarteira] = useState(true);
  const [showIbov, setShowIbov] = useState(true);
  const [showCdi, setShowCdi] = useState(false);
  const [showIpca, setShowIpca] = useState(false);
  const [showIfix, setShowIfix] = useState(false);
  const [showSp500, setShowSp500] = useState(false);
  const [showIdiv, setShowIdiv] = useState(false);

  const alphaIbov = summary?.alpha_vs_ibov ?? null;
  const alphaCdi = summary?.alpha_vs_cdi ?? null;
  const rentabTotal = summary?.rentabilidade_acumulada ?? null;
  const proventosTotais = summary?.proventos_totais ?? null;
  const displayPct = (value: number | null) => value === null ? "Sem dado comparável" : `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
  const tablePct = (value: number | null) => value === null ? "—" : `${value.toFixed(2)}%`;

  // We use reversed rawHistory for the table
  const tableData = [...rawHistory].reverse();
  const hasReportedReturn = history.some((point) => point.rebased_cart != null);

  return (
    <div className="space-y-6">
      <div className="flex justify-end mb-4">
        <WealthPeriodToggle active={period} onChange={setPeriod} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <WealthKpiCard
          title="Diferença reportada vs IBOV"
          value={<span className={alphaIbov === null ? "" : colorForValue(alphaIbov)}>{isLoading ? "..." : displayPct(alphaIbov)}</span>}
          icon={Activity}
          iconBgColor={alphaIbov !== null && alphaIbov < 0 ? "bg-[#e97070]/10" : "bg-[#4ecf98]/10"}
          iconColor={alphaIbov !== null && alphaIbov < 0 ? "text-[#e97070]" : "text-[#4ecf98]"}
          sub={isLoading ? "" : <span className="text-[#7EB8F7]">IBOV: {tablePct(summary?.ibov_acumulado_pct ?? null)}</span>}
          subType="text"
        />
        <WealthKpiCard
          title="Diferença reportada vs CDI"
          value={<span className={alphaCdi === null ? "" : colorForValue(alphaCdi)}>{isLoading ? "..." : displayPct(alphaCdi)}</span>}
          icon={Target}
          iconBgColor={alphaCdi !== null && alphaCdi < 0 ? "bg-[#e97070]/10" : "bg-[#4ecf98]/10"}
          iconColor={alphaCdi !== null && alphaCdi < 0 ? "text-[#e97070]" : "text-[#4ecf98]"}
          sub={isLoading ? "" : <span className="text-[#7F77DD]">CDI: {tablePct(summary?.cdi_acumulado_pct ?? null)}</span>}
          subType="text"
        />
        <WealthKpiCard
          title="Rentabilidade informada pela fonte"
          value={isLoading ? "..." : displayPct(rentabTotal)}
          icon={TrendingUp}
          iconBgColor="bg-[#7F77DD]/10"
          iconColor="text-[#7F77DD]"
        />
        <WealthKpiCard
          title="PROVENTOS NO PERÍODO"
          value={<span className="text-[#7EB8F7]">{isLoading ? "..." : proventosTotais === null ? "Sem dado governado" : formatCurrency(proventosTotais)}</span>}
          icon={Coins}
          iconBgColor="bg-[#7EB8F7]/10"
          iconColor="text-[#7EB8F7]"
          sub="MyProfit · medida reportada"
          subType="text"
          subColor="neutral"
        />
      </div>

      <div className="grid grid-cols-1 gap-6">
        <WealthChartCard 
          title="Percentuais acumulados reportados pela fonte"
          isLoading={isLoading} 
          isError={isError} 
          className="h-[450px]"
          action={hasReportedReturn ?
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <button onClick={() => setShowCarteira(!showCarteira)} className={cn("px-3 py-1 rounded-full transition-colors border", showCarteira ? "bg-[#4ecf98]/05 text-[#4ecf98] border-[#4ecf98]/40" : "bg-transparent text-neutral-600 border-white/[0.08]")}>Carteira</button>
              {history.some((point) => point.rebased_ibov != null) && <button onClick={() => setShowIbov(!showIbov)} className={cn("px-3 py-1 rounded-full transition-colors border", showIbov ? "bg-[#7EB8F7]/05 text-[#7EB8F7] border-[#7EB8F7]/40" : "bg-transparent text-neutral-600 border-white/[0.08]")}>IBOV</button>}
              {history.some((point) => point.rebased_cdi != null) && <button onClick={() => setShowCdi(!showCdi)} className={cn("px-3 py-1 rounded-full transition-colors border", showCdi ? "bg-[#7F77DD]/05 text-[#7F77DD] border-[#7F77DD]/40" : "bg-transparent text-neutral-600 border-white/[0.08]")}>CDI</button>}
              {history.some((point) => point.rebased_ipca != null) && <button onClick={() => setShowIpca(!showIpca)} className={cn("px-3 py-1 rounded-full transition-colors border", showIpca ? "bg-[#f5a623]/05 text-[#f5a623] border-[#f5a623]/40" : "bg-transparent text-neutral-600 border-white/[0.08]")}>IPCA</button>}
              {history.some((point) => point.rebased_ifix != null) && <button onClick={() => setShowIfix(!showIfix)} className={cn("px-3 py-1 rounded-full transition-colors border", showIfix ? "bg-[#f687b3]/05 text-[#f687b3] border-[#f687b3]/40" : "bg-transparent text-neutral-600 border-white/[0.08]")}>IFIX</button>}
              {history.some((point) => point.rebased_sp500 != null) && <button onClick={() => setShowSp500(!showSp500)} className={cn("px-3 py-1 rounded-full transition-colors border", showSp500 ? "bg-[#5DCAA5]/05 text-[#5DCAA5] border-[#5DCAA5]/40" : "bg-transparent text-neutral-600 border-white/[0.08]")}>S&P 500</button>}
              {history.some((point) => point.rebased_idiv != null) && <button onClick={() => setShowIdiv(!showIdiv)} className={cn("px-3 py-1 rounded-full transition-colors border", showIdiv ? "bg-[#EF9F27]/05 text-[#EF9F27] border-[#EF9F27]/40" : "bg-transparent text-neutral-600 border-white/[0.08]")}>IDIV</button>}
            </div>
          : undefined}
        >
          {hasReportedReturn ? <AdvancedAlphaChart
            data={history}
            showCarteira={showCarteira}
            showIbov={showIbov}
            showCdi={showCdi}
            showIpca={showIpca}
            showIfix={showIfix}
            showSp500={showSp500}
            showIdiv={showIdiv}
          /> : <p className="text-sm text-muted-foreground">Sem percentuais comparáveis reportados pela fonte.</p>}
        </WealthChartCard>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <WealthChartCard title="Fluxo de Caixa de Investimentos" isLoading={isLoading} isError={isError} className="h-[350px]">
          <CashflowBarChart data={rawHistory} />
        </WealthChartCard>
        
        <WealthChartCard title="Matriz Analítica Completa" isLoading={isLoading} isError={isError} tableMode>
          <WealthTable
            data={tableData}
            pageSize={12}
            rowClassName={(item, index) => index === 0 ? "bg-white/[0.02]" : ""}
            columns={[
              { header: "Mês", accessorKey: "month", className: "text-white font-medium" },
              { header: "Cart % (Mês)", cell: (item) => item.rentabilidade_mensal_pct === null ? "Sem dado governado" : `${item.rentabilidade_mensal_pct.toFixed(2)}%`, align: "right", headerClassName: "text-[#4ecf98]", className: (item) => item.rentabilidade_mensal_pct === null || item.rentabilidade_mensal_pct === 0 ? "text-neutral-600 font-medium" : `${colorForValue(item.rentabilidade_mensal_pct)} font-medium` },
              { header: "Cart % (Acum)", cell: (item) => tablePct(item.rentabilidade_acumulada_pct), align: "right", headerClassName: "text-[#4ecf98]", className: (item) => item.rentabilidade_acumulada_pct == null || item.rentabilidade_acumulada_pct === 0 ? "text-neutral-600 font-medium" : `${colorForValue(item.rentabilidade_acumulada_pct)} font-medium` },
              { header: "IBOV (Mês)", cell: (item) => tablePct(item.ibov_mensal_pct), align: "right", headerClassName: "text-[#7EB8F7]", className: (item) => item.ibov_mensal_pct == null || item.ibov_mensal_pct === 0 ? "text-neutral-600" : colorForValue(item.ibov_mensal_pct) },
              { header: "IBOV (Acum)", cell: (item) => tablePct(item.ibov_acumulado_pct), align: "right", headerClassName: "text-[#7EB8F7]", className: (item) => item.ibov_acumulado_pct == null || item.ibov_acumulado_pct === 0 ? "text-neutral-600" : colorForValue(item.ibov_acumulado_pct) },
              { header: "CDI (Mês)", cell: (item) => tablePct(item.cdi_mensal_pct), align: "right", headerClassName: "text-[#7F77DD]", className: (item) => item.cdi_mensal_pct == null || item.cdi_mensal_pct === 0 ? "text-neutral-600" : colorForValue(item.cdi_mensal_pct) },
              { header: "CDI (Acum)", cell: (item) => tablePct(item.cdi_acumulado_pct), align: "right", headerClassName: "text-[#7F77DD]", className: (item) => item.cdi_acumulado_pct == null || item.cdi_acumulado_pct === 0 ? "text-neutral-600" : colorForValue(item.cdi_acumulado_pct) },
            ]}
          />
        </WealthChartCard>
      </div>

    </div>
  );
}
