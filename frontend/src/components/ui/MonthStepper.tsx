"use client";

import { Calendar, ChevronLeft, ChevronRight } from "lucide-react";

import { addMonths, formatMonthLabel } from "@/lib/period";
import { cn } from "@/lib/utils";

interface MonthStepperProps {
  month: string;
  onChange: (nextMonth: string) => void;
  className?: string;
}

export function MonthStepper({ month, onChange, className }: MonthStepperProps) {
  return (
    <div
      className={cn(
        "inline-flex items-center rounded-lg border border-border bg-card p-0.5 shadow-xs",
        className,
      )}
    >
      <button
        type="button"
        onClick={() => onChange(addMonths(month, -1))}
        aria-label="Mês anterior"
        className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <ChevronLeft aria-hidden="true" className="h-4 w-4" />
      </button>

      <span className="inline-flex min-w-[144px] items-center justify-center gap-1.5 px-2 text-xs font-semibold text-foreground">
        <Calendar aria-hidden="true" className="h-3.5 w-3.5 text-brand" />
        {formatMonthLabel(month)}
      </span>

      <button
        type="button"
        onClick={() => onChange(addMonths(month, 1))}
        aria-label="Próximo mês"
        className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <ChevronRight aria-hidden="true" className="h-4 w-4" />
      </button>
    </div>
  );
}
