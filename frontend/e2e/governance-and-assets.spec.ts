import { mkdir, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { expect, test } from "@playwright/test";

const CATALOG_ROOT = join(process.cwd(), ".visual-catalog", "governance-after");
const SHOULD_CAPTURE = process.env.FIN_GOV_CAPTURE === "1";

test("validates owned-assets UUID navigation and complete Governance 4-pillar redesign across light/dark desktop and mobile without hydration errors", async ({
  page,
}) => {
  test.setTimeout(180_000);

  const hydrationErrors: string[] = [];
  const pageErrors: string[] = [];
  const captures: Array<{ surface: string; theme: string; viewport: string; file: string }> = [];

  page.on("console", (msg) => {
    const text = msg.text();
    if (
      msg.type() === "error" &&
      /hydration|did not match|text content does not match|server rendered html/i.test(text)
    ) {
      hydrationErrors.push(text);
    }
  });
  page.on("pageerror", (err) => pageErrors.push(String(err)));

  const snap = async (surface: string, theme: "light" | "dark", viewport: string) => {
    if (!SHOULD_CAPTURE) return;
    const rel = `${surface}/${theme}/${viewport}.png`;
    const file = join(CATALOG_ROOT, rel);
    await mkdir(dirname(file), { recursive: true });
    await page.screenshot({ path: file, fullPage: true });
    captures.push({ surface, theme, viewport, file: rel });
  };

  const checkClean = async (label: string) => {
    const metrics = await page.evaluate(() => ({
      overflow: document.documentElement.scrollWidth - window.innerWidth,
      asideCount: document.querySelectorAll("aside").length,
    }));
    expect(metrics.overflow, `Horizontal overflow on ${label}`).toBeLessThanOrEqual(1);
    expect(metrics.asideCount, `Duplicate aside on ${label}`).toBeLessThanOrEqual(1);
  };

  // 1. Authenticate
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/login", { waitUntil: "networkidle" });
  await page.getByLabel("E-mail").fill("e2e@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token"))).toBe("synthetic-e2e-token");

  // 2. Canonical UUID Owned-Assets Routes
  // 2a. Non-ticker Fixed Income by UUID
  for (const theme of ["light", "dark"] as const) {
    await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
    await page.goto("/wealth/assets/11111111-1111-4111-8111-111111111111", {
      waitUntil: "networkidle",
    });
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await expect(page.getByRole("heading", { name: "RDB Pós 100% CDI" })).toBeVisible();
    await expect(page.getByText("Informado pela fonte").first()).toBeVisible();
    await expect(page.getByText("Valor informado pela fonte", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: /Consultar referência pública/i })).toHaveCount(0);
    await checkClean(`/wealth/assets/rdb (${theme})`);
    if (theme === "dark") await snap("owned-asset-rdb-uuid", theme, "1366x768");
  }

  // 2b. Listed FII by UUID + 422 invalid UUID + 404 unknown UUID
  await page.goto("/wealth/assets/22222222-2222-4222-8222-222222222222", { waitUntil: "networkidle" });
  await expect(page.getByRole("heading", { name: "KNCR11" })).toBeVisible();
  await expect(page.getByText("Mercado público (referência separada)")).toBeVisible();
  await snap("owned-asset-kncr11-uuid", "dark", "1366x768");

  await page.goto("/wealth/assets/not-a-uuid", { waitUntil: "networkidle" });
  await expect(page.getByText("Identificador de ativo inválido")).toBeVisible();

  await page.goto("/wealth/assets/99999999-9999-4999-8999-999999999999", { waitUntil: "networkidle" });
  await expect(page.getByText("Ativo não encontrado na carteira")).toBeVisible();

  // 2c. Public Market Instrument (/wealth/market/B3/PETR4) from Explore + 404 for unadmitted symbol
  await page.goto("/wealth/explore", { waitUntil: "networkidle" });
  await page.getByRole("link", { name: "Abrir página pública de B3:PETR4" }).click();
  await page.waitForURL("**/wealth/market/B3/PETR4");
  await expect(page.getByRole("heading", { name: "PETR4" })).toBeVisible();
  await expect(page.getByText("R$ 37,85")).toBeVisible();
  await expect(page.getByText("Não disponível")).toBeVisible();
  await expect(page.getByText("Não vinculados")).toBeVisible();
  await expect(page.getByText("Não incluída")).toBeVisible();
  await checkClean("/wealth/market/B3/PETR4 (dark 1366x768)");
  await snap("public-asset-petr4", "dark", "1366x768");

  await page.goto("/wealth/market/B3/UNADMIT4", { waitUntil: "networkidle" });
  await expect(page.getByText("B3:UNADMIT4 — Instrumento não admitido nesta fonte")).toBeVisible();

  // 3. Governance 4-pillar surfaces (light & dark desktop + mobile)
  const governanceRoutes = [
    { slug: "gov-overview", path: "/governance", expectedTab: "Visão Geral", captureLight: true },
    { slug: "gov-imports", path: "/governance/imports", expectedTab: "Importações", captureLight: true },
    { slug: "gov-imports-new", path: "/governance/imports/new", expectedTab: "Importações", captureLight: false },
    { slug: "gov-imports-review", path: "/governance/imports/review?run=syn-run-proventos", expectedTab: "Importações", captureLight: false },
    { slug: "gov-imports-detail", path: "/governance/imports/syn-run-ativos", expectedTab: "Importações", captureLight: false },
    { slug: "gov-classify", path: "/governance/classify", expectedTab: "Revisão", captureLight: true },
    { slug: "gov-reconciliation", path: "/governance/reconciliation", expectedTab: "Revisão", captureLight: false },
    { slug: "gov-quality", path: "/governance/quality", expectedTab: "Qualidade & Auditoria", captureLight: true },
    { slug: "gov-audit", path: "/governance/audit", expectedTab: "Qualidade & Auditoria", captureLight: true },
    { slug: "gov-database", path: "/governance/database", expectedTab: "Qualidade & Auditoria", captureLight: false },
    { slug: "gov-learning", path: "/governance/learning", expectedTab: "Qualidade & Auditoria", captureLight: false },
  ] as const;

  for (const route of governanceRoutes) {
    for (const theme of ["light", "dark"] as const) {
      await page.setViewportSize({ width: 1366, height: 768 });
      await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
      await page.goto(route.path, { waitUntil: "networkidle" });
      await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
      const activeNav = await page
        .locator('nav[aria-label="Navegação da seção"] a[aria-current="page"]')
        .textContent();
      expect(activeNav?.trim(), `Expected active Governance pillar on ${route.path}`).toBe(
        route.expectedTab,
      );
      await checkClean(`${route.path} (${theme} 1366x768)`);
      if (theme === "dark" || route.captureLight) {
        await snap(route.slug, theme, "1366x768");
      }
    }
  }

  // Interactive verification: Import Review Destination Preview + Proventos Structured Conflict Comparison
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.evaluate(() => localStorage.setItem("fin_theme", "dark"));
  await page.goto("/governance/imports/review?run=syn-run-proventos", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await page.getByRole("button", { name: "Analisar efeitos nesta conta" }).click();
  await expect(page.getByText("Bloqueado por divergência")).toBeVisible();
  await expect(page.getByText("Divergências identificadas (1)")).toBeVisible();
  await expect(page.getByText(/310,00/)).toBeVisible();
  await expect(page.getByText(/318,50/)).toBeVisible();
  await expect(page.getByText(/\+8,50/)).toBeVisible();
  await expect(page.getByText(/Excluir somente esta linha da confirmação atual/)).toBeVisible();
  await snap("gov-imports-review-conflict", "dark", "1366x768");

  // Interactive verification: Explicit MyProfit Resume + Evolução Conflict (NO partial exclusion) + Discard Staging Preserved Copy
  await page.goto("/governance/imports/syn-run-evolucao-resumable", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await expect(page.getByText("Pode ser retomada").first()).toBeVisible();
  await snap("gov-import-resumable", "dark", "1366x768");
  await page.getByRole("button", { name: "Retomar revisão" }).click();
  const resumeDialog = page.getByRole("dialog");
  await expect(resumeDialog.getByText("Retomar revisão da importação")).toBeVisible();
  await expect(resumeDialog.getByRole("button", { name: "Confirmar retomada" })).toBeDisabled();
  await resumeDialog.getByRole("checkbox").click();
  await resumeDialog.getByRole("button", { name: "Confirmar retomada" }).click();
  await page.waitForURL("**/governance/imports/review?run=syn-run-evolucao-resumable&resumed=1");
  await expect(page.getByText("Revisão retomada com sucesso — importação ainda não confirmada")).toBeVisible();
  await page.getByRole("button", { name: "Analisar efeitos nesta conta" }).click();
  await expect(page.getByRole("heading", { name: "Competência 11/2026" })).toBeVisible();
  await expect(page.getByText(/248\.500,00/)).toBeVisible();
  await expect(page.getByText(/A exclusão parcial por linha não está disponível/)).toBeVisible();
  await expect(page.getByRole("checkbox")).toHaveCount(0);
  await snap("gov-imports-review-evolucao-conflict", "dark", "1366x768");
  await page.getByRole("button", { name: "Descartar revisão" }).click();
  await expect(page.getByRole("dialog").getByText(/staging são preservados para auditoria/i)).toBeVisible();
  await page.getByRole("dialog").getByRole("button", { name: "Voltar à revisão" }).click();

  // Interactive verification: Governance Pending Actions Queue on /governance
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.evaluate(() => localStorage.setItem("fin_theme", "dark"));
  await page.goto("/governance", { waitUntil: "networkidle" });
  await expect(page.getByText("Pendências de importação e divergências")).toBeVisible();
  await expect(page.getByText("Revisão pendente")).toBeVisible();
  await expect(page.getByText("Divergência aberta")).toBeVisible();

  // Interactive verification: TransactionGovernanceModal auto-close on success & stay-open on failure (both /transactions and /governance/classify)
  await page.goto("/transactions", { waitUntil: "networkidle" });
  await page.locator("tbody tr button").first().click();
  const txDialog = page.getByRole("dialog");
  await expect(txDialog.getByText("Governança de Transação")).toBeVisible();
  await txDialog.getByLabel(/Motivo da alteração/i).fill("SIMULAR_ERRO");
  await txDialog.getByRole("button", { name: "Saída", exact: true }).click();
  await txDialog.getByRole("button", { name: "Salvar classificação" }).click();
  await expect(txDialog.getByText("Não foi possível salvar a classificação. Tente novamente.")).toBeVisible();
  // Still open on error; now fix reason and save -> must auto-close!
  await txDialog.getByLabel(/Motivo da alteração/i).fill("Confirmado E2E");
  await txDialog.getByRole("button", { name: "Salvar classificação" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);

  // Interactive verification: Classification Drawer / Modal auto-close on /governance/classify
  await page.goto("/governance/classify", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await page.getByRole("button", { name: "Classificar" }).first().click();
  const govDialog = page.getByRole("dialog");
  await expect(govDialog.getByText("Governança de Transação")).toBeVisible();
  await snap("gov-classify-modal", "dark", "1366x768");
  await govDialog.getByRole("button", { name: "Entrada", exact: true }).click();
  await govDialog.getByRole("button", { name: "Salvar classificação" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);

  // Interactive verification: Quality Evidence Drawer
  await page.goto("/governance/quality", { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Evidência" }).first().click();
  await expect(page.getByText("ECONOMIC_CLASSIFICATION").last()).toBeVisible();
  await page.keyboard.press("Escape");

  // Mobile verification on key Governance routes
  await page.setViewportSize({ width: 390, height: 844 });
  for (const mobileRoute of [
    { slug: "gov-overview", path: "/governance" },
    { slug: "gov-classify", path: "/governance/classify" },
    { slug: "gov-quality", path: "/governance/quality" },
  ]) {
    await page.goto(mobileRoute.path, { waitUntil: "networkidle" });
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await checkClean(`${mobileRoute.path} (dark 390x844)`);
    await snap(mobileRoute.slug, "dark", "390x844");
  }

  expect(hydrationErrors, `Hydration errors: ${hydrationErrors.join(" | ")}`).toEqual([]);
  expect(pageErrors, `Page errors: ${pageErrors.join(" | ")}`).toEqual([]);

  if (SHOULD_CAPTURE) {
    await writeFile(join(CATALOG_ROOT, "manifest.json"), JSON.stringify(captures, null, 2), "utf8");
    console.log(`GOV_CATALOG=${CATALOG_ROOT} CAPTURES=${captures.length}`);
  }
});
