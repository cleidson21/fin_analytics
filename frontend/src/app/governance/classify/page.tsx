"use client";

import { PageLayout } from "@/components/layout/PageLayout";
import { GovernanceClassificationsTab } from "@/components/governance/GovernanceClassificationsTab";
import { GovernanceSubNav } from "@/components/governance/GovernanceSubNav";

export default function GovernanceClassifyPage() {
  return (
    <PageLayout title="Revisão · Classificação" hideTitle>
      <h1 className="sr-only">Classificação de Transações</h1>
      <GovernanceSubNav group="review" />
      <GovernanceClassificationsTab />
    </PageLayout>
  );
}
