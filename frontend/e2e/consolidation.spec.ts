import { expect, test, type Page } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import { join, relative, resolve } from "node:path";

test.setTimeout(4 * 60_000);

const SHOULD_CAPTURE = process.env.FIN_CONSOLIDATION_CAPTURE === "1";
const CATALOG_ROOT = resolve(process.cwd(), ".visual-catalog", "consolidation-after");

const VIEWPORTS = [
  { name: "1366x768", width: 1366, height: 768 },
  { name: "390x844", width: 390, height: 844 },
] as const;

function attachRuntimeErrorGuards(page: Page) {
  const hydrationErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on("pageerror", (err) => {
    pageErrors.push(err.message);
  });
  page.on("console", (msg) => {
    if (msg.type() === "error") {
      const text = msg.text();
      if (/hydrat|did not match|server rendered html/i.test(text)) {
        hydrationErrors.push(text);
      }
    }
  });

  return { hydrationErrors, pageErrors };
}

test("verifies zero hydration errors, login password toggle, new compact backend contracts, installments drawer, and Investments continuity", async ({
  page,
  request,
}) => {
  const { hydrationErrors, pageErrors } = attachRuntimeErrorGuards(page);
  const captures: Array<{ surface: string; theme: string; viewport: string; file: string }> = [];

  const snap = async (surface: string, theme: string, viewportName: string) => {
    if (!SHOULD_CAPTURE) return;
    const folder = join(CATALOG_ROOT, surface, theme);
    await mkdir(folder, { recursive: true });
    const file = join(folder, `${viewportName}.png`);
    await page.screenshot({ path: file, fullPage: true, animations: "disabled" });
    captures.push({
      surface,
      theme,
      viewport: viewportName,
      file: relative(CATALOG_ROOT, file).replaceAll("\\", "/"),
    });
  };

  // 1. Measure exact response payload reduction on synthetic API reflecting real backend contracts
  const authHeaders = { Authorization: "Bearer synthetic-e2e-token" };
  const [txFullRes, txOpRes, recFullRes, recCompactRes] = await Promise.all([
    request.get("http://127.0.0.1:38080/api/v1/governance/transactions?view=full", {
      headers: authHeaders,
    }),
    request.get("http://127.0.0.1:38080/api/v1/governance/transactions?view=operational", {
      headers: authHeaders,
    }),
    request.get("http://127.0.0.1:38080/api/v1/recurring-expenses?include_occurrences=true", {
      headers: authHeaders,
    }),
    request.get("http://127.0.0.1:38080/api/v1/recurring-expenses?include_occurrences=false", {
      headers: authHeaders,
    }),
  ]);
  const txFullBytes = (await txFullRes.body()).byteLength;
  const txOpBytes = (await txOpRes.body()).byteLength;
  const recFullBytes = (await recFullRes.body()).byteLength;
  const recCompactBytes = (await recCompactRes.body()).byteLength;
  expect(txOpBytes).toBeLessThan(txFullBytes);
  expect(recCompactBytes).toBeLessThan(recFullBytes);
  console.log(
    `PAYLOAD_METRICS tx_full=${txFullBytes} tx_operational=${txOpBytes} rec_with_occ=${recFullBytes} rec_compact=${recCompactBytes}`,
  );

  // 2. Unauthenticated direct access to /budget (hard reload) -> zero hydration errors
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/budget", { waitUntil: "domcontentloaded" });
  await page.reload({ waitUntil: "networkidle" }).catch(() => undefined);

  // 3. Login page: theme compliance, password visibility toggle (never submits form), authentication
  await page.goto("/login", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  const passwordInput = page.getByLabel("Senha", { exact: true });
  await expect(passwordInput).toHaveAttribute("type", "password");

  await page.getByLabel("E-mail").fill("e2e@example.test");
  await passwordInput.fill("Synthetic-Only-2026!");

  const toggleBtn = page.getByRole("button", { name: "Mostrar senha" });
  await toggleBtn.click();
  await expect(passwordInput).toHaveAttribute("type", "text");
  await expect(page).toHaveURL(/\/login$/); // did not submit form
  await page.getByRole("button", { name: "Ocultar senha" }).click();
  await expect(passwordInput).toHaveAttribute("type", "password");

  for (const theme of ["light", "dark"] as const) {
    await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
    await page.reload({ waitUntil: "networkidle" });
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await snap("login", theme, "1366x768");
  }

  await page.getByLabel("E-mail").fill("e2e@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem("fin_token")))
    .toBe("synthetic-e2e-token");

  // 4. Hard reload on /budget with authenticated session (the exact bug scenario!) + dark/light check
  for (const theme of ["light", "dark"] as const) {
    await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
    await page.goto("/budget", { waitUntil: "networkidle" });
    await page.reload({ waitUntil: "networkidle" });
    await expect(page.getByRole("button", { name: /Menu da conta/i })).toBeVisible();
  }

  // 5. Dashboard simplified PatrimonialComposition + progressive disclosure + operational transactions
  const dashboardRequests: string[] = [];
  page.on("request", (req) => {
    if (req.url().includes("/api/v1/")) dashboardRequests.push(req.url());
  });

  for (const theme of ["light", "dark"] as const) {
    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
      await page.goto("/", { waitUntil: "networkidle" });
      await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
      await expect(page.getByText(/R\$\s*248\.750,40/)).toBeVisible();
      await snap("dashboard", theme, vp.name);
    }
  }
  expect(
    dashboardRequests.some((u) => u.includes("/governance/transactions") && u.includes("view=operational")),
  ).toBe(true);

  // Expand PatrimonialComposition details on Dashboard
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/", { waitUntil: "networkidle" });
  await page.getByText(/Detalhes da consolidação patrimonial/i).click();
  await expect(page.getByText("Patrimônio líquido consolidado", { exact: true })).toBeVisible();

  // 6. Transactions uses view=operational and loads full detail only on click
  dashboardRequests.length = 0;
  await page.goto("/transactions", { waitUntil: "networkidle" });
  expect(
    dashboardRequests.some((u) => u.includes("/governance/transactions?") && u.includes("view=operational")),
  ).toBe(true);
  expect(dashboardRequests.some((u) => u.includes("/governance/transactions/pierre/"))).toBe(false);
  await page.getByRole("button", { name: /Editar transação Salário/i }).click();
  await expect(page.getByText("Governança de Transação")).toBeVisible();
  expect(dashboardRequests.some((u) => u.includes("/governance/transactions/pierre/syn-tx-1"))).toBe(true);
  await page.keyboard.press("Escape");

  // 7. Recurring Expenses uses include_occurrences=false and fetches /occurrences only when drawer opens
  dashboardRequests.length = 0;
  await page.goto("/recurring-expenses", { waitUntil: "networkidle" });
  expect(
    dashboardRequests.some((u) => u.includes("/recurring-expenses?include_occurrences=false")),
  ).toBe(true);
  expect(dashboardRequests.some((u) => u.includes("/occurrences"))).toBe(false);
  await page.getByRole("button", { name: /Ver detalhes de Condomínio/i }).click();
  await expect(page.getByText(/Boleto Condomínio Horizonte 12\/2026/)).toBeVisible();
  expect(dashboardRequests.some((u) => u.includes("/recurring-expenses/rec-1/occurrences"))).toBe(true);
  await page.keyboard.press("Escape");

  // 8. Installments uses /pierre/installments/observed with drawer + explicit 403 handling
  await page.goto("/installments", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await expect(page.getByText('Notebook Trabalho 14" 06/12')).toBeVisible();
  await page.getByRole("button", { name: /Ver detalhes de Notebook Trabalho/i }).click();
  await expect(page.getByText("pierre : syn-inst-1")).toBeVisible();
  await snap("installments-drawer", "dark", "1366x768");
  await page.keyboard.press("Escape");

  await page.route("**/api/v1/pierre/installments/observed*", (route) =>
    route.fulfill({ status: 403, json: { detail: { code: "INSTALLMENTS_SCOPE_UNCERTIFIED" } } }),
  );
  await page.goto("/installments", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await expect(page.getByText(/Acesso restrito ao escopo certificado/)).toBeVisible();
  await snap("installments-uncertified", "dark", "1366x768");
  await page.unroute("**/api/v1/pierre/installments/observed*");

  // 9. Investimentos continuity: 4-pillar nav, WealthSubNav, full PatrimonialComposition in /wealth
  for (const theme of ["light", "dark"] as const) {
    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.evaluate((value) => localStorage.setItem("fin_theme", value), theme);
      await page.goto("/wealth", { waitUntil: "networkidle" });
      await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
      await expect(page.getByRole("heading", { name: "Resumo da carteira" })).toBeVisible();
      await expect(page.getByLabel("Composição patrimonial")).toBeVisible();
      await snap("wealth", theme, vp.name);
    }
  }

  // 10. Logout flow + verify zero hydration or unexpected runtime errors across entire session
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.getByRole("button", { name: /Menu da conta/i }).click();
  await page.getByRole("menuitem", { name: "Sair da conta" }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem("fin_token"))).toBeNull();

  expect(hydrationErrors, `Hydration errors detected: ${hydrationErrors.join(" | ")}`).toEqual([]);
  expect(pageErrors, `Unexpected page errors detected: ${pageErrors.join(" | ")}`).toEqual([]);

  if (SHOULD_CAPTURE) {
    await writeFile(join(CATALOG_ROOT, "manifest.json"), JSON.stringify(captures, null, 2), "utf8");
    console.log(`CONSOLIDATION_CATALOG=${CATALOG_ROOT} CAPTURES=${captures.length}`);
  }
});
