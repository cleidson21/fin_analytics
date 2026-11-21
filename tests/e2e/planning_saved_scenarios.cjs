// Real JWT and app, disposable SQLite, controlled browser network.
const { chromium, expect } = require("playwright/test");
const fs = require("node:fs");
const path = require("node:path");

const evidence = process.env.SAVED_SCENARIOS_E2E_ROOT;
const frontend = "http://127.0.0.1:3007";
const backend = "http://127.0.0.1:8097";
const credentials = JSON.parse(fs.readFileSync(path.join(evidence, "saved-scenarios-auth.json"), "utf8"));
const collection = backend + "/api/v1/planning/saved-scenarios";

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE });
  try {
    for (const viewport of [{ width: 798, height: 676 }, { width: 390, height: 844 }]) {
      const context = await browser.newContext({ viewport });
      const external = [];
      await context.route("**/*", route => {
        const origin = new URL(route.request().url()).origin;
        if ([frontend, backend].includes(origin)) return route.continue();
        external.push(origin);
        return route.abort();
      });
      const login = await context.request.post(backend + "/api/v1/auth/login", { data: credentials });
      expect(login.status()).toBe(200);
      const identity = await login.json();
      const headers = { Authorization: "Bearer " + identity.access_token };
      await context.addInitScript(({ token, user }) => {
        localStorage.setItem("fin_token", token);
        localStorage.setItem("fin_user", JSON.stringify(user));
      }, { token: identity.access_token, user: identity.user });

      const page = await context.newPage();
      let projections = 0;
      page.on("request", request => {
        if (request.method() === "POST" && request.url().endsWith("/planning/projection")) projections++;
      });
      const button = name => page.getByRole("button", { name, exact: true });
      const scenarioName = "Cenário sintético " + viewport.width;
      const panel = page.getByRole("region", { name: "Meus cenários" });
      await page.goto(frontend + "/wealth-intelligence/planning?intent=simulate");
      await page.getByLabel("Patrimônio inicial", { exact: true }).fill("12.345,67");
      await page.getByLabel("Aporte mensal", { exact: true }).fill("125,50");
      await page.getByLabel("Retorno esperado ao ano", { exact: true }).fill("6,25");
      await page.getByLabel("Horizonte (meses)", { exact: true }).fill("12");
      await page.getByRole("button", { name: /Opções avançadas/ }).click();
      await page.getByLabel("Data-base personalizada").fill("21/11/2026");
      await button("Meus cenários").click();
      await expect(panel.getByText("Nenhum cenário salvo.")).toBeVisible();
      await page.getByLabel("Nome do cenário").fill(scenarioName);
      const firstCreate = page.waitForResponse(response => response.url() === collection && response.request().method() === "POST");
      await button("Salvar cenário").click();
      const created = await firstCreate;
      expect(created.status()).toBe(201);
      const { id } = await created.json();
      await expect(panel.getByText("Cenário salvo.", { exact: true })).toBeVisible();
      await expect(panel.getByText(scenarioName, { exact: true })).toBeVisible();
      expect(projections).toBe(0);
      await panel.screenshot({ path: path.join(evidence, `saved-list-${viewport.width}.png`) });

      await page.reload();
      await button("Meus cenários").click();
      await expect(panel.getByText(scenarioName, { exact: true })).toBeVisible();
      await button("Retomar").click();
      await expect(panel.getByText(/Cenário retomado/)).toBeVisible();
      await expect(page.getByLabel("Aporte mensal", { exact: true })).toHaveValue("R$ 125,50");
      await expect(panel.getByText(/Data-base salva 21\/11\/2026/)).toBeVisible();
      expect(projections).toBe(0);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      await page.screenshot({ path: path.join(evidence, `saved-resumed-${viewport.width}.png`), fullPage: true });

      const projection = page.waitForResponse(response => response.url().endsWith("/planning/projection"));
      await button("Executar projeção").click();
      expect((await projection).status()).toBe(200);
      expect(projections).toBe(1);
      await page.getByLabel("Nome do cenário").fill(scenarioName + " editado");
      await button("Atualizar cenário").click();
      await expect(panel.getByText("Cenário atualizado.")).toBeVisible();
      const saved = await (await context.request.get(collection + "/" + id, { headers })).json();
      expect(saved.revision).toBe(2);
      expect(saved.projection.assumptions.as_of_date).toBe("2026-11-21");
      const update = await context.request.put(collection + "/" + id, { headers, data: {
        name: scenarioName + " externo", projection: saved.projection, expected_revision: 2,
      } });
      expect(update.status()).toBe(200);
      await page.getByLabel("Nome do cenário").fill("Edição local");
      await button("Atualizar cenário").click();
      await expect(panel.getByRole("alert")).toContainText("O cenário mudou");
      await expect(page.getByLabel("Nome do cenário")).toHaveValue("Edição local");
      await panel.screenshot({ path: path.join(evidence, `saved-conflict-${viewport.width}.png`) });

      await button("Atualizar lista").click();
      await expect(panel.getByText(scenarioName + " externo")).toBeVisible();
      await button("Excluir").click();
      await expect(panel.getByRole("group", { name: "Confirmar exclusão" })).toBeVisible();
      await button("Confirmar exclusão").click();
      await expect(panel.getByText("Cenário excluído.")).toBeVisible();
      await expect(panel.getByText("Nenhum cenário salvo.")).toBeVisible();
      expect((await context.request.get(collection + "/" + id, { headers })).status()).toBe(404);
      await button("Comparar a partir desta projeção").click();
      await expect(page).toHaveURL(/intent=compare/);
      expect(projections).toBe(1);
      expect(external).toEqual([]);
      await context.close();
      console.log(`Saved scenarios passed at ${viewport.width}×${viewport.height}.`);
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
