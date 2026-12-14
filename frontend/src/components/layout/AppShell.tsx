"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { X } from "lucide-react";

import { cn } from "@/lib/utils";
import {
  getTabsForPath,
  isNavigationTabActive,
  isSidebarNavigationActive,
  SECONDARY_NAV,
  SIDEBAR_NAV,
} from "@/config/navigation";

type MobileNavContextValue = {
  isOpen: boolean;
  open: () => void;
  close: () => void;
  toggle: () => void;
};

const MobileNavContext = createContext<MobileNavContextValue>({
  isOpen: false,
  open: () => {},
  close: () => {},
  toggle: () => {},
});

export function useMobileNav() {
  return useContext(MobileNavContext);
}

export function getActivePrimarySectionName(pathname: string): string {
  const primary = SIDEBAR_NAV.find((item) => isSidebarNavigationActive(pathname, item.href));
  if (primary) return primary.name;
  if (
    pathname.startsWith("/settings") ||
    pathname.startsWith("/accounts") ||
    pathname.startsWith("/profile")
  ) {
    return "Configurações";
  }
  return "Controle Financeiro";
}

function BrandLockup({ compact = false, onNavigate }: { compact?: boolean; onNavigate?: () => void }) {
  return (
    <Link
      href="/"
      onClick={onNavigate}
      className="group inline-flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring"
    >
      <Image
        src="/logo.jpg"
        alt="FinAnalytics"
        width={compact ? 30 : 36}
        height={compact ? 30 : 36}
        priority
        className="shrink-0 rounded-lg ring-1 ring-border transition-transform group-hover:scale-[1.03] motion-reduce:transition-none"
      />
      <div className="flex flex-col leading-none">
        <span
          className={cn(
            "font-semibold tracking-tight text-foreground",
            compact ? "text-sm" : "text-[15px]",
          )}
        >
          FinAnalytics
        </span>
        <span className="mt-0.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-brand">
          Wealth OS
        </span>
      </div>
    </Link>
  );
}

