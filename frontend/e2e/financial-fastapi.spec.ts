import { expect, test } from "@playwright/test";

const apiPort = Number(process.env.FIN_E2E_API_PORT || 38991);
const webPort = Number(process.env.FIN_E2E_WEB_PORT || 31991);
const api = `http://127.0.0.1:${apiPort}/api/v1`;

test("real Next and FastAPI share only synthetic owned financial facts", async ({ page, context }) => {
  const allowed = new Set([`http://127.0.0.1:${webPort}`, `http://127.0.0.1:${apiPort}`]);
  await context.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if ((url.protocol === "http:" || url.protocol === "https:") && !allowed.has(url.origin))
      return route.abort("blockedbyclient");
    return route.continue();
  });

  await page.goto("/login", { waitUntil: "domcontentloaded", timeout: 60_000 });
  await expect(page.getByRole("button", { name: "Entrar", exact: true })).toBeEnabled();
  await expect(page.getByLabel("E-mail")).toBeVisible();
  await page.getByLabel("E-mail").fill("financial-control@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  const loginResponse = page.waitForResponse((response) =>
    response.url() === `${api}/auth/login` && response.status() === 200);
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await loginResponse;
  expect(new URL(page.url()).search).toBe("");
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token")), { timeout: 15_000 }).not.toBeNull();
  const token = await page.evaluate(() => localStorage.getItem("fin_token"));
  expect(token).toBeTruthy();
  const headers = { Authorization: `Bearer ${token}` };

  await page.goto("/categories");
  await page.waitForLoadState("networkidle");
  await page.getByRole("tab", { name: "Categorias próprias" }).click();
  await expect(page.getByRole("tab", { name: "Categorias próprias" })).toHaveAttribute("aria-selected", "true");
  await page.getByLabel("Nome da categoria própria").fill("Synthetic browser category");
  await page.getByRole("button", { name: "Criar categoria" }).click();
  await expect(page.getByText("Synthetic browser category")).toBeVisible();
  const own = await context.request.get(`${api}/categories/own`, { headers });
  expect(own.ok()).toBeTruthy();
  expect((await own.json()).some((row: { display_name: string }) => row.display_name === "Synthetic browser category"))
    .toBeTruthy();

  const month = new Date().toISOString().slice(0, 7);
  const saved = await context.request.put(`${api}/budget/monthly/limits`, { headers, data: {
    month, category_provider: "pierre", category_name: "Synthetic services",
    limit_brl: "123.45", expected_revision: 0,
  } });
  expect(saved.status()).toBe(200);
  const budget = await context.request.get(`${api}/budget/monthly/${month}`, { headers });
  expect(budget.status()).toBe(200);
  expect((await budget.json()).categories.some((row: { limit_brl: string | null }) => row.limit_brl === "123.45"))
    .toBeTruthy();
  await page.goto(`/budget?month=${month}`);
  await expect(page.locator("body")).toContainText("123,45");

  const candidates = await context.request.get(`${api}/recurring-expenses?include_occurrences=false`, { headers });
  expect(candidates.status()).toBe(200);
  const collection = await candidates.json();
  expect(collection.candidates).toHaveLength(1);
  expect(collection.candidates[0].occurrences).toBeUndefined();
  const occurrences = await context.request.get(
    `${api}/recurring-expenses/${collection.candidates[0].candidate_id}/occurrences`, { headers });
  expect(occurrences.status()).toBe(200);
  expect((await occurrences.json()).occurrence_count).toBe(3);
  await page.goto("/recurring-expenses");
  await expect(page.locator("body")).toContainText("Synthetic monthly service");

  const installments = await context.request.get(`${api}/pierre/installments/observed?q=observed`, { headers });
  expect(installments.status()).toBe(200);
  expect((await installments.json()).filtered_summary.complete_metadata_count).toBe(1);
  await page.goto("/installments");
  await expect(page.locator("body")).toContainText("Synthetic observed installment");
  await page.getByRole("button", { name: "Filtros", exact: true }).click();
  await page.getByLabel("Por página").selectOption("25");
  await expect(page.getByText("Página 1 de 2")).toBeVisible();
  await page.getByRole("button", { name: "Próxima" }).click();
  await expect(page.getByText("Página 2 de 2")).toBeVisible();
  await page.getByRole("tab", { name: "Incompletas" }).click();
  await expect(page.locator("body")).toContainText("Synthetic extra installment 26");
  await page.getByRole("tab", { name: "Todas" }).click();
  await page.getByRole("searchbox", { name: "Buscar parcela por descrição" }).fill("Synthetic observed");
  await expect(page.locator("body")).toContainText("Synthetic observed installment");
  await expect(page.getByRole("button", { name: "Próxima" })).toHaveCount(0);

  const readiness = await context.request.get(`${api}/investments/portfolio-readiness`, { headers });
  expect(readiness.status()).toBe(200);
  const evidence = await readiness.json();
  expect(evidence.state).toBe("EVIDENCE_REQUIRED");
  expect(evidence.certified_position_total_brl).toBeNull();
  await page.goto("/wealth/patrimonio");
  await expect(page.locator("body")).toContainText("Composição e evolução mensal observada");
  await expect(page.locator("body")).toContainText("Cobertura parcial");
  const ownedAssets = await context.request.get(`${api}/investments/owned-assets`, { headers });
  expect(ownedAssets.status()).toBe(200);
  const owned = await ownedAssets.json();
  expect(owned.items).toHaveLength(2);
  const product = owned.items.find((item: { identity: { kind: string } }) =>
    item.identity.kind === "PRODUCT_WITHOUT_CERTIFIED_TICKER");
  if (!product) throw new Error("Synthetic product position missing");
  expect(product.identity.reported_symbol).toBeNull();
  const productDetail = await context.request.get(
    `${api}/investments/owned-assets/${product.identity.asset_id}`, { headers });
  expect(productDetail.status()).toBe(200);
  expect((await productDetail.json()).position.reported_current_value).toBeNull();
  const listed = owned.items.find((item: { identity: { reported_symbol: string | null } }) =>
    item.identity.reported_symbol === "SYNTHETIC3");
  if (!listed) throw new Error("Synthetic listed position missing");
  const ownedDetail = await context.request.get(
    `${api}/investments/owned-assets/${listed.identity.asset_id}`, { headers });
  expect(ownedDetail.status()).toBe(200);
  expect((await ownedDetail.json()).position.native_currency).toBeNull();
  await page.goto("/wealth/asset/SYNTHETIC3");
  await expect(page.locator("body")).toContainText("SYNTHETIC3");

  const allocation = await context.request.get(`${api}/investments/desired-allocation`, { headers });
  expect((await allocation.json()).state).toBe("NOT_DEFINED");
  await page.goto("/wealth/allocation");
  await expect(page.getByLabel("Distribuição patrimonial desejada")).toBeVisible();
  await page.getByLabel("Ações (%)").fill("100");
  await page.getByRole("button", { name: "Salvar distribuição de 100%" }).click();
  await expect(page.getByLabel("Distribuição patrimonial desejada")).toContainText("Revisão 1");
  const persistedAllocation = await context.request.get(`${api}/investments/desired-allocation`, { headers });
  expect((await persistedAllocation.json()).classes).toEqual([{ asset_class: "STOCK", percent: "100" }]);

  const monitor = await context.request.get(`${api}/monitor/rules`, { headers });
  expect(monitor.status()).toBe(200);
  expect((await monitor.json()).rules).toEqual([]);
  await page.goto("/wealth/monitor");
  await expect(page.getByRole("region", { name: "Regras do Monitor" })).toContainText("Nenhuma regra cadastrada");
  const income = await context.request.get(`${api}/income/payments`, { headers });
  expect(income.status()).toBe(200);
  expect((await income.json()).events).toEqual([]);
  await page.goto("/wealth/dividends");
  await expect(page.getByRole("region", { name: "Resumo mensal dos proventos" })).toBeVisible();
});

