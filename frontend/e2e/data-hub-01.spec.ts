import { expect, test, type Page } from "@playwright/test";

async function loginSynthetic(page: Page) {
  await page.goto("/login");
  await page.getByLabel(/e-?mail/i).fill("e2e@example.test");
  await page.getByLabel(/^senha/i).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: /entrar/i }).click();
  await page.waitForURL((url: URL) => !url.pathname.includes("/login"), { timeout: 15000 });
}

test.describe("Data Hub Smart Import 01 — 3-Step Governed Universal Import", () => {
  test("Smart Import 3-step CSV auto-detection, ambiguity check, layout memory reuse, advanced settings, and zero financial writes", async ({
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

    await page.goto("/governance/imports");
    const universalLink = page.getByRole("link", { name: /prévia ofx \/ csv/i });
    await expect(universalLink).toBeVisible({ timeout: 10000 });
    await universalLink.click();
    await page.waitForURL("**/governance/imports/universal", { timeout: 10000 });

    await expect(page.getByText(/importação universal · data hub/i)).toBeVisible();
    await expect(page.getByText(/somente prévia · gravação desativada/i)).toBeVisible();

    // Step 1 starts clean: zero manual format/delimiter/column configuration visible upfront
    await expect(page.getByLabel(/delimitador/i)).toHaveCount(0);
    await expect(page.getByLabel(/instituição externa/i)).toHaveCount(0);

    // Upload synthetic BR CSV with ambiguous slash date (03/12/2026) -> Smart Import detects CSV & flags date ambiguity
    const csvBuffer = Buffer.from(
      "Data;Valor;Descricao;Identificador;Tipo\n03/12/2026;-189,45;=CMD|calc;FIT-101;DEBIT\n",
      "utf-8",
    );
    await page.locator("#data-hub-file-input").setInputFiles({
      name: "extrato-sintetico.csv",
      mimeType: "text/csv",
      buffer: csvBuffer,
    });

    // Step 2: Automatic recognition + ambiguity confirmation box
    await expect(page.getByText(/2\. conferir reconhecimento automático/i)).toBeVisible();
    await expect(page.getByText(/confirme os pontos ambíguos antes de gerar a prévia/i)).toBeVisible();
    await expect(page.getByLabel(/confirmar formato de data/i)).toBeVisible();

    // Save structural layout locally and verify reuse badge
    await page.getByRole("button", { name: /salvar layout/i }).click();
    await expect(page.getByText(/layout salvo reutilizado/i)).toBeVisible();

    // Open Configurações avançadas and inspect CSV columns on server
    await page.getByRole("button", { name: /configurações avançadas/i }).click();
    await page.getByRole("button", { name: /inspecionar colunas no servidor/i }).click();
    await expect(page.getByText(/5 colunas · 3 linhas/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText(/1 célula\(s\) com prefixo de fórmula detectada\(s\)/i)).toBeVisible();
    // Collapse Advanced Settings again for clean UX capture
    await page.getByRole("button", { name: /configurações avançadas/i }).click();

    // Fill minimal external scope, link canonical account, and acknowledge voluntary origin
    await page.getByLabel(/instituição externa/i).fill("0341");
    await page.getByLabel(/conta externa/i).fill("12345-6");
    await page.getByLabel(/conta no finanalytics/i).selectOption("acct-syn-1");
    await page.locator("#dh-ownership-ack").check();

    // Step 3: Run governed preview
    await page.getByRole("button", { name: /gerar prévia de efeitos/i }).click();
    await expect(page.getByText(/3\. revisar prévia e divergências/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText(/fórmula neutralizada/i)).toBeVisible();
    await expect(page.getByText(/divergência de valor/i)).toBeVisible();
    await expect(page.getByText(/provável duplicidade/i)).toBeVisible();
    await expect(page.getByText(/somente prévia · sem gravação financeira/i)).toBeVisible();

    // Confirm ZERO operational confirmation button exists
    await expect(page.getByRole("button", { name: /confirmar importação/i })).toHaveCount(0);

    // Filter divergences tab
    await page.getByRole("tab", { name: /divergências \/ revisão/i }).click();
    await expect(page.getByText(/farmácia sintética/i)).toBeVisible();

    // P2: Editing institution after preview must immediately invalidate preview & digest
    await page.getByLabel(/instituição externa/i).fill("0001");
    await expect(page.getByText(/3\. revisar prévia e divergências/i)).toHaveCount(0);
    await expect(page.getByText(/a prévia anterior e seu digest foram invalidados/i)).toBeVisible();

    // Restore institution and regenerate preview so layout checks & captures run on active preview
    await page.getByLabel(/instituição externa/i).fill("0341");
    await page.getByRole("button", { name: /gerar prévia de efeitos/i }).click();
    await expect(page.getByText(/3\. revisar prévia e divergências/i)).toBeVisible({ timeout: 10000 });

    // Verify no horizontal overflow on desktop
    const desktopOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(desktopOverflow).toBe(false);

    // Capture comparative screenshots if SMART_IMPORT_CAPTURE_DIR is provided
    const captureDir = process.env.SMART_IMPORT_CAPTURE_DIR ?? process.env.DATA_HUB_CAPTURE_DIR;
    if (captureDir) {
      await page.screenshot({
        path: `${captureDir}/smart-import-01-preview-light-1366x768.png`,
        fullPage: true,
      });
      await page.evaluate(() => document.documentElement.classList.add("dark"));
      await page.screenshot({
        path: `${captureDir}/smart-import-01-preview-dark-1366x768.png`,
        fullPage: true,
      });
      await page.setViewportSize({ width: 390, height: 844 });
      const mobileOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
      );
      expect(mobileOverflow).toBe(false);
      await page.screenshot({
        path: `${captureDir}/smart-import-01-preview-dark-390x844.png`,
        fullPage: false,
      });
    }

    expect(errors).toEqual([]);
  });

  test("Smart Router forwards MyProfit patrimonial files to /governance/imports and handles unrecognized files explicitly", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.setViewportSize({ width: 1366, height: 768 });
    await loginSynthetic(page);
    await page.goto("/governance/imports/universal");

    // 1. Upload MyProfit Evolucao CSV -> routed directly to MyProfit patrimonial flow
    await page.locator("#data-hub-file-input").setInputFiles({
      name: "myprofit-evolucao.csv",
      mimeType: "text/csv",
      buffer: Buffer.from("Data;Patrimônio\n2026-11;120000,00\n2026-12;125000,00\n", "utf-8"),
    });
    await expect(page.getByText(/arquivo patrimonial myprofit identificado/i)).toBeVisible();
    await expect(page.getByRole("link", { name: /abrir fluxo patrimonial myprofit/i })).toHaveAttribute(
      "href",
      "/governance/imports",
    );
    await expect(page.getByRole("button", { name: /gerar prévia de efeitos/i })).toHaveCount(0);

    // 2. Upload unrecognized file -> asks user explicitly without inventing financial interpretation
    await page.getByRole("button", { name: /escolher outro arquivo/i }).click();
    await page.locator("#data-hub-file-input").setInputFiles({
      name: "notas.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("texto arbitrario sem delimitador nem tags ofx", "utf-8"),
    });
    await expect(page.getByText(/2\. confirmar tipo de documento/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /extrato bancário \(ofx \/ csv\)/i })).toBeVisible();

    expect(errors).toEqual([]);
  });

  test("Data Hub 01.2.1 — Links, immutable staging, explicit conflict resolution, governed confirmation, and execution history", async ({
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
    await page.goto("/governance/imports/universal");

    // 1. Inspect Vínculos autorizados tab
    await page.getByRole("tab", { name: /vínculos autorizados/i }).click();
    await expect(page.getByText(/OFX · 0341 \/ 12345-6/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText(/Prévia \+ Confirmação/i)).toBeVisible();

    // 2. Return to Prévia e revisão, attach OFX (auto-fills 0341/12345-6), select dedicated link in Advanced, and stage run
    await page.getByRole("tab", { name: /prévia e revisão/i }).click();
    await page.locator("#data-hub-file-input").setInputFiles({
      name: "extrato-homolog.ofx",
      mimeType: "application/xml",
      buffer: Buffer.from(
        "<OFX><SIGNONMSGSRSV1><SONRS><FI><FID>0341</FID></FI></SONRS></SIGNONMSGSRSV1><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>BRL</CURDEF><BANKACCTFROM><ACCTID>12345-6</ACCTID></BANKACCTFROM></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>",
        "utf-8",
      ),
    });
    await page.getByRole("button", { name: /configurações avançadas/i }).click();
    await page.getByLabel(/vínculo data hub dedicado/i).selectOption("link-syn-1");
    await page.locator("#dh-ownership-ack").check();

    await page.getByRole("button", { name: /salvar staging para revisão/i }).click();
    await expect(page.getByText(/resolução explícita de conflitos/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText(/transporte conflito sintético/i).first()).toBeVisible();

    // 3. Resolve probable duplicate explicitly with auditable reason
    await page.locator("#dec-action-fp-syn-prob-2").selectOption("ADMIT_NEW");
    await page.locator("#dec-reason-fp-syn-prob-2").fill("Corrida distinta homologada pelo titular");
    await page.getByRole("button", { name: /registrar decisões/i }).click();
    await expect(page.getByText(/pronta para confirmação explícita/i)).toBeVisible({ timeout: 10000 });

    // 4. Confirm explicitly and verify observed badge
    await page.getByLabel(/confirmo explicitamente que revisei o resumo/i).check();
    await page.getByRole("button", { name: /confirmar importação governada/i }).click();
    await expect(page.getByText(/importação confirmada com sucesso/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText("Registrado (observado)").first()).toBeVisible();

    // 5. Verify Histórico de execuções reflects confirmed run
    await page.setViewportSize({ width: 1366, height: 768 });
    await page.getByRole("tab", { name: /histórico de execuções/i }).click();
    await expect(page.getByText(/2 admitidas · 0 ignoradas/i)).toBeVisible({ timeout: 10000 });

    expect(errors).toEqual([]);
  });

  test("Data Hub 04.1 — Read-only reconciliation proposals (Pierre x OFX/CSV), automated triage, coverage, and card settlement", async ({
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
    await page.goto("/governance/imports/universal");

    await page.getByRole("tab", { name: /^reconciliação$/i }).click();
    await expect(page.getByText(/propostas de reconciliação \(pierre × ofx\/csv\)/i)).toBeVisible({
      timeout: 10000,
    });
    await expect(page.getByText(/somente leitura · zero escrita financeira/i)).toBeVisible();
    await expect(page.getByText(/triagem automática ativa/i)).toBeVisible();

    // Default automated triage shows ambiguous items (Provável duplicidade & Pagamento de fatura), hiding SAME_SOURCE_REPEAT
    await expect(page.getByText("Provável duplicidade").first()).toBeVisible();
    await expect(page.getByText("Pagamento de fatura").first()).toBeVisible();
    await expect(page.getByText("Repetição na mesma fonte")).toHaveCount(0);

    // Switching to "Todas as propostas" reveals auto-classified items too
    await page.getByRole("tab", { name: /todas as propostas/i }).click();
    await expect(page.getByText("Repetição na mesma fonte").first()).toBeVisible();

    // Switch back to "Apenas ambiguidades" for clean screenshot capture
    await page.getByRole("tab", { name: /apenas ambiguidades/i }).click();
    await expect(page.getByText("Repetição na mesma fonte")).toHaveCount(0);

    const desktopOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(desktopOverflow).toBe(false);

    if (process.env.DATA_HUB_041_CAPTURE_DIR) {
      await page.screenshot({
        path: `${process.env.DATA_HUB_041_CAPTURE_DIR}/data-hub-04-1-reconciliation-light-1366x768.png`,
        fullPage: true,
      });
      await page.evaluate(() => document.documentElement.classList.add("dark"));
      await page.screenshot({
        path: `${process.env.DATA_HUB_041_CAPTURE_DIR}/data-hub-04-1-reconciliation-dark-1366x768.png`,
        fullPage: true,
      });
      await page.setViewportSize({ width: 390, height: 844 });
      const mobileOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
      );
      expect(mobileOverflow).toBe(false);
      await page.screenshot({
        path: `${process.env.DATA_HUB_041_CAPTURE_DIR}/data-hub-04-1-reconciliation-dark-390x844.png`,
        fullPage: false,
      });
    }

    expect(errors).toEqual([]);
  });
});
