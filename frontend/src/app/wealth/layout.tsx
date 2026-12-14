import { ReactNode } from "react";
import { PageLayout } from "@/components/layout/PageLayout";
import { WealthSubNav } from "@/components/wealth/WealthSubNav";
import { PortfolioReadinessProvider } from "@/hooks/usePortfolioReadiness";

export default function WealthLayout({ children }: { children: ReactNode }) {
  return (
    <PageLayout title="Investimentos" hideTitle={true}>
      <PortfolioReadinessProvider>
        <WealthSubNav />
        {children}
      </PortfolioReadinessProvider>
    </PageLayout>
  );
}
