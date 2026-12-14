import { Suspense, type ReactNode } from "react";

import { TopNav } from "@/components/layout/TopNav";
import { IntelligenceSubNav } from "@/components/wealth-intelligence/IntelligenceSubNav";

export function PageLayout({
  title,
  subtitle,
  hideTitle,
  breadcrumb,
  children,
}: {
  title?: string;
  subtitle?: string;
  hideTitle?: boolean;
  breadcrumb?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <Suspense fallback={<div aria-hidden="true" className="h-14 border-b border-border bg-card" />}>
        <TopNav />
      </Suspense>

      <section
        className={`mx-auto flex w-full max-w-[1440px] flex-1 flex-col gap-5 px-4 sm:px-6 lg:px-8 ${
          hideTitle ? "py-5 sm:py-6" : "py-5 sm:py-7"
        }`}
      >
        {!hideTitle && (
          <header className="space-y-1.5 border-b border-border-subtle pb-4">
            {breadcrumb && <div className="mb-2">{breadcrumb}</div>}
            <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-[26px]">
              {title}
            </h1>
            {subtitle ? <p className="text-sm text-muted-foreground">{subtitle}</p> : null}
          </header>
        )}

        <IntelligenceSubNav />

        <div className="min-w-0 space-y-5">{children}</div>
      </section>
    </div>
  );
}
