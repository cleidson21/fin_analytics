import { expect, test, type BrowserContext, type Page } from "@playwright/test";

const apiPort = Number(process.env.FIN_E2E_API_PORT || 38991);
const webPort = Number(process.env.FIN_E2E_WEB_PORT || 31991);
const api = `http://127.0.0.1:${apiPort}/api/v1`;
const schema = process.env.FIN_E2E_SCHEMA_REVISION || "c28e7b51d492";

const evolutionRevisionJourney = async ({ page, context }: { page: Page; context: BrowserContext }) => {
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
  expect(new URL(page.url()).search).toBe("");
  const headers = { Authorization: `Bearer ${await page.evaluate(() => localStorage.getItem("fin_token"))}` };
  const months = ["Jan", "Fev", "Mar", "Abr", "Mai"];
  const csv = (increment: number) => "Data;Patrimônio\n" + months.map((month, index) =>
    `${month}-2024;R$ ${1000 + index * 100 + increment},00`).join("\n") + "\n";
  const upload = async (increment: number, scope = "Carteira sintética") => {
    const response = await context.request.post(`${api}/governance/imports/upload`, {
      headers, multipart: { source_type: "MYPROFIT_EVOLUCAO", declared_export_scope: scope,
        file: { name: "synthetic-evolution.csv", mimeType: "text/csv", buffer: Buffer.from(csv(increment)) } },
    });
    expect(response.status()).toBe(200);
    return (await response.json()).run_id as string;
  };
  const preview = async (run: string, extra: Record<string, unknown> = {}) => {
    const response = await context.request.post(`${api}/governance/imports/${run}/preview`, {
      headers, data: { account_id: "synthetic-portfolio", ...extra },
    });
    expect(response.status()).toBe(200);
    return response.json();
  };
  const baseline = await upload(0);
  expect((await preview(baseline)).state).toBe("READY");
  const first = await context.request.post(`${api}/governance/imports/${baseline}/confirm`, {
    headers, data: { account_id: "synthetic-portfolio" },
  });
  expect(first.status()).toBe(200);

  const run = await upload(25);
  const overlapping = await upload(50);
  const initial = await preview(run);
  expect(initial.state).toBe("BLOCKED");
  expect(initial.items.filter((item: { status: string }) => item.status === "CONFLICT")).toHaveLength(5);
  const staleOverlap = await preview(overlapping);
  const overlapDecisions = staleOverlap.items.filter((item: { status: string }) => item.status === "CONFLICT")
    .map((item: { source_line_no: number; decision_fingerprint: string }) => ({
      source_line_no: item.source_line_no, decision_fingerprint: item.decision_fingerprint,
      action: "KEEP_EXISTING", reason: "Comparação sintética anterior",
    }));
  expect(overlapDecisions).toHaveLength(5);
  const overlapReady = await preview(overlapping, { expected_revision: staleOverlap.revision,
    acknowledge_evolution_review: true, evolution_decisions: overlapDecisions });
  expect(overlapReady.state).toBe("READY");
  const blocked = await context.request.post(`${api}/governance/imports/${run}/confirm`, {
    headers, data: { account_id: "synthetic-portfolio" },
  });
  expect(blocked.status()).toBe(409);

  await page.goto(`/governance/imports/review?run=${encodeURIComponent(run)}`);
  await page.getByLabel("Conta / carteira de destino").fill("synthetic-portfolio");
  await page.getByRole("button", { name: "Analisar efeitos nesta conta" }).click();
  await expect(page.getByText("Divergências identificadas (5)")).toBeVisible();
  await expect(page.getByText("0 de 5 competências revisadas")).toBeVisible();
  await page.getByRole("group", { name: "Ação coletiva" }).getByRole("button", { name: "Atualizar competência" }).click();
  await page.getByLabel("Motivo comum").fill("Revisão sintética da fonte");
  await page.getByRole("button", { name: "Preencher 5 elegíveis" }).click();
  await expect(page.getByText("5 de 5 competências revisadas")).toBeVisible();
  const january = page.getByRole("article", { name: "Competência 01/2024" });
  if (!(await january.getByRole("radio", { name: /Manter informação anterior/ }).isVisible()))
    await january.getByRole("button", { name: /Competência 01\/2024/ }).click();
  await january.getByRole("radio", { name: /Manter informação anterior/ }).click();
  await page.getByRole("checkbox", { name: /Confirmo que revisei individualmente/ }).check();
  await page.getByRole("button", { name: "Recalcular efeitos da revisão" }).click();
  await expect(page.getByText(/Prévia da revisão de competências pronta/i)).toBeVisible();
  const ready = await preview(run, { expected_revision: initial.revision, acknowledge_evolution_review: true,
    evolution_decisions: initial.items.filter((item: { status: string }) => item.status === "CONFLICT")
      .map((item: { source_line_no: number; decision_fingerprint: string }, index: number) => ({
        source_line_no: item.source_line_no, decision_fingerprint: item.decision_fingerprint,
        action: index === 0 ? "KEEP_EXISTING" : "ADMIT_SOURCE", reason: "Revisão sintética da fonte",
      })) });
  expect(ready.state).toBe("READY");
  expect(ready.decision_digest).toMatch(/^[0-9a-f]{64}$/);
  const confirm = page.getByRole("button", { name: "Confirmar revisão e importação" });
  await expect(confirm).toBeEnabled();
  const schemaPendingResponse = schema === "9f3c7d21a6b4"
    ? page.waitForResponse((response) => response.url() === `${api}/governance/imports/${run}/confirm`)
    : null;
  await confirm.click();
  if (schema === "9f3c7d21a6b4") {
    const response = await schemaPendingResponse!;
    expect(response.status()).toBe(409);
    expect((await response.json()).detail.code).toBe("EVOLUTION_REVISION_SCHEMA_PENDING");
    await expect(page.locator("body")).toContainText("Erro ao confirmar");
    expect((await (await context.request.get(`http://127.0.0.1:${apiPort}/__e2e/evolution-revisions`, { headers })).json()).count).toBe(0);
    return;
  }
  await expect(page.getByText("Importação confirmada com sucesso!")).toBeVisible();
  const persisted = await context.request.get(`http://127.0.0.1:${apiPort}/__e2e/evolution-revisions`, { headers });
  expect(persisted.status()).toBe(200);
  const persistedBody = await persisted.json();
  expect(persistedBody.count).toBe(5);
  expect(persistedBody.actions.sort()).toEqual(["KEEP_EXISTING", "ADMIT_SOURCE", "ADMIT_SOURCE", "ADMIT_SOURCE", "ADMIT_SOURCE"].sort());
  const confirmedDecisions = ready.review_decisions.map((item: {
    source_line_no: number; decision_fingerprint: string; action: string; reason: string,
  }) => ({ source_line_no: item.source_line_no, decision_fingerprint: item.decision_fingerprint,
    action: item.action, reason: item.reason }));
  const repeated = await context.request.post(`${api}/governance/imports/${run}/confirm`, { headers,
    data: { account_id: "synthetic-portfolio", expected_revision: initial.revision,
      expected_decision_digest: ready.decision_digest, acknowledge_evolution_review: true,
      evolution_decisions: confirmedDecisions } });
  expect(repeated.status()).toBe(200);
  expect((await repeated.json()).already_confirmed).toBe(true);
  const stale = await context.request.post(`${api}/governance/imports/${overlapping}/confirm`, { headers,
    data: { account_id: "synthetic-portfolio", expected_revision: staleOverlap.revision,
      expected_decision_digest: overlapReady.decision_digest, acknowledge_evolution_review: true,
      evolution_decisions: overlapDecisions } });
  expect(stale.status()).toBe(409);
  expect((await preview(overlapping)).revision).not.toBe(staleOverlap.revision);
  expect((await (await context.request.get(`http://127.0.0.1:${apiPort}/__e2e/evolution-revisions`, { headers })).json()).count).toBe(5);
  const incompatible = await upload(75, "Escopo diferente");
  const structural = await preview(incompatible);
  const incompatibleItems = structural.items.filter((item: { status: string }) => item.status === "CONFLICT");
  expect(incompatibleItems).toHaveLength(5);
  expect(incompatibleItems.every((item: { review_eligible?: boolean }) => item.review_eligible === false)).toBe(true);
};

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

