import type { ComponentPropsWithoutRef, ReactNode } from "react";

import { cn } from "@/lib/utils";

type SurfaceTone = "default" | "subtle" | "accent";

interface SurfaceCardProps extends ComponentPropsWithoutRef<"section"> {
  tone?: SurfaceTone;
  interactive?: boolean;
  as?: "section" | "article" | "div";
}

const toneClasses: Record<SurfaceTone, string> = {
  default: "bg-card border-border shadow-xs",
  subtle: "bg-surface border-border-subtle",
  accent: "bg-card border-border border-l-2 border-l-brand shadow-xs",
};

export function SurfaceCard({
  as = "section",
  tone = "default",
  interactive = false,
  className,
  children,
  ...props
}: SurfaceCardProps) {
  const Comp = as;
  return (
    <Comp
      className={cn(
        "min-w-0 rounded-xl border text-card-foreground transition-colors motion-reduce:transition-none",
        toneClasses[tone],
        interactive && "hover:border-foreground/20 hover:bg-surface-raised/60",
        className,
      )}
      {...props}
    >
      {children}
    </Comp>
  );
}

export function SurfaceCardHeader({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={cn("flex items-start justify-between gap-3 px-4 pt-4 sm:px-5 sm:pt-5", className)}>
      {children}
    </div>
  );
}

export function SurfaceCardEyebrow({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <p
      className={cn(
        "text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground",
        className,
      )}
    >
      {children}
    </p>
  );
}

export function SurfaceCardTitle({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <h2 className={cn("text-sm font-semibold tracking-tight text-foreground", className)}>
      {children}
    </h2>
  );
}

export function SurfaceCardContent({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return <div className={cn("px-4 pb-4 pt-3 sm:px-5 sm:pb-5", className)}>{children}</div>;
}
