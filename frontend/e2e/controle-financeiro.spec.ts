import { expect, test, type Page } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import { join, relative, resolve } from "node:path";

test.setTimeout(5 * 60_000);

const SHOULD_CAPTURE = process.env.FIN_CF_CAPTURE === "1";
const CATALOG_ROOT = resolve(process.cwd(), ".visual-catalog", "controle-financeiro-after");

const VIEWPORTS = [
  { name: "1366x768", width: 1366, height: 768 },
  { name: "390x844", width: 390, height: 844 },
] as const;

const THEMES = ["light", "dark"] as const;

async function installControleFinanceiroFixtures(page: Page) {
  await page.route("**/api/v1/dashboard/summary-v2*", (route) =>
    route.fulfill({
      status: 200,
      json: {
        currency_status: "BRL",
        month: "2026-12",
        receitas: { current: 18450.0, previous: 17200.0, delta_pct: 7.3 },
        despesas: { current: 9640.5, previous: 10380.25, delta_pct: -7.1 },
        saldo_liquido: { current: 8809.5, previous: 6819.75, delta_pct: 29.2 },
      },
    }),
  );

  await page.route("**/api/v1/dashboard/wealth*", (route) =>
    route.fulfill({
      status: 200,
      json: {
        month: "2026-12",
        reference_date: "2026-12-08",
        coverage: "PARTIAL",
        investment_portfolio: {
          amount: "248750.40",
          currency: "BRL",
          reference_month: "2026-11",
          source: "MYPROFIT_EVOLUCAO",
        },
        bank_availability: "34210.85",
        recognized_liabilities: "4890.00",
        gross_wealth: null,
        net_wealth: null,
        reasons: ["ASSET_COVERAGE_UNCONFIRMED"],
      },
    }),
  );

  await page.route("**/api/v1/dashboard/pacing-v2*", (route) =>
    route.fulfill({
      status: 200,
      json: {
        currency_status: "BRL",
        current_month: "2026-12",
        previous_month: "2026-11",
        current_expenses: 9640.5,
        previous_expenses: 10380.25,
        delta_percentage: -7.1,
        trend: "DOWN",
        severity: "LOW",
        message: "Ritmo abaixo do mês anterior.",
        daily_data: [
          { date: "2026-12-01", current_amount: 1200, previous_amount: 1450 },
          { date: "2026-12-05", current_amount: 4120, previous_amount: 4980 },
          { date: "2026-12-09", current_amount: 7890, previous_amount: 8820 },
          { date: "2026-12-12", current_amount: 9640.5, previous_amount: 10380.25 },
        ],
      },
    }),
  );

  await page.route("**/api/v1/dashboard/heatmap*", (route) =>
    route.fulfill({
      status: 200,
      json: Array.from({ length: 31 }, (_, i) => ({
        date: `2026-12-${String(i + 1).padStart(2, "0")}`,
        amount: i < 10 ? "350.00" : "0.00",
        intensity: i < 10 ? ((i % 4) + 1) * 0.22 : 0,
      })),
    }),
  );

  await page.route("**/api/v1/dashboard/categories*", (route) =>
    route.fulfill({
      status: 200,
      json: [
        { category: "MORADIA", category_provider: "pierre", category_name: "MORADIA", total: 3920.0 },
        { category: "ALIMENTACAO", category_provider: "pierre", category_name: "ALIMENTACAO", total: 2490.5 },
        { category: "TRANSPORTE", category_provider: "pierre", category_name: "TRANSPORTE", total: 1120.0 },
        { category: "SAUDE", category_provider: "pierre", category_name: "SAUDE", total: 890.0 },
        { category: "Educação", category_provider: "finanalytics", category_name: "educacao", total: 420.0 },
      ],
    }),
  );

  await page.route("**/api/v1/categories/own*", (route) =>
    route.fulfill({
      status: 200,
      json: [
        { provider: "finanalytics", name: "educacao", display_name: "Educação continuada", archived: false, revision: 2 },
        { provider: "finanalytics", name: "viagens", display_name: "Viagens", archived: true, revision: 3 },
      ],
    }),
  );

  await page.route("**/api/v1/categories", (route) =>
    route.fulfill({
      status: 200,
      json: [
        { provider: "pierre", name: "MORADIA", display_name: "Moradia" },
        { provider: "pierre", name: "ALIMENTACAO", display_name: "Alimentação" },
        { provider: "finanalytics", name: "educacao", display_name: "Educação continuada" },
      ],
    }),
  );

  await page.route("**/api/v1/accounts", (route) =>
    route.fulfill({
      status: 200,
      json: [
        { name: "Conta Principal", provider: "pierre", external_id: "acc-1" },
        { name: "Cartão Corporativo", provider: "pierre", external_id: "acc-2" },
      ],
    }),
  );

  await page.route("**/api/v1/governance/transactions*", (route) =>
    route.fulfill({
      status: 200,
      json: {
        total: 4,
        items: [
          {
            raw: {
              provider: "pierre",
              external_id: "tx-1",
              date: "2026-12-09",
              description: "Salário Mensal · Crédito Sintético",
              category: "FINANCAS",
              type: "CREDIT",
              account_name: "Conta Principal",
              amount: 14500.0,
              currency: "BRL",
            },
            governance: { governance_status: "CLASSIFIED", economic_classification: "ENTRADA" },
          },
          {
            raw: {
              provider: "pierre",
              external_id: "tx-2",
              date: "2026-12-08",
              description: "Condomínio Residencial Horizonte",
              category: "MORADIA",
              type: "DEBIT",
              account_name: "Conta Principal",
              amount: 1850.0,
              currency: "BRL",
            },
            governance: { governance_status: "CLASSIFIED", economic_classification: "SAIDA" },
          },
          {
            raw: {
              provider: "pierre",
              external_id: "tx-3",
              date: "2026-12-07",
              description: "Supermercado Central Sintético",
              category: "ALIMENTACAO",
              type: "DEBIT",
              account_name: "Cartão Corporativo",
              amount: 642.8,
              currency: "BRL",
            },
            governance: { governance_status: "CLASSIFIED", economic_classification: "SAIDA" },
          },
          {
            raw: {
              provider: "pierre",
              external_id: "tx-4",
              date: "2026-12-05",
              description: "Assinatura Cloud Analytics",
              category: "ASSINATURAS",
              type: "DEBIT",
              account_name: "Cartão Corporativo",
              amount: 49.0,
              currency: "USD",
            },
            governance: { governance_status: "PENDING", economic_classification: null },
          },
        ],
      },
    }),
  );

  await page.route("**/api/v1/governance/summary*", (route) =>
    route.fulfill({
      status: 200,
      json: {
        total_entrada: 14500.0,
        total_saida: 2492.8,
        resultado: 12007.2,
        currency_status: "BRL",
        provisional: false,
        pending_count: 1,
        classified_count: 3,
        ignored_count: 0,
      },
    }),
  );

  await page.route("**/api/v1/budget/monthly/categories", (route) =>
    route.fulfill({
      status: 200,
      json: [
        { provider: "pierre", name: "MORADIA", display_name: "Moradia" },
        { provider: "pierre", name: "ALIMENTACAO", display_name: "Alimentação" },
        { provider: "pierre", name: "TRANSPORTE", display_name: "Transporte" },
        { provider: "finanalytics", name: "educacao", display_name: "Educação continuada" },
      ],
    }),
  );

  await page.route("**/api/v1/budget/monthly/20*", (route) =>
    route.fulfill({
      status: 200,
      json: {
        month: "2026-12",
        partial_month: true,
        planned_brl: "7000.00",
        realized_brl: "6530.50",
        provisional: false,
        categories: [
          {
            category_provider: "pierre",
            category_name: "MORADIA",
            category_display_name: "Moradia",
            limit_brl: "4000.00",
            revision: 1,
            realized_brl: "3920.00",
            remaining_brl: "80.00",
            exceeded_brl: "0.00",
            used_percent: "98.0",
            uncovered_count: 0,
            provisional: false,
          },
          {
            category_provider: "pierre",
            category_name: "ALIMENTACAO",
            category_display_name: "Alimentação",
            limit_brl: "2000.00",
            revision: 1,
            realized_brl: "2490.50",
            remaining_brl: "0.00",
            exceeded_brl: "490.50",
            used_percent: "124.5",
            uncovered_count: 0,
            provisional: false,
          },
          {
            category_provider: "finanalytics",
            category_name: "educacao",
            category_display_name: "Educação continuada",
            limit_brl: "1000.00",
            revision: 1,
            realized_brl: "420.00",
            remaining_brl: "580.00",
            exceeded_brl: "0.00",
            used_percent: "42.0",
            uncovered_count: 0,
            provisional: false,
          },
          {
            category_provider: "pierre",
            category_name: "TRANSPORTE",
            category_display_name: "Transporte",
            limit_brl: null,
            revision: 0,
            realized_brl: "1120.00",
            remaining_brl: null,
            exceeded_brl: null,
            used_percent: null,
            uncovered_count: 0,
            provisional: false,
          },
        ],
      },
    }),
  );

  await page.route("**/api/v1/recurring-expenses/*/history", (route) =>
    route.fulfill({
      status: 200,
      json: [
        {
          decision: "CONFIRMED",
          revision: 1,
          evidence_fingerprint: "fp-1",
          observed_count: 5,
          last_occurrence_on: "2026-12-08",
          changed_at: "2026-11-15T12:00:00Z",
          periodicity: "MONTHLY",
          money_coverage: "COMPLETE",
          observed_total_brl: "649.50",
          source_keys: ["occ-1"],
        },
      ],
    }),
  );

  await page.route("**/api/v1/recurring-expenses/*/occurrences*", (route) =>
    route.fulfill({
      status: 200,
      json: {
        candidate_id: "rec-1",
        as_of: "2026-12-10",
        evidence_fingerprint: "fp-1",
        state: "CONFIRMED",
        occurrence_count: 2,
        money_coverage: "COMPLETE",
        occurrences: [
          {
            source_key: "occ-1",
            occurred_on: "2026-12-08",
            description: "Boleto Condomínio Dez/26",
            original_amount: "1850.00",
            original_currency: "BRL",
            amount_brl: "1850.00",
            money_source: "ORIGINAL_BRL",
            provisional: false,
          },
          {
            source_key: "occ-2",
            occurred_on: "2026-11-08",
            description: "Boleto Condomínio Nov/26",
            original_amount: "1850.00",
            original_currency: "BRL",
            amount_brl: "1850.00",
            money_source: "ORIGINAL_BRL",
            provisional: false,
          },
        ],
      },
    }),
  );

  await page.route("**/api/v1/recurring-expenses?*", (route) =>
    route.fulfill({
      status: 200,
      json: {
        as_of: "2026-12-10",
        source: "PIERRE",
        estimate_summary: {
          confirmed_count: 2,
          estimated_count: 2,
          unavailable_count: 0,
          coverage: "COMPLETE",
          available_monthly_brl: "1979.90",
          available_annual_brl: "23758.80",
          method: "LAST_CONFIRMED",
          not_future_obligation: true,
        },
        candidates: [
          {
            candidate_id: "rec-1",
            evidence_fingerprint: "fp-1",
            display_name: "Condomínio Residencial Horizonte",
            category_provider: "pierre",
            category_name: "MORADIA",
            category_display_name: "Moradia",
            periodicity: "MONTHLY",
            state: "CONFIRMED",
            decision: "CONFIRMED",
            decision_revision: 1,
            occurrence_count: 6,
            observed_months: ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"],
            first_occurrence_on: "2026-07-08",
            last_occurrence_on: "2026-12-08",
            window_start: "2026-06-10",
            window_end: "2026-12-10",
            current_month_partial: false,
            money_coverage: "COMPLETE",
            uncovered_count: 0,
            observed_total_brl: "11100.00",
            last_amount_brl: "1850.00",
            estimated_monthly_brl: "1850.00",
            annual_equivalent_brl: "22200.00",
            estimate_reference_brl: "1850.00",
            estimate_reference_on: "2026-12-08",
            estimate_money_source: "ORIGINAL_BRL",
            estimate_status: "AVAILABLE",
            estimate_reason: null,
            duplicate_like: false,
            occurrences: [
              {
                source_key: "occ-1",
                occurred_on: "2026-12-08",
                description: "Boleto Condomínio Dez/26",
                original_amount: "1850.00",
                original_currency: "BRL",
                amount_brl: "1850.00",
                money_source: "ORIGINAL_BRL",
                provisional: false,
              },
              {
                source_key: "occ-2",
                occurred_on: "2026-11-08",
                description: "Boleto Condomínio Nov/26",
                original_amount: "1850.00",
                original_currency: "BRL",
                amount_brl: "1850.00",
                money_source: "ORIGINAL_BRL",
                provisional: false,
              },
            ],
          },
          {
            candidate_id: "rec-2",
            evidence_fingerprint: "fp-2",
            display_name: "Internet Fibra 600Mbps",
            category_provider: "pierre",
            category_name: "ASSINATURAS",
            category_display_name: "Assinaturas",
            periodicity: "MONTHLY",
            state: "CONFIRMED",
            decision: "CONFIRMED",
            decision_revision: 1,
            occurrence_count: 5,
            observed_months: ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12"],
            first_occurrence_on: "2026-08-05",
            last_occurrence_on: "2026-12-05",
            window_start: "2026-06-10",
            window_end: "2026-12-10",
            current_month_partial: false,
            money_coverage: "COMPLETE",
            uncovered_count: 0,
            observed_total_brl: "649.50",
            last_amount_brl: "129.90",
            estimated_monthly_brl: "129.90",
            annual_equivalent_brl: "1558.80",
            estimate_reference_brl: "129.90",
            estimate_reference_on: "2026-12-05",
            estimate_money_source: "ORIGINAL_BRL",
            estimate_status: "AVAILABLE",
            estimate_reason: null,
            duplicate_like: false,
            occurrences: [
              {
                source_key: "occ-3",
                occurred_on: "2026-12-05",
                description: "Fatura Fibra Sintética",
                original_amount: "129.90",
                original_currency: "BRL",
                amount_brl: "129.90",
                money_source: "ORIGINAL_BRL",
                provisional: false,
              },
            ],
          },
          {
            candidate_id: "rec-3",
            evidence_fingerprint: "fp-3",
            display_name: "Streaming Música & Podcasts",
            category_provider: "pierre",
            category_name: "ASSINATURAS",
            category_display_name: "Assinaturas",
            periodicity: "MONTHLY",
            state: "CANDIDATE",
            decision: null,
            decision_revision: 0,
            occurrence_count: 3,
            observed_months: ["2026-10", "2026-11", "2026-12"],
            first_occurrence_on: "2026-10-04",
            last_occurrence_on: "2026-12-04",
            window_start: "2026-06-10",
            window_end: "2026-12-10",
            current_month_partial: true,
            money_coverage: "COMPLETE",
            uncovered_count: 0,
            observed_total_brl: "104.70",
            last_amount_brl: "34.90",
            estimated_monthly_brl: null,
            annual_equivalent_brl: null,
            estimate_reference_brl: null,
            estimate_reference_on: null,
            estimate_money_source: null,
            estimate_status: "NOT_CONFIRMED",
            estimate_reason: null,
            duplicate_like: false,
            occurrences: [
              {
                source_key: "occ-4",
                occurred_on: "2026-12-04",
                description: "Streaming Plano Família",
                original_amount: "34.90",
                original_currency: "BRL",
                amount_brl: "34.90",
                money_source: "ORIGINAL_BRL",
                provisional: false,
              },
            ],
          },
        ],
      },
    }),
  );

  await page.route("**/api/v1/pierre/installments/observed*", (route) =>
    route.fulfill({
      status: 200,
      json: {
        source: "GOVERNED_PIERRE_TRANSACTIONS",
        state: "OBSERVED",
        coverage: "OBSERVED_ONLY",
        future_obligations_available: false,
        total: 2,
        page: 1,
        page_size: 50,
        items: [
          {
            provider: "pierre",
            external_id: "inst-1",
            account_provider: "pierre",
            account_external_id: "acc-1",
            description: 'Notebook Trabalho 14" 06/12',
            date: "2026-12-08",
            transaction_status: "POSTED",
            installment_number: 6,
            total_installments: 12,
            metadata_status: "COMPLETE",
            original_amount: "450.00",
            original_currency: "BRL",
            brl_amount: "450.00",
            money_status: "REPORTED",
            money_reason: null,
          },
          {
            provider: "pierre",
            external_id: "inst-2",
            account_provider: "pierre",
            account_external_id: "acc-2",
            description: "Passagem Aérea Nacional 05/06",
            date: "2026-12-05",
            transaction_status: "POSTED",
            installment_number: 5,
            total_installments: 6,
            metadata_status: "COMPLETE",
            original_amount: "300.00",
            original_currency: "BRL",
            brl_amount: "300.00",
            money_status: "REPORTED",
            money_reason: null,
          },
        ],
      },
    }),
  );
}

