"use client";

import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { CircleHelp, Info, X } from "lucide-react";
import { Popover } from "radix-ui";

import { cn } from "@/lib/utils";

export interface ContextualHelpProps {
  /** Accessible button label describing what this help explains. */
  label: string;
  /** Optional short heading shown inside the popover. */
  title?: string;
  /** Main explanation content. Keep concise; use paragraphs or lists for popover mode. */
  children: ReactNode;
  /** Optional discrete technical reference code (kept out of main UI). */
  technicalNote?: string;
  /** "tooltip" enables hover + focus + click for brief help; "popover" opens on click/keyboard with close button. */
  variant?: "tooltip" | "popover";
  /** "help" renders CircleHelp (concept/definition); "info" renders Info (provenance/limitations). */
  icon?: "help" | "info";
  side?: "top" | "right" | "bottom" | "left";
  align?: "start" | "center" | "end";
  className?: string;
}

export function ContextualHelp({
  label,
  title,
  children,
  technicalNote,
  variant = "popover",
  icon = "help",
  side = "bottom",
  align = "center",
  className,
}: ContextualHelpProps) {
  const [open, setOpen] = useState(false);
  const closeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const contentId = useId();
  const Icon = icon === "info" ? Info : CircleHelp;

  const clearTimer = () => {
    if (closeTimerRef.current) {
      clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
  };

  useEffect(() => clearTimer, []);

  const handlePointerEnter = (event: React.PointerEvent) => {
    if (variant !== "tooltip" || event.pointerType !== "mouse") return;
    clearTimer();
    setOpen(true);
  };

  const handlePointerLeave = (event: React.PointerEvent) => {
    if (variant !== "tooltip" || event.pointerType !== "mouse") return;
    clearTimer();
    closeTimerRef.current = setTimeout(() => setOpen(false), 140);
  };

  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger asChild>
        <button
          type="button"
          aria-label={label}
          aria-expanded={open}
          aria-controls={open ? contentId : undefined}
          onPointerEnter={handlePointerEnter}
          onPointerLeave={handlePointerLeave}
          onFocus={() => {
            if (variant === "tooltip") setOpen(true);
          }}
          onBlur={(event) => {
            if (variant === "tooltip" && !event.currentTarget.contains(event.relatedTarget as Node | null)) {
              setOpen(false);
            }
          }}
          className={cn(
            "inline-flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            className,
          )}
        >
          <Icon className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </Popover.Trigger>

      <Popover.Portal>
        <Popover.Content
          id={contentId}
          side={side}
          align={align}
          sideOffset={6}
          collisionPadding={12}
          onPointerEnter={handlePointerEnter}
          onPointerLeave={handlePointerLeave}
          onOpenAutoFocus={(event) => {
            if (variant === "tooltip") event.preventDefault();
          }}
          className={cn(
            "z-50 rounded-xl border border-border bg-popover text-popover-foreground shadow-md outline-none animate-in fade-in-0 zoom-in-95 duration-150 motion-reduce:animate-none",
            variant === "tooltip" ? "max-w-[260px] px-3 py-2.5 text-xs" : "w-80 max-w-[calc(100vw-24px)] p-4 text-xs",
          )}
        >
          {(title || variant === "popover") && (
            <div className="mb-1.5 flex items-start justify-between gap-2">
              {title ? (
                <p className="text-xs font-semibold text-foreground">{title}</p>
              ) : (
                <span className="sr-only">{label}</span>
              )}
              {variant === "popover" && (
                <Popover.Close
                  aria-label="Fechar ajuda"
                  className="-mr-1 -mt-1 inline-flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                </Popover.Close>
              )}
            </div>
          )}

          <div className="space-y-1.5 leading-relaxed text-muted-foreground">{children}</div>

          {technicalNote && (
            <p className="mt-2.5 border-t border-border-subtle pt-2 font-mono text-[10px] text-muted-foreground/80 break-all">
              {technicalNote}
            </p>
          )}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
