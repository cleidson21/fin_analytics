import { describe, expect, it } from "vitest";

import {
  SECTION_TABS,
  SIDEBAR_NAV,
  buildPeriodAwareTabHref,
  getTabsForPath,
  isNavigationTabActive,
  isSidebarNavigationActive,
} from "./navigation";

const wealthHrefs = SECTION_TABS.wealthIntelligence.map((tab) => tab.href);

describe("Inteligência Patrimonial navigation", () => {
  it("defines the 4-pillar hierarchy and canonical Goals route", () => {
    expect(SECTION_TABS.wealthIntelligence.map(({ name, href }) => ({ name, href }))).toEqual([
      { name: "Diagnóstico", href: "/wealth-intelligence" },
      { name: "Metas", href: "/wealth-intelligence/goals" },
      { name: "Planejamento", href: "/wealth-intelligence/planning" },
      { name: "Central", href: "/wealth-intelligence/insights" },
    ]);
  });

  it.each([
    ["/wealth-intelligence", "/wealth-intelligence"],
    ["/wealth-intelligence/health", "/wealth-intelligence"],
    ["/wealth-intelligence/position", "/wealth-intelligence"],
    ["/wealth-intelligence/goals", "/wealth-intelligence/goals"],
    ["/wealth-intelligence/planning", "/wealth-intelligence/planning"],
    ["/wealth-intelligence/fire", "/wealth-intelligence/planning"],
    ["/wealth-intelligence/insights", "/wealth-intelligence/insights"],
  ])("activates only the expected pillar tab for %s", (pathname, expected) => {
    expect(getTabsForPath(pathname)).toBe(SECTION_TABS.wealthIntelligence);
    const active = wealthHrefs.filter((href) => isNavigationTabActive(pathname, href, wealthHrefs));
    expect(active).toEqual([expected]);
  });

  it.each([
    "/wealth-intelligence",
    "/wealth-intelligence/insights",
    "/wealth-intelligence/position",
    "/wealth-intelligence/goals",
    "/wealth-intelligence/health",
    "/wealth-intelligence/planning",
    "/wealth-intelligence/fire",
    "/goals",
  ])("keeps only Inteligência Patrimonial active in the sidebar for %s", (pathname) => {
    const active = SIDEBAR_NAV.filter((item) =>
      isSidebarNavigationActive(pathname, item.href),
    ).map((item) => item.name);
    expect(active).toEqual(["Inteligência Patrimonial"]);
  });

  it("maps the legacy route to the canonical Goals tab while the redirect resolves", () => {
    const active = wealthHrefs.filter((href) => isNavigationTabActive("/goals", href, wealthHrefs));
    expect(active).toEqual(["/wealth-intelligence/goals"]);
  });

  it("preserves the current query only between Wealth Home and Health", () => {
    const params = new URLSearchParams("month=2026-09&view=compact");
    expect(
      buildPeriodAwareTabHref(
        "/wealth-intelligence",
        "/wealth-intelligence/health",
        params,
      ),
    ).toBe("/wealth-intelligence/health?month=2026-09&view=compact");
    expect(
      buildPeriodAwareTabHref(
        "/wealth-intelligence/health",
        "/wealth-intelligence",
        params,
      ),
    ).toBe("/wealth-intelligence?month=2026-09&view=compact");
    expect(
      buildPeriodAwareTabHref(
        "/wealth-intelligence",
        "/wealth-intelligence/goals",
        params,
      ),
    ).toBe("/wealth-intelligence/goals");
  });
});

describe("Controle Financeiro 4-pillar navigation", () => {
  const dashboardHrefs = SECTION_TABS.dashboard.map((tab) => tab.href);

  it("exposes the 4 consolidated Controle Financeiro pillars", () => {
    expect(SECTION_TABS.dashboard.map(({ name, href }) => ({ name, href }))).toEqual([
      { name: "Visão Geral", href: "/" },
      { name: "Transações", href: "/transactions" },
      { name: "Orçamento", href: "/budget" },
      { name: "Compromissos", href: "/recurring-expenses" },
    ]);
  });

  it.each([
    ["/", "/"],
    ["/transactions", "/transactions"],
    ["/budget", "/budget"],
    ["/categories", "/budget"],
    ["/recurring-expenses", "/recurring-expenses"],
    ["/installments", "/recurring-expenses"],
  ])("maps route %s to parent pillar tab %s while keeping Controle Financeiro active", (pathname, expectedTab) => {
    expect(getTabsForPath(pathname)).toBe(SECTION_TABS.dashboard);
    expect(isSidebarNavigationActive(pathname, "/")).toBe(true);
    const active = dashboardHrefs.filter((href) =>
      isNavigationTabActive(pathname, href, dashboardHrefs),
    );
    expect(active).toEqual([expectedTab]);
  });

  it("synchronizes valid month query between Dashboard, Budget, and Categories", () => {
    const params = new URLSearchParams("month=2026-10&extra=1");
    expect(buildPeriodAwareTabHref("/", "/budget", params)).toBe("/budget?month=2026-10");
    expect(buildPeriodAwareTabHref("/budget", "/", params)).toBe("/?month=2026-10");
    expect(buildPeriodAwareTabHref("/categories", "/budget", params)).toBe("/budget?month=2026-10");
    expect(buildPeriodAwareTabHref("/", "/transactions", params)).toBe("/transactions");
  });
});

