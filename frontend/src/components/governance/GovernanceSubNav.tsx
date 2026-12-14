"use client";

import { usePathname } from "next/navigation";
import {
  Database,
  FileSearch,
  History,
  ListChecks,
  Server,
  ShieldCheck,
} from "lucide-react";

import { SegmentedTabs, type SegmentedTabOption } from "@/components/ui/SegmentedTabs";

export type GovernanceSubNavGroup = "review" | "quality";

const REVIEW_ITEMS: SegmentedTabOption[] = [
  { id: "/governance/classify", label: "Classificação", href: "/governance/classify", icon: ListChecks },
  {
    id: "/governance/reconciliation",
    label: "Reconciliação",
    href: "/governance/reconciliation",
    icon: FileSearch,
  },
  {
    id: "/governance/data/positions",
    label: "Dados MyProfit",
    href: "/governance/data/positions",
    icon: Database,
  },
];

const QUALITY_ITEMS: SegmentedTabOption[] = [
  { id: "/governance/quality", label: "Qualidade", href: "/governance/quality", icon: ShieldCheck },
  { id: "/governance/audit", label: "Auditoria", href: "/governance/audit", icon: History },
  { id: "/governance/database", label: "Diagnóstico", href: "/governance/database", icon: Server },
];

export function GovernanceSubNav({ group }: { group: GovernanceSubNavGroup }) {
  const pathname = usePathname() ?? "";
  const items = group === "review" ? REVIEW_ITEMS : QUALITY_ITEMS;

  let activeId = items[0].id;
  if (group === "review") {
    if (pathname.startsWith("/governance/reconciliation")) activeId = "/governance/reconciliation";
    else if (pathname.startsWith("/governance/data")) activeId = "/governance/data/positions";
    else activeId = "/governance/classify";
  } else {
    if (pathname.startsWith("/governance/audit")) activeId = "/governance/audit";
    else if (pathname.startsWith("/governance/database")) activeId = "/governance/database";
    else activeId = "/governance/quality";
  }

  return (
    <div className="mb-5 flex items-center justify-between gap-3">
      <SegmentedTabs
        items={items}
        activeId={activeId}
        ariaLabel={
          group === "review" ? "Subáreas de Revisão" : "Subáreas de Qualidade e Auditoria"
        }
      />
    </div>
  );
}
