import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const CAPTURE_DIR = process.env.DATA_HUB_02_CAPTURE_DIR || "";

async function maybeCapture(page: Page, filename: string) {
  if (!CAPTURE_DIR) return;
  fs.mkdirSync(CAPTURE_DIR, { recursive: true });
  await page.screenshot({ path: path.join(CAPTURE_DIR, filename), fullPage: true });
}

async function loginSynthetic(page: Page) {
  await page.goto("/login");
  await page.getByLabel(/e-?mail/i).fill("e2e@example.test");
  await page.getByLabel(/^senha/i).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: /entrar/i }).click();
  await page.waitForURL((url: URL) => !url.pathname.includes("/login"), { timeout: 15000 });
}

async function setTheme(page: Page, theme: "light" | "dark") {
  await page.evaluate((mode) => {
    const root = document.documentElement;
    root.classList.toggle("dark", mode === "dark");
    root.style.colorScheme = mode;
    localStorage.setItem("theme", mode);
  }, theme);
}

test.describe("Data Hub 02 — Market Integration Health across Settings, Wealth, Allocation, Monitor & Insights", () => {
  test("Settings Integrations tab renders detailed market health, retention rights, and distinct local vs provider quotas in light, dark, and mobile", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (msg) => {
      if (msg.type() === "error" && /hydrat/i.test(msg.text())) {
        errors.push(msg.text());
      }
    });

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);

    await page.goto("/settings?tab=integrations");
    await expect(
      page.getByText("Saúde, frescor e retenção das integrações de mercado"),
    ).toBeVisible({ timeout: 10000 });
    await expect(page.getByText("Banco Central (SGS)")).toBeVisible();
    await expect(page.getByText("CVM Dados Abertos")).toBeVisible();
    await expect(page.getByText("brapi.dev (B3)")).toBeVisible();
    await expect(page.getByText("Yahoo Finance (Auxiliar)")).toBeVisible();
    await expect(page.getByText(/Não informada pelo fornecedor/i).first()).toBeVisible();
    await expect(page.getByText("Somente memória · termos pendentes")).toBeVisible();
    await expect(page.getByText("Persistência proibida")).toBeVisible();

    await setTheme(page, "light");
    await maybeCapture(page, "data-hub-02-settings-light-1366x768.png");

    await setTheme(page, "dark");
    await maybeCapture(page, "data-hub-02-settings-dark-1366x768.png");

    await page.setViewportSize({ width: 390, height: 844 });
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(2);
    await maybeCapture(page, "data-hub-02-settings-dark-390x844.png");

    expect(errors).toEqual([]);
  });

  test("Wealth, Allocation, Monitor, and Central de Inteligência display compact expandable integration health strip", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);

    // 1. /wealth
    await page.goto("/wealth");
    await expect(page.getByText("Saúde das fontes de mercado")).toBeVisible({ timeout: 10000 });
    await expect(page.getByText("BCB · Atualizado")).toBeVisible();
    await page.getByRole("button", { name: /^Detalhes$/i }).click();
    await expect(page.getByText("5/5 séries oficiais atualizadas")).toBeVisible();
    await setTheme(page, "dark");
    await maybeCapture(page, "data-hub-02-wealth-compact-dark-1366x768.png");

    // 2. /wealth/allocation
    await page.goto("/wealth/allocation");
    await expect(page.getByText("Recência das fontes de mercado")).toBeVisible({ timeout: 10000 });

    // 3. /wealth/monitor
    await page.goto("/wealth/monitor");
    await expect(page.getByText("Saúde das fontes monitoradas")).toBeVisible({ timeout: 10000 });

    // 4. /wealth-intelligence/insights
    await page.goto("/wealth-intelligence/insights");
    await expect(page.getByText("Saúde das fontes públicas")).toBeVisible({ timeout: 10000 });

    expect(errors).toEqual([]);
  });
});