test("transaction detail opens the governed modal", async ({ page, context }) => {
  const allowed = new Set([`http://127.0.0.1:${webPort}`, `http://127.0.0.1:${apiPort}`]);
  await context.route("**/*", (route) => {
    const url = new URL(route.request().url());
    return (url.protocol === "http:" || url.protocol === "https:") && !allowed.has(url.origin)
      ? route.abort("blockedbyclient") : route.continue();
  });
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Entrar", exact: true })).toBeEnabled();
  await page.getByLabel("E-mail").fill("financial-control@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token"))).not.toBeNull();
  const transactions = page.waitForResponse((response) =>
    response.url().includes("/governance/transactions?") && response.status() === 200);
  await page.goto("/transactions");
  await transactions;
  await expect(page.getByRole("button", { name: /Editar transação Synthetic observed installment/ })).toBeVisible();
  const detail = page.waitForResponse((response) =>
    response.url().includes("/governance/transactions/pierre/observed-installment") && response.status() === 200);
  await page.getByRole("button", { name: /Editar transação Synthetic observed installment/ }).click();
  await detail;
  await expect(page.getByRole("dialog", { name: "Governança de Transação" })).toBeVisible();
});

test("public admitted asset and owner review are independent of positions", async ({ page, context }) => {
  const allowed = new Set([`http://127.0.0.1:${webPort}`, `http://127.0.0.1:${apiPort}`]);
  await context.route("**/*", (route) => {
    const url = new URL(route.request().url());
    return (url.protocol === "http:" || url.protocol === "https:") && !allowed.has(url.origin)
      ? route.abort("blockedbyclient") : route.continue();
  });
  await page.goto("/login", { waitUntil: "domcontentloaded", timeout: 60_000 });
  await expect(page.getByRole("button", { name: "Entrar", exact: true })).toBeEnabled();
  await page.getByLabel("E-mail").fill("financial-control@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token")), { timeout: 15_000 }).not.toBeNull();
  const token = await page.evaluate(() => localStorage.getItem("fin_token"));
  const headers = { Authorization: `Bearer ${token}` };

  await page.goto("/wealth/market");
  await expect(page.locator("body")).toContainText("Mercado");
  const publicAsset = await page.evaluate(async ({ url, bearer }) => {
    const response = await fetch(url, { headers: { Authorization: bearer } });
    return { status: response.status, body: await response.json() };
  }, { url: `${api}/market/assets/B3/PETR4`, bearer: `Bearer ${token}` });
  expect(publicAsset.status).toBe(200);
  expect(publicAsset.body.history.observed_sessions).toBe(3);
  expect(publicAsset.body.history.freshness).toBe("UNKNOWN");
  expect(publicAsset.body.private_position.state).toBe("NOT_INCLUDED");
  const unadmitted = await context.request.get(`${api}/market/assets/B3/KNCR11`, { headers });
  expect(unadmitted.status()).toBe(404);

  await page.goto("/governance/reconciliation");
  await expect(page.locator("body")).toContainText("MyProfit · Proventos");
  const pending = await context.request.get(`${api}/governance/pending-actions?page_size=1`, { headers });
  expect(pending.status()).toBe(200);
  expect((await pending.json()).items[0].run_id).toBe("synthetic-review-run");
});

