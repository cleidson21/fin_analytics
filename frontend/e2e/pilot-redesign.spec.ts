import { expect, test, type Page } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import { join, relative, resolve } from "node:path";

test.setTimeout(5 * 60_000);

const PHASE = process.env.FIN_PILOT_PHASE; // "before" | "after" | undefined
const SHOULD_CAPTURE = PHASE === "before" || PHASE === "after";
const CATALOG_ROOT = resolve(process.cwd(), ".visual-catalog", `pilot-${PHASE || "verify"}`);

const VIEWPORTS = [
  { name: "1920x1080", width: 1920, height: 1080 },
  { name: "1366x768", width: 1366, height: 768 },
  { name: "768x1024", width: 768, height: 1024 },
  { name: "390x844", width: 390, height: 844 },
] as const;

const THEMES = ["light", "dark"] as const;

/**
 * Synthetic dashboard fixtures used strictly inside Playwright interception to
 * exercise populated analytical views (KPIs, PatrimonialComposition, Pacing
 * LineChart, Heatmap, Categories table, Recent Transactions) without altering
 * real backend contracts or real financial databases.
 */
async function installSyntheticDashboardFixtures(page: Page) {
  await page.route("**/api/v1/dashboard/summary-v2*", async (route) => {
    await route.fulfill({
      status: 200,
      json: {
        currency_status: "BRL",
        month: "2026-12",
        receitas: { current: 18450.0, previous: 17200.0, delta_pct: 7.3 },
        despesas: { current: 9640.5, previous: 10380.25, delta_pct: -7.1 },
        saldo_liquido: { current: 8809.5, previous: 6819.75, delta_pct: 29.2 },
      },
    });
  });

  await page.route("**/api/v1/dashboard/wealth*", async (route) => {
    await route.fulfill({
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
    });
  });

  await page.route("**/api/v1/dashboard/pacing-v2*", async (route) => {
    await route.fulfill({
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
          { date: "2026-12-03", current_amount: 2650, previous_amount: 3100 },
          { date: "2026-12-05", current_amount: 4120, previous_amount: 4980 },
          { date: "2026-12-07", current_amount: 6340, previous_amount: 7150 },
          { date: "2026-12-09", current_amount: 7890, previous_amount: 8820 },
          { date: "2026-12-12", current_amount: 9640.5, previous_amount: 10380.25 },
        ],
      },
    });
  });

  await page.route("**/api/v1/dashboard/heatmap*", async (route) => {
    const days = Array.from({ length: 31 }, (_, i) => {
      const day = String(i + 1).padStart(2, "0");
      const intensities = [0.85, 0.25, 0, 0.45, 0.92, 0.18, 0.62, 0, 0.34, 0.55];
      const intensity = i < 14 ? intensities[i % intensities.length] : 0;
      return {
        date: `2026-12-${day}`,
        amount: intensity > 0 ? (intensity * 950).toFixed(2) : "0.00",
        intensity,
      };
    });
    await route.fulfill({ status: 200, json: days });
  });

  await page.route("**/api/v1/dashboard/categories*", async (route) => {
    const url = route.request().url();
    const isPrev = url.includes("2026-11");
    await route.fulfill({
      status: 200,
      json: isPrev
        ? [
            { category: "MORADIA", total: 3850.0 },
            { category: "ALIMENTACAO", total: 2140.0 },
            { category: "TRANSPORTE", total: 1380.0 },
            { category: "SAUDE", total: 960.0 },
            { category: "LAZER", total: 720.0 },
          ]
        : [
            { category: "MORADIA", total: 3920.0 },
            { category: "ALIMENTACAO", total: 2490.5 },
            { category: "TRANSPORTE", total: 1120.0 },
            { category: "SAUDE", total: 890.0 },
            { category: "ASSINATURAS", total: 420.0 },
          ],
    });
  });

  await page.route("**/api/v1/governance/transactions*", async (route) => {
    await route.fulfill({
      status: 200,
      json: {
        total: 5,
        items: [
          {
            raw: {
              provider: "pierre",
              external_id: "syn-tx-1",
              date: "2026-12-09",
              description: "Salário Mensal · Crédito Sintético",
              category: "FINANCAS",
              type: "CREDIT",
              account_name: "Conta Principal",
              amount: 14500.0,
              currency: "BRL",
            },
            governance: { economic_classification: "ENTRADA" },
          },
          {
            raw: {
              provider: "pierre",
              external_id: "syn-tx-2",
              date: "2026-12-08",
              description: "Condomínio Residencial Horizonte",
              category: "MORADIA",
              type: "DEBIT",
              account_name: "Conta Principal",
              amount: 1850.0,
              currency: "BRL",
            },
            governance: { economic_classification: "SAIDA" },
          },
          {
            raw: {
              provider: "pierre",
              external_id: "syn-tx-3",
              date: "2026-12-07",
              description: "Supermercado Central Sintético",
              category: "ALIMENTACAO",
              type: "DEBIT",
              account_name: "Cartão Corporativo",
              amount: 642.8,
              currency: "BRL",
            },
            governance: { economic_classification: "SAIDA" },
          },
          {
            raw: {
              provider: "pierre",
              external_id: "syn-tx-4",
              date: "2026-12-06",
              description: "Transferência entre Contas Próprias",
              category: "OUTROS",
              type: "TRANSFER",
              account_name: "Reserva Liquidez",
              amount: 2000.0,
              currency: "BRL",
            },
            governance: { economic_classification: "IGNORAR" },
          },
          {
            raw: {
              provider: "pierre",
              external_id: "syn-tx-5",
              date: "2026-12-05",
              description: "Assinatura Cloud Analytics",
              category: "ASSINATURAS",
              type: "DEBIT",
              account_name: "Cartão Internacional",
              amount: 49.0,
              currency: "USD",
            },
            governance: { economic_classification: "PENDING" },
          },
        ],
      },
    });
  });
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