function SidebarNavList({
  pathname,
  onNavigate,
  includeCurrentSectionTabs = false,
}: {
  pathname: string;
  onNavigate?: () => void;
  includeCurrentSectionTabs?: boolean;
}) {
  const sectionTabs = includeCurrentSectionTabs ? getTabsForPath(pathname) : null;
  const tabHrefs = sectionTabs ? sectionTabs.map((tab) => tab.href) : [];

  return (
    <nav aria-label="Navegação principal" className="flex flex-1 flex-col gap-6 overflow-y-auto">
      <div>
        <p className="mb-2 px-2.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">
          Plataforma
        </p>
        <div className="space-y-0.5">
          {SIDEBAR_NAV.map((item) => {
            const isActive = isSidebarNavigationActive(pathname, item.href);

            return (
              <Link
                key={item.name}
                href={item.href}
                onClick={onNavigate}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "group relative flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13.5px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring motion-reduce:transition-none",
                  isActive
                    ? "bg-brand-subtle text-brand-subtle-foreground font-semibold"
                    : "text-sidebar-foreground/80 hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
                )}
              >
                {isActive && (
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-brand"
                  />
                )}
                <item.icon
                  aria-hidden="true"
                  className={cn(
                    "h-4 w-4 shrink-0 transition-colors",
                    isActive
                      ? "text-brand"
                      : "text-muted-foreground group-hover:text-sidebar-accent-foreground",
                  )}
                />
                <span className="truncate">{item.name}</span>
              </Link>
            );
          })}
        </div>
      </div>

      {sectionTabs && sectionTabs.length > 0 && (
        <div>
          <p className="mb-2 px-2.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">
            {getActivePrimarySectionName(pathname)}
          </p>
          <div className="space-y-0.5">
            {sectionTabs.map((tab) => {
              const active = isNavigationTabActive(pathname, tab.href, tabHrefs);
              return (
                <Link
                  key={tab.href}
                  href={tab.href}
                  onClick={onNavigate}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring",
                    active
                      ? "bg-sidebar-accent font-semibold text-sidebar-accent-foreground"
                      : "text-muted-foreground hover:bg-sidebar-accent/70 hover:text-sidebar-accent-foreground",
                  )}
                >
                  <tab.icon aria-hidden="true" className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">{tab.name}</span>
                </Link>
              );
            })}
          </div>
        </div>
      )}

      <div>
        <p className="mb-2 px-2.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">
          Sistema
        </p>
        <div className="space-y-0.5">
          {SECONDARY_NAV.map((item) => {
            const isActive =
              item.href === "/settings"
                ? pathname.startsWith("/settings") ||
                  pathname.startsWith("/accounts") ||
                  pathname.startsWith("/profile")
                : pathname === item.href;

            return (
              <Link
                key={item.name}
                href={item.href}
                onClick={onNavigate}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "group relative flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13.5px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring motion-reduce:transition-none",
                  isActive
                    ? "bg-sidebar-accent font-semibold text-sidebar-accent-foreground"
                    : "text-sidebar-foreground/80 hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
                )}
              >
                {isActive && (
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-brand"
                  />
                )}
                <item.icon
                  aria-hidden="true"
                  className={cn(
                    "h-4 w-4 shrink-0",
                    isActive
                      ? "text-foreground"
                      : "text-muted-foreground group-hover:text-sidebar-accent-foreground",
                  )}
                />
                <span className="truncate">{item.name}</span>
              </Link>
            );
          })}
        </div>
      </div>
    </nav>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const isLoginPage = pathname === "/login";
  const [mobileOpen, setMobileOpen] = useState(false);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  const open = useCallback(() => setMobileOpen(true), []);
  const close = useCallback(() => setMobileOpen(false), []);
  const toggle = useCallback(() => setMobileOpen((prev) => !prev), []);

  // Close mobile drawer on route change
  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  // Escape key & body scroll lock while mobile drawer is open
  useEffect(() => {
    if (!mobileOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeBtnRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileOpen(false);
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [mobileOpen]);

  if (isLoginPage) {
    return <>{children}</>;
  }

  return (
    <MobileNavContext.Provider value={{ isOpen: mobileOpen, open, close, toggle }}>
      <div className="min-h-screen bg-background text-foreground">
        <div className="flex min-h-screen">
          {/* Desktop persistent sidebar */}
          <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-sidebar-border bg-sidebar px-4 py-5 text-sidebar-foreground lg:flex">
            <div className="mb-7 px-1">
              <BrandLockup />
            </div>

            <SidebarNavList pathname={pathname} />

            <div className="mt-4 border-t border-sidebar-border pt-3.5 px-2">
              <p className="text-[11px] font-medium text-muted-foreground">
                Motor Financeiro Privado
              </p>
              <p className="mt-0.5 text-[10px] text-muted-foreground/75">
                Dados governados · Local-first
              </p>
            </div>
          </aside>

          {/* Mobile / Tablet Navigation Drawer */}
          {mobileOpen && (
            <div className="fixed inset-0 z-50 lg:hidden">
              <div
                aria-hidden="true"
                onClick={close}
                className="fixed inset-0 bg-black/50 backdrop-blur-[2px] animate-in fade-in duration-150"
              />
              <div
                id="mobile-navigation-drawer"
                role="dialog"
                aria-modal="true"
                aria-label="Navegação principal"
                className="fixed inset-y-0 left-0 flex w-[min(86vw,310px)] flex-col border-r border-sidebar-border bg-sidebar px-4 py-4 text-sidebar-foreground shadow-md animate-in slide-in-from-left duration-200"
              >
                <div className="mb-5 flex items-center justify-between gap-2 border-b border-sidebar-border pb-3.5">
                  <BrandLockup compact onNavigate={close} />
                  <button
                    ref={closeBtnRef}
                    type="button"
                    onClick={close}
                    aria-label="Fechar menu de navegação"
                    className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border bg-card text-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                <SidebarNavList
                  pathname={pathname}
                  onNavigate={close}
                  includeCurrentSectionTabs={true}
                />

                <div className="mt-4 border-t border-sidebar-border pt-3 px-2">
                  <p className="text-[11px] text-muted-foreground">
                    Motor Financeiro Privado
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Main column — overflow-x-clip keeps sticky headers working while preventing horizontal leak */}
          <main className="flex min-w-0 flex-1 flex-col overflow-x-clip">{children}</main>
        </div>
      </div>
    </MobileNavContext.Provider>
  );
}
