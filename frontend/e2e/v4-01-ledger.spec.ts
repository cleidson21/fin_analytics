import { expect, test } from "@playwright/test";

test.describe("FinAnalytics V4-02B — Login Form + Simulated Pluggy Nubank E2E Journey (3101 / 8101)", () => {
  test("Validates /login form (error, password toggle, submit), connects simulated Nubank, syncs balances/spending/cashflow/installments, classifies inline, and replays idempotently", async ({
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
    await page.goto("/login?next=/v4/ledger");

    // 1. Validate password visibility toggle does NOT submit the form
    const emailInput = page.getByLabel(/e-?mail/i);
    const passwordInput = page.locator("#login-password");
    const toggleBtn = page.getByRole("button", { name: /mostrar senha/i });
    await expect(passwordInput).toHaveAttribute("type", "password");
    await toggleBtn.click();
    await expect(passwordInput).toHaveAttribute("type", "text");
    await page.getByRole("button", { name: /ocultar senha/i }).click();
    await expect(passwordInput).toHaveAttribute("type", "password");

    // 2. Validate invalid credentials show accessible error without redirecting
    await emailInput.fill("v4-e2e@example.test");
    await passwordInput.fill("SenhaIncorreta123!");
    await page.getByRole("button", { name: /^entrar$/i }).click();
    await expect(page.getByText(/credenciais inválidas|invalid|incorret/i)).toBeVisible({ timeout: 10000 });
    expect(page.url()).toContain("/login");

    // 3. Submit valid synthetic credentials via real /login form -> lands directly on /v4/ledger
    await passwordInput.fill("Synthetic-V4-2026!");
    await page.getByRole("button", { name: /^entrar$/i }).click();
    await page.waitForURL((url: URL) => url.pathname.startsWith("/v4/ledger"), { timeout: 20000 });

    await expect(page.getByText(/FinAnalytics V4 · Núcleo Neutro/i)).toBeVisible({ timeout: 15000 });
    await expect(page.getByText(/Conexão simulada/i).first()).toBeVisible();

    // 4. Register simulated Nubank connection & click Sincronizar
    await page.getByRole("button", { name: /conectar nubank \(simulado\)/i }).click();
    await expect(page.getByRole("button", { name: /^Sincronizar$/i })).toBeVisible({ timeout: 10000 });

    await page.getByRole("button", { name: /^Sincronizar$/i }).click();
    await expect(page.getByText(/sincronização simulada concluída/i)).toBeVisible({ timeout: 15000 });

    // 5. Verify observed balances (bank balance, credit limit, and explicit unavailable savings balance!)
    await expect(page.getByText(/6\.420,35/).first()).toBeVisible();
    await expect(page.getByText(/12\.000,00/).first()).toBeVisible();
    await expect(page.getByText(/Indisponível na fonte/i).first()).toBeVisible();

    // 6. Verify bank + card transactions and Pluggy suggestion
    await expect(page.getByText("MERCADO VERDE CENTRAL").first()).toBeVisible();
    await expect(page.getByText("Sugestão Pluggy").first()).toBeVisible();

    // 7. Inline classification correction on ambiguous merchant (ATELIE SERVICOS LOCAIS)
    const row = page.locator("tr", { hasText: "ATELIE SERVICOS LOCAIS" }).first();
    await row.getByRole("button", { name: /^Corrigir$/i }).click();
    await row.getByLabel(/^Categoria$/i).selectOption("cat_servicos");
    await row.getByRole("button", { name: /salvar e criar regra/i }).click();
    await expect(page.getByText(/classificação salva e regra criada/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText("Confirmada por você").first()).toBeVisible();

    // 8. Idempotent re-sync creates 0 duplicates and preserves USER_OVERRIDE
    await page.getByRole("button", { name: /^Sincronizar$/i }).click();
    await expect(page.getByText(/sem duplicidades/i)).toBeVisible({ timeout: 10000 });
    await expect(page.getByText("Confirmada por você").first()).toBeVisible();

    // 9. Verify Future Observed Installments tab
    await page.getByRole("tab", { name: /parcelas futuras/i }).click();
    await expect(page.getByText("ELETRO CASA ONLINE 2/6")).toBeVisible();
    await expect(page.getByText(/Fora das despesas realizadas/i)).toBeVisible();

    // 10. Verify Accounts & Coverage tab
    await page.getByRole("tab", { name: /contas e cobertura/i }).click();
    await expect(page.getByText(/faturas fechadas indisponíveis na fonte/i)).toBeVisible();
    await expect(page.getByText("Sem registros").first()).toBeVisible();

    // 11. Verify Investments tab (explicit unavailable cost basis)
    await page.getByRole("tab", { name: /posições observadas/i }).click();
    await expect(page.getByText(/indisponível na fonte \(use myprofit\)/i).first()).toBeVisible();

    // 12. Verify desktop + mobile layout without horizontal overflow
    await page.getByRole("tab", { name: /transações e cartões/i }).click();
    const desktopOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(desktopOverflow).toBe(false);

    await page.setViewportSize({ width: 390, height: 844 });
    const mobileOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(mobileOverflow).toBe(false);

    expect(errors).toEqual([]);
  });
});
