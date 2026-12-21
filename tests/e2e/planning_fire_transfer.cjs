// Synthetic UI -> real disposable FIRE endpoint. Start planning_explanation_ui_demo on 8082.
const { chromium, expect } = require('playwright/test');
const demoPassword = process.env.FIN_SYNTHETIC_DEMO_PASSWORD;
if (!demoPassword || Buffer.byteLength(demoPassword, 'utf8') < 16 || Buffer.byteLength(demoPassword, 'utf8') > 72) {
  throw new Error('Set FIN_SYNTHETIC_DEMO_PASSWORD for the disposable demo');
}
(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE });
  try {
    for (const viewport of [{ width: 798, height: 676 }, { width: 390, height: 844 }]) {
      const context = await browser.newContext({ viewport });
      await context.route('**/*', route => {
        const url = new URL(route.request().url());
        return ['http://127.0.0.1:3004', 'http://127.0.0.1:8082'].includes(url.origin) ? route.continue() : route.abort();
      });
      const page = await context.newPage();
      let calculations = 0;
      page.on('request', request => { if (request.url().endsWith('/fire/analysis')) calculations++; });
      await page.goto('http://127.0.0.1:3004/login');
      await page.locator('input[type=text]').fill('planning-demo@example.test');
      await page.locator('input[type=password]').fill(demoPassword);
      await page.getByRole('button', { name: 'Entrar', exact: true }).click();
      await page.waitForURL('http://127.0.0.1:3004/');
      await page.goto('http://127.0.0.1:3004/wealth-intelligence/planning?intent=simulate');
      await page.getByLabel('Patrimônio inicial', { exact: true }).fill('1.000,01');
      await page.getByLabel('Aporte mensal', { exact: true }).fill('100,01');
      await page.getByLabel('Retorno esperado ao ano', { exact: true }).fill('0');
      await page.getByLabel('Horizonte (meses)', { exact: true }).fill('12');
      await page.getByRole('button', { name: 'Continuar análise no FIRE' }).click();
      await expect(page.getByRole('region', { name: 'Revisar premissas do Planning' })).toBeVisible();
      expect(calculations).toBe(0);
      await page.getByRole('button', { name: /Valor informado por mim/ }).click();
      await page.getByLabel('Patrimônio inicial (BRL)', { exact: true }).fill('2.000,00');
      await expect(page.getByText('Substituirá a entrada atual 2.000,00.')).toBeVisible();
      await page.getByRole('button', { name: 'Confirmar e aplicar premissas' }).click();
      await expect(page.getByLabel('Patrimônio inicial (BRL)', { exact: true })).toHaveValue('1.000,01');
      await page.getByLabel('Aporte mensal do cenário (BRL)', { exact: true }).fill('200,02');
      await page.getByLabel('Gasto mensal desejado (BRL)', { exact: true }).fill('100');
      await page.getByLabel('Taxa anual de retirada (% a.a.)', { exact: true }).fill('4');
      await page.getByText('Premissas avançadas', { exact: true }).click();
      await page.getByLabel('Inflação anual esperada (% a.a.)', { exact: true }).fill('0');
      expect(calculations).toBe(0);
      const response = page.waitForResponse(r => r.url().endsWith('/fire/analysis'));
      await page.getByRole('button', { name: 'Projetar data', exact: true }).click();
      expect((await response).status()).toBe(200);
      expect(calculations).toBe(1);
      await page.goto('http://127.0.0.1:3004/wealth-intelligence/planning?intent=simulate');
      await page.getByRole('button', { name: 'Continuar análise no FIRE' }).click();
      await expect(page).toHaveURL(/planning/);
      await page.getByLabel('Patrimônio inicial', { exact: true }).fill('10');
      await page.getByLabel('Aporte mensal', { exact: true }).fill('0');
      await page.getByLabel('Retorno esperado ao ano', { exact: true }).fill('0');
      await page.getByLabel('Horizonte (meses)', { exact: true }).fill('12');
      await page.getByRole('button', { name: 'Continuar análise no FIRE' }).click();
      await page.getByRole('button', { name: 'Cancelar transferência' }).click();
      await expect(page.getByRole('region', { name: 'Revisar premissas do Planning' })).toHaveCount(0);
      expect(calculations).toBe(1);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
      await page.reload();
      await expect(page.getByRole('region', { name: 'Revisar premissas do Planning' })).toHaveCount(0);
      expect(calculations).toBe(1);
      console.log(JSON.stringify({ viewport, status: 'PASS', fireRequests: calculations }));
      await context.close();
    }
  } finally { await browser.close(); }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
