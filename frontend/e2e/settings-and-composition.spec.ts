import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

const CAPTURE_DIR = path.resolve(
  process.env.FIN_E2E_CAPTURE_DIR || ".visual-catalog",
  "settings-composition",
);

function ensureCaptureDir() {
  fs.mkdirSync(CAPTURE_DIR, { recursive: true });
}

async function loginSynthetic(page: Page) {
  await page.goto("/login", { waitUntil: "networkidle" });
  await page.getByLabel("E-mail", { exact: true }).fill("e2e@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem("fin_token")))
    .toBe("synthetic-e2e-token");
}

async function setTheme(page: Page, theme: "dark" | "light") {
  await page.evaluate((target) => {
    localStorage.setItem("theme", target);
    document.documentElement.classList.toggle("dark", target === "dark");
    document.documentElement.style.colorScheme = target;
  }, theme);
  await page.waitForTimeout(180);
}

async function assertNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => {
    return document.documentElement.scrollWidth - document.documentElement.clientWidth;
  });
  expect(overflow).toBeLessThanOrEqual(2);
}

test.describe("Observed Composition, Dividends UX, Governance Updates & Settings Redesign", () => {
  test.beforeAll(() => {
    ensureCaptureDir();
  });

  test("validates observed-composition AVAILABLE/PARTIAL/UNAVAILABLE/BLOCKED states and smart quantities", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    const hydrationErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error" && /hydrat/i.test(msg.text())) {
        hydrationErrors.push(msg.text());
      }
    });

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);

    // 1. AVAILABLE state (default synthetic-api response) + indicative comparison override
    await page.route("**/api/v1/investments/desired-allocation", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          state: "ACTIVE",
          revision: 3,
          updated_at: "2026-12-02",
          classes: [
            { asset_class: "FIXED_INCOME", percent: "50.00" },
            { asset_class: "FII", percent: "30.00" },
            { asset_class: "CRYPTO", percent: "20.00" },
          ],
          recognized_classes: ["FIXED_INCOME", "STOCK", "FII", "CRYPTO"],
        }),
      });
    });

    await page.goto("/wealth/allocation", { waitUntil: "networkidle" });
    await setTheme(page, "dark");
    await expect(
      page.getByText("Composição informada pelo MyProfit", { exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Base disponível")).toBeVisible();
    await expect(page.getByText("Distribuição por classe")).toBeVisible();
    await expect(page.getByText("Distribuição dos investimentos disponíveis")).toBeVisible();
    await expect(page.getByText("Maiores posições (Top 3)")).toBeVisible();
    await expect(
      page.getByText("Comparação indicativa · Informado pelo MyProfit vs. Desejada"),
    ).toBeVisible();
    // Smart quantity formatting: 180 (not 180,00000000) and 0,015428
    await expect(page.locator("table").getByText("180", { exact: true }).first()).toBeVisible();
    await expect(page.locator("table").getByText("0,015428", { exact: true })).toBeVisible();
    await assertNoHorizontalOverflow(page);
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "allocation-available_dark_1366x768.png"),
      fullPage: true,
    });

    await setTheme(page, "light");
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "allocation-available_light_1366x768.png"),
      fullPage: true,
    });

    // 2. PARTIAL state
    await page.route("**/api/v1/investments/observed-composition*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          state: "PARTIAL",
          authority: "SOURCE_OBSERVED",
          certified_10_5_b: false,
          reference_date: "2026-12-02",
          currency: "BRL",
          denominator: "COVERED_SOURCE_ROWS_ONLY",
          coverage: { included: 2, source_rows: 3, excluded: 1 },
          observed_subtotal: "57676.40",
          excluded: [{ source_line_no: 3, reason: "VALUE_OR_CURRENCY_UNPROVEN" }],
          by_class: [
            { asset_class: "FIXED_INCOME", value: "38920.40", share_percent: "67.48" },
            { asset_class: "FII", value: "18756.00", share_percent: "32.52" },
          ],
          top_positions: [
            { asset_id: "11111111-1111-4111-8111-111111111111", source_label: "RDB Pós 100% CDI", asset_class: "FIXED_INCOME", value: "38920.40", share_percent: "67.48" },
            { asset_id: "22222222-2222-4222-8222-222222222222", source_label: "KNCR11", asset_class: "FII", value: "18756.00", share_percent: "32.52" },
          ],
        }),
      });
    });
    await setTheme(page, "dark");
    await page.reload({ waitUntil: "networkidle" });
    await expect(page.getByText("Subtotal parcial informado")).toBeVisible();
    await expect(page.getByText("Dados parciais").first()).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "allocation-partial_dark_1366x768.png"),
      fullPage: false,
    });

    // 3. UNAVAILABLE state
    await page.unroute("**/api/v1/investments/observed-composition*");
    await page.route("**/api/v1/investments/observed-composition*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          state: "UNAVAILABLE",
          reason: "NO_HOMOGENEOUS_PRESENTATION_CURRENCY",
          authority: "SOURCE_OBSERVED",
          certified_10_5_b: false,
        }),
      });
    });
    await page.reload({ waitUntil: "networkidle" });
    await expect(page.getByText("Composição informada indisponível")).toBeVisible();

    // 4. BLOCKED state
    await page.unroute("**/api/v1/investments/observed-composition*");
    await page.route("**/api/v1/investments/observed-composition*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          state: "BLOCKED",
          reason: "MULTIPLE_PORTFOLIO_SCOPES",
          authority: "SOURCE_OBSERVED",
          certified_10_5_b: false,
        }),
      });
    });
    await page.reload({ waitUntil: "networkidle" });
    await expect(page.getByText("Composição bloqueada neste escopo")).toBeVisible();

    // 5. /wealth overview card uses observed composition cleanly
    await page.unroute("**/api/v1/investments/observed-composition*");
    await page.goto("/wealth", { waitUntil: "networkidle" });
    await expect(
      page.getByText("Composição informada pelo MyProfit", { exact: true }),
    ).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "wealth-overview-composition_dark_1366x768.png"),
      fullPage: false,
    });

    expect(pageErrors).toEqual([]);
    expect(hydrationErrors).toEqual([]);
  });

  test("validates Dividends monthly monetary totals, period filter, Governance updates, and redesigned Settings/Profile/Accounts", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    const hydrationErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error" && /hydrat/i.test(msg.text())) {
        hydrationErrors.push(msg.text());
      }
    });

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);
    await setTheme(page, "dark");

    // 1. Dividends page
    await page.goto("/wealth/dividends", { waitUntil: "networkidle" });
    await expect(page.getByText("Último mês (11/2026)")).toBeVisible();
    await expect(page.getByText("R$ 225,40").first()).toBeVisible();
    await page.getByRole("button", { name: "2026", exact: true }).click();
    await expect(page.getByText("Total no recorte: R$ 435,90")).toBeVisible();
    await page.getByLabel("Competência").fill("2026-11");
    await expect(page.getByText("Proventos em 11/2026")).toBeVisible();
    await expect(page.getByText("Total filtrado em 11/2026:")).toBeVisible();
    await assertNoHorizontalOverflow(page);
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "dividends-monthly_dark_1366x768.png"),
      fullPage: true,
    });

    // 2. Governance Imports nullable counters & status distinction
    await page.goto("/governance/imports", { waitUntil: "networkidle" });
    await expect(page.getByText("proventos_dez_2026.csv")).toBeVisible();
    await expect(page.getByText("ativos_duplicado_nov.csv")).toBeVisible();
    await expect(page.getByText("Descartada", { exact: true })).toBeVisible();
    await assertNoHorizontalOverflow(page);

    // 3. Settings 4-tab redesign (Desktop Dark + Light)
    await page.goto("/settings", { waitUntil: "networkidle" });
    await expect(page.getByText("Acesso autorizado até 31/12/2027")).toBeVisible();
    await expect(page.getByText("Autenticação de dois fatores")).toHaveCount(0);
    await assertNoHorizontalOverflow(page);
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "settings-security_dark_1366x768.png"),
      fullPage: false,
    });

    await page.getByRole("tab", { name: "Integrações" }).click();
    await expect(page.getByText("Pierre Finance (Open Finance)")).toBeVisible();
    await expect(page.getByText("brapi (Mercado brasileiro)")).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "settings-integrations_dark_1366x768.png"),
      fullPage: false,
    });

    await page.getByRole("tab", { name: "Inteligência Artificial" }).click();
    await expect(
      page.getByRole("region", { name: "Política de Inteligência Artificial" })
        .getByText("Execução generativa bloqueada"),
    ).toBeVisible();
    await expect(page.getByText("Suspensa (não sondada)")).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "settings-ai_dark_1366x768.png"),
      fullPage: false,
    });

    await page.getByRole("tab", { name: "Dados e operações" }).click();
    await expect(page.getByText("Não executada", { exact: true })).toBeVisible();
    await expect(page.getByText("Não verificada", { exact: true })).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "settings-operations-light_dark_1366x768.png"),
      fullPage: false,
    });
    await page.getByRole("button", { name: "Executar verificação profunda" }).click();
    await expect(page.getByText("OK", { exact: true })).toBeVisible();
    await expect(page.getByText("Sem violações detectadas")).toBeVisible();

    await setTheme(page, "light");
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "settings-operations-deep_light_1366x768.png"),
      fullPage: false,
    });

    // 4. Profile & Accounts light mode verification
    await page.goto("/accounts", { waitUntil: "networkidle" });
    await expect(page.getByText("Sem saldo conciliado")).toBeVisible();
    await assertNoHorizontalOverflow(page);
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "accounts_light_1366x768.png"),
      fullPage: false,
    });

    // 5. Mobile 390x844 Settings & Allocation
    await page.setViewportSize({ width: 390, height: 844 });
    await setTheme(page, "dark");
    await page.goto("/settings", { waitUntil: "networkidle" });
    await assertNoHorizontalOverflow(page);
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "settings_dark_390x844.png"),
      fullPage: false,
    });

    await page.goto("/wealth/allocation", { waitUntil: "networkidle" });
    await assertNoHorizontalOverflow(page);
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "allocation_dark_390x844.png"),
      fullPage: false,
    });

    expect(pageErrors).toEqual([]);
    expect(hydrationErrors).toEqual([]);
  });
});
