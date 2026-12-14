import React from "react";
import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";

import { cn } from "@/lib/utils";

interface DeltaBadgeProps {
  value: number;
  invertido?: boolean;
  className?: string;
}

export function DeltaBadge({ value, invertido = false, className }: DeltaBadgeProps) {
  if (value === 0) {
    return (
      <span
        className={cn(
          "financial-figure inline-flex items-center gap-1 rounded-full border border-border bg-muted/65 px-2 py-0.5 text-[11px] font-semibold text-muted-foreground",
          className,
        )}
      >
        <Minus aria-hidden="true" className="h-3 w-3" />
        0.0%
      </span>
    );
  }

  const formattedValue = value > 0 ? `+${value.toFixed(1)}%` : `${value.toFixed(1)}%`;
  const isPositiveSemantic = invertido ? value < 0 : value > 0;
  const DirectionIcon = value > 0 ? ArrowUpRight : ArrowDownRight;

  const toneClass = isPositiveSemantic
    ? "border-financial-positive/25 bg-financial-positive/10 text-financial-positive"
    : "border-financial-negative/25 bg-financial-negative/10 text-financial-negative";

  return (
    <span
      className={cn(
        "financial-figure inline-flex items-center gap-0.5 rounded-full border px-2 py-0.5 text-[11px] font-semibold",
        toneClass,
        className,
      )}
    >
      <DirectionIcon aria-hidden="true" className="h-3 w-3" />
      {formattedValue}
    </span>
  );
}
