"use client";

import { usePathname } from "next/navigation";
import {
  Compass,
  LayoutDashboard,
  PieChart,
  ShieldCheck,
  Star,
  TrendingUp,
  Wallet,
} from "lucide-react";

import { SegmentedTabs } from "@/components/ui/SegmentedTabs";

const CARTEIRA_TABS = [
  { id: "/wealth", label: "Resumo", href: "/wealth", icon: LayoutDashboard },
  { id: "/wealth/patrimonio", label: "Patrimônio", href: "/wealth/patrimonio", icon: Wallet },
  { id: "/wealth/allocation", label: "Alocação", href: "/wealth/allocation", icon: PieChart },
];

const MERCADO_TABS = [
  { id: "/wealth/market", label: "Macro & Radar", href: "/wealth/market", icon: Compass },
  { id: "/wealth/watchlist", label: "Acompanhamento", href: "/wealth/watchlist", icon: Star },
  { id: "/wealth/explore", label: "Explorar", href: "/wealth/explore", icon: TrendingUp },
  { id: "/wealth/monitor", label: "Monitor", href: "/wealth/monitor", icon: ShieldCheck },
];

export function WealthSubNav() {
  const pathname = usePathname();

  const isCarteira =
    pathname === "/wealth" ||
    pathname.startsWith("/wealth/patrimonio") ||
    pathname.startsWith("/wealth/allocation") ||
    pathname.startsWith("/wealth/asset");

  if (isCarteira) {
    const activeId = pathname.startsWith("/wealth/asset")
      ? "/wealth/allocation"
      : pathname.startsWith("/wealth/patrimonio")
        ? "/wealth/patrimonio"
        : pathname.startsWith("/wealth/allocation")
          ? "/wealth/allocation"
          : "/wealth";
    return (
      <div className="mb-4 flex items-center justify-between gap-3 border-b border-border/70 pb-3">
        <SegmentedTabs
          items={CARTEIRA_TABS}
          activeId={activeId}
          ariaLabel="Subáreas de Carteira"
        />
      </div>
    );
  }

  const isMercado =
    pathname.startsWith("/wealth/market") ||
    pathname.startsWith("/wealth/watchlist") ||
    pathname.startsWith("/wealth/explore") ||
    pathname.startsWith("/wealth/monitor");

  if (isMercado) {
    const activeId = pathname.startsWith("/wealth/watchlist")
      ? "/wealth/watchlist"
      : pathname.startsWith("/wealth/explore")
        ? "/wealth/explore"
        : pathname.startsWith("/wealth/monitor")
          ? "/wealth/monitor"
          : "/wealth/market";
    return (
      <div className="mb-4 flex items-center justify-between gap-3 border-b border-border/70 pb-3">
        <SegmentedTabs
          items={MERCADO_TABS}
          activeId={activeId}
          ariaLabel="Subáreas de Mercado"
        />
      </div>
    );
  }

  return null;
}
