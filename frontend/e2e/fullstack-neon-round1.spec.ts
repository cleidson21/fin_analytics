import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";

const CAPTURE_DIR = path.resolve(
  process.env.FIN_E2E_CAPTURE_DIR || ".visual-catalog",
  "fullstack-neon-r1",
);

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

test.describe("Full-Stack Neon Round 1 — Codex Contracts & Wealth Intelligence", () => {
  test("verifies Imports filters, correction_impact, Monitor domain, Goals monitoring+batch, Intelligence next_steps and Settings ai_runtime+wealth_authorization", async ({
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

    // 1. Governance Imports — server-side source_domain, status & filename search q
    await page.goto("/governance/imports", { waitUntil: "networkidle" });
    await expect(page.getByText("ativos_dez_2026.csv")).toBeVisible();
    await expect(page.getByText("API Pierre")).toBeVisible();

    await page.getByRole("tab", { name: "Pierre Finance" }).click();
    await expect(page.getByText("API Pierre")).toBeVisible();
    await expect(page.getByText("ativos_dez_2026.csv")).toHaveCount(0);

    await page.getByRole("tab", { name: "MyProfit" }).click();
    await page.getByPlaceholder("Buscar por nome do arquivo…").fill("ativos_dez");
    await expect(page.getByText("ativos_dez_2026.csv")).toBeVisible();
    await expect(page.getByText("proventos_dez_2026.csv")).toHaveCount(0);

    // 2. Import Detail — correction_impact read-only diagnostic (no correction button)
    await page.goto("/governance/imports/syn-run-ativos");
    await expect(page.getByText("Diagnóstico de impacto de correção")).toBeVisible();
    await expect(page.getByText("Composição informada da carteira")).toBeVisible();
    await expect(page.getByRole("button", { name: /retificar|corrigir/i })).toHaveCount(0);
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "import-detail-impact_dark_1366x768.png"),
      fullPage: false,
    });

    // 3. Goals — Goal Monitoring Overview (gap_amount) + Batch Contribution Drawer
    await page.goto("/goals");
    await expect(page.getByText(/Faltam R\$\s*17\.500,00/)).toBeVisible();
    await page.getByRole("button", { name: /Simular aportes/i }).click();
    await expect(page.getByText("Simular aportes em conjunto")).toBeVisible();
    await page.getByRole("button", { name: /Calcular aportes necessários/i }).click();
    await expect(page.getByText(/R\$\s*15\.018,55\/mês/)).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "goals-batch-drawer_dark_1366x768.png"),
      fullPage: false,
    });

    // 4. Central de Inteligência — next_steps, pt-BR source labels, new GOALS/PORTFOLIO intents
    await page.goto("/wealth-intelligence/insights", { waitUntil: "networkidle" });
    await setTheme(page, "light");
    await expect(page.getByText("Concluir revisão de importações pendentes")).toBeVisible();
    await expect(page.locator("article").getByText("Orçamento mensal").first()).toBeVisible();
    await expect(page.locator("article").getByText("Composição informada").first()).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "intelligence-next-steps_light_1366x768.png"),
      fullPage: false,
    });

    // 5. Settings — exact ai_runtime + wealth_authorization
    await page.goto("/settings");
    await expect(
      page.getByText(
        "Investimentos · Escopo independente desativado (usando autorização local principal)",
      ),
    ).toBeVisible();
    await page.getByRole("tab", { name: "Inteligência Artificial" }).click();
    await expect(
      page.getByRole("region", { name: "Política de Inteligência Artificial" })
        .getByText("Execução generativa bloqueada"),
    ).toBeVisible();
    await expect(page.getByText("Implementada (não sondada)")).toBeVisible();
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "settings-ai-runtime_light_1366x768.png"),
      fullPage: false,
    });

    // 6. Monitor — domain=MACRO & domain=BUDGET selector
    await page.goto("/wealth/monitor");
    await expect(page.getByRole("tab", { name: "Indicadores macro" })).toBeVisible();
    await page.getByRole("tab", { name: "Indicadores macro" }).click();
    await expect(page.getByText("Regras e ocorrências sobre séries públicas (BCB)")).toBeVisible();

    expect(hydrationErrors).toEqual([]);
    expect(pageErrors).toEqual([]);
  });
});