test("five Evolution revisions use the real review UI and disposable FastAPI persistence", evolutionRevisionJourney);

const loginAs = async (page: Page, context: BrowserContext) => {
  const allowed = new Set([`http://127.0.0.1:${webPort}`, `http://127.0.0.1:${apiPort}`]);
  await context.route("**/*", (route) => {
    const url = new URL(route.request().url());
    return (url.protocol === "http:" || url.protocol === "https:") && !allowed.has(url.origin)
      ? route.abort("blockedbyclient") : route.continue();
  });
  await page.goto("/login");
  await page.getByLabel("E-mail").fill("financial-control@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar", exact: true }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token"))).not.toBeNull();
  const token = await page.evaluate(() => localStorage.getItem("fin_token"));
  return { Authorization: `Bearer ${token}` };
};

test("Data Hub preview works on the operational revision; governed persistence waits for the migration", async ({ page, context }) => {
  test.skip(schema !== "e4b6a2c9d713", "Requires the operational-shape synthetic schema");
  const headers = await loginAs(page, context);
  await page.goto("/governance/imports/universal");
  await expect(page.getByRole("region", { name: "Etapa 1: Selecionar arquivo" })).toBeVisible();
  const capabilities = await context.request.get(`${api}/governance/data-hub/capabilities`, { headers });
  expect(capabilities.status()).toBe(200);
  const accounts = (await capabilities.json()).canonical_accounts as { account_id: string }[];
  expect(accounts.map((a) => a.account_id)).toEqual(["pierre:synthetic-account"]);
  // Exercise the actual three-step Next.js flow against this disposable FastAPI.
  await page.locator("#data-hub-file-input").setInputFiles({
    name: "extrato-sintetico.csv", mimeType: "text/csv",
    buffer: Buffer.from("Data;Valor;Descricao;Identificador;Tipo\n18/12/2026;-10,50;Compra sintetica;FIT-SYN-1;DEBIT\n"),
  });
  await expect(page.getByText(/2\. conferir reconhecimento automático/i)).toBeVisible();
  await page.getByLabel(/instituição externa/i).fill("0341");
  await page.getByLabel(/conta externa/i).fill("12345-6");
  await page.getByLabel(/conta no finanalytics/i).selectOption("pierre:synthetic-account");
  await page.locator("#dh-ownership-ack").check();
  await page.getByRole("button", { name: /gerar prévia de efeitos/i }).click();
  await expect(page.getByText(/3\. revisar prévia e divergências/i)).toBeVisible();
  await expect(page.getByText(/somente prévia · sem gravação financeira/i)).toBeVisible();
  const ofx = `<?xml version="1.0" encoding="UTF-8"?><OFX><SIGNONMSGSRSV1><SONRS><FI><FID>0341</FID></FI></SONRS></SIGNONMSGSRSV1>`
    + `<BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>BRL</CURDEF><BANKACCTFROM><ACCTID>12345-6</ACCTID><ACCTTYPE>CHECKING</ACCTTYPE></BANKACCTFROM>`
    + `<BANKTRANLIST><DTSTART>20260301</DTSTART><DTEND>20260331</DTEND>`
    + `<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20260310</DTPOSTED><TRNAMT>-45.00</TRNAMT><FITID>PRE-1</FITID><NAME>Padaria Previa</NAME></STMTTRN>`
    + `</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>`;
  const preview = await context.request.post(`${api}/governance/data-hub/preview`, {
    headers,
    multipart: {
      file: { name: "previa.ofx", mimeType: "application/xml", buffer: Buffer.from(ofx) },
      file_format: "OFX_XML", institution_code: "0341", external_account_id: "12345-6",
      declared_currency: "BRL", ownership_declaration_acknowledged: "true",
      canonical_account_id: "pierre:synthetic-account",
    },
  });
  expect(preview.status()).toBe(200);
  const previewBody = await preview.json();
  expect(previewBody.summary.NEW_ENTRY).toBe(1);
  expect(previewBody.confirmation_contract.financial_writes_performed).toBe(0);
  await page.getByRole("tab", { name: "Vínculos autorizados" }).click();
  await expect(page.getByText("Persistência de vínculos Data Hub aguardando migration")).toBeVisible();
  for (const path of ["links", "runs", "observed-entries"]) {
    const pending = await context.request.get(`${api}/governance/data-hub/${path}`, { headers });
    expect(pending.status()).toBe(503);
    expect((await pending.json()).detail.code).toBe("DATA_HUB_SCHEMA_PENDING");
  }
  const blocked = await context.request.post(`${api}/governance/data-hub/confirm`, { headers });
  expect(blocked.status()).toBe(403);
  expect((await blocked.json()).detail.code).toBe("DATA_HUB_CONFIRMATION_NOT_AUTHORIZED");
});