describe("Investimentos 4-pillar navigation", () => {
  const wealthTabHrefs = SECTION_TABS.wealth.map((tab) => tab.href);

  it("exposes 4 consolidated Investimentos pillars", () => {
    expect(SECTION_TABS.wealth.map(({ name, href }) => ({ name, href }))).toEqual([
      { name: "Carteira", href: "/wealth" },
      { name: "Evolução", href: "/wealth/evolution" },
      { name: "Proventos", href: "/wealth/dividends" },
      { name: "Mercado", href: "/wealth/market" },
    ]);
  });

  it.each([
    ["/wealth", "/wealth"],
    ["/wealth/patrimonio", "/wealth"],
    ["/wealth/allocation", "/wealth"],
    ["/wealth/asset/PETR4", "/wealth"],
    ["/wealth/assets/11111111-1111-4111-8111-111111111111", "/wealth"],
    ["/wealth/evolution", "/wealth/evolution"],
    ["/wealth/dividends", "/wealth/dividends"],
    ["/wealth/market", "/wealth/market"],
    ["/wealth/market/B3/PETR4", "/wealth/market"],
    ["/wealth/watchlist", "/wealth/market"],
    ["/wealth/explore", "/wealth/market"],
    ["/wealth/monitor", "/wealth/market"],
  ])("maps %s to parent Investimentos pillar %s", (pathname, expectedTab) => {
    expect(getTabsForPath(pathname)).toBe(SECTION_TABS.wealth);
    expect(isSidebarNavigationActive(pathname, "/wealth")).toBe(true);
    const active = wealthTabHrefs.filter((href) =>
      isNavigationTabActive(pathname, href, wealthTabHrefs),
    );
    expect(active).toEqual([expectedTab]);
  });
});

describe("Governança 4-pillar navigation", () => {
  const governanceHrefs = SECTION_TABS.governance.map((tab) => tab.href);

  it("exposes 4 consolidated Governança pillars", () => {
    expect(SECTION_TABS.governance.map(({ name, href }) => ({ name, href }))).toEqual([
      { name: "Visão Geral", href: "/governance" },
      { name: "Importações", href: "/governance/imports" },
      { name: "Revisão", href: "/governance/classify" },
      { name: "Qualidade & Auditoria", href: "/governance/quality" },
    ]);
  });

  it.each([
    ["/governance", "/governance"],
    ["/governance/imports", "/governance/imports"],
    ["/governance/imports/new", "/governance/imports"],
    ["/governance/imports/review", "/governance/imports"],
    ["/governance/imports/run-123", "/governance/imports"],
    ["/governance/classify", "/governance/classify"],
    ["/governance/reconciliation", "/governance/classify"],
    ["/governance/data/positions", "/governance/classify"],
    ["/governance/data/evolucao", "/governance/classify"],
    ["/governance/data/dividends", "/governance/classify"],
    ["/governance/data/categories", "/governance/classify"],
    ["/governance/quality", "/governance/quality"],
    ["/governance/audit", "/governance/quality"],
    ["/governance/database", "/governance/quality"],
    ["/governance/learning", "/governance/quality"],
  ])("maps %s to parent Governança pillar %s", (pathname, expectedTab) => {
    expect(getTabsForPath(pathname)).toBe(SECTION_TABS.governance);
    expect(isSidebarNavigationActive(pathname, "/governance")).toBe(true);
    const active = governanceHrefs.filter((href) =>
      isNavigationTabActive(pathname, href, governanceHrefs),
    );
    expect(active).toEqual([expectedTab]);
  });
});
