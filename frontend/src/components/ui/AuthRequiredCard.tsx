import { ShieldAlert } from "lucide-react";
import Link from "next/link";
import { PageLayout } from "@/components/layout/PageLayout";
import { buttonVariants } from "@/components/ui/button";

export function AuthRequiredCard({ title = "Área Restrita" }: { title?: string }) {
  return (
    <PageLayout title={title} hideTitle={true}>
      <div className="flex flex-col items-center justify-center py-16">
        <div className="w-full max-w-md rounded-xl border border-destructive/25 bg-card p-6 text-center shadow-xs sm:p-8">
          <div className="mx-auto mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-destructive/12 text-destructive">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <h2 className="mb-2 text-lg font-semibold tracking-tight text-foreground">
            Área administrativa protegida
          </h2>
          <p className="mb-6 text-sm text-muted-foreground">
            Autenticação necessária. Você precisa fazer login para acessar este recurso.
          </p>
          <Link href="/login" className={buttonVariants({ variant: "default", size: "lg" })}>
            Ir para Login
          </Link>
        </div>
      </div>
    </PageLayout>
  );
}
