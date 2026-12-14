"use client";

import Link from "next/link";

import { GovernanceSubNav } from "@/components/governance/GovernanceSubNav";
import { PageLayout } from "@/components/layout/PageLayout";
import { Button } from "@/components/ui/button";
import { StatePanel } from "@/components/ui/StatePanel";

export default function LearningDashboard() {
  return (
    <PageLayout title="Memória de Classificação" hideTitle>
      <h1 className="sr-only">Memória de Classificação</h1>
      <GovernanceSubNav group="quality" />

      <StatePanel
        kind="unavailable"
        title="Memória automática de classificação desativada"
        description="As regras automáticas de aprendizado não estão ativas nesta versão. A classificação de transações permanece sob revisão manual auditável na fila de Revisão."
        action={
          <div className="flex flex-wrap items-center justify-center gap-2">
            <Button asChild size="sm">
              <Link href="/governance/classify">Ir para Revisão</Link>
            </Button>
            <Button asChild variant="outline" size="sm">
              <Link href="/governance/quality">Ver Qualidade</Link>
            </Button>
          </div>
        }
      />
    </PageLayout>
  );
}
