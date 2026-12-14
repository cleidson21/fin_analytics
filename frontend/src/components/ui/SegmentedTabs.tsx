"use client";

import Link from "next/link";
import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

export interface SegmentedTabOption {
  id: string;
  label: string;
  count?: number;
  icon?: LucideIcon;
  href?: string;
}

interface SegmentedTabsProps {
  items: SegmentedTabOption[];
  activeId: string;
  onChange?: (id: string) => void;
  ariaLabel?: string;
  className?: string;
}

export function SegmentedTabs({
  items,
  activeId,
  onChange,
  ariaLabel,
  className,
}: SegmentedTabsProps) {
  return (
    <div
      role={items.some((item) => item.href) ? undefined : "tablist"}
      aria-label={ariaLabel}
      className={cn(
        "inline-flex max-w-full flex-wrap items-center gap-0.5 rounded-lg border border-border bg-surface p-0.5",
        className,
      )}
    >
      {items.map((item) => {
        const active = item.id === activeId;
        const Icon = item.icon;
        const baseClasses = cn(
          "inline-flex h-8 cursor-pointer items-center gap-1.5 whitespace-nowrap rounded-md px-3 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none",
          active
            ? "bg-card font-semibold text-foreground shadow-xs ring-1 ring-border"
            : "text-muted-foreground hover:text-foreground",
        );

        const content = (
          <>
            {Icon && (
              <Icon
                aria-hidden="true"
                className={cn("h-3.5 w-3.5 shrink-0", active ? "text-brand" : "text-muted-foreground")}
              />
            )}
            <span>{item.label}</span>
            {typeof item.count === "number" && (
              <span
                className={cn(
                  "financial-figure rounded-full px-1.5 py-0.2 text-[10px] font-semibold",
                  active
                    ? "bg-brand-subtle text-brand-subtle-foreground"
                    : "bg-muted text-muted-foreground",
                )}
              >
                {item.count}
              </span>
            )}
          </>
        );

        if (item.href) {
          return (
            <Link
              key={item.id}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={baseClasses}
            >
              {content}
            </Link>
          );
        }

        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange?.(item.id)}
            className={baseClasses}
          >
            {content}
          </button>
        );
      })}
    </div>
  );
}
