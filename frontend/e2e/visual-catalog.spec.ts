import { expect, test } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import { join, relative, resolve } from "node:path";
import { SECTION_TABS } from "../src/config/navigation";

test.skip(process.env.FIN_VISUAL_CAPTURE !== "1", "Run npm run visual:capture with the disposable synthetic servers");
test.setTimeout(15 * 60_000);

const root = resolve(process.cwd(), ".visual-catalog");
const runDir = join(root, new Date().toISOString().replace(/[:.]/g, "-"));
const sections = Object.entries(SECTION_TABS).flatMap(([module, tabs]) =>
  tabs.map(({ href }) => ({ module, route: href })));
const routes = [...new Map([
  ...sections,
  { module: "wealth", route: "/wealth/performance" },
  { module: "wealth", route: "/wealth/patrimonio" },
  { module: "wealth", route: "/wealth/allocation" },
  { module: "wealth", route: "/wealth/watchlist" },
  { module: "wealth", route: "/wealth/explore" },
  { module: "wealth", route: "/wealth/monitor" },
  { module: "governance", route: "/governance/database" },
  { module: "governance", route: "/governance/reconciliation" },
  { module: "governance", route: "/governance/imports/new" },
  { module: "dashboard", route: "/cashflow" },
  { module: "dashboard", route: "/categories" },
  { module: "dashboard", route: "/installments" },
  { module: "governance", route: "/governance/data/categories" },
  { module: "governance", route: "/governance/data/dividends" },
  { module: "governance", route: "/governance/data/evolucao" },
  { module: "governance", route: "/governance/data/positions" },
  { module: "governance", route: "/governance/imports/synthetic-run" },
  { module: "governance", route: "/governance/imports/review" },
  { module: "governance", route: "/governance/learning" },
  { module: "wealth", route: "/wealth/asset/SYNTH4" },
  { module: "wealth", route: "/wealth/positions" },
].map((item) => [item.route, item])).values()];
const viewports = [
  { name: "desktop-1920x1080", width: 1920, height: 1080 },
  { name: "mobile-390x844", width: 390, height: 844 },
];
const representative = [
  { name: "desktop-1366x768", width: 1366, height: 768 },
  { name: "tablet-768x1024", width: 768, height: 1024 },
];
type Entry = { module: string; route: string; theme: string; viewport: string;
  state: string; fixture: string; component: string; file: string; note: string };

