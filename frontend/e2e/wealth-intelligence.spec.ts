import { mkdir } from "node:fs/promises";
import { join } from "node:path";
import { expect, test } from "@playwright/test";

const CAPTURE_ROOT = process.env.INTEL_CAPTURE_ROOT || "";

test("validates 4-pillar Wealth Intelligence redesign, Investments 409/monitor fixes, and Governance learning honest state", async ({
  page,
}) => {
  test.setTimeout(180_000);
  const hydrationErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("console", (msg) => {
    if (msg.type() === "error" && /hydration|did not match/i.test(msg.text())) {
      hydrationErrors.push(msg.text());
    }
  });

  if (CAPTURE_ROOT) {
    await mkdir(CAPTURE_ROOT, { recursive: true });
  }

  async function snap(slug: string, theme: "dark" | "light", viewport: string) {
    if (!CAPTURE_ROOT) return;
    await page.screenshot({
      path: join(CAPTURE_ROOT, `${slug}_${theme}_${viewport}.png`),
      fullPage: false,
    });
  }

  async function checkClean(label: string) {
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 2,
    );
    expect(overflow, `Horizontal overflow on ${label}`).toBe(false);
  }

  // Login via synthetic API
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/login", { waitUntil: "networkidle" });
  await page.getByLabel("E-mail", { exact: true }).fill("e2e@example.test");
  await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
  await page.getByRole("button", { name: "Entrar" }).click();
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem("fin_token")))
    .toBe("synthetic-e2e-token");

  // 1. Verify Investments Allocation & Overview handle 409 LEGACY_ALLOCATION_UNCERTIFIED cleanly
  await page.goto("/wealth/allocation", { waitUntil: "networkidle" });
  await expect(page.getByText("Meus investimentos").first()).toBeVisible();
  await expect(
    page.getByText("Composição informada pelo MyProfit", { exact: true }),
  ).toBeVisible();
  await checkClean("/wealth/allocation (dark 1366x768)");

  // 2. Verify Governance /governance/learning honest state & Memória removed from subnav
  await page.goto("/governance/learning", { waitUntil: "networkidle" });
  await expect(page.getByText("Memória automática de classificação desativada")).toBeVisible();
  await expect(page.getByRole("link", { name: "Memória" })).toHaveCount(0);

  // 3. Verify 4-pillar Wealth Intelligence routes (Dark 1366x768)
  await page.evaluate(() => localStorage.setItem("fin_theme", "dark"));

  const routes = [
    { slug: "intel-overview", path: "/wealth-intelligence", expectText: /Patrimônio de investimentos/i },
    { slug: "intel-health", path: "/wealth-intelligence/health", expectText: /Capacidade sustentável de aporte/i },
    { slug: "intel-position", path: "/wealth-intelligence/position", expectText: /Observações na competência/i },
    { slug: "intel-goals", path: "/wealth-intelligence/goals", expectText: /Reserva de emergência/i },
    { slug: "intel-planning", path: "/wealth-intelligence/planning", expectText: /Simulação sob demanda/i },
    { slug: "intel-fire", path: "/wealth-intelligence/fire", expectText: /Escolha a análise/i },
    { slug: "intel-central", path: "/wealth-intelligence/insights", expectText: /Análise determinística/i },
  ];

  for (const r of routes) {
    await page.goto(r.path, { waitUntil: "networkidle" });
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await expect(page.getByText(r.expectText).first()).toBeVisible();
    await checkClean(`${r.path} (dark 1366x768)`);
    await snap(r.slug, "dark", "1366x768");
  }

  // Interactive verification: FIRE analysis execution (explicit submit -> visual hero + progress bars)
  await page.goto("/wealth-intelligence/fire", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await page.getByLabel("Gasto mensal desejado (BRL)").fill("6000");
  await page.getByLabel("Taxa anual de retirada (% a.a.)").fill("4");
  await page.getByRole("button", { name: /Analisar independência/i }).click();
  await expect(page.getByText("Meta de independência financeira")).toBeVisible();
  await expect(page.getByText("Capital acumulado vs. meta")).toBeVisible();
  await snap("intel-fire-result", "dark", "1366x768");

  // Interactive verification: Central de Inteligência briefings & structured inquiry
  await page.goto("/wealth-intelligence/insights", { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
  await page.getByRole("tab", { name: /Briefings/i }).click();
  await page.getByRole("button", { name: /Gerar briefing/i }).click();
  await expect(page.getByText(/Briefing sintético/i)).toBeVisible();
  await page.getByRole("tab", { name: /Consulta estruturada/i }).click();
  await page.getByRole("button", { name: /Consultar/i }).click();
  await expect(page.getByText(/Resposta determinística sintética/i)).toBeVisible();

  // Light mode check on key surfaces
  await page.evaluate(() => localStorage.setItem("fin_theme", "light"));
  for (const r of [
    { slug: "intel-health", path: "/wealth-intelligence/health" },
    { slug: "intel-goals", path: "/wealth-intelligence/goals" },
    { slug: "intel-central", path: "/wealth-intelligence/insights" },
  ]) {
    await page.goto(r.path, { waitUntil: "networkidle" });
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await checkClean(`${r.path} (light 1366x768)`);
    await snap(r.slug, "light", "1366x768");
  }

  // Mobile 390x844 verification
  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => localStorage.setItem("fin_theme", "dark"));
  for (const r of [
    { slug: "intel-health", path: "/wealth-intelligence/health" },
    { slug: "intel-goals", path: "/wealth-intelligence/goals" },
    { slug: "intel-fire", path: "/wealth-intelligence/fire" },
    { slug: "intel-central", path: "/wealth-intelligence/insights" },
  ]) {
    await page.goto(r.path, { waitUntil: "networkidle" });
    await page.addStyleTag({ content: "nextjs-portal { display: none !important; }" });
    await checkClean(`${r.path} (dark 390x844)`);
    await snap(r.slug, "dark", "390x844");
  }

  expect(hydrationErrors, `Hydration errors: ${hydrationErrors.join(" | ")}`).toEqual([]);
  expect(pageErrors, `Page errors: ${pageErrors.join(" | ")}`).toEqual([]);
});
