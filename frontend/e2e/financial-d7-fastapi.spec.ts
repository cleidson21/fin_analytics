import { expect, test } from "@playwright/test";

const apiPort = Number(process.env.FIN_E2E_API_PORT || 38991);
const webPort = Number(process.env.FIN_E2E_WEB_PORT || 31991);
const api = `http://127.0.0.1:${apiPort}/api/v1`;

test("D7 full series uses real Next, FastAPI and disposable SQLite", async ({ page, context }) => {
  test.skip(process.env.FIN_E2E_SCHEMA_REVISION !== "d7a4b8c2e610", "Requires the D7 synthetic schema");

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
  const headers = { Authorization: `Bearer ${await page.evaluate(() => localStorage.getItem("fin_token"))}` };
  const pendingBriefings = await context.request.get(`${api}/intelligence/briefings/runs?kind=BUDGET`, { headers });
  expect(pendingBriefings.status()).toBe(503);
  expect((await pendingBriefings.json()).detail.code).toBe("BRIEFING_RUNS_SCHEMA_PENDING");

  const seeded = await context.request.post(`http://127.0.0.1:${apiPort}/__e2e/d7-series`, { headers });
  expect(seeded.status()).toBe(200);
  const fixture = await seeded.json() as {
    old_run_id: string; old_csv: string; new_csv: string; later_csv: string;
    months: number; changed_months: number;
  };
  expect([fixture.months, fixture.changed_months]).toEqual([52, 7]);
  expect((await (await context.request.get(`http://127.0.0.1:${apiPort}/__e2e/d7-state`, { headers })).json()).scope_diagnostic)
    .toEqual(["synthetic-portfolio"]);
  const oldDetail = await context.request.get(`${api}/governance/imports/${fixture.old_run_id}`, { headers });
  expect(oldDetail.status()).toBe(200);
  expect((await oldDetail.json()).canonical_account_id).toBe("synthetic-portfolio");
  const oldCsv = Buffer.from(fixture.old_csv);
  const newCsv = Buffer.from(fixture.new_csv);
  const file = (buffer: Buffer) => ({ name: "evolution-synthetic.csv", mimeType: "text/csv", buffer });
  const state = async () => {
    const response = await context.request.get(`http://127.0.0.1:${apiPort}/__e2e/d7-state`, { headers });
    expect(response.status()).toBe(200);
    return response.json();
  };
  const upload = async (buffer: Buffer) => {
    const response = await context.request.post(`${api}/governance/imports/upload`, { headers,
      multipart: { source_type: "MYPROFIT_EVOLUCAO", declared_export_scope: "Carteira sintética",
        file: file(buffer) } });
    expect(response.status()).toBe(200);
    return (await response.json()).run_id as string;
  };

  // Historical evidence path A: a changed file cannot certify preserved staging.
  await page.goto(`/governance/imports/${fixture.old_run_id}`);
  const historical = page.getByRole("region", { name: "Regularização de Evolução MyProfit (D7)" });
  await expect(historical).toBeVisible();
  await historical.getByLabel("Escopo declarado da exportação").fill("Carteira sintética");
  await historical.getByLabel("Moeda de apresentação").selectOption("BRL");
  await historical.getByLabel("Arquivo original do run").setInputFiles(file(newCsv));
  await historical.getByRole("button", { name: "Analisar evidência documental" }).click();
  await expect(historical.getByRole("alert")).toContainText("D7_STAGING_VALUES_MISMATCH");
  await historical.getByLabel("Arquivo original do run").setInputFiles(file(oldCsv));
  await historical.getByRole("button", { name: "Analisar evidência documental" }).click();
  await expect(historical.getByText("Nenhuma (somente vínculo documental)")).toBeVisible();
  await historical.getByRole("button", { name: "Confirmar vínculo documental" }).click();
  await expect(historical.getByText(/vinculada com sucesso/)).toBeVisible();
  expect((await state()).bound_documents).toBe(1);
  expect((await state()).archived_months).toBe(0);

  const run = await upload(newCsv);
  const uploaded = await context.request.get(`${api}/governance/imports/${run}`, { headers });
  expect(uploaded.status()).toBe(200);
  const sourceHash = (await uploaded.json()).checksum;
  expect(sourceHash).toMatch(/^[0-9a-f]{64}$/);
  const discarded = await context.request.post(`${api}/governance/imports/${run}/rollback`, { headers });
  expect(discarded.status()).toBe(200);
  const resumed = await context.request.post(`${api}/governance/imports/${run}/resume`, { headers,
    data: { expected_source_sha256: sourceHash, acknowledge_resume: true } });
  expect(resumed.status()).toBe(200);
  expect((await resumed.json()).state).toBe("AWAITING_REVIEW");

  await page.goto(`/governance/imports/${run}`);
  const panel = page.getByRole("region", { name: "Regularização de Evolução MyProfit (D7)" });
  await expect(panel).toBeVisible();
  await panel.getByLabel("Escopo declarado da exportação").fill("Carteira sintética");
  await panel.getByLabel("Moeda de apresentação").selectOption("BRL");
  await panel.getByLabel("Motivo para estabelecer nova base de referência observada")
    .fill("Série legada sintética sem equivalência documental");
  await panel.getByLabel("Arquivo original do run").setInputFiles(file(oldCsv));
  await panel.getByRole("button", { name: "Analisar efeitos da nova base" }).click();
  await expect(panel.getByRole("alert")).toContainText("D7_FILE_HASH_MISMATCH");

  const invalid = async (exportScope: string, currency: string) => {
    const response = await context.request.post(`${api}/governance/imports/${run}/observed-baseline/preview`, {
      headers, multipart: { account_id: "synthetic-portfolio", export_scope: exportScope,
        presentation_currency: currency, reason: "Série legada sintética sem equivalência documental",
        file: file(newCsv) },
    });
    return response;
  };
  expect((await (await invalid("Outro escopo", "BRL")).json()).detail.code).toBe("D7_DECLARED_SCOPE_MISMATCH");
  expect((await (await invalid("Carteira sintética", "USD")).json()).detail.code)
    .toBe("D7_DOCUMENT_IDENTITY_OR_CURRENCY_INVALID");

  await panel.getByLabel("Arquivo original do run").setInputFiles(file(newCsv));
  await panel.getByRole("button", { name: "Analisar efeitos da nova base" }).click();
  await expect(panel.getByText("45 sem alteração de valor")).toBeVisible();
  const changed = panel.getByRole("tab", { name: /Somente alteradas/ });
  const all = panel.getByRole("tab", { name: /Todas as competências/ });
  await expect(changed).toHaveAttribute("aria-selected", "true");
  await expect(panel.getByRole("row", { name: /Alterada/ })).toHaveCount(7);
  await all.click();
  await expect(panel.getByRole("row")).toHaveCount(53);
  await changed.click();
  await expect(panel.getByRole("row", { name: /Alterada/ })).toHaveCount(7);
  await panel.getByRole("button", { name: "Comparar" }).first().click();
  await expect(panel.getByText(/Ant\.:/).first()).toBeVisible();

  const preview = await invalid("Carteira sintética", "BRL");
  expect(preview.status()).toBe(200);
  const digest = (await preview.json()).digest as string;
  const stale = await context.request.post(`${api}/governance/imports/${run}/observed-baseline/confirm`, {
    headers, multipart: { account_id: "synthetic-portfolio", export_scope: "Carteira sintética",
      presentation_currency: "BRL", reason: "Série legada sintética sem equivalência documental",
      expected_digest: "0".repeat(64), acknowledge_no_equivalence: "true", file: file(newCsv) },
  });
  expect(stale.status()).toBe(409);
  expect((await stale.json()).detail.code).toBe("D7_BASELINE_PREVIEW_STALE");
  expect((await state()).archived_months).toBe(0);

  const confirm = panel.getByRole("button", { name: "Confirmar nova base observada" });
  await expect(confirm).toBeDisabled();
  await panel.getByRole("checkbox").check();
  await expect(confirm).toBeEnabled();
  await confirm.click();
  await expect(panel.getByText(/Nova base de referência observada estabelecida/)).toBeVisible();
  const persisted = await state();
  expect(persisted.active_months).toBe(52);
  expect(persisted.archived_months).toBe(52);
  expect(persisted.archived_previous_runs).toEqual([fixture.old_run_id]);
  expect(persisted.old_run_has_recorded_sha).toBe(false);

  const replay = await context.request.post(`${api}/governance/imports/${run}/observed-baseline/confirm`, {
    headers, multipart: { account_id: "synthetic-portfolio", export_scope: "Carteira sintética",
      presentation_currency: "BRL", reason: "Série legada sintética sem equivalência documental",
      expected_digest: digest, acknowledge_no_equivalence: "true", file: file(newCsv) },
  });
  expect(replay.status()).toBe(200);
  expect((await replay.json()).already_confirmed).toBe(true);
  expect((await state()).archived_months).toBe(52);

  // D1 remains the explicit mechanism for a later comparable month revision.
  const later = await upload(Buffer.from(fixture.later_csv));
  const laterPreview = await context.request.post(`${api}/governance/imports/${later}/preview`, {
    headers, data: { account_id: "synthetic-portfolio" },
  });
  expect(laterPreview.status()).toBe(200);
  const review = await laterPreview.json();
  expect(review.items.filter((item: { status: string }) => item.status === "CONFLICT")).toHaveLength(1);
  const changedMonth = review.items.find((item: { status: string }) => item.status === "CONFLICT") as {
    source_line_no: number; decision_fingerprint: string; review_eligible: boolean;
  };
  expect(changedMonth.review_eligible).toBe(true);
  const decision = { source_line_no: changedMonth.source_line_no,
    decision_fingerprint: changedMonth.decision_fingerprint, action: "ADMIT_SOURCE",
    reason: "Revisão sintética posterior à D7" };
  const reviewed = await context.request.post(`${api}/governance/imports/${later}/preview`, { headers,
    data: { account_id: "synthetic-portfolio", expected_revision: review.revision,
      acknowledge_evolution_review: true, evolution_decisions: [decision] } });
  expect(reviewed.status()).toBe(200);
  const ready = await reviewed.json();
  expect(ready.state).toBe("READY");
  const laterConfirm = await context.request.post(`${api}/governance/imports/${later}/confirm`, { headers,
    data: { account_id: "synthetic-portfolio", expected_revision: review.revision,
      expected_decision_digest: ready.decision_digest,
      acknowledge_evolution_review: true, evolution_decisions: [decision] } });
  expect(laterConfirm.status()).toBe(200);
  const revisionRows = await context.request.get(`http://127.0.0.1:${apiPort}/__e2e/evolution-revisions`, { headers });
  expect((await revisionRows.json()).count).toBe(1);
  expect((await state()).archived_months).toBe(52);
});
