import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

interface FinancialKpiCardProps {
  label: string;
  value: ReactNode;
  valueClassName?: string;
  note?: ReactNode;
  badge?: ReactNode;
  icon?: LucideIcon;
  iconClassName?: string;
  loading?: boolean;
  unavailable?: boolean;
  className?: string;
}

export function FinancialKpiCard({
  label,
  value,
  valueClassName,
  note,
  badge,
  icon: Icon,
  iconClassName,
  loading = false,
  unavailable = false,
  className,
}: FinancialKpiCardProps) {
  return (
    <article
      className={cn(
        "min-w-0 rounded-xl border border-border bg-card p-4 shadow-xs transition-colors sm:p-5",
        className,
      )}
    >
      {loading ? (
        <div className="space-y-3" aria-busy="true">
          <div className="h-3.5 w-24 animate-pulse rounded bg-muted motion-reduce:animate-none" />
          <div className="h-7 w-36 animate-pulse rounded bg-muted motion-reduce:animate-none" />
          <div className="h-4 w-20 animate-pulse rounded bg-muted motion-reduce:animate-none" />
        </div>
      ) : (
        <>
          <div className="flex items-center justify-between gap-2">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              {label}
            </p>
            {Icon && (
              <span
                className={cn(
                  "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-border-subtle bg-surface text-muted-foreground",
                  iconClassName,
                )}
              >
                <Icon aria-hidden="true" className="h-3.5 w-3.5" />
              </span>
            )}
          </div>

          <p
            className={cn(
              "financial-figure mt-2.5 text-2xl font-semibold tracking-tight",
              unavailable ? "text-unavailable-foreground font-medium text-lg" : "text-foreground",
              valueClassName,
            )}
          >
            {value}
          </p>

          {(note || badge) && (
            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
              {badge && <div>{badge}</div>}
              {note && <p className="text-xs text-muted-foreground">{note}</p>}
            </div>
          )}
        </>
      )}
    </article>
  );
}
