// Real synthetic HTTP backend, no provider calls or operational database.
const { chromium, expect } = require('playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const evidence = process.env.PREVIEW_EVIDENCE;
const frontend = 'http://127.0.0.1:3006';
const backend = 'http://127.0.0.1:8092';

(async () => {
  const credentials = JSON.parse(fs.readFileSync(path.join(evidence, 'connection.json'), 'utf8'));
  const browser = await chromium.launch({ headless: true, executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE });
  try {
    for (const viewport of [{ width: 798, height: 676 }, { width: 390, height: 844 }]) {
      const context = await browser.newContext({ viewport });
      const allowed = new Set([frontend, backend]);
      const external = [];
      await context.route('**/*', route => {
        const url = new URL(route.request().url());
        if (allowed.has(url.origin)) return route.continue();
        external.push(url.origin);
        return route.abort();
      });
      const headers = { 'X-Fixture-Key': credentials.control };
      const setMode = mode => context.request.post(`${backend}/__preview_fixture/${mode}`, { headers });
      const counts = async () => (await context.request.get(`${backend}/__preview_fixture`, { headers })).json();
      await setMode('available');
      const login = await context.request.post(`${backend}/api/v1/auth/login`, {
        data: { email: credentials.email, password: credentials.password },
      });
      expect(login.status()).toBe(200);
      const identity = await login.json();
      await context.addInitScript(({ token, user }) => {
        localStorage.setItem('fin_token', token);
        localStorage.setItem('fin_user', JSON.stringify(user));
      }, { token: identity.access_token, user: identity.user });
      const page = await context.newPage();
      const before = await counts();
      await page.goto(`${frontend}/wealth-intelligence/planning?intent=simulate`);
      await expect(page.getByLabel('Origem do patrimônio inicial')).toBeVisible();
      expect(await counts()).toEqual(before);
      await page.getByRole('button', { name: /Opções avançadas/ }).click();
      await page.getByLabel('Data-base personalizada').fill('12/11/2026');
      await page.getByLabel('Origem do patrimônio inicial').selectOption('INVESTMENT_PORTFOLIO_SNAPSHOT');
      const panel = page.getByRole('region', { name: 'Prévia patrimonial MyProfit' });
      await expect(panel.getByText(/87\.654,32/)).toBeVisible();
      await expect(panel.getByText(/Competência 10\/2026/)).toBeVisible();
      expect((await counts()).projection).toBe(before.projection);
      await panel.screenshot({ path: path.join(evidence, `preview-available-${viewport.width}.png`) });

      await setMode('empty');
      await panel.getByRole('button', { name: 'Atualizar prévia' }).click();
      await expect(panel.getByText('Não há dados patrimoniais elegíveis nesta fonte.')).toBeVisible();
      await expect(panel.getByText(/R\$/)).toHaveCount(0);
      await panel.screenshot({ path: path.join(evidence, `preview-empty-${viewport.width}.png`) });

      await setMode('available');
      await panel.getByRole('button', { name: 'Atualizar prévia' }).click();
      await expect(panel.getByText(/87\.654,32/)).toBeVisible();
      await page.getByLabel('Origem do patrimônio inicial').selectOption('USER_PROVIDED_SCENARIO');
      await expect(panel).toHaveCount(0);
      await page.getByLabel('Patrimônio inicial', { exact: true }).fill('15,25');
      await page.getByLabel('Origem do patrimônio inicial').selectOption('INVESTMENT_PORTFOLIO_SNAPSHOT');
      await expect(panel.getByText(/87\.654,32/)).toBeVisible();
      await page.getByLabel('Aporte mensal', { exact: true }).fill('100');
      await page.getByLabel('Retorno esperado ao ano', { exact: true }).fill('0');
      await page.getByLabel('Horizonte (meses)', { exact: true }).fill('12');
      await setMode('changed');
      expect((await counts()).projection).toBe(before.projection);
      const projected = page.waitForResponse(response => response.url().endsWith('/planning/projection'));
      await page.getByRole('button', { name: 'Executar projeção', exact: true }).click();
      expect((await projected).status()).toBe(200);
      await expect(page.getByRole('alert').filter({ hasText: 'A origem patrimonial mudou desde a prévia.' })).toBeVisible();
      expect((await counts()).projection).toBe(before.projection + 1);
      expect((await counts()).preview).toBe(before.preview + 4);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      const stored = await page.evaluate(() => Object.values(localStorage).join(' '));
      expect(stored).not.toContain('87654.32');
      expect(stored).not.toContain('98765.43');
      expect(external).toEqual([]);
      console.log(JSON.stringify({ viewport, status: 'PASS', explicitProjectionRequests: 1,
        previewRequests: (await counts()).preview - before.preview, externalRequests: external.length }));
      await context.close();
    }
  } finally { await browser.close(); }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
