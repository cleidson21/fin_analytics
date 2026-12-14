"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useState, useRef, useEffect } from "react";
import { LogOut, User, ChevronDown, ShieldCheck, Menu } from "lucide-react";

import { cn } from "@/lib/utils";
import {
  buildPeriodAwareTabHref,
  getTabsForPath,
  isNavigationTabActive,
} from "@/config/navigation";
import { useAuth } from "@/contexts/AuthContext";
import { useHydrated } from "@/hooks/useHydrated";
import { ThemeSwitcher } from "@/components/ui/ThemeSwitcher";
import { getActivePrimarySectionName, useMobileNav } from "@/components/layout/AppShell";

function UserMenu() {
  const { user, logout } = useAuth();
  const hydrated = useHydrated();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", handleClick);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClick);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  if (!hydrated || !user) return null;

  const initials = (user.name || user.email || "U")
    .split(" ")
    .slice(0, 2)
    .map((w: string) => w[0])
    .join("")
    .toUpperCase();

  const firstName = (user.name || user.email || "Usuário").split(" ")[0];

  return (
    <div ref={ref} className="relative z-30">
      <button
        type="button"
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label={`Menu da conta ${firstName}`}
        onClick={() => setOpen((v) => !v)}
        className={cn(
          "flex h-9 cursor-pointer items-center gap-2 rounded-lg border pl-1.5 pr-2.5 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none",
          open
            ? "border-foreground/20 bg-accent"
            : "border-border bg-card hover:bg-accent/70",
        )}
      >
        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-brand-subtle text-[11px] font-semibold text-brand-subtle-foreground ring-1 ring-inset ring-brand/25">
          {initials}
        </span>
        <span className="hidden text-xs font-medium text-foreground sm:block">{firstName}</span>
        <ChevronDown
          aria-hidden="true"
          className={cn(
            "h-3.5 w-3.5 text-muted-foreground transition-transform duration-150 motion-reduce:transition-none",
            open && "rotate-180",
          )}
        />
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 top-full mt-2 w-60 overflow-hidden rounded-xl border border-border bg-popover text-popover-foreground shadow-md"
        >
          <div className="flex items-center gap-3 border-b border-border px-3.5 py-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-subtle text-xs font-semibold text-brand-subtle-foreground ring-1 ring-inset ring-brand/25">
              {initials}
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-foreground">
                {user.name || "Usuário"}
              </p>
              <p className="truncate text-xs text-muted-foreground">{user.email}</p>
            </div>
          </div>

          <div className="border-b border-border px-3.5 py-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-brand/25 bg-brand-subtle px-2.5 py-0.5 text-[11px] font-semibold text-brand-subtle-foreground">
              <ShieldCheck aria-hidden="true" className="h-3 w-3" />
              {user.role}
            </span>
          </div>

          <div className="p-1.5">
            <Link
              href="/profile"
              role="menuitem"
              onClick={() => setOpen(false)}
              className="flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm text-foreground/90 transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <User aria-hidden="true" className="h-4 w-4 text-muted-foreground" />
              Meu perfil
            </Link>
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                logout();
              }}
              className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm text-destructive transition-colors hover:bg-destructive/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-destructive"
            >
              <LogOut aria-hidden="true" className="h-4 w-4" />
              Sair da conta
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export function TopNav() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const { isOpen, toggle } = useMobileNav();
  const activeTabRef = useRef<HTMLAnchorElement | null>(null);

  useEffect(() => {
    activeTabRef.current?.scrollIntoView?.({ inline: "center", block: "nearest" });
  }, [pathname]);

  const tabs = getTabsForPath(pathname);
  if (!tabs) {
    return null;
  }

  const tabHrefs = tabs.map((candidate) => candidate.href);
  const primarySectionName = getActivePrimarySectionName(pathname);

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-card/90 backdrop-blur-md">
      {/* Row 1 on mobile/tablet (<lg): Menu trigger + Brand/Section + Utility controls */}
      <div className="flex h-13 items-center justify-between gap-2 border-b border-border-subtle px-3.5 sm:px-5 lg:hidden">
        <div className="flex min-w-0 items-center gap-2.5">
          <button
            type="button"
            onClick={toggle}
            aria-label="Abrir menu de navegação"
            aria-expanded={isOpen}
            aria-controls="mobile-navigation-drawer"
            className="inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-lg border border-border bg-surface text-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Menu aria-hidden="true" className="h-4 w-4" />
          </button>

          <Link
            href="/"
            className="flex min-w-0 items-center gap-2 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Image
              src="/logo.jpg"
              alt="FinAnalytics"
              width={26}
              height={26}
              className="shrink-0 rounded-md ring-1 ring-border"
            />
            <div className="flex min-w-0 flex-col leading-tight">
              <span className="truncate text-xs font-semibold text-foreground">
                FinAnalytics
              </span>
              <span className="truncate text-[10px] font-medium text-muted-foreground">
                {primarySectionName}
              </span>
            </div>
          </Link>
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          <ThemeSwitcher compact />
          <UserMenu />
        </div>
      </div>

      {/* Desktop unified single-row topbar + Mobile single-line scrollable section tabs */}
      <div className="mx-auto flex w-full max-w-[1440px] items-center justify-between gap-4 px-3.5 sm:px-5 lg:h-14 lg:px-8">
        <nav
          aria-label="Navegação da seção"
          className="no-scrollbar flex min-w-0 flex-1 flex-nowrap items-center gap-1 overflow-x-auto py-1.5 lg:py-0"
        >
          {tabs.map((tab) => {
            const isActive = isNavigationTabActive(pathname, tab.href, tabHrefs);
            const Icon = tab.icon;

            return (
              <Link
                key={tab.name}
                ref={isActive ? activeTabRef : undefined}
                href={buildPeriodAwareTabHref(pathname, tab.href, searchParams)}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "relative inline-flex h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg px-2.5 text-[13px] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transition-none lg:h-9",
                  isActive
                    ? "bg-accent font-semibold text-foreground"
                    : "font-medium text-muted-foreground hover:bg-muted/60 hover:text-foreground",
                )}
              >
                <Icon
                  aria-hidden="true"
                  className={cn(
                    "h-3.5 w-3.5 shrink-0",
                    isActive ? "text-brand" : "text-muted-foreground/80",
                  )}
                />
                <span>{tab.name}</span>
                {isActive && (
                  <span
                    aria-hidden="true"
                    className="absolute inset-x-2.5 -bottom-[11px] hidden h-[2px] rounded-full bg-brand lg:block"
                  />
                )}
              </Link>
            );
          })}
        </nav>

        {/* Desktop utility controls */}
        <div className="hidden shrink-0 items-center gap-2.5 border-l border-border pl-3 lg:flex">
          <ThemeSwitcher compact />
          <UserMenu />
        </div>
      </div>
    </header>
  );
}
