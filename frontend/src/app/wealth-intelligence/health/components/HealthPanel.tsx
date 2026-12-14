import type { ReactNode } from "react";

import { SurfaceCard } from "@/components/ui/SurfaceCard";

interface HealthPanelProps {
  title: string;
  action?: ReactNode;
  help?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function HealthPanel({
  title,
  action,
  help,
  children,
  className = "",
}: HealthPanelProps) {
  return (
    <SurfaceCard as="section" className={`p-5 ${className}`}>
      <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-1.5">
          <h2 className="text-sm font-semibold tracking-tight text-foreground">{title}</h2>
          {help}
        </div>
        {action}
      </header>
      {children}
    </SurfaceCard>
  );
}
