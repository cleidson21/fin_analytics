"use client";

import Link from "next/link";
import { ArrowUpRight } from "lucide-react";

import { GovernanceSubNav } from "@/components/governance/GovernanceSubNav";
import { PageLayout } from "@/components/layout/PageLayout";
import { OperationsDiagnosticsPanel } from "@/components/operations/OperationsDiagnosticsPanel";
import { AuthRequiredCard } from "@/components/ui/AuthRequiredCard";
import { useAuth } from "@/contexts/AuthContext";

export default function DatabaseAdminPage() {
  const { user } = useAuth();

  if (!user) return <AuthRequiredCard title="Diagnóstico do banco" />;

  return (
    <PageLayout title="Diagnóstico do banco" hideTitle>
      <h1 className="sr-only">Diagnóstico do banco de dados</h1>
      <GovernanceSubNav group="quality" />

      <div className="space-y-4">
        <div className="flex justify-end">
          <Link
            href="/settings?tab=operations"
            className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <span>Abrir em Configurações › Dados e operações</span>
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>

        <OperationsDiagnosticsPanel />
      </div>
    </PageLayout>
  );
}
