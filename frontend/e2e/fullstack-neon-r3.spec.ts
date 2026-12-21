import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const CAPTURE_DIR = path.resolve(
  process.env.FIN_E2E_CAPTURE_DIR || ".visual-catalog",
  "fullstack-neon-r3",
);

async function loginSynthetic(page: Page) {
  await page.goto("/login");
  await page.getByLabel(/e-?mail/i).fill("e2e@example.test");
  await page.getByLabel(/^senha/i).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: /entrar/i }).click();
  await page.waitForURL((url: URL) => !url.pathname.includes("/login"), { timeout: 15000 });
}

test.describe("Full-Stack Neon R3 — D7, Explainer, Advisor, Copilot & Consolidated AI Settings", () => {
  test.beforeAll(() => {
    fs.mkdirSync(CAPTURE_DIR, { recursive: true });
  });
  test("D7 Path B: 52 competences with 7 changed in filtered table, checksum error, and explicit confirm", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);

    await page.goto("/governance/imports/syn-run-evolucao-d7");
    await expect(page.getByText(/regularização de dados legados \(d7\)/i)).toBeVisible({
      timeout: 10000,
    });

    // Path B is auto-selected for RUNNING runs; verify missing scope triggers explicit validation
    const d7Region = page.getByRole("region", { name: /regularização de evolução/i });
    const previewBtn = d7Region.getByRole("button", { name: /analisar efeitos da nova base/i });
    await previewBtn.click();
    await expect(d7Region.getByRole("alert")).toContainText(/escopo da exportação/i);

    // Fill explicit scope, currency, reason
    await d7Region.getByLabel(/escopo declarado da exportação/i).fill("Carteira Principal");
    await d7Region.getByLabel(/moeda de apresentação/i).selectOption("BRL");
    await d7Region
      .getByLabel(/motivo para estabelecer nova base/i)
      .fill("Série legada sem arquivo original; substituindo pela exportação integral.");

    // Upload mismatched checksum file first -> expect D7_FILE_HASH_MISMATCH message
    const fileInput = d7Region.getByLabel(/arquivo original do run/i);
    await fileInput.setInputFiles({
      name: "wrong_checksum.csv",
      mimeType: "text/csv",
      buffer: Buffer.from("Mes;Patrimonio\n2026-12;1000"),
    });
    await previewBtn.click();
    await expect(d7Region.getByRole("alert")).toContainText(/checksum|não corresponde|sha-256/i);

    // Upload matching file -> expect 52 competences with 7 changed in default changed-only view
    await fileInput.setInputFiles({
      name: "evolucao_completa_52m_sintetico.xlsx",
      mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      buffer: Buffer.from("synthetic-valid-d7-payload"),
    });
    await previewBtn.click();

    await expect(page.getByRole("tab", { name: /somente alteradas/i })).toBeVisible({
      timeout: 10000,
    });
    await expect(page.getByText(/45 sem alteração de valor/i)).toBeVisible();

    // Expand first changed competence to verify Ant. vs Novo comparison
    await page.getByRole("button", { name: /comparar/i }).first().click();
    await expect(page.getByText(/214\.800,00/)).toBeVisible();

    await page.screenshot({
      path: path.join(CAPTURE_DIR, "d7-baseline-preview_light_1366x768.png"),
      fullPage: true,
    });

    // Confirm stays disabled until explicit ack checkbox is checked
    const confirmBtn = page.getByRole("button", { name: /confirmar nova base observada/i });
    await expect(confirmBtn).toBeDisabled();
    await page.getByRole("checkbox").check();
    await expect(confirmBtn).toBeEnabled();

    await confirmBtn.click();
    await expect(page.getByText(/nova base de referência observada estabelecida/i)).toBeVisible({
      timeout: 10000,
    });

    expect(errors).toEqual([]);
  });

  test("Central de Inteligência: Structured Advisor & Guided R4-B Copilot", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);

    await page.goto("/wealth-intelligence/insights");
    await expect(page.getByRole("tab", { name: /advisor/i })).toBeVisible({ timeout: 10000 });

    // Open Advisor tab & run structured diagnosis
    await page.getByRole("tab", { name: /advisor/i }).click();
    await page.getByRole("button", { name: /gerar diagnóstico/i }).click();
    await expect(page.getByText(/moradia acima do teto mensal/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText(/carteira observada \(myprofit\)/i)).toBeVisible();

    await page.screenshot({
      path: path.join(CAPTURE_DIR, "advisor-structured_light_1366x768.png"),
      fullPage: true,
    });

    // Open Copilot guiado tab & query FIRE explicit subject
    await page.getByRole("tab", { name: /copilot guiado/i }).click();
    await page.getByRole("button", { name: /independência financeira \(fire\)/i }).click();
    await page.getByRole("button", { name: /consultar assunto selecionado/i }).click();
    await expect(page.getByText(/ferramentas: read_fire_context/i)).toBeVisible({ timeout: 10000 });

    await page.screenshot({
      path: path.join(CAPTURE_DIR, "copilot-r4b_light_1366x768.png"),
      fullPage: true,
    });

    expect(errors).toEqual([]);
  });

  test("Consolidated AI Settings: 6 operational states, loopback probe, and read-only activation", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);

    await page.goto("/settings?tab=ai");
    await expect(page.getByText(/estados operacionais consolidados/i)).toBeVisible({
      timeout: 10000,
    });
    await expect(page.getByText(/inferência bloqueada \(r4\)/i)).toBeVisible();
    await expect(page.getByText(/trilha durável pendente/i)).toBeVisible();

    // Run loopback probe and confirm inference remains blocked despite positive probe
    await page.getByRole("button", { name: /verificar disponibilidade local/i }).click();
    await expect(page.getByText(/qwen3\.5:4b-q4_K_M/i).first()).toBeVisible({ timeout: 10000 });
    await expect(page.getByText(/sonda positiva não libera inferência/i)).toBeVisible();

    // Dark mode screenshot
    await page.evaluate(() => {
      document.documentElement.classList.add("dark");
    });
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "settings-ai-consolidated_dark_1366x768.png"),
      fullPage: true,
    });

    expect(errors).toEqual([]);
  });
});
