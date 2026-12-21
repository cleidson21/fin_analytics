/* Run with the bundled Playwright package in NODE_PATH. Backend is the real
 * goal_budget_context_demo.py with HEALTH_CONTEXT_WAL/READ_ONLY_LOGIN=true.
 * HEALTH_CONTEXT_CERTIFICATE_MODE_FILE and HEALTH_CONTEXT_TEST_MODE_FILE must
 * point to the same disposable test controls used by this script's directory.
 * Only synthetic controls/screenshots are written; no provider calls permitted.
 */
const { chromium, expect } = require('playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const demoPassword = process.env.FIN_SYNTHETIC_DEMO_PASSWORD;
if (!demoPassword || Buffer.byteLength(demoPassword, 'utf8') < 16 || Buffer.byteLength(demoPassword, 'utf8') > 72) {
  throw new Error('Set FIN_SYNTHETIC_DEMO_PASSWORD for the disposable demo');
}
const directory = path.resolve(process.argv[2]);
const base = process.env.HEALTH_E2E_URL || 'http://127.0.0.1:3003';
const api = 'http://127.0.0.1:8083';
const mode = value => fs.writeFileSync(path.join(directory, 'certificate-mode'), value);
const source = value => fs.writeFileSync(path.join(directory, 'source-mode'), value);
const results = [];
const smoke = process.env.HEALTH_E2E_SMOKE === 'true';
const operational = process.env.HEALTH_CONTEXT_OPERATIONAL_SESSION === 'true';

(async () => {
  const browser = await chromium.launch({ headless: true,
    ...(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE ? {executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE} : {}) });
  try {
    for (const viewport of [{ width:798,height:676 }, { width:390,height:844 }]) {
      const label = `${viewport.width}x${viewport.height}`;
      const context = await browser.newContext({ viewport, serviceWorkers:'block' });
      const external = [];
      await context.route('**/*', route => {
        const url = new URL(route.request().url());
        // The UI can be served by an already-running local frontend. Every API
        // request is routed to the disposable backend before network dispatch.
        if (['127.0.0.1','localhost'].includes(url.hostname) && url.pathname.startsWith('/api/v1/')) {
          return route.continue({url:api+url.pathname+url.search});
        }
        if (['http:','https:'].includes(url.protocol) && !['127.0.0.1','localhost'].includes(url.hostname)) {
          external.push(url.origin); return route.abort();
        }
        if (['http:','https:'].includes(url.protocol) && ![new URL(base).origin,api].includes(url.origin)) {
          external.push(url.origin); return route.abort();
        }
        return route.continue();
      });
      const page = await context.newPage();
      page.setDefaultTimeout(15000);
      let token;
      page.on('response', async response => {
        if (response.url().endsWith('/auth/login') && response.status() === 200) {
          const body = await response.json(); token = body.access_token;
        }
      });
      const pass = scenario => results.push({ viewport:label,scenario,status:'PASS' });
      if (operational) {
        mode('disabled');
        const disabled = await page.request.get(api+'/api/v1/planning/goals/budget-context?as_of_date=2026-10-31');
        expect(disabled.status()).toBe(503);
        pass('temporary session starts disabled and denies before authentication');
        mode('new-session');
      }
      async function login(password=demoPassword) {
        await page.goto(base+'/login');
        await page.locator('input[type=text]').fill('planning-demo@example.test');
        await page.locator('input[type=password]').fill(password);
        await page.getByRole('button',{name:'Entrar',exact:true}).click();
      }
      async function planning() {
        await page.goto(base+'/wealth-intelligence/planning');
        await page.getByRole('tab',{name:'Objetivo',exact:true}).click();
        await page.getByRole('tab',{name:'Meta cadastrada',exact:true}).click();
        await page.getByRole('button',{name:'Distribuir orçamento',exact:true}).click();
        await page.getByText('Data-base e convenções',{exact:true}).click();
        await page.getByLabel('Data-base (opcional)',{exact:true}).fill('31/10/2026');
      }
      async function refreshDate(value) {
        const date = value.split('/').reverse().join('-');
        const response = page.waitForResponse(r => r.url().includes('/planning/goals/budget-context?as_of_date='+date));
        await page.getByLabel('Data-base (opcional)',{exact:true}).fill(value);
        return await response;
      }
      const reference = page.getByRole('region',{name:'Referência de poupança mensal'});
      const copy = page.getByRole('button',{name:'Usar como referência no orçamento',exact:true});
      mode(operational ? 'new-session' : 'valid'); source('ready');
      await login('WrongSyntheticPassword');
      await expect(page.getByText('Credenciais inválidas',{exact:false})).toBeVisible();
      pass('invalid read-only login');
      await login();
      await page.waitForURL(base+'/');
      await planning();
      await expect(reference.getByText('R$ 150,00',{exact:true})).toBeVisible();
      await expect(copy).toBeEnabled();
      await copy.click();
      await expect(page.getByLabel('Orçamento mensal',{exact:true})).toHaveValue('150,00');
      await page.getByLabel('Orçamento mensal',{exact:true}).fill('200,00');
      await expect(page.getByText('Orçamento editado manualmente (USER_OVERRIDE).',{exact:false})).toBeVisible();
      pass('WAL restricted login, real Health, copy and edit');
      const restricted = await page.request.post(api+'/api/v1/planning/goals/budget-preview', {
        headers:{ Authorization:`Bearer ${token}` }, data:{} });
      // Even a well-formed request would be denied; use the registered GET to
      // independently confirm the scoped token cannot access general Planning.
      const denied = await page.request.get(api+'/api/v1/planning/ai-lab/comparison', {
        headers:{ Authorization:`Bearer ${token}` } });
      expect(denied.status()).toBe(403);
      expect([403,422]).toContain(restricted.status());
      pass('restricted token does not authorize R6.5 or other APIs');
      await reference.screenshot({path:path.join(directory,`wal-reference-${label}.png`)});
      if (!smoke) {
      if (operational) {
        source('missing');
        const unavailable = await refreshDate('30/10/2026');
        expect((await unavailable.json()).value).toBeNull();
        await expect(copy).toHaveCount(0);
        await expect(reference.getByText('R$ 150,00',{exact:true})).toHaveCount(0);
        source('ready'); await refreshDate('31/10/2026');
        await expect(copy).toBeVisible();
        pass('unavailable reference preserves null and removes copy');
      }
      mode('insufficient');
      await refreshDate('30/10/2026');
      await expect(reference.getByText('Acesso à referência não autorizado.',{exact:false})).toBeVisible();
      await expect(copy).toHaveCount(0);
      await expect(reference.getByText('R$ 150,00',{exact:true})).toHaveCount(0);
      pass('insufficient certificate clears reference and copy');
      mode('missing');
      await refreshDate('29/10/2026');
      await expect(reference.getByText('Acesso à referência não autorizado.',{exact:false})).toBeVisible();
      await expect(copy).toHaveCount(0);
      pass('missing certificate denied');
      mode('disabled');
      const disabled = await refreshDate('28/10/2026');
      expect(disabled.status()).toBe(503);
      expect((await disabled.json()).detail.code).toBe('BUDGET_CONTEXT_DISABLED');
      // Current HTTP client keeps this code status-only; verify its existing
      // controlled error rather than pretend the specialized message is exposed.
      await expect(reference.getByText('Não foi possível consultar a referência mensal.',{exact:false})).toBeVisible();
      await expect(copy).toHaveCount(0);
      pass('shutdown denies before context');
      if (operational) {
        const claims = JSON.parse(Buffer.from(token.split('.')[1], 'base64url').toString('utf8'));
        expect(claims.exp * 1000).toBeGreaterThan(Date.now());
        mode('valid');
        const stillClosed = await page.request.get(api+'/api/v1/planning/goals/budget-context?as_of_date=2026-10-31', {
          headers:{ Authorization:`Bearer ${token}` } });
        expect(stillClosed.status()).toBe(503);
        mode('new-session');
        const staleSession = await page.request.get(api+'/api/v1/planning/goals/budget-context?as_of_date=2026-10-31', {
          headers:{ Authorization:`Bearer ${token}` } });
        expect(staleSession.status()).toBe(403);
        await page.locator('button').filter({has:page.locator('svg.lucide-chevron-down')}).click();
        await page.getByRole('button',{name:'Sair da conta',exact:true}).click();
        await login(); await page.waitForURL(base+'/'); await planning();
        pass('unexpired token denied after shutdown and in new temporary session');
      }
      // Restore valid state before proving logout clears visible financial data.
      mode('valid'); await refreshDate('31/10/2026');
      }
      await expect(copy).toBeVisible();
      await page.locator('button').filter({has:page.locator('svg.lucide-chevron-down')}).click();
      await page.getByRole('button',{name:'Sair da conta',exact:true}).click();
      await expect(copy).toHaveCount(0);
      await expect(reference).toHaveCount(0);
      pass('logout clears prior session');
      // R6.5 remains a separate conventional synthetic session, never a scope
      // extension of the read-only token. Its ordinary login may write test data.
      mode('conventional');
      await login(); await page.waitForURL(base+'/'); await planning();
      await expect(copy).toBeVisible(); await copy.click();
      await page.getByLabel('Orçamento mensal',{exact:true}).fill('200,00');
      await page.getByRole('checkbox',{name:'Meta sintética de demonstração',exact:false}).check();
      await page.getByLabel('Horizonte em meses',{exact:true}).fill('12');
      await page.getByLabel('Retorno hipotético anual (%)',{exact:true}).fill('0');
      await page.getByLabel('Aporte A · Meta sintética de demonstração',{exact:true}).fill('100,00');
      await page.getByLabel('Aporte B · Meta sintética de demonstração',{exact:true}).fill('100,00');
      await page.getByRole('button',{name:'Comparar cenários',exact:true}).click();
      await expect(page.getByRole('article',{name:'Resultado de Meta sintética de demonstração'})).toBeVisible();
      pass('existing R6.5 A/B works in separate conventional synthetic session');
      mode('missing');
      await refreshDate('30/10/2026');
      await expect(copy).toHaveCount(0);
      const pierre = await page.request.get(api+'/api/v1/accounts', {
        headers:{ Authorization:`Bearer ${token}` } });
      expect(pierre.status()).toBe(200);
      pass('missing Health certificate cannot fall back and preserves Pierre read');
      mode('valid'); await refreshDate('31/10/2026');
      const dimensions = await page.evaluate(() => ({scroll:document.documentElement.scrollWidth,width:innerWidth}));
      expect(dimensions.scroll).toBeLessThanOrEqual(dimensions.width);
      expect(external).toEqual([]);
      await page.screenshot({path:path.join(directory,`wal-planning-${label}.png`),fullPage:true});
      pass('responsive layout and zero external requests');
      await context.close();
    }
    fs.writeFileSync(path.join(directory,'results.json'),JSON.stringify(results,null,2));
    console.log(JSON.stringify({passed:results.length,results}));
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1;});
