import { mkdir, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { expect, test } from "@playwright/test";

const CATALOG_ROOT = join(process.cwd(), ".visual-catalog", "investimentos-final-after");
const SHOULD_CAPTURE =
  process.env.FIN_FINAL_CAPTURE === "1" ||
  process.env.FIN_WEALTH_CAPTURE === "1" ||
  process.env.FIN_REFINEMENT_CAPTURE === "1";

const WEALTH_ROUTES = [
  { slug: "wealth-home", path: "/wealth", expectedNav: "Carteira" },
  { slug: "wealth-patrimonio", path: "/wealth/patrimonio", expectedNav: "Carteira" },
  { slug: "wealth-allocation", path: "/wealth/allocation", expectedNav: "Carteira" },
  { slug: "wealth-evolution", path: "/wealth/evolution", expectedNav: "Evolução" },
  { slug: "wealth-dividends", path: "/wealth/dividends", expectedNav: "Proventos" },
  { slug: "wealth-market", path: "/wealth/market", expectedNav: "Mercado" },
  { slug: "wealth-watchlist", path: "/wealth/watchlist", expectedNav: "Mercado" },
  { slug: "wealth-explore", path: "/wealth/explore", expectedNav: "Mercado" },
  { slug: "wealth-monitor", path: "/wealth/monitor", expectedNav: "Mercado" },
] as const;

test("validates observed installments (filtered_summary, q, metadata_status, expand, filters, drawer), multi-class /wealth/asset/[ticker], simplified /wealth/patrimonio, and all 9 Investimentos routes without hydration or layout errors", async ({
  page,
}) => {
  test.setTimeout(180_000);

  const hydrationErrors: string[] = [];
  const pageErrors: string[] = [];
  const captures: Array<{ surface: string; theme: string; viewport: string; file: string }> = [];

  page.on("console", (msg) => {
    const text = msg.text();
    if (
      msg.type() === "error" &&
      /hydration|did not match|text content does not match|server rendered html/i.test(text)
    ) {
      hydrationErrors.push(text);
    }
  });
  page.on("pageerror", (err) => {
    pageErrors.push(String(err));
  });

  const snap = async (surface: string, theme: "light" | "dark", viewport: string) => {
    if (!SHOULD_CAPTURE) return;
    const rel = `${surface}/${theme}/${viewport}.png`;
    const file = join(CATALOG_ROOT, rel);
    await mkdir(dirname(file), { recursive: true });
    await page.screenshot({ path: file, fullPage: true });
    captures.push({ surface, theme, viewport, file: rel });
  };

  const checkLayoutClean = async (label: string) => {
    const metrics = await page.evaluate(() => {
      const overflow = document.documentElement.scrollWidth - window.innerWidth;
      const asideCount = document.querySelectorAll("aside").length;
      return { overflow, asideCount };
    });
    expect(metrics.overflow, `Horizontal overflow on ${label}`).toBeLessThanOrEqual(1);
    expect(metrics.asideCount, `Duplicate nested PageLayout aside detected on ${label}`).toBeLessThanOrEqual(1);
  };

  // 1. Authenticate
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/login", { waitUntil: "networkidle" });
  await page.getByLabel("E-mail").fill("e2e@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token"))).toBe("synthetic-e2e-token");

  const observedUrls: string[] = [];
  const readinessUrls: string[] = [];
  page.on("request", (req) => {
    if (req.url().includes("/pierre/installments/observed")) observedUrls.push(req.url());
    if (req.url().includes("/investments/portfolio-readiness")) readinessUrls.push(req.url());
  });

  // 2. Observed Installments: Pierre-inspired layout, filtered_summary, q, metadata_status, expand, drawer, filters, NO_OBSERVATIONS, 422
  for (const theme of ["light", "dark"] as const) {
    await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
    await page.setViewportSize({ width: 1366, height: 768 });
    await page.goto("/installments", { waitUntil: "networkidle" });
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await expect(page.getByText('Notebook Trabalho 14" 06/12')).toBeVisible();
    await expect(page.getByText("Eletrônicos")).toBeVisible();
    await expect(page.getByText("Moeda indisponível").first()).toBeVisible();
    await expect(page.getByText("96,67% em BRL")).toBeVisible();
    await checkLayoutClean(`/installments (${theme} desktop)`);
    await snap("installments-observed", theme, "1366x768");
  }

  // Inline card expand + selective capture
  await page.getByRole("button", { name: /Expandir Notebook Trabalho/i }).click();
  await expect(page.getByText("Valor em BRL")).toBeVisible();
  await snap("installments-expanded", "dark", "1366x768");

  // Test ContextualHelp popover interaction (click + Escape close)
  await page.getByRole("button", { name: "Sobre parcelas observadas e agrupamento" }).click();
  await expect(page.getByText(/identificador da compra original/i)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByText(/identificador da compra original/i)).toBeHidden();

  // Mobile capture
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload({ waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await checkLayoutClean("/installments (dark mobile)");
  await snap("installments-observed", "dark", "390x844");

  // Desktop interactive checks: drawer, q search, metadata_status, pagination, account filter, NO_OBSERVATIONS, 422
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/installments", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });

  // Open detail drawer on unavailable-currency item
  await page.getByRole("button", { name: /Ver detalhes de Compra Exterior Sem Moeda/i }).click();
  await expect(page.getByText("CURRENCY_UNVERIFIED")).toBeVisible();
  await expect(page.getByText("pierre : syn-inst-2")).toBeVisible();
  await page.keyboard.press("Escape");

  // Test metadata_status tab ("Incompletas" -> 1 item out of 60)
  observedUrls.length = 0;
  await page.getByRole("tab", { name: "Incompletas" }).click();
  await expect(page.getByText("Parcela Sintética #4", { exact: false })).toBeVisible();
  expect(observedUrls.some((u) => u.includes("metadata_status=INCOMPLETE"))).toBe(true);
  await page.getByRole("tab", { name: "Todas" }).click();
  await expect(page.getByText('Notebook Trabalho 14" 06/12')).toBeVisible();

  // Test global search q ("Notebook")
  observedUrls.length = 0;
  await page.getByLabel("Buscar parcela por descrição").fill("Notebook");
  await expect.poll(() => observedUrls.some((u) => u.includes("q=Notebook"))).toBe(true);
  await expect(page.getByText('Notebook Trabalho 14" 06/12')).toBeVisible();
  await page.getByLabel("Buscar parcela por descrição").fill("");
  await expect(page.getByText("Compra Exterior Sem Moeda 02/03")).toBeVisible();

  // Pagination: switch to page 2 (60 items, 50/page -> 10 items on page 2)
  await page.getByRole("button", { name: "Próxima" }).click();
  await expect(page.getByText("Parcela Sintética #51", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Anterior" }).click();
  await expect(page.getByText('Notebook Trabalho 14" 06/12')).toBeVisible();

  // Open discrete Filtros panel & filter by account -> sends BOTH account_provider and account_external_id
  await page.getByRole("button", { name: /Filtros/i }).click();
  observedUrls.length = 0;
  await page.getByLabel("Conta certificada").selectOption(JSON.stringify(["pierre", "acc-2"]));
  await expect(page.getByText("Compra Exterior Sem Moeda 02/03")).toBeVisible();
  expect(
    observedUrls.some((u) => u.includes("account_provider=pierre") && u.includes("account_external_id=acc-2")),
  ).toBe(true);

  // Filter to empty date range -> NO_OBSERVATIONS
  await page.getByLabel("Data inicial").fill("2020-01-01");
  await page.getByLabel("Data final").fill("2020-01-31");
  await expect(page.getByText("Nenhuma parcela observada neste recorte")).toBeVisible();
  await expect(page.getByText(/não comprova inexistência de compras parceladas/i)).toBeVisible();

  // Invalid date range -> validation state
  await page.getByLabel("Data inicial").fill("2026-12-20");
  await page.getByLabel("Data final").fill("2026-12-01");
  await expect(page.getByText("Parâmetros de filtro inválidos")).toBeVisible();
  await page.getByRole("button", { name: "Redefinir filtros" }).click();
  await expect(page.getByText('Notebook Trabalho 14" 06/12')).toBeVisible();

  // 3. Individual Asset Pages — Adaptive multi-class layouts & edge cases
  // 3a. KNCR11 (FII) — light + dark + market refresh + Proventos tab + mobile
  for (const theme of ["light", "dark"] as const) {
    await page.setViewportSize({ width: 1366, height: 768 });
    await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
    await page.goto("/wealth/asset/KNCR11", { waitUntil: "networkidle" });
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await expect(page.getByRole("heading", { name: "KNCR11" })).toBeVisible();
    await expect(page.getByText("Fundo Imobiliário", { exact: true })).toBeVisible();
    await expect(page.getByText("11,85%")).toBeVisible();
    await page.getByRole("button", { name: /Atualizar mercado/i }).click();
    await expect(page.getByText("Abertura")).toBeVisible();
    await checkLayoutClean(`/wealth/asset/KNCR11 (${theme} 1366x768)`);
    await snap("asset-kncr11-fii", theme, "1366x768");
  }

  // Proventos tab on KNCR11
  await page.getByRole("tab", { name: /Proventos/i }).click();
  await expect(page.getByText("Proventos registrados")).toBeVisible();
  await expect(page.getByRole("cell", { name: "14/11/2026" })).toBeVisible();
  await snap("asset-kncr11-dividends", "dark", "1366x768");

  // Mobile check on KNCR11
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload({ waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await checkLayoutClean("/wealth/asset/KNCR11 (dark 390x844)");
  await snap("asset-kncr11-fii", "dark", "390x844");

  // 3b. Non-exchange FIXED_INCOME: RDB Pós 100% CDI
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto(`/wealth/asset/${encodeURIComponent("RDB Pós 100% CDI")}`, { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await expect(page.getByRole("heading", { name: "RDB Pós 100% CDI" })).toBeVisible();
  await expect(page.getByText(/Instrumento sem negociação em bolsa/i)).toBeVisible();
  await expect(page.getByText("Características contratuais")).toBeVisible();
  await expect(page.getByRole("button", { name: /Atualizar mercado/i })).toHaveCount(0);
  await checkLayoutClean("/wealth/asset/RDB (dark 1366x768)");
  await snap("asset-rdb-fixed-income", "dark", "1366x768");

  // 3c. Stale quote (PETR4 — backend freshness authority)
  await page.goto("/wealth/asset/PETR4", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await expect(page.getByText(/Defasada segundo a fonte/i)).toBeVisible();
  await expect(page.getByText(/em 15\/09\/2026/i)).toBeVisible();
  await checkLayoutClean("/wealth/asset/PETR4 (dark 1366x768)");
  await snap("asset-petr4-stale", "dark", "1366x768");

  // 3d. Fundamentals without quote (NOQUOTE4)
  await page.goto("/wealth/asset/NOQUOTE4", { waitUntil: "networkidle" });
  await expect(page.getByText("Cotação indisponível")).toBeVisible();
  await expect(page.getByText("Fundamentos disponíveis sem cotação")).toBeVisible();
  await expect(page.getByText("16,8%")).toBeVisible();

  // 3e. Nonexistent asset (404)
  await page.goto("/wealth/asset/INEXIST99", { waitUntil: "networkidle" });
  await expect(page.getByText("INEXIST99 — Ativo não encontrado")).toBeVisible();

  // 4. Verify deduplicated /investments/portfolio-readiness across SPA navigation & simplified /wealth/patrimonio
  readinessUrls.length = 0;
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/wealth", { waitUntil: "networkidle" });
  await page.getByRole("link", { name: "Patrimônio", exact: true }).click();
  await page.waitForURL("**/wealth/patrimonio");
  await page.waitForLoadState("networkidle").catch(() => undefined);
  await expect(page.getByText("Indisponível · cobertura parcial")).toBeVisible();
  await page.getByRole("link", { name: "Alocação", exact: true }).click();
  await page.waitForURL("**/wealth/allocation");
  await page.waitForLoadState("networkidle").catch(() => undefined);
  expect(readinessUrls.length, "Portfolio readiness should be fetched once across Carteira tabs").toBeLessThanOrEqual(1);

  // 5. All 9 Investimentos routes — light/dark cleanliness + selective captures of /wealth/patrimonio
  for (const route of WEALTH_ROUTES) {
    for (const theme of ["light", "dark"] as const) {
      await page.setViewportSize({ width: 1366, height: 768 });
      await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
      await page.goto(route.path, { waitUntil: "networkidle" });
      await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
      const activeNav = await page
        .locator('nav[aria-label="Navegação da seção"] a[aria-current="page"]')
        .textContent();
      expect(activeNav?.trim(), `Expected active pillar on ${route.path}`).toBe(route.expectedNav);
      await checkLayoutClean(`${route.path} (${theme} 1366x768)`);
      if (route.slug === "wealth-patrimonio" || route.slug === "wealth-home") {
        await snap(route.slug, theme, "1366x768");
      }
    }

    await page.setViewportSize({ width: 390, height: 844 });
    await page.reload({ waitUntil: "networkidle" });
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await checkLayoutClean(`${route.path} (dark 390x844)`);
  }

  expect(hydrationErrors, `Hydration errors detected: ${hydrationErrors.join(" | ")}`).toEqual([]);
  expect(pageErrors, `Unexpected page errors detected: ${pageErrors.join(" | ")}`).toEqual([]);

  if (SHOULD_CAPTURE) {
    await writeFile(join(CATALOG_ROOT, "manifest.json"), JSON.stringify(captures, null, 2), "utf8");
    console.log(`FINAL_CATALOG=${CATALOG_ROOT} CAPTURES=${captures.length}`);
  }
});
