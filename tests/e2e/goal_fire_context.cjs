// Run with the existing planning_saved_scenarios_backend.py disposable harness.
const { chromium, expect } = require("playwright/test");
const fs = require("node:fs");
const path = require("node:path");

const evidence = process.env.SAVED_SCENARIOS_E2E_ROOT;
const frontend = "http://127.0.0.1:3099";
const backend = "http://127.0.0.1:8097";
const goals = backend + "/api/v1/goals";
const analysis = backend + "/api/v1/fire/analysis";
const firePath = "/wealth-intelligence/fire";
const goalsPath = "/wealth-intelligence/goals";
const credentials = JSON.parse(fs.readFileSync(path.join(evidence, "saved-scenarios-auth.json"), "utf8"));
const assumptions = {
  "Patrimônio inicial (BRL)": "125.000,01",
  "Gasto mensal desejado (BRL)": "4.200,75",
  "Taxa anual de retirada (% a.a.)": "4",
  "Aporte mensal do cenário (BRL)": "850,25",
  "Horizonte (meses)": "120",
  "Retorno anual esperado (% a.a.)": "5,25",
};

async function createGoal(api, headers, name, goal_type) {
  const response = await api.post(goals, { headers, data: {
    name, goal_type, target_amount: 876543.21, current_amount: 23456.78,
    monthly_contribution: 4567.89, target_date: "2041-11-23",
  } });
  expect(response.status()).toBe(201);
  return response.json();
}