test("synthetic MyProfit conflict requires an individual decision and preserves prior events", async ({ page, context }) => {
  const allowed = new Set([`http://127.0.0.1:${webPort}`, `http://127.0.0.1:${apiPort}`]);
  await context.route("**/*", (route) => {
    const url = new URL(route.request().url());
    return (url.protocol === "http:" || url.protocol === "https:") && !allowed.has(url.origin)
      ? route.abort("blockedbyclient") : route.continue();
  });
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Entrar", exact: true })).toBeEnabled();
  await page.getByLabel("E-mail").fill("financial-control@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token"))).not.toBeNull();
  const token = await page.evaluate(() => localStorage.getItem("fin_token"));
  const headers = { Authorization: `Bearer ${token}` };
  const upload = async (csv: string) => {
    const response = await context.request.post(`${api}/governance/imports/upload`, {
      headers, multipart: { source_type: "MYPROFIT_PROVENTOS", file: {
        name: "synthetic-proventos.csv", mimeType: "text/csv", buffer: Buffer.from(csv, "utf8"),
      } },
    });
    expect(response.status()).toBe(200);
    return (await response.json()).run_id as string;
  };
  const header = "Ativo,Recebido,Tipo,Data pgto.,Data COM,Valor por cota,Cotas\n";
  const first = header
    + 'SYNTHETIC3,"R$ 100,00",DIVIDENDO,15/01/2024,10/01/2024,"R$ 1,00",100\n'
    + 'SYNTHETIC3,"R$ 150,00",DIVIDENDO,16/01/2024,11/01/2024,"R$ 1,50",100\n';
  const firstRun = await upload(first);
  const baseline = await context.request.post(`${api}/governance/imports/${firstRun}/preview`, {
    headers, data: { account_id: "synthetic-portfolio" },
  });
  expect(baseline.status()).toBe(200);
  expect((await baseline.json()).state).toBe("READY");
  const firstConfirmation = await context.request.post(`${api}/governance/imports/${firstRun}/confirm`, {
    headers, data: { account_id: "synthetic-portfolio" },
  });
  expect(firstConfirmation.status()).toBe(200);

  const second = header
    + 'SYNTHETIC3,"R$ 101,00",DIVIDENDO,15/01/2024,10/01/2024,"R$ 1,00",100\n'
    + 'SYNTHETIC3,"R$ 150,00",DIVIDENDO,16/01/2024,11/01/2024,"R$ 1,50",100\n';
  const run = await upload(second);
  const preview = await context.request.post(`${api}/governance/imports/${run}/preview`, {
    headers, data: { account_id: "synthetic-portfolio" },
  });
  expect(preview.status()).toBe(200);
  const analysis = await preview.json();
  expect(analysis.state).toBe("BLOCKED");
  const conflict = analysis.items.find((item: { status: string }) => item.status === "CONFLICT");
  expect(conflict?.reason).toBe("PAYMENT_AMOUNT_DIFFERS");
  const blocked = await context.request.post(`${api}/governance/imports/${run}/confirm`, {
    headers, data: { account_id: "synthetic-portfolio" },
  });
  expect(blocked.status()).toBe(409);

  await page.goto(`/governance/imports/review?run=${encodeURIComponent(run)}`);
  await page.getByLabel("Conta / carteira de destino").fill("synthetic-portfolio");
  await page.getByRole("button", { name: "Analisar efeitos nesta conta" }).click();
  await expect(page.locator("body")).toContainText("Bloqueado por divergência");
  const decision = { source_line_no: conflict.source_line_no,
    decision_fingerprint: conflict.decision_fingerprint,
    reason: "Manter evento sintético anterior; investigar divergência separadamente" };
  const request = { account_id: "synthetic-portfolio", expected_revision: analysis.revision,
    conflict_exclusions: [decision], acknowledge_partial: true };
  const partial = await context.request.post(`${api}/governance/imports/${run}/preview`, {
    headers, data: request,
  });
  expect(partial.status()).toBe(200);
  const partialAnalysis = await partial.json();
  expect(partialAnalysis.state).toBe("READY");
  const confirmed = await context.request.post(`${api}/governance/imports/${run}/confirm`, {
    headers, data: { ...request, expected_decision_digest: partialAnalysis.decision_digest },
  });
  expect(confirmed.status()).toBe(200);
  expect((await confirmed.json()).report.excluded_by_owner).toBe(1);
  const repeated = await context.request.post(`${api}/governance/imports/${run}/confirm`, {
    headers, data: { ...request, expected_decision_digest: partialAnalysis.decision_digest },
  });
  expect(repeated.status()).toBe(200);
  expect((await repeated.json()).already_confirmed).toBe(true);
  const stale = await context.request.post(`${api}/governance/imports/${run}/confirm`, {
    headers, data: { ...request, conflict_exclusions: [{ ...decision, reason: "Changed decision" }],
      expected_decision_digest: partialAnalysis.decision_digest },
  });
  expect(stale.status()).toBe(409);
  const divergences = await context.request.get(`${api}/governance/imports/${run}/divergences`, { headers });
  expect(divergences.status()).toBe(200);
  expect((await divergences.json()).divergences[0].state).toBe("EXCLUDED_FROM_CONFIRMATION");
  const income = await context.request.get(`${api}/income/payments`, { headers });
  expect(income.status()).toBe(200);
  expect((await income.json()).events).toHaveLength(2);
});

