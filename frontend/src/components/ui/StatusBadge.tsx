import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type StatusTone =
  | "positive"
  | "negative"
  | "warning"
  | "info"
  | "neutral"
  | "unavailable"
  | "brand";

const toneStyles: Record<StatusTone, string> = {
  positive:
    "border-success/30 bg-success/10 text-success-foreground dark:border-success/25 dark:bg-success/15",
  negative:
    "border-destructive/30 bg-destructive/10 text-destructive dark:border-destructive/30 dark:bg-destructive/15",
  warning:
    "border-warning/35 bg-warning/12 text-warning-foreground dark:border-warning/30 dark:bg-warning/15",
  info: "border-info/30 bg-info/10 text-info-foreground dark:border-info/25 dark:bg-info/15",
  neutral: "border-border bg-muted/65 text-muted-foreground",
  unavailable:
    "border-unavailable/30 bg-unavailable/10 text-unavailable-foreground",
  brand:
    "border-brand/30 bg-brand-subtle text-brand-subtle-foreground",
};

interface StatusBadgeProps {
  tone?: StatusTone;
  children: ReactNode;
  className?: string;
  dot?: boolean;
}

export function StatusBadge({
  tone = "neutral",
  children,
  className,
  dot = false,
}: StatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-semibold tracking-wide whitespace-nowrap",
        toneStyles[tone],
        className,
      )}
    >
      {dot && <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current opacity-85" />}
      {children}
    </span>
  );
}