async function preparePage(page: Page, route: string, theme: "light" | "dark", viewport: (typeof VIEWPORTS)[number]) {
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
  if (await page.locator(".recharts-surface").count()) {
    await page.waitForTimeout(500);
  }
  await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
}

async function measureContrast(page: Page, selector: string) {
  return page.evaluate((sel) => {
    const canvas = document.createElement("canvas");
    canvas.width = 1;
    canvas.height = 1;
    const ctx = canvas.getContext("2d", { willReadFrequently: true });

    const parseColor = (str: string): [number, number, number, number] => {
      if (!ctx) return [0, 0, 0, 1];
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = "rgba(0,0,0,0)";
      ctx.fillStyle = str;
      ctx.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
      return [r, g, b, a / 255];
    };

    const blend = (
      fg: [number, number, number, number],
      bg: [number, number, number],
    ): [number, number, number] => {
      const a = fg[3];
      return [
        Math.round(fg[0] * a + bg[0] * (1 - a)),
        Math.round(fg[1] * a + bg[1] * (1 - a)),
        Math.round(fg[2] * a + bg[2] * (1 - a)),
      ];
    };

    const luminance = ([r, g, b]: [number, number, number]) => {
      const [rs, gs, bs] = [r, g, b].map((v) => {
        const s = v / 255;
        return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
      });
      return 0.2126 * rs + 0.7152 * gs + 0.0722 * bs;
    };

    const effectiveBg = (el: Element): [number, number, number] => {
      const layers: Array<[number, number, number, number]> = [];
      let cur: Element | null = el;
      while (cur) {
        const bg = getComputedStyle(cur).backgroundColor;
        if (bg && bg !== "transparent" && bg !== "rgba(0, 0, 0, 0)") {
          const parsed = parseColor(bg);
          if (parsed[3] > 0) layers.unshift(parsed);
          if (parsed[3] >= 0.995) break;
        }
        cur = cur.parentElement;
      }
      let base: [number, number, number] = [255, 255, 255];
      for (const layer of layers) base = blend(layer, base);
      return base;
    };

    const el = document.querySelector(sel);
    if (!el) return null;
    const style = getComputedStyle(el);
    const bg = effectiveBg(el);
    const fg = blend(parseColor(style.color), bg);
    const l1 = luminance(fg);
    const l2 = luminance(bg);
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    return { ratio: Number(ratio.toFixed(2)), text: el.textContent?.trim().slice(0, 50) ?? "" };
  }, selector);
}