async function loginSynthetic(page: Page) {
  await page.goto("/login");
  await page.locator('input[type="text"]').fill("e2e@example.test");
  await page.locator('input[type="password"]').fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem("fin_token")))
    .toBe("synthetic-e2e-token");
}

async function visitAndCheck(
  page: Page,
  route: string,
  theme: "light" | "dark",
  viewport: (typeof VIEWPORTS)[number],
) {
  await page.setViewportSize({ width: viewport.width, height: viewport.height });
  await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
  await page.goto(route, { waitUntil: "domcontentloaded", timeout: 30_000 });
  await page.locator("body").waitFor({ state: "visible" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await page.waitForLoadState("networkidle", { timeout: 8_000 }).catch(() => undefined);
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise<void>((done) => requestAnimationFrame(() => requestAnimationFrame(() => done())));
  });
  await expect(page.locator("html")).toHaveAttribute("data-theme", theme);

  const metrics = await page.evaluate(() => {
    const vw = window.innerWidth;
    const docOverflow = document.documentElement.scrollWidth - vw;
    let maxClip = 0;
    document.querySelectorAll("main article, main section, main header").forEach((el) => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.right > vw + 1) {
        maxClip = Math.max(maxClip, Math.round(rect.right - vw));
      }
    });
    return { docOverflow, maxClip };
  });

  expect(metrics.docOverflow, `Overflow on ${route} (${theme}, ${viewport.name})`).toBeLessThanOrEqual(1);
  expect(metrics.maxClip, `Clipped right on ${route} (${theme}, ${viewport.name})`).toBeLessThanOrEqual(1);
}

