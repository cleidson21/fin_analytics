import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

const CAPTURE_DIR =
  "C:/Users/Cleidson/.gemini/antigravity/brain/67420a20-a420-4a1c-aeca-40e3d2266c3c/captures/evolution-d1-fire";

function ensureCaptureDir() {
  fs.mkdirSync(CAPTURE_DIR, { recursive: true });
}

async function setTheme(page: Page, theme: "dark" | "light") {
  await page.evaluate((target) => {
    localStorage.setItem("theme", target);
    document.documentElement.classList.toggle("dark", target === "dark");
    document.documentElement.style.colorScheme = target;
  }, theme);
  await page.waitForTimeout(150);
}

async function assertNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => {
    return document.documentElement.scrollWidth - document.documentElement.clientWidth;
  });
  expect(overflow).toBeLessThanOrEqual(2);
}

test.describe("MyProfit Evolution D1 Competence Review, FIRE Trajectory & Login Safety", () => {
  test.beforeAll(() => {
    ensureCaptureDir();
  });

  test("login via Enter never exposes credentials in URL and validates D1 5-competence review + FIRE trajectory chart", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    const hydrationErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error" && /hydrat/i.test(msg.text())) {
        hydrationErrors.push(msg.text());
      }
    });

    await page.setViewportSize({ width: 1366, height: 768 });
    await page.goto("/login", { waitUntil: "networkidle" });
    await expect(page.locator('form[method="post"]')).toBeVisible();

    await page.getByLabel("E-mail", { exact: true }).fill("e2e@example.test");
    await page.getByLabel("Senha", { exact: true }).fill("Synthetic-Only-2026!");
    await page.getByLabel("Senha", { exact: true }).press("Enter");

    await expect
      .poll(() => page.evaluate(() => localStorage.getItem("fin_token")))
      .toBe("synthetic-e2e-token");
    expect(page.url()).not.toContain("Synthetic-Only-2026!");
    expect(page.url()).not.toContain("e2e@example.test");

    // 1. Resume D1 Evolution run (RECORDED_CANCELLATION) & inspect 5 altered competences (Aug–Dec 2026)
    await page.goto("/governance/imports/review?run=syn-run-evolucao-d1", {
      waitUntil: "networkidle",
    });
    await setTheme(page, "dark");
    await expect(page.getByText("Pode ser retomada", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: "Retomar revisão" }).click();
    await page.getByRole("checkbox").click();
    await page.getByRole("button", { name: "Confirmar retomada" }).click();
    await expect(
      page.getByText(/Revisão retomada com sucesso — importação ainda não confirmada/i),
    ).toBeVisible();

    await page.getByRole("button", { name: "Analisar efeitos nesta conta" }).click();
    await expect(page.getByText("Divergências identificadas (5)")).toBeVisible();
    await expect(page.getByText("0 de 5 competências revisadas")).toBeVisible();
    await expect(page.getByText("Mês em aberto")).toBeVisible();
    await assertNoHorizontalOverflow(page);

    await page.screenshot({
      path: path.join(CAPTURE_DIR, "evolution-d1-conflicts_dark_1366x768.png"),
      fullPage: true,
    });

    // Collective fill for 5 eligible competences + individual override on first competence
    await page.getByRole("button", { name: "Atualizar competência" }).click();
    await page.getByLabel("Motivo comum").fill("Reprocessamento oficial MyProfit");
    await page.getByRole("button", { name: "Preencher 5 elegíveis" }).click();
    await expect(page.getByText("5 de 5 competências revisadas")).toBeVisible();

    await page.getByRole("radio", { name: /Manter informação anterior/i }).first().click();
    await page.getByRole("checkbox", { name: /Confirmo que revisei individualmente/i }).click();
    await page.getByRole("button", { name: "Recalcular efeitos da revisão" }).click();

    await expect(page.getByText(/Prévia da revisão de competências pronta/i)).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Confirmar revisão e importação" }),
    ).toBeEnabled();

    await setTheme(page, "light");
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "evolution-d1-ready_light_1366x768.png"),
      fullPage: true,
    });

    // Confirm explicitly
    await page.getByRole("button", { name: "Confirmar revisão e importação" }).click();
    await expect(page.getByText("Importação confirmada com sucesso!")).toBeVisible();

    // 2. FIRE Trajectory Chart (Engine periods, zero browser recalculation)
    await page.goto("/wealth-intelligence/fire", { waitUntil: "networkidle" });
    await setTheme(page, "dark");
    await page.getByRole("button", { name: /Previsão de alcance/i }).click();
    await page.getByLabel("Gasto mensal desejado (BRL)").fill("6000");
    await page.getByLabel("Taxa anual de retirada (% a.a.)").fill("4");
    await page.getByLabel("Aporte mensal do cenário (BRL)").fill("6000");
    await page.getByLabel("Retorno anual esperado (% a.a.)").fill("5");
    await page.getByLabel("Horizonte (meses)").fill("120");
    await page.locator('form button[type="submit"]').click();

    await expect(page.getByText("Trajetória projetada · Quando atinjo")).toBeVisible();
    await expect(page.getByText("R$ 1.815.400,00")).toBeVisible();
    await assertNoHorizontalOverflow(page);
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "fire-trajectory_dark_1366x768.png"),
      fullPage: true,
    });

    await page.getByRole("button", { name: "Capital vs. Aportes" }).click();
    await setTheme(page, "light");
    await page.screenshot({
      path: path.join(CAPTURE_DIR, "fire-trajectory-contrib_light_1366x768.png"),
      fullPage: true,
    });

    expect(pageErrors).toEqual([]);
    expect(hydrationErrors).toEqual([]);
  });
});