test("capture navigable synthetic surfaces and evidence states", async ({ page }) => {
  const entries: Entry[] = [];
  const capture = async (module: string, route: string, theme: string, viewport: typeof viewports[number],
    state: string, fixture: string, component = "page", note = "") => {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
    const response = await page.goto(route, { waitUntil: "domcontentloaded", timeout: 30_000 });
    await page.locator("body").waitFor({ state: "visible" });
    // Next's dev overlay is tooling chrome, not a product component. Keep the
    // application's own error and unavailable states visible in screenshots.
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await page.waitForLoadState("networkidle", { timeout: 8_000 }).catch(() => undefined);
    await page.evaluate(async () => {
      await document.fonts.ready;
      await new Promise<void>((done) => requestAnimationFrame(() => requestAnimationFrame(() => done())));
    });
    if (await page.locator(".recharts-surface").count()) await page.waitForTimeout(900);
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    const safeRoute = route === "/" ? "home" : route.slice(1).replaceAll("/", "_");
    const folder = join(runDir, module, safeRoute, theme, viewport.name, state);
    await mkdir(folder, { recursive: true });
    const file = join(folder, `${component}.png`);
    await page.screenshot({ path: file, fullPage: true, animations: "disabled" });
    entries.push({ module, route, theme, viewport: viewport.name, state, fixture, component,
      file: relative(runDir, file).replaceAll("\\", "/"),
      note: note || `HTTP ${response?.status() ?? "unknown"}; synthetic owner` });
  };

  await page.goto("/login");
  for (const theme of ["light", "dark"]) {
    for (const viewport of viewports) {
      await capture("session", "/login", theme, viewport, "anonymous", "synthetic-api.mjs");
    }
  }
  await page.locator('input[type="text"]').fill("e2e@example.test");
  await page.locator('input[type="password"]').fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token"))).toBe("synthetic-e2e-token");

  for (const { module, route } of routes) {
    for (const theme of ["light", "dark"]) {
      for (const viewport of viewports) {
        await capture(module, route, theme, viewport, "default", "synthetic-api.mjs");
      }
    }
  }
  for (const route of ["/", "/wealth/evolution", "/governance/imports/new", "/wealth-intelligence/insights"]) {
    const area = routes.find((item) => item.route === route)?.module ?? "dashboard";
    for (const viewport of representative) {
      await capture(area, route, "dark", viewport, "default", "synthetic-api.mjs");
    }
  }
  await capture("wealth", "/wealth/allocation", "dark", viewports[0], "blocked",
    "synthetic-api.mjs:PENDING_MIGRATION", "page", "Synthetic migration gate; no real schema accessed");
  await capture("governance", "/governance/imports/new", "light", viewports[0], "form",
    "synthetic-api.mjs");
  const form = page.locator("form").first();
  if (await form.isVisible().catch(() => false)) {
    const file = join(runDir, "governance", "governance_imports_new", "light", viewports[0].name, "form", "form.png");
    await form.screenshot({ path: file, animations: "disabled" });
    entries.push({ module: "governance", route: "/governance/imports/new", theme: "light",
      viewport: viewports[0].name, state: "form", fixture: "synthetic-api.mjs", component: "form",
      file: relative(runDir, file).replaceAll("\\", "/"), note: "Import form; no upload performed" });
  }
  await capture("wealthIntelligence", "/goals", "dark", viewports[0], "default", "synthetic-api.mjs");
  const newGoal = page.getByRole("button", { name: "Nova meta" });
  if (await newGoal.isVisible().catch(() => false)) {
    await newGoal.click();
    const dialog = page.getByRole("dialog", { name: "Nova meta" });
    await dialog.waitFor({ state: "visible" });
    const file = join(runDir, "wealthIntelligence", "goals", "dark", viewports[0].name, "modal", "dialog.png");
    await mkdir(resolve(file, ".."), { recursive: true });
    await dialog.screenshot({ path: file, animations: "disabled" });
    entries.push({ module: "wealthIntelligence", route: "/goals", theme: "dark",
      viewport: viewports[0].name, state: "modal", fixture: "synthetic-api.mjs", component: "dialog",
      file: relative(runDir, file).replaceAll("\\", "/"), note: "Unsaved synthetic goal form" });
  }

  // An explicit source fixture exercises the absent/zero boundary independently
  // of the broad navigation catalogue. No real server or financial file is read.
  let evolutionState: "filled" | "empty" | "partial" | "error" = "filled";
  await page.route("**/api/v1/investments/evolution/**", async (route) => {
    if (evolutionState === "error") return route.fulfill({ status: 503, json: { detail: "SYNTHETIC_FAILURE" } });
    const history = evolutionState === "empty" ? [] : [
      { month: "2026-09", patrimonio: "100", patrimonio_value: 100,
        compras: null, compras_value: null, vendas: null, vendas_value: null,
        proventos: null, proventos_value: null, rentabilidade_mensal_pct: null,
        rentabilidade_acumulada_pct: 0, ibov_mensal_pct: 0, ibov_acumulado_pct: 0,
        cdi_mensal_pct: null, cdi_acumulado_pct: null,
        ipca_mensal_pct: null, ipca_acumulado_pct: null, ifix_mensal_pct: null, ifix_acumulado_pct: null,
        sp500_mensal_pct: null, sp500_acumulado_pct: null, idiv_mensal_pct: null, idiv_acumulado_pct: null },
      { month: "2026-10", patrimonio: "110", patrimonio_value: 110,
        compras: null, compras_value: null, vendas: null, vendas_value: null,
        proventos: null, proventos_value: null, rentabilidade_mensal_pct: null,
        rentabilidade_acumulada_pct: evolutionState === "partial" ? null : 10,
        ibov_mensal_pct: null, ibov_acumulado_pct: evolutionState === "partial" ? null : 5,
        cdi_mensal_pct: null, cdi_acumulado_pct: null,
        ipca_mensal_pct: null, ipca_acumulado_pct: null, ifix_mensal_pct: null, ifix_acumulado_pct: null,
        sp500_mensal_pct: null, sp500_acumulado_pct: null, idiv_mensal_pct: null, idiv_acumulado_pct: null },
    ];
    const summary = evolutionState === "empty"
      ? { current_wealth: null, reference_month: null, accumulated_return_pct: null,
          total_dividends: 0, total_invested: 0, yield_on_cost_pct: null,
          ibov_acumulado: null, cdi_acumulado: null, alpha_vs_ibov: null, alpha_vs_cdi: null }
      : { current_wealth: 110, reference_month: "2026-10",
          accumulated_return_pct: evolutionState === "partial" ? null : 10,
          total_dividends: 0, total_invested: 0, yield_on_cost_pct: null,
          ibov_acumulado: evolutionState === "partial" ? null : 5,
          cdi_acumulado: null, alpha_vs_ibov: evolutionState === "partial" ? null : 5,
          alpha_vs_cdi: null };
    await route.fulfill({ status: 200, json: route.request().url().endsWith("/history") ? history : summary });
  });
  for (const state of ["filled", "empty", "partial", "error"] as const) {
    evolutionState = state;
    await capture("wealth", "/wealth/evolution", "dark", viewports[0], state,
      `visual-catalog.spec.ts:${state}`);
    if (state === "filled") {
      const chart = page.locator(".recharts-surface").first();
      if (await chart.isVisible().catch(() => false)) {
        const file = join(runDir, "wealth", "wealth_evolution", "dark", viewports[0].name, state, "chart.png");
        await chart.screenshot({ path: file, animations: "disabled" });
        entries.push({ module: "wealth", route: "/wealth/evolution", theme: "dark",
          viewport: viewports[0].name, state, fixture: "visual-catalog.spec.ts:filled", component: "chart",
          file: relative(runDir, file).replaceAll("\\", "/"), note: "Source-reported cumulative percentages" });
      }
      const table = page.locator("table").first();
      if (await table.isVisible().catch(() => false)) {
        const file = join(runDir, "wealth", "wealth_evolution", "dark", viewports[0].name, state, "table.png");
        await table.screenshot({ path: file, animations: "disabled" });
        entries.push({ module: "wealth", route: "/wealth/evolution", theme: "dark",
          viewport: viewports[0].name, state, fixture: "visual-catalog.spec.ts:filled", component: "table",
          file: relative(runDir, file).replaceAll("\\", "/"), note: "Zero and absent values remain distinct" });
      }
    }
  }
  // Persist a complete, self-contained local index even if a route displays an
  // honest unavailable state from the synthetic API.
  const html = `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>FinAnalytics visual catalogue</title>
  <style>body{font:14px system-ui;margin:2rem;background:#111;color:#eee}a{color:#8bc5ff}img{max-width:480px;display:block;margin:.5rem 0 2rem}article{border-bottom:1px solid #555}</style>
  <h1>FinAnalytics — catálogo visual sintético</h1><p>Capturas Playwright headless com API e titular sintéticos. Não são homologação real.</p>
  ${entries.map((entry) => `<article><h2>${entry.route} · ${entry.state}</h2><p>${entry.module} · ${entry.theme} · ${entry.viewport} · ${entry.component} · fixture ${entry.fixture} · ${entry.note}</p><a href="${entry.file}">${entry.file}</a><img loading="lazy" src="${entry.file}" alt="${entry.route} ${entry.state}"></article>`).join("\n")}</html>`;
  await writeFile(join(runDir, "index.html"), html, "utf8");
  await writeFile(join(runDir, "index.json"), JSON.stringify(entries, null, 2), "utf8");
  console.log(`VISUAL_CATALOG=${join(runDir, "index.html")} CAPTURES=${entries.length}`);
});
