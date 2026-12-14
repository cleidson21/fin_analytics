"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LineChart, PieChart, Receipt, Tag } from "lucide-react";

import { GovernanceSubNav } from "@/components/governance/GovernanceSubNav";
import { cn } from "@/lib/utils";

export function DataNav() {
  const pathname = usePathname() ?? "";

  const tabs = [
    { name: "Posições", href: "/governance/data/positions", icon: PieChart },
    { name: "Evolução", href: "/governance/data/evolucao", icon: LineChart },
    { name: "Proventos", href: "/governance/data/dividends", icon: Receipt },
    { name: "Categorias", href: "/governance/data/categories", icon: Tag },
  ];

  return (
    <div className="mb-5 space-y-3">
      <GovernanceSubNav group="review" />
      <div
        role="navigation"
        aria-label="Tabelas de dados MyProfit"
        className="flex flex-wrap items-center gap-1.5 border-b border-border-subtle pb-3"
      >
        {tabs.map((tab) => {
          const isActive = pathname === tab.href;
          return (
            <Link
              key={tab.href}
              href={tab.href}
              aria-current={isActive ? "page" : undefined}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors",
                isActive
                  ? "border-brand/35 bg-brand-subtle text-brand"
                  : "border-transparent text-muted-foreground hover:bg-accent hover:text-foreground",
              )}
            >
              <tab.icon className="h-3.5 w-3.5" aria-hidden="true" />
              {tab.name}
            </Link>
          );
        })}
      </div>
    </div>
  );
}
