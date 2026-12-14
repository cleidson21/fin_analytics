import { Suspense } from "react";
import { DashboardPage } from "@/components/dashboard/DashboardPage";

export const dynamic = "force-dynamic";

export default function Home() {
  return (
    <Suspense fallback={<div className="p-6 text-sm text-muted-foreground">Carregando visão geral…</div>}>
      <DashboardPage />
    </Suspense>
  );
}
