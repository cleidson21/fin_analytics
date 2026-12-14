import { expect, test } from "@playwright/test";

test("synthetic owner can inspect Monitor, Market, Explore, Income and CVM states", async ({ page, request }) => {
  const anonymous = await request.get("http://127.0.0.1:38080/api/v1/monitor/rules");
  expect(anonymous.status()).toBe(401);
  await page.goto("/login");
  await page.locator('input[type="text"]').fill("e2e@example.test");
  await page.locator('input[type="password"]').fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token"))).toBe("synthetic-e2e-token");

  await page.goto("/wealth/monitor");
  await expect(page.getByRole("heading", { name: "Monitor" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Criar regra" })).toBeVisible();

  await page.goto("/wealth/market");
  await expect(page.getByRole("heading", { name: "Mercado", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Consultar índice CVM" }).click();
  await expect(page.getByText("Documento sintético")).toBeVisible();
  await page.getByRole("button", { name: "Consultar avisos oficiais" }).click();
  await expect(page.getByText("Aviso sintético para revisão")).toBeVisible();
  await expect(page.getByText(/Eventos anunciados elegíveis: 0/)).toBeVisible();
  await page.getByLabel("Ativo").selectOption("B3:SYNTH4");
  await expect(page.getByText(/SYNTHETIC_UNAVAILABLE/)).toBeVisible();

  await page.goto("/wealth/explore");
  await expect(page.getByText("B3:WEGE3")).toBeVisible();
  await page.getByRole("button", { name: "Comparar DFP 2024–2025" }).click();
  await expect(page.getByText(/ROE: 15%/)).toBeVisible();
  await page.getByRole("combobox", { name: "FCA referência" }).selectOption("2024");
  await page.getByRole("button", { name: "Vínculos documentais FCA" }).click();
  await expect(page.getByText(/B3:PETR4 · CONFIRMED em 2024-01-01/)).toBeVisible();

  await page.goto("/wealth/allocation");
  await expect(page.getByText(/Cadastro aguardando ativação da migration/)).toBeVisible();
  await expect(page.getByRole("button", { name: /Salvar distribuição/ })).toHaveCount(0);
  await page.getByLabel("Patrimônio declarado", { exact: true }).fill("1000.00");
  await page.getByLabel("Aporte declarado", { exact: true }).fill("100.00");
  await page.getByLabel("Atual Ações").fill("60");
  await page.getByLabel("Atual Renda Fixa").fill("40");
  await page.getByLabel("Desejada Ações").fill("50");
  await page.getByLabel("Desejada Renda Fixa").fill("50");
  await page.getByLabel("Aporte Renda Fixa").fill("100.00");
  await page.getByRole("button", { name: "Calcular cenário declarado" }).click();
  await expect(page.getByText(/Patrimônio hipotético declarado: 1000.00 BRL; após aporte: 1100.00 BRL/)).toBeVisible();
  await page.getByRole("combobox", { name: "Base atual declarada" }).selectOption("AMOUNTS");
  await page.getByLabel("Atual Ações").fill("600.00");
  await page.getByLabel("Atual Renda Fixa").fill("400.00");
  await page.getByLabel("Não aportar").last().check();
  await page.getByRole("button", { name: "Calcular cenário declarado" }).click();
  await expect(page.getByText(/Patrimônio hipotético declarado: 1000.00 BRL/)).toBeVisible();

  await page.goto("/wealth-intelligence/insights");
  await expect(page.getByRole("heading", { name: "Central de inteligência" })).toBeVisible();
  await expect(page.getByText(/Despesas elegíveis observadas: 120.00 BRL/)).toBeVisible();
  await page.getByRole("combobox", { name: "Filtrar fonte" }).selectOption("MONTHLY_BUDGET");
  await expect(page.getByText(/Limite orçamentário excedido/)).toBeVisible();
  await expect(page.getByText(/Despesas elegíveis observadas: 120.00 BRL/)).toHaveCount(0);
  await page.getByRole("combobox", { name: "Recorte" }).selectOption("BUDGET");
  await page.getByRole("button", { name: "Gerar briefing" }).click();
  await expect(page.getByText(/Briefing orçamentário sintético/)).toBeVisible();
  await page.getByRole("button", { name: "Consultar", exact: true }).click();
  await expect(page.getByText(/DETERMINISTIC_NO_LLM.v1/)).toBeVisible();

  await page.goto("/settings");
  await expect(page.getByText(/Banco: revisão SYNTHETIC/)).toBeVisible();
  await page.getByRole("button", { name: "Verificar backups OPS" }).click();
  await expect(page.getByText(/Inventário NO_RECOGNIZED_BACKUPS/)).toBeVisible();

  await page.goto("/governance/database");
  await expect(page.getByText(/Schema instalado/)).toBeVisible();
  await expect(page.getByText(/Chaves estrangeiras/)).toBeVisible();
  await expect(page.getByText(/Sem violações detectadas/)).toBeVisible();
  await expect(page.getByRole("button", { name: /VACUUM|ANALYZE/ })).toHaveCount(0);

  await page.goto("/governance/reconciliation");
  await expect(page.getByText(/Fontes avaliadas separadamente/)).toBeVisible();
  await expect(page.getByText(/Divergências:\s*não avaliadas/)).toBeVisible();
  await expect(page.getByRole("button", { name: /Confirmar Match/ })).toHaveCount(0);

  await page.goto("/wealth/dividends");
  await expect(page.getByText(/1 eventos registrados/)).toBeVisible();
  await expect(page.getByText(/moeda de apresentação não comprovada/).first()).toBeVisible();
  await expect(page.getByText(/Agregado indisponível/)).toBeVisible();
});