test("Controle Financeiro 6-route redesign visual and interactive validation", async ({ page }) => {
  await loginSynthetic(page);
  await installControleFinanceiroFixtures(page);

  const captures: Array<{ route: string; theme: string; viewport: string; file: string }> = [];
  const snap = async (slug: string, theme: string, viewportName: string) => {
    if (!SHOULD_CAPTURE) return;
    const folder = join(CATALOG_ROOT, slug, theme);
    await mkdir(folder, { recursive: true });
    const file = join(folder, `${viewportName}.png`);
    await page.screenshot({ path: file, fullPage: true, animations: "disabled" });
    captures.push({
      route: slug,
      theme,
      viewport: viewportName,
      file: relative(CATALOG_ROOT, file).replaceAll("\\", "/"),
    });
  };

  const routes = [
    { path: "/", slug: "dashboard", expectedTab: "Visão Geral" },
    { path: "/transactions", slug: "transactions", expectedTab: "Transações" },
    { path: "/budget", slug: "budget", expectedTab: "Orçamento" },
    { path: "/categories", slug: "categories", expectedTab: "Orçamento" },
    { path: "/recurring-expenses", slug: "recurring-expenses", expectedTab: "Compromissos" },
    { path: "/installments", slug: "installments", expectedTab: "Compromissos" },
  ] as const;

  for (const r of routes) {
    for (const theme of THEMES) {
      for (const vp of VIEWPORTS) {
        await visitAndCheck(page, r.path, theme, vp);
        const activeTabText = await page
          .locator('nav[aria-label="Navegação da seção"] a[aria-current="page"]')
          .textContent();
        expect(activeTabText?.trim()).toBe(r.expectedTab);
        await snap(r.slug, theme, vp.name);
      }
    }
  }

  // Interactive checks on desktop 1366x768 dark
  // 1. Recurring Expenses slide-over drawer + collapsible history + methodology
  await visitAndCheck(page, "/recurring-expenses", "dark", VIEWPORTS[0]);
  await page.getByRole("button", { name: "Metodologia" }).click();
  await expect(page.getByText(/Não representam obrigações futuras/)).toBeVisible();
  await page.getByRole("button", { name: /Ver detalhes de Condomínio/i }).click();
  await expect(page.getByText("Boleto Condomínio Dez/26")).toBeVisible();
  await snap("recurring-drawer", "dark", VIEWPORTS[0].name);
  await page.getByRole("button", { name: /Histórico de decisões/i }).click();
  await expect(page.getByText("#1")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByText("Boleto Condomínio Dez/26")).toBeHidden();

  // 2. Budget modal dialog
  await visitAndCheck(page, "/budget", "light", VIEWPORTS[0]);
  await page.getByRole("button", { name: /Definir limite/i }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await snap("budget-modal", "light", VIEWPORTS[0].name);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();

  // 3. Transactions collapsible filters
  await visitAndCheck(page, "/transactions", "light", VIEWPORTS[0]);
  await page.getByRole("button", { name: /Filtros/i }).click();
  await expect(page.getByText("Período inicial")).toBeVisible();

  // 4. Categories dual tab switch
  await visitAndCheck(page, "/categories", "dark", VIEWPORTS[0]);
  await page.getByRole("tab", { name: "Categorias próprias" }).click();
  await expect(page.getByText("Educação continuada")).toBeVisible();

  // 5. Installments observed detail drawer
  await visitAndCheck(page, "/installments", "light", VIEWPORTS[0]);
  await page.getByRole("button", { name: /Ver detalhes de Notebook Trabalho/i }).click();
  await expect(page.getByText("pierre : inst-1")).toBeVisible();

  if (SHOULD_CAPTURE) {
    await writeFile(join(CATALOG_ROOT, "manifest.json"), JSON.stringify(captures, null, 2), "utf8");
    console.log(`CF_CATALOG=${CATALOG_ROOT} CAPTURES=${captures.length}`);
  }
});
