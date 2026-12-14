import {
  BarChart3,
  Building2,
  Compass,
  HeartPulse,
  LayoutDashboard,
  LineChart,
  Receipt,
  Repeat2,
  Settings,
  Target,
  Upload,
  ShieldCheck,
  History,
  UserCircle,
  Wallet,
} from "lucide-react";

type SearchParamsLike = {
  get(name: string): string | null;
  toString(): string;
};

// GOVERNANCE_TABS removido pois os sub-módulos ganharam rotas próprias

export const SIDEBAR_NAV = [
  { name: "Controle Financeiro", href: "/", icon: LayoutDashboard },
  { name: "Investimentos", href: "/wealth", icon: LineChart },
  { name: "Inteligência Patrimonial", href: "/wealth-intelligence", icon: Target },
  { name: "Governança", href: "/governance", icon: ShieldCheck },
] as const;

export const SECONDARY_NAV = [{ name: "Configurações", href: "/settings", icon: Settings }] as const;

export const SECTION_TABS = {
  dashboard: [
    { name: "Visão Geral", href: "/", icon: LayoutDashboard },
    { name: "Transações", href: "/transactions", icon: Receipt },
    { name: "Orçamento", href: "/budget", icon: Wallet },
    { name: "Compromissos", href: "/recurring-expenses", icon: Repeat2 },
  ],
  wealth: [
    { name: "Carteira", href: "/wealth", icon: Wallet },
    { name: "Evolução", href: "/wealth/evolution", icon: LineChart },
    { name: "Proventos", href: "/wealth/dividends", icon: BarChart3 },
    { name: "Mercado", href: "/wealth/market", icon: Compass },
  ],
  governance: [
    { name: "Visão Geral", href: "/governance", icon: LayoutDashboard },
    { name: "Importações", href: "/governance/imports", icon: Upload },
    { name: "Revisão", href: "/governance/classify", icon: ShieldCheck },
    { name: "Qualidade & Auditoria", href: "/governance/quality", icon: History },
  ],
  settings: [
    { name: "Geral", href: "/settings", icon: Settings },
    { name: "Perfil", href: "/profile", icon: UserCircle },
    { name: "Contas", href: "/accounts", icon: Building2 },
  ],
  wealthIntelligence: [
    { name: "Diagnóstico", href: "/wealth-intelligence", icon: HeartPulse },
    { name: "Metas", href: "/wealth-intelligence/goals", icon: Target },
    { name: "Planejamento", href: "/wealth-intelligence/planning", icon: LineChart },
    { name: "Central", href: "/wealth-intelligence/insights", icon: Compass },
  ],
} as const;

export function getTabsForPath(pathname: string) {
  if (pathname.startsWith("/wealth-intelligence") || pathname.startsWith("/goals")) return SECTION_TABS.wealthIntelligence;
  if (pathname.startsWith("/wealth")) return SECTION_TABS.wealth;
  if (pathname.startsWith("/governance")) return SECTION_TABS.governance;
  if (pathname.startsWith("/settings") || pathname.startsWith("/accounts") || pathname.startsWith("/profile")) return SECTION_TABS.settings;

  // /cashflow e /transactions compartilham as tabs de Controle Financeiro
  return SECTION_TABS.dashboard;
}

export function isSidebarNavigationActive(pathname: string, href: string): boolean {
  if (href === "/") {
    return (
      pathname === "/" ||
      pathname.startsWith("/transactions") ||
      pathname.startsWith("/categories") ||
      pathname.startsWith("/installments") ||
      pathname.startsWith("/budget") ||
      pathname.startsWith("/recurring-expenses")
    );
  }
  if (href === "/governance") return pathname.startsWith("/governance");
  if (href === "/wealth-intelligence") {
    return pathname.startsWith("/wealth-intelligence") || pathname.startsWith("/goals");
  }
  if (href === "/wealth") return pathname === "/wealth" || pathname.startsWith("/wealth/");
  return pathname === href || pathname.startsWith(`${href}/`);
}

function resolveParentTabPath(pathname: string): string {
  if (pathname.startsWith("/categories")) return "/budget";
  if (pathname.startsWith("/installments")) return "/recurring-expenses";
  if (
    pathname.startsWith("/wealth/patrimonio") ||
    pathname.startsWith("/wealth/allocation") ||
    pathname.startsWith("/wealth/asset") ||
    pathname.startsWith("/wealth/positions") ||
    pathname.startsWith("/wealth/performance")
  ) {
    return "/wealth";
  }
  if (
    pathname.startsWith("/wealth/watchlist") ||
    pathname.startsWith("/wealth/explore") ||
    pathname.startsWith("/wealth/monitor")
  ) {
    return "/wealth/market";
  }
  if (
    pathname.startsWith("/governance/reconciliation") ||
    pathname === "/governance/data" ||
    pathname.startsWith("/governance/data/")
  ) {
    return "/governance/classify";
  }
  if (
    pathname.startsWith("/governance/audit") ||
    pathname.startsWith("/governance/database") ||
    pathname.startsWith("/governance/learning")
  ) {
    return "/governance/quality";
  }
  if (
    pathname.startsWith("/wealth-intelligence/health") ||
    pathname.startsWith("/wealth-intelligence/position")
  ) {
    return "/wealth-intelligence";
  }
  if (pathname.startsWith("/wealth-intelligence/fire")) {
    return "/wealth-intelligence/planning";
  }
  return pathname;
}

export function isNavigationTabActive(
  pathname: string,
  href: string,
  tabHrefs: readonly string[],
): boolean {
  const activePath = resolveParentTabPath(pathname);

  if (activePath.startsWith("/goals") && href === "/wealth-intelligence/goals") return true;

  if (activePath === href) return true;

  const exactTabExists = tabHrefs.includes(activePath);
  if (exactTabExists) return false;

  const isSectionBase =
    href === "/" || href === "/wealth" || href === "/governance" || href === "/wealth-intelligence";
  const hasMoreSpecificMatch = tabHrefs.some(
    (candidate) =>
      candidate !== href &&
      candidate !== "/" &&
      activePath.startsWith(`${candidate}/`),
  );

  if (isSectionBase) {
    const insideSection = href === "/" ? activePath.startsWith("/") : activePath.startsWith(`${href}/`);
    return insideSection && !hasMoreSpecificMatch;
  }

  return activePath.startsWith(`${href}/`);
}

export function buildHrefWithSearchParams(pathname: string, searchParams: SearchParamsLike) {
  const queryString = searchParams.toString();
  return queryString ? `${pathname}?${queryString}` : pathname;
}

const MONTH_PATTERN = /^\d{4}-\d{2}$/;

export function buildPeriodAwareTabHref(
  currentPathname: string,
  targetHref: string,
  searchParams: SearchParamsLike,
): string {
  const wealthHealthPeriodRoutes = new Set([
    "/wealth-intelligence",
    "/wealth-intelligence/health",
  ]);
  if (wealthHealthPeriodRoutes.has(currentPathname) && wealthHealthPeriodRoutes.has(targetHref)) {
    return buildHrefWithSearchParams(targetHref, searchParams);
  }

  const controleMonthRoutes = new Set(["/", "/budget", "/categories"]);
  if (controleMonthRoutes.has(currentPathname) && controleMonthRoutes.has(targetHref)) {
    const month = searchParams.get("month");
    if (month && MONTH_PATTERN.test(month)) {
      return `${targetHref}?month=${encodeURIComponent(month)}`;
    }
  }

  return targetHref;
}
