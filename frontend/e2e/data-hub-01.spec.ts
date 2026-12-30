import { expect, test, type Page } from "@playwright/test";

async function loginSynthetic(page: Page) {
  await page.goto("/login");
  await page.getByLabel(/e-?mail/i).fill("e2e@example.test");
  await page.getByLabel(/^senha/i).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: /entrar/i }).click();
  await page.waitForURL((url: URL) => !url.pathname.includes("/login"), { timeout: 15000 });
}

test.describe("Data Hub 01 — Governed Universal Import (OFX / CSV Preview Only)", () => {
  test("Navigates from /governance/imports to /governance/imports/universal, previews CSV with divergences, and never shows confirm button", async ({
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

    await expect(page.getByText(/data hub 01 · prévia governada/i)).toBeVisible();
    await expect(page.getByText(/confirmação financeira desativada/i)).toBeVisible();

    // Switch to CSV versioned layout
    await page.getByRole("button", { name: /csv com layout versionado/i }).click();
    await page.getByLabel(/layout versionado/i).selectOption("br.bank.semicolon_br.v1");

    // Upload synthetic CSV
    await page.locator("#data-hub-file-input").setInputFiles({
      name: "extrato-sintetico.csv",
      mimeType: "text/csv",
      buffer: Buffer.from(
        "Data;Valor;Descricao;Identificador;Tipo\n03/12/2026;-189,45;=CMD|calc;FIT-101;DEBIT\n",
        "utf-8",
      ),
    });

    // Step 5: Inspect CSV columns
    await page.getByRole("button", { name: /inspecionar colunas do csv/i }).click();
    await expect(page.getByText(/5 colunas · 3 linhas/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText(/1 célula\(s\) com prefixo de fórmula detectada\(s\)/i)).toBeVisible();

    // Fill external scope, link canonical account, and acknowledge voluntary origin
    await page.getByLabel(/instituição externa/i).fill("0341");
    await page.getByLabel(/conta externa/i).fill("12345-6");
    await page.getByLabel(/conta canônica finanalytics/i).selectOption("acct-syn-1");
    await page.locator("#dh-ownership-ack").check();

    // Run governed preview
    await page.getByRole("button", { name: /gerar prévia de efeitos/i }).click();
    await expect(page.getByText(/6\. prévia governada de efeitos/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText(/fórmula neutralizada/i)).toBeVisible();
    await expect(page.getByText(/divergência de valor/i)).toBeVisible();
    await expect(page.getByText(/provável duplicidade/i)).toBeVisible();
    await expect(page.getByText(/confirmação indisponível no data hub 01/i)).toBeVisible();

    // Confirm ZERO operational confirmation button exists
    await expect(page.getByRole("button", { name: /confirmar importação/i })).toHaveCount(0);

    // Filter divergences tab
    await page.getByRole("tab", { name: /divergências \/ revisão/i }).click();
    await expect(page.getByText(/farmácia sintética/i)).toBeVisible();

    // P2: Editing institution after preview must immediately invalidate preview & digest
    await page.getByLabel(/instituição externa/i).fill("0001");
    await expect(page.getByText(/6\. prévia governada de efeitos/i)).toHaveCount(0);
    await expect(page.getByText(/a prévia anterior e seu digest foram invalidados/i)).toBeVisible();

    // Restore institution and regenerate preview so layout checks run on active preview
    await page.getByLabel(/instituição externa/i).fill("0341");
    await page.getByRole("button", { name: /gerar prévia de efeitos/i }).click();
    await expect(page.getByText(/6\. prévia governada de efeitos/i)).toBeVisible({ timeout: 10000 });

    // Verify no horizontal overflow on desktop
    const desktopOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(desktopOverflow).toBe(false);

    // Capture screenshot if DATA_HUB_CAPTURE_DIR is provided
    if (process.env.DATA_HUB_CAPTURE_DIR) {
      await page.screenshot({
        path: `${process.env.DATA_HUB_CAPTURE_DIR}/data-hub-01-csv-preview-light-1366x768.png`,
        fullPage: true,
      });
      await page.evaluate(() => document.documentElement.classList.add("dark"));
      await page.screenshot({
        path: `${process.env.DATA_HUB_CAPTURE_DIR}/data-hub-01-csv-preview-dark-1366x768.png`,
        fullPage: true,
      });
      await page.setViewportSize({ width: 390, height: 844 });
      const mobileOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
      );
      expect(mobileOverflow).toBe(false);
      await page.screenshot({
        path: `${process.env.DATA_HUB_CAPTURE_DIR}/data-hub-01-csv-preview-dark-390x844.png`,
        fullPage: false,
      });
    }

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

    // 2. Return to Prévia e revisão, attach OFX, select dedicated link, and stage run
    await page.getByRole("tab", { name: /prévia e revisão/i }).click();
    await page.locator("#data-hub-file-input").setInputFiles({
      name: "extrato-homolog.ofx",
      mimeType: "application/xml",
      buffer: Buffer.from("<OFX/>", "utf-8"),
    });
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

    // Capture light screenshot before confirm if requested
    if (process.env.DATA_HUB_0121_CAPTURE_DIR) {
      await page.screenshot({
        path: `${process.env.DATA_HUB_0121_CAPTURE_DIR}/data-hub-01-2-1-review-light-1366x768.png`,
        fullPage: true,
      });
    }

    // 4. Confirm explicitly and verify confirmed ledger badges
    await page.getByLabel(/confirmo explicitamente que revisei o resumo/i).check();
    await page.getByRole("button", { name: /confirmar importação governada/i }).click();
    await expect(page.getByText(/importação confirmada com sucesso/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText("Confirmado no ledger").first()).toBeVisible();

    if (process.env.DATA_HUB_0121_CAPTURE_DIR) {
      await page.evaluate(() => document.documentElement.classList.add("dark"));
      await page.screenshot({
        path: `${process.env.DATA_HUB_0121_CAPTURE_DIR}/data-hub-01-2-1-confirmed-dark-1366x768.png`,
        fullPage: true,
      });
      await page.setViewportSize({ width: 390, height: 844 });
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow).toBeLessThanOrEqual(2);
      await page.screenshot({
        path: `${process.env.DATA_HUB_0121_CAPTURE_DIR}/data-hub-01-2-1-confirmed-dark-390x844.png`,
        fullPage: false,
      });
    }

    // 5. Verify Histórico de execuções reflects confirmed run
    await page.setViewportSize({ width: 1366, height: 768 });
    await page.getByRole("tab", { name: /histórico de execuções/i }).click();
    await expect(page.getByText(/2 admitidas · 0 ignoradas/i)).toBeVisible({ timeout: 10000 });

    expect(errors).toEqual([]);
  });
});