async function checkJourney(browser, viewport) {
  const desktop = viewport.width === 798;
  const context = await browser.newContext({ viewport });
  try {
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
    const suffix = desktop ? "desktop" : "mobile";
    const retirement = await createGoal(context.request, headers, "Aposentadoria sintética · " + suffix, "RETIREMENT");
    const independence = await createGoal(context.request, headers, "Independência sintética · " + suffix, "FINANCIAL_INDEPENDENCE");
    const travel = await createGoal(context.request, headers, "Viagem sintética · " + suffix, "TRAVEL");
    const paused = await createGoal(context.request, headers, "Aposentadoria pausada · " + suffix, "RETIREMENT");
    const removed = await createGoal(context.request, headers, "Meta removida · " + suffix, "RETIREMENT");
    expect((await context.request.put(goals + "/" + paused.id, { headers, data: { status: "PAUSED" } })).status()).toBe(200);

    await context.addInitScript(({ token, user }) => {
      localStorage.setItem("fin_token", token);
      localStorage.setItem("fin_user", JSON.stringify(user));
    }, { token: identity.access_token, user: identity.user });

    const page = await context.newPage();
    await page.clock.setFixedTime(new Date());
    const calculations = [];
    page.on("request", request => {
      if (request.method() === "POST" && request.url() === analysis) calculations.push(request.postDataJSON());
    });
    const button = name => page.getByRole("button", { name });
    const input = name => page.getByLabel(name, { exact: true });
    const card = goal => page.getByRole("article").filter({ has: page.getByRole("heading", { name: goal.name, exact: true }) });
    const continueFrom = goal => card(goal).getByRole("link", { name: "Continuar no FIRE" });
    const panel = page.getByRole("region", { name: "Meta de origem" });
    const result = page.getByRole("region", { name: "Resultado da análise" });
    const reread = goal => page.waitForResponse(response => response.url() === goals + "/" + goal.id
      && response.request().method() === "GET");
    const capture = (name, locator) => locator
      ? locator.screenshot({ path: path.join(evidence, name + ".png") })
      : page.screenshot({ path: path.join(evidence, name + ".png"), fullPage: true });
    const checkAssumptions = async () => {
      await expect(button("Previsão de alcance")).toHaveAttribute("aria-pressed", "true");
      await expect(button(/Valor informado por mim/)).toHaveAttribute("aria-pressed", "true");
      for (const [label, value] of Object.entries(assumptions)) await expect(input(label)).toHaveValue(value);
    };
    const calculate = async () => {
      const sent = page.waitForResponse(response => response.url() === analysis && response.request().method() === "POST");
      await button("Projetar data").click();
      const response = await sent;
      expect(response.status()).toBe(200);
      await expect(result).toBeVisible();
      return response.json();
    };
    const openGoals = async () => {
      await page.getByRole("navigation", { name: "Navegação da seção" }).locator('a[href="' + goalsPath + '"]').click();
      await expect(page).toHaveURL(frontend + goalsPath);
    };

    await page.goto(frontend + firePath);
    await button("Previsão de alcance").click();
    await button(/Valor informado por mim/).click();
    for (const [label, value] of Object.entries(assumptions)) await input(label).fill(value);
    await openGoals();
    await expect(continueFrom(retirement)).toBeVisible();
    await expect(continueFrom(independence)).toBeVisible();
    for (const goal of [travel, paused]) {
      await expect(card(goal)).toBeVisible();
      await expect(continueFrom(goal)).toHaveCount(0);
    }
    await expect(card(retirement).getByRole("link", { name: "Simular esta meta" })).toBeVisible();
    if (desktop) {
      await capture("01-goals-elegivel-desktop", card(retirement));
      await capture("02-goals-inelegivel-desktop", card(travel));
    }

    const chosen = desktop ? retirement : independence;
    const viewed = reread(chosen);
    await continueFrom(chosen).click();
    expect((await viewed).status()).toBe(200);
    await expect(page).toHaveURL(frontend + firePath);
    await expect(panel).toContainText(chosen.name);
    await expect(panel).toContainText(desktop ? "Goals · Aposentadoria" : "Goals · Independência Financeira");
    await expect(panel).not.toContainText(/R\$|23\.456|876\.543|4\.567/);
    await expect(button("Projetar data")).toBeDisabled();
    await button("Confirmar contexto").click();
    await expect(panel.getByRole("status")).toHaveText("Contexto confirmado");
    await expect(page.getByRole("region", { name: "Revisar premissas do Planning" })).toHaveCount(0);
    await checkAssumptions();
    expect(calculations).toHaveLength(0);
    await capture(desktop ? "03-fire-contexto-confirmado-desktop" : "06-fire-contexto-confirmado-mobile");

    const checkedAgain = reread(chosen);
    const contextualResult = await calculate();
    expect((await checkedAgain).status()).toBe(200);
    expect(calculations).toHaveLength(1);
    const contextualRequest = calculations[0];
    expect(contextualRequest).toEqual({
      analysis_type: "PROJECTED_DATE", as_of_date: expect.any(String),
      initial_wealth: { source: "USER_PROVIDED_SCENARIO", amount: "125000.01", observed_at: expect.any(String) },
      monthly_retirement_spending: "4200.75", assumed_annual_withdrawal_rate: "0.04",
      scenario_monthly_contribution: "850.25", expected_return_rate: "0.0525",
      return_type: "REAL", horizon_months: 120,
    });
    expect(contextualResult.provenance.initial_wealth_fact.source).toBe("USER_PROVIDED_SCENARIO");
    if (desktop) await capture("04-fire-execucao-explicita-desktop");

    await button("Descartar contexto").click();
    await expect(panel).toHaveCount(0);
    await expect(result).toBeVisible();
    await expect(result).not.toContainText("Premissas alteradas");
    await checkAssumptions();
    expect(calculations).toHaveLength(1);
    if (desktop) await capture("05-fire-descarte-resultado-preservado-desktop");
    expect(await calculate()).toEqual(contextualResult);
    expect(calculations).toEqual([contextualRequest, contextualRequest]);

    await openGoals();
    await expect(continueFrom(removed)).toBeVisible();
    expect((await context.request.delete(goals + "/" + removed.id, { headers })).status()).toBe(204);
    const missing = reread(removed);
    await continueFrom(removed).click();
    expect((await missing).status()).toBe(404);
    await expect(page.getByText(/O contexto da meta está indisponível/)).toBeVisible();
    await expect(page.getByText(removed.name, { exact: true })).toHaveCount(0);
    await expect(panel).toHaveCount(0);
    await expect(button("Projetar data")).toBeEnabled();
    await checkAssumptions();
    expect(calculations).toHaveLength(2);
    if (desktop) await capture("07-fire-meta-removida-desktop");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    expect(external).toEqual([]);
    console.log(JSON.stringify({ viewport, eligible: 2, ineligible: 2, removed: 404,
      explicitCalculations: calculations.length, sameFinancialPayload: true, externalRequests: external.length }));
  } finally {
    await context.close();
  }
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE });
  try {
    for (const viewport of [{ width: 798, height: 676 }, { width: 390, height: 844 }]) {
      await checkJourney(browser, viewport);
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