test("Data Hub confirms synthetic facts on the official chain without touching the certified ledger", async ({ page, context }) => {
  test.skip(schema !== "f2c8d4a1b905", "Requires the Data Hub revision on the official chain");
  const headers = await loginAs(page, context);
  const month = new Date().toISOString().slice(0, 7);
  const ledgerView = async () => ({
    budget: await (await context.request.get(`${api}/budget/monthly/${month}`, { headers })).json(),
    recurring: await (await context.request.get(`${api}/recurring-expenses?include_occurrences=false`, { headers })).json(),
    installments: (await (await context.request.get(`${api}/pierre/installments/observed?q=Synthetic`, { headers })).json()).filtered_summary,
  });
  const before = await ledgerView();

  const account = "pierre:synthetic-account";
  const created = await context.request.post(`${api}/governance/data-hub/links`, { headers, data: {
    canonical_account_id: account, source_namespace: "OFX", institution_code: "0341",
    external_account_id: "12345-6", currency_code: "BRL", grant_confirm_capability: true,
    ownership_evidence_note: "Titular anexou o extrato sintético" } });
  expect(created.status()).toBe(201);
  const link = await created.json();
  expect(link.canonical_account_id).toBe(account);
  expect(link.reuses_pierre_certificate).toBe(false);

  const ofx = `<?xml version="1.0" encoding="UTF-8"?><OFX><SIGNONMSGSRSV1><SONRS><FI><FID>0341</FID></FI></SONRS></SIGNONMSGSRSV1>`
    + `<BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>BRL</CURDEF><BANKACCTFROM><ACCTID>12345-6</ACCTID><ACCTTYPE>CHECKING</ACCTTYPE></BANKACCTFROM>`
    + `<BANKTRANLIST><DTSTART>20260301</DTSTART><DTEND>20260331</DTEND>`
    + `<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20260310</DTPOSTED><TRNAMT>-120.50</TRNAMT><FITID>E2E-1</FITID><NAME>Mercado Sintetico</NAME></STMTTRN>`
    + `<STMTTRN><TRNTYPE>CREDIT</TRNTYPE><DTPOSTED>20260311</DTPOSTED><TRNAMT>300.00</TRNAMT><FITID>E2E-2</FITID><NAME>Reembolso Sintetico</NAME></STMTTRN>`
    + `</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>`;
  const staged = await context.request.post(`${api}/governance/data-hub/runs`, { headers,
    multipart: { file: { name: "extrato.ofx", mimeType: "application/xml", buffer: Buffer.from(ofx) },
      file_format: "OFX_XML", institution_code: "0341", external_account_id: "12345-6", declared_currency: "BRL",
      ownership_declaration_acknowledged: "true", account_link_id: link.link_id } });
  expect(staged.status()).toBe(201);
  const run = await staged.json();
  expect(run.items.map((i: { effect: string }) => i.effect)).toEqual(["NEW_ENTRY", "NEW_ENTRY"]);
  expect(run.confirmation_readiness.ready).toBe(true);

  const confirmBody = { expected_revision: run.revision, preview_digest: run.preview_digest,
    idempotency_key: "e2e-confirm-1", confirmed_by_holder: true };
  const confirmed = await context.request.post(`${api}/governance/data-hub/runs/${run.run_id}/confirm`, { headers, data: confirmBody });
  expect(confirmed.status()).toBe(200);
  const result = await confirmed.json();
  expect(result.admitted_count).toBe(2);
  expect(result.ledger_writes_performed).toBe(0);
  const replay = await context.request.post(`${api}/governance/data-hub/runs/${run.run_id}/confirm`, { headers, data: confirmBody });
  expect((await replay.json()).idempotent_replay).toBe(true);

  const summary = await (await context.request.get(`${api}/governance/data-hub/observed-summary`, { headers })).json();
  expect(summary.used_by_budget_or_balance_engines).toBe(false);
  expect(summary.items).toHaveLength(1);
  expect(summary.items[0]).toMatchObject({ canonical_account_id: account, competence_month: "2026-03",
    inflow: "300.00", outflow: "-120.50", net: "179.50", entry_count: 2 });
  expect(await ledgerView()).toEqual(before);

  await page.goto("/governance/imports/universal");
  await page.getByRole("tab", { name: "Histórico de execuções" }).click();
  await expect(page.getByText("Confirmada · fatos observados registrados")).toBeVisible();

  const revoked = await context.request.post(`${api}/governance/data-hub/links/${link.link_id}/revoke`, { headers,
    data: { reason: "Revogação sintética após homologação" } });
  expect(revoked.status()).toBe(200);
  const afterRevocation = await context.request.post(`${api}/governance/data-hub/runs/${run.run_id}/confirm`, { headers, data: confirmBody });
  expect(afterRevocation.status()).toBe(403);
  expect((await afterRevocation.json()).detail.code).toBe("DATA_HUB_AUTHORIZATION_REVOKED_OR_EXPIRED");
  expect(await ledgerView()).toEqual(before);
});