test("discarded MyProfit evolution and income staging return to browser review only after explicit resume", async ({ page, context }) => {
  const allowed = new Set([`http://127.0.0.1:${webPort}`, `http://127.0.0.1:${apiPort}`]);
  await context.route("**/*", (route) => {
    const url = new URL(route.request().url());
    return (url.protocol === "http:" || url.protocol === "https:") && !allowed.has(url.origin)
      ? route.abort("blockedbyclient") : route.continue();
  });
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Entrar", exact: true })).toBeEnabled();
  await page.getByLabel("E-mail").fill("financial-control@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token"))).not.toBeNull();
  const token = await page.evaluate(() => localStorage.getItem("fin_token"));
  const headers = { Authorization: `Bearer ${token}` };
  const fixtures = [
    { kind: "MYPROFIT_EVOLUCAO", csv: "Data;Patrimônio\nFev-2024;R$ 200,00\n" },
    { kind: "MYPROFIT_PROVENTOS", csv: "Ativo;Recebido;Tipo;Data pgto.;Data COM;Valor por cota;Cotas\n"
      + "RESUMEB3;R$ 20,00;DIVIDENDO;15/02/2024;10/02/2024;R$ 2,00;10\n" },
  ];
  for (const fixture of fixtures) {
    const upload = await context.request.post(`${api}/governance/imports/upload`, {
      headers, multipart: { source_type: fixture.kind, file: {
        name: "synthetic-resume.csv", mimeType: "text/csv", buffer: Buffer.from(fixture.csv),
      } },
    });
    expect(upload.status()).toBe(200);
    const { run_id: runId, source_sha256: digest } = await upload.json();
    const base = `${api}/governance/imports/${runId}`;
    expect((await context.request.post(`${base}/rollback`, { headers })).status()).toBe(200);
    await page.goto(`/governance/imports/review?run=${encodeURIComponent(runId)}`);
    await expect(page.getByRole("button", { name: "Analisar efeitos nesta conta" })).toHaveCount(0);
    const resumed = await context.request.post(`${base}/resume`, { headers, data: {
      expected_source_sha256: digest, acknowledge_resume: true,
    } });
    expect(resumed.status()).toBe(200);
    await page.reload();
    await expect(page.getByRole("button", { name: "Analisar efeitos nesta conta" })).toBeVisible();
    await page.getByLabel("Conta / carteira de destino").fill("synthetic-portfolio");
    await page.getByRole("button", { name: "Analisar efeitos nesta conta" }).click();
    await expect(page.locator("body")).toContainText("Pronto para confirmação");
  }
});
