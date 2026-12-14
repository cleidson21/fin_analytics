"use client";

import Link from "next/link";
import { ArrowUpRight, Coins, Info, Wallet } from "lucide-react";

import { Button } from "@/components/ui/button";
import { CollapsibleSection } from "@/components/ui/CollapsibleSection";
import { StatePanel } from "@/components/ui/StatePanel";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { SurfaceCard, SurfaceCardContent } from "@/components/ui/SurfaceCard";
import { WealthKpiCard } from "@/components/wealth/ui/WealthKpiCard";
import { usePerformanceData } from "@/hooks/usePerformanceData";
import { formatCurrency } from "@/lib/utils";

export default function PerformancePage() {
  const { data, isLoading, isError } = usePerformanceData();

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight text-foreground sm:text-2xl">
              Performance da carteira
            </h1>
            <StatusBadge tone="unavailable">Certificação pendente</StatusBadge>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            Retorno certificado, CAGR, TWR e MWR aguardam valoração e fluxos conciliados.
          </p>
        </div>
        <Button asChild variant="outline" size="sm">
          <Link href="/wealth/evolution">
            Ver evolução reportada pela fonte
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </Button>
      </div>

      {isError && (
        <StatePanel
          kind="error"
          title="Não foi possível consultar o resumo observado."
          description="Verifique a sessão e tente novamente mais tarde."
        />
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <WealthKpiCard
          title="Carteira observada na fonte"
          value={
            isLoading
              ? "…"
              : data?.market_value == null
                ? "Sem dado governado"
                : formatCurrency(data.market_value)
          }
          icon={Wallet}
          iconBgColor="bg-financial-positive/10"
          iconColor="text-financial-positive"
          sub={data?.reference_month ? `MyProfit · ${data.reference_month}` : "Fonte MyProfit"}
        />
        <WealthKpiCard
          title="Proventos na evolução da fonte"
          value={
            isLoading
              ? "…"
              : data?.metrics.dividends_received == null
                ? "Sem dado governado"
                : formatCurrency(data.metrics.dividends_received)
          }
          icon={Coins}
          iconBgColor="bg-warning/12"
          iconColor="text-warning-foreground"
          sub="Medida reportada; natureza e cobertura não certificadas"
        />
      </div>

      <SurfaceCard as="section">
        <SurfaceCardContent className="flex items-start gap-3">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
          <p className="text-xs leading-relaxed text-muted-foreground">
            Custo de aquisição, ganho não realizado, retorno total, CAGR, TWR e MWR permanecem{" "}
            <strong className="text-foreground">indisponíveis</strong> até a certificação patrimonial
            e a metodologia aplicável (10.5-B).
          </p>
        </SurfaceCardContent>
      </SurfaceCard>

      <CollapsibleSection title="Limitações e referência metodológica">
        <p className="text-xs leading-relaxed text-muted-foreground">
          A performance certificada e os ganhos realizados ou não realizados dependem de valoração e
          fluxos conciliados. A evolução informada pelo MyProfit pode ser consultada separadamente
          em Evolução e não representa retorno certificado.
        </p>
      </CollapsibleSection>
    </div>
  );
}
