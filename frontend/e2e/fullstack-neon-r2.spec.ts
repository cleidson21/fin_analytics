import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";

const CAPTURE_DIR =
  "C:/Users/Cleidson/.gemini/antigravity/brain/67420a20-a420-4a1c-aeca-40e3d2266c3c/captures/fullstack-neon-r2";

async function loginSynthetic(page: import("@playwright/test").Page) {
  await page.goto("/login", { waitUntil: "networkidle" });
  await page.getByLabel("E-mail", { exact: true }).fill("e2e@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect(page).toHaveURL(/\/$/);
}

async function setTheme(page: import("@playwright/test").Page, theme: "dark" | "light") {
  await page.evaluate((selectedTheme) => {
    window.localStorage.setItem("finanalytics_theme", selectedTheme);
    window.localStorage.setItem("theme", selectedTheme);
    document.documentElement.classList.toggle("dark", selectedTheme === "dark");
    document.documentElement.classList.toggle("light", selectedTheme === "light");
  }, theme);
}

test.describe("Full-Stack Neon R2 — Persistent Briefings, Ollama Probe & Wealth Intelligence Polish", () => {
  test("verifies persistent briefings lifecycle, pt-BR fact formatting, Goals capacity disclaimer and Settings Ollama probe", async ({
    page,
  }) => {
    fs.mkdirSync(CAPTURE_DIR, { recursive: true });
    const hydrationErrors: string[] = [];
    const pageErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error" && /hydrat|did not match|server rendered/i.test(msg.text())) {
        hydrationErrors.push(msg.text());
      }
    });
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);
    await setTheme(page, "dark");

    // 1. Central de Inteligência — formatted pt-BR fact values, dates & coverage (zero raw SOURCE_OBSERVED)
    await page.goto("/wealth-intelligence/insights", { waitUntil: "networkidle" });
    await expect(page.getByText("R$ 67.176,40")).toBeVisible();
    await expect(page.getByText(/02\/12\/2026/)).toBeVisible();
    await expect(page.getByText(/Informado pelo MyProfit/)).toBeVisible();
    await expect(page.getByText("SOURCE_OBSERVED")).toHaveCount(0);

    // 2. Persistent Briefings tab — live preview vs saved snapshot + history
    await page.getByRole("tab", { name: /Briefings/i }).click();
    await expect(page.getByText(/Histórico salvo \(1\)/i)).toBeVisible();

    await page.getByRole("button", { name: /Gerar briefing/i }).click();
    await expect(page.getByText("Recomputação atual (não salva)")).toBeVisible();

    await page.getByRole("button", { name: /Salvar no histórico/i }).click();
    await expect(page.getByText(/Histórico persistido · #1/)).toBeVisible();
    await expect(page.getByText(/Snapshot persistido \(MONTHLY/)).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "briefings-persisted_dark_1366x768.png"),
      fullPage: false,
    });

    // 3. Settings — explicit on-demand Ollama local probe (Qwen 3.5 4B, execution suspended)
    await page.goto("/settings", { waitUntil: "networkidle" });
    await setTheme(page, "light");
    await page.getByRole("tab", { name: "Inteligência Artificial" }).click();
    await page.getByRole("button", { name: "Verificar disponibilidade local" }).click();
    await expect(page.getByText("Serviço encontrado · modelos identificados").first()).toBeVisible();
    await expect(page.getByText("Execução suspensa")).toBeVisible();
    await expect(page.getByText("Qwen 3.5 4B: detectado (qwen3.5:4b-q4_K_M)")).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "settings-ollama-probe_light_1366x768.png"),
      fullPage: false,
    });

    // 4. Goals — Batch contribution drawer distinguishes required contribution vs available capacity
    await page.goto("/goals", { waitUntil: "networkidle" });
    await page.getByRole("button", { name: /Simular aportes/i }).click();
    await expect(page.getByText("Aporte necessário ≠ capacidade disponível")).toBeVisible();

    expect(hydrationErrors).toEqual([]);
    expect(pageErrors).toEqual([]);
  });
});
