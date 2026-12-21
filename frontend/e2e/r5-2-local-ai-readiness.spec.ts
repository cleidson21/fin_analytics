import { expect, test, type Page } from "@playwright/test";

async function loginSynthetic(page: Page) {
  await page.goto("/login");
  await page.getByLabel(/e-?mail/i).fill("e2e@example.test");
  await page.getByLabel(/^senha/i).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: /entrar/i }).click();
  await page.waitForURL((url: URL) => !url.pathname.includes("/login"), { timeout: 15000 });
}

test.describe("R5.2 Local AI Readiness — Settings, Advisor, Copilot & ProjectionExplainerCard", () => {
  test("Settings AI defaults to 4B recommended, warns on 9B experimental, and keeps R4 gate closed", async ({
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

    await page.goto("/settings?tab=ai");
    const select = page.getByLabel("Modelo selecionado");
    await expect(select).toBeVisible({ timeout: 10000 });
    await expect(select).toHaveValue("qwen3.5:4b-q4_K_M");
    await expect(page.getByText(/homologado · padrão/i)).toBeVisible();
    await expect(page.getByText(/inferência bloqueada \(r4\)/i)).toBeVisible();

    // Selecting experimental 9B shows explicit VRAM offload warning and does NOT open any gate
    await select.selectOption("qwen3.5:9b-q4_K_M");
    await expect(page.getByText(/experimental · limite vram/i)).toBeVisible();
    await expect(page.getByRole("note")).toContainText(/8 GB VRAM/i);
    await expect(page.getByText(/inferência bloqueada \(r4\)/i)).toBeVisible();

    // Return to recommended 4B
    await select.selectOption("qwen3.5:4b-q4_K_M");
    await expect(select).toHaveValue("qwen3.5:4b-q4_K_M");

    expect(errors).toEqual([]);
  });

  test("Advisor & Copilot enforce server policy even when frontend selects experimental 9B", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);

    await page.goto("/wealth-intelligence/insights");
    await page.getByRole("tab", { name: /advisor/i }).click();

    const advisorSelect = page.locator("#advisor-local-model");
    await expect(advisorSelect).toHaveValue("qwen3.5:4b-q4_K_M");
    await advisorSelect.selectOption("qwen3.5:9b-q4_K_M");

    const [advisorResp] = await Promise.all([
      page.waitForResponse((r) => r.url().includes("/api/v1/ai/advisor/analyze")),
      page.getByRole("button", { name: /gerar diagnóstico/i }).click(),
    ]);
    const advisorJson = await advisorResp.json();
    expect(advisorJson.selected_model_id).toBe("qwen3.5:9b-q4_K_M");
    expect(advisorJson.effective_model_id).toBe("qwen3.5:4b-q4_K_M");
    expect(advisorJson.preference_overridden_by_server).toBe(true);
    expect(advisorJson.llm_used).toBe(false);

    // Switch to Copilot tab; preference is synchronized, server still enforces 4B + R4 closed
    await page.getByRole("tab", { name: /copilot guiado/i }).click();
    const copilotSelect = page.locator("#copilot-local-model");
    await expect(copilotSelect).toHaveValue("qwen3.5:9b-q4_K_M");

    const [copilotResp] = await Promise.all([
      page.waitForResponse((r) => r.url().includes("/api/v1/ai/copilot/query")),
      page.getByRole("button", { name: /consultar assunto selecionado/i }).click(),
    ]);
    const copilotJson = await copilotResp.json();
    expect(copilotJson.effective_model_id).toBe("qwen3.5:4b-q4_K_M");
    expect(copilotJson.preference_overridden_by_server).toBe(true);
    expect(copilotJson.llm_used).toBe(false);

    expect(errors).toEqual([]);
  });

  test("Planning ProjectionExplainerCard renders Engine facts and keeps local inference gated", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));

    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);

    await page.goto("/wealth-intelligence/planning");
    await expect(page.getByRole("button", { name: /executar projeção/i })).toBeVisible({
      timeout: 15000,
    });
    await page.getByRole("textbox", { name: "Patrimônio inicial" }).fill("50000");
    await page.getByLabel(/aporte mensal/i).fill("1500");
    await page.getByLabel(/retorno esperado ao ano/i).fill("10");
    await page.getByLabel(/horizonte \(meses\)/i).fill("24");
    await page.getByRole("button", { name: /executar projeção/i }).click();

    const explainerRegion = page.getByRole("region", { name: /explicador financeiro local/i });
    await expect(explainerRegion).toBeVisible({ timeout: 10000 });

    const [explainResp] = await Promise.all([
      page.waitForResponse((r) => r.url().includes("/api/v1/ai/explain-projection")),
      explainerRegion.getByRole("button", { name: /explicar projeção/i }).click(),
    ]);
    const explainJson = await explainResp.json();
    expect(explainJson.state).toBe("BLOCKED");
    expect(explainJson.llm_used).toBe(false);
    expect(explainJson.effective_model_id).toBe("qwen3.5:4b-q4_K_M");

    await expect(explainerRegion.getByText(/inferência local bloqueada \(r4\)/i).first()).toBeVisible();
    await expect(explainerRegion.getByText(/91\.450,25/)).toBeVisible();
    await expect(explainerRegion.getByText(/projeção condicionada às premissas/i)).toBeVisible();

    expect(errors).toEqual([]);
  });
});
