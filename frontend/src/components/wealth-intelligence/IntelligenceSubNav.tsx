"use client";

import { Suspense } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { Building2, Flame, HeartPulse, LayoutDashboard, LineChart } from "lucide-react";

import { SegmentedTabs, type SegmentedTabOption } from "@/components/ui/SegmentedTabs";
import { buildPeriodAwareTabHref } from "@/config/navigation";

function IntelligenceSubNavContent() {
  const pathname = usePathname() ?? "";
  const searchParams = useSearchParams();

  const isDiagnosisPillar =
    pathname === "/wealth-intelligence" ||
    pathname.startsWith("/wealth-intelligence/health") ||
    pathname.startsWith("/wealth-intelligence/position");

  const isPlanningPillar =
    pathname.startsWith("/wealth-intelligence/planning") ||
    pathname.startsWith("/wealth-intelligence/fire");

  if (!isDiagnosisPillar && !isPlanningPillar) return null;

  const items: SegmentedTabOption[] = isDiagnosisPillar
    ? [
        {
          id: "/wealth-intelligence",
          label: "Visão Geral",
          href: buildPeriodAwareTabHref(pathname, "/wealth-intelligence", searchParams),
          icon: LayoutDashboard,
        },
        {
          id: "/wealth-intelligence/health",
          label: "Saúde Financeira",
          href: buildPeriodAwareTabHref(pathname, "/wealth-intelligence/health", searchParams),
          icon: HeartPulse,
        },
        {
          id: "/wealth-intelligence/position",
          label: "Posição Patrimonial",
          href: "/wealth-intelligence/position",
          icon: Building2,
        },
      ]
    : [
        {
          id: "/wealth-intelligence/planning",
          label: "Simulador & Projeções",
          href: "/wealth-intelligence/planning",
          icon: LineChart,
        },
        {
          id: "/wealth-intelligence/fire",
          label: "Independência (FIRE)",
          href: "/wealth-intelligence/fire",
          icon: Flame,
        },
      ];

  let activeId = items[0].id;
  if (isDiagnosisPillar) {
    if (pathname.startsWith("/wealth-intelligence/health")) {
      activeId = "/wealth-intelligence/health";
    } else if (pathname.startsWith("/wealth-intelligence/position")) {
      activeId = "/wealth-intelligence/position";
    } else {
      activeId = "/wealth-intelligence";
    }
  } else if (pathname.startsWith("/wealth-intelligence/fire")) {
    activeId = "/wealth-intelligence/fire";
  }

  return (
    <div className="flex items-center justify-between gap-3">
      <SegmentedTabs
        items={items}
        activeId={activeId}
        ariaLabel={
          isDiagnosisPillar
            ? "Subáreas de Diagnóstico"
            : "Subáreas de Planejamento e Independência"
        }
      />
    </div>
  );
}

export function IntelligenceSubNav() {
  return (
    <Suspense fallback={null}>
      <IntelligenceSubNavContent />
    </Suspense>
  );
}