test("pilot redesign visual capture and responsive verification", async ({ page }) => {
  await loginSynthetic(page);
  await installSyntheticDashboardFixtures(page);

  const captures: Array<{
    surface: string;
    theme: string;
    viewport: string;
    file: string;
    overflow: number;
    clippedRightPx: number;
  }> = [];
  const captureShot = async (surface: string, theme: string, viewportName: string) => {
    const { overflow, clippedRightPx } = await page.evaluate(() => {
      const vw = window.innerWidth;
      const docOverflow = document.documentElement.scrollWidth - vw;
      let maxClip = 0;
      document.querySelectorAll("main article, main section, main header").forEach((el) => {
        const rect = el.getBoundingClientRect();
        if (rect.width > 0 && rect.right > vw + 1) {
          maxClip = Math.max(maxClip, Math.round(rect.right - vw));
        }
      });
      return { overflow: docOverflow, clippedRightPx: maxClip };
    });
    if (SHOULD_CAPTURE) {
      const folder = join(CATALOG_ROOT, surface, theme);
      await mkdir(folder, { recursive: true });
      const file = join(folder, `${viewportName}.png`);
      await page.screenshot({ path: file, fullPage: true, animations: "disabled" });
      captures.push({
        surface,
        theme,
        viewport: viewportName,
        file: relative(CATALOG_ROOT, file).replaceAll("\\", "/"),
        overflow,
        clippedRightPx,
      });
    }
    return { overflow, clippedRightPx };
  };

  // 1. Populated Dashboard across all 4 viewports x 2 themes
  for (const theme of THEMES) {
    for (const viewport of VIEWPORTS) {
      await preparePage(page, "/", theme, viewport);
      await expect(page.getByLabel("Composição patrimonial")).toBeVisible();
      await expect(page.getByText("Receitas", { exact: true })).toBeVisible();
      const { overflow, clippedRightPx } = await captureShot("dashboard", theme, viewport.name);
      if (PHASE !== "before") {
        expect(overflow, `Horizontal overflow on / (${theme}, ${viewport.name})`).toBeLessThanOrEqual(1);
        expect(clippedRightPx, `Clipped content on / (${theme}, ${viewport.name})`).toBeLessThanOrEqual(1);
        await expect(page.locator(".recharts-surface").first()).toBeVisible();
        await expect(page.getByText("Cobertura parcial").first()).toBeVisible();
        await page.getByText("Detalhes da consolidação patrimonial").click();
        await expect(page.getByText("Indisponível").first()).toBeVisible();
      }
    }
  }

  // 2. Wealth quick links contrast & Insight de Risco check (desktop + mobile, light + dark)
  for (const theme of THEMES) {
    for (const viewport of [VIEWPORTS[0], VIEWPORTS[3]]) {
      await preparePage(page, "/wealth", theme, viewport);
      const { overflow, clippedRightPx } = await captureShot("wealth", theme, viewport.name);
      if (PHASE !== "before") {
        expect(overflow, `Horizontal overflow on /wealth (${theme}, ${viewport.name})`).toBeLessThanOrEqual(1);
        expect(clippedRightPx, `Clipped content on /wealth (${theme}, ${viewport.name})`).toBeLessThanOrEqual(1);
        const quickLinkContrast = await measureContrast(page, 'main article a[href="/wealth/patrimonio"] span');
        expect(quickLinkContrast, "Quick link contrast probe").not.toBeNull();
        expect(
          quickLinkContrast!.ratio,
          `Quick link contrast too low in ${theme}: ${quickLinkContrast!.ratio}`,
        ).toBeGreaterThanOrEqual(4.5);
        const riskTitleContrast = await measureContrast(page, "h4");
        expect(riskTitleContrast, "Insight de Risco title contrast probe").not.toBeNull();
        expect(
          riskTitleContrast!.ratio,
          `Insight de Risco title contrast too low in ${theme}: ${riskTitleContrast!.ratio}`,
        ).toBeGreaterThanOrEqual(4.5);
      }
    }
  }

  // 3. Mobile & Tablet navigation drawer verification + Wealth Evolution tab rail check
  for (const viewport of [VIEWPORTS[2], VIEWPORTS[3]]) {
    await preparePage(page, "/wealth/evolution", "dark", viewport);
    const { overflow, clippedRightPx } = await captureShot("wealth-evolution", "dark", viewport.name);
    if (PHASE !== "before") {
      expect(overflow, `Horizontal overflow on /wealth/evolution (${viewport.name})`).toBeLessThanOrEqual(1);
      expect(clippedRightPx, `Clipped content on /wealth/evolution (${viewport.name})`).toBeLessThanOrEqual(1);
      // Verify active tab is auto-scrolled into view inside the single-line tab rail
      const activeTabBox = await page
        .locator('nav[aria-label="Navegação da seção"] a[aria-current="page"]')
        .boundingBox();
      expect(activeTabBox).not.toBeNull();
      expect(activeTabBox!.x).toBeGreaterThanOrEqual(-1);
      expect(activeTabBox!.x + activeTabBox!.width).toBeLessThanOrEqual(viewport.width + 1);

      const menuBtn = page.getByRole("button", { name: /Abrir menu de navegação/i });
      await expect(menuBtn).toBeVisible();
      await menuBtn.click();
      const drawer = page.getByRole("dialog", { name: /Navegação principal/i });
      await expect(drawer).toBeVisible();
      await expect(drawer.getByRole("link", { name: "Controle Financeiro" })).toBeVisible();
      await expect(drawer.getByRole("link", { name: "Investimentos" })).toBeVisible();
      await expect(drawer.getByRole("link", { name: "Inteligência Patrimonial" })).toBeVisible();
      await expect(drawer.getByRole("link", { name: "Governança" })).toBeVisible();
      await expect(drawer.getByRole("link", { name: "Configurações" })).toBeVisible();
      if (SHOULD_CAPTURE) {
        await captureShot("mobile-drawer", "dark", viewport.name);
      }
      await page.keyboard.press("Escape");
      await expect(drawer).toBeHidden();

      // Verify UserMenu dropdown opens and dismisses cleanly on Escape
      const userMenuBtn = page.locator('button[aria-haspopup="menu"]:visible').first();
      await userMenuBtn.click();
      await expect(page.getByRole("menu")).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(page.getByRole("menu")).toBeHidden();
    }
  }

  // 4. Error / unavailable dashboard state check (light + dark on 1366x768)
  await page.unroute("**/api/v1/dashboard/summary-v2*");
  await page.route("**/api/v1/dashboard/summary-v2*", (route) =>
    route.fulfill({ status: 403, json: { detail: "Forbidden" } }),
  );
  for (const theme of THEMES) {
    await preparePage(page, "/", theme, VIEWPORTS[1]);
    await expect(page.getByRole("alert").filter({ hasText: /Autorização financeira/i })).toBeVisible();
    await captureShot("dashboard-error", theme, VIEWPORTS[1].name);
    if (PHASE !== "before") {
      const alertContrast = await measureContrast(page, 'main [role="alert"] p');
      expect(alertContrast?.ratio ?? 0).toBeGreaterThanOrEqual(4.5);
    }
  }

  if (SHOULD_CAPTURE) {
    await writeFile(join(CATALOG_ROOT, "manifest.json"), JSON.stringify(captures, null, 2), "utf8");
    console.log(`PILOT_CATALOG=${CATALOG_ROOT} CAPTURES=${captures.length}`);
  }
});
