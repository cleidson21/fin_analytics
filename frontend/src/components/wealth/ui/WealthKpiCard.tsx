import { cn } from "@/lib/utils";
import { LucideIcon } from "lucide-react";
import { ReactNode } from "react";

interface WealthKpiCardProps {
  title: string;
  value: string | ReactNode;
  icon: LucideIcon;
  iconBgColor?: string;
  iconColor?: string;
  sub?: ReactNode;
  subType?: "badge" | "text";
  subColor?: "positive" | "negative" | "neutral";
  className?: string;
}

export function WealthKpiCard({
  title,
  value,
  icon: Icon,
  iconBgColor = "bg-surface",
  iconColor = "text-foreground",
  sub,
  subType = "text",
  subColor = "neutral",
  className,
}: WealthKpiCardProps) {
  const badgeColors = {
    positive: "border-success/25 bg-success/10 text-success-foreground",
    negative: "border-destructive/25 bg-destructive/10 text-destructive",
    neutral: "border-border bg-muted text-muted-foreground",
  };

  const badge = badgeColors[subColor];

  return (
    <div
      className={cn(
        "group relative flex h-full min-w-0 flex-col rounded-xl border border-border bg-card p-4 text-card-foreground shadow-xs transition-colors duration-150 hover:border-foreground/20 motion-reduce:transition-none sm:p-5",
        className,
      )}
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 className="text-[11px] font-semibold uppercase tracking-[0.11em] text-muted-foreground">
          {title}
        </h3>
        <div
          className={cn(
            "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-border-subtle",
            iconBgColor,
          )}
        >
          <Icon size={16} className={iconColor} />
        </div>
      </div>

      <div className="financial-figure mb-1.5 text-xl font-semibold leading-snug tracking-tight text-foreground">
        {value}
      </div>

      {sub && (
        <div>
          {subType === "badge" ? (
            <span
              className={cn(
                "inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold",
                badge,
              )}
            >
              {sub}
            </span>
          ) : (
            <div className="text-xs text-muted-foreground">{sub}</div>
          )}
        </div>
      )}
    </div>
  );
}
