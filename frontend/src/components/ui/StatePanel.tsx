import type { ReactNode } from "react";
import { AlertCircle, Inbox, Loader2, Lock, MinusCircle } from "lucide-react";

import { cn } from "@/lib/utils";

export type StateKind = "loading" | "error" | "empty" | "unavailable" | "blocked";

const stateConfig: Record<
  StateKind,
  {
    icon: typeof AlertCircle;
    container: string;
    iconWrap: string;
    role: "alert" | "status";
  }
> = {
  loading: {
    icon: Loader2,
    container: "border-border bg-card",
    iconWrap: "bg-muted text-muted-foreground",
    role: "status",
  },
  error: {
    icon: AlertCircle,
    container: "border-destructive/30 bg-destructive/[0.04] dark:bg-destructive/[0.08]",
    iconWrap: "bg-destructive/12 text-destructive",
    role: "alert",
  },
  blocked: {
    icon: Lock,
    container: "border-warning/35 bg-warning/[0.06] dark:bg-warning/[0.09]",
    iconWrap: "bg-warning/15 text-warning-foreground",
    role: "alert",
  },
  empty: {
    icon: Inbox,
    container: "border-border bg-surface/60",
    iconWrap: "bg-muted text-muted-foreground",
    role: "status",
  },
  unavailable: {
    icon: MinusCircle,
    container: "border-border bg-surface/60",
    iconWrap: "bg-unavailable/15 text-unavailable-foreground",
    role: "status",
  },
};

interface StatePanelProps {
  kind: StateKind;
  title?: string;
  description: ReactNode;
  action?: ReactNode;
  footer?: ReactNode;
  className?: string;
  compact?: boolean;
}

export function StatePanel({
  kind,
  title,
  description,
  action,
  footer,
  className,
  compact = false,
}: StatePanelProps) {
  const cfg = stateConfig[kind];
  const Icon = cfg.icon;

  return (
    <div
      role={cfg.role}
      className={cn(
        "rounded-xl border text-card-foreground",
        cfg.container,
        compact ? "p-4" : "p-5 sm:p-6",
        className,
      )}
    >
      <div className="flex items-start gap-3.5">
        <span
          aria-hidden="true"
          className={cn(
            "mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg",
            cfg.iconWrap,
          )}
        >
          <Icon className={cn("h-4 w-4", kind === "loading" && "animate-spin")} />
        </span>
        <div className="min-w-0 flex-1 space-y-1.5">
          {title && <h2 className="text-sm font-semibold text-foreground">{title}</h2>}
          <p className="text-sm leading-relaxed text-foreground/90">{description}</p>
          {action && <div className="pt-2">{action}</div>}
          {footer && <div className="pt-1 text-xs text-muted-foreground">{footer}</div>}
        </div>
      </div>
    </div>
  );
}
