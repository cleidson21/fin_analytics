/* Real browser -> fixed 8084 dedicated application -> disposable WAL ledger.
 * Run alongside goal_budget_context_demo.py with HEALTH_CONTEXT_VISUAL_TRANSPORT=true.
 * Only synthetic controls and sanitized scenario results are persisted.
 */
const { chromium, expect: baseExpect } = require('playwright/test');
const expect = baseExpect.configure({ timeout: 15000 });
const fs = require('node:fs');
const path = require('node:path');
const demoPassword = process.env.FIN_SYNTHETIC_DEMO_PASSWORD;
if (!demoPassword || Buffer.byteLength(demoPassword, 'utf8') < 16 || Buffer.byteLength(demoPassword, 'utf8') > 72) {
  throw new Error('Set FIN_SYNTHETIC_DEMO_PASSWORD for the disposable demo');
}
const directory = path.resolve(process.argv[2]);
const base = 'http://127.0.0.1:3000';
const api = 'http://127.0.0.1:8083';
const health = 'http://127.0.0.1:8084';
const endpoint = '/api/v1/planning/goals/budget-context';
const mode = value => fs.writeFileSync(path.join(directory, 'certificate-mode'), value);
const source = value => fs.writeFileSync(path.join(directory, 'source-mode'), value);
const backendCounts = () => JSON.parse(fs.readFileSync(path.join(directory, 'http-counts.json'), 'utf8'));
const results = [];
const countEvidence = [];

(async () => {
  const browser = await chromium.launch({ headless: true,
    executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE });
  try {
    for (const viewport of [{ width: 798, height: 676 }, { width: 390, height: 844 }]) {
      const label = `${viewport.width}x${viewport.height}`;
      const context = await browser.newContext({ viewport, serviceWorkers: 'block' });
      const external = [];
      await context.route('**/*', route => {
        const url = new URL(route.request().url());
        if (['http:', 'https:'].includes(url.protocol) && ![base, api, health].includes(url.origin)) {
          external.push(url.origin); return route.abort();
        }
        return route.continue();
      });
      const page = await context.newPage();
      page.setDefaultTimeout(20000);
      let ordinaryToken, healthToken;
      page.on('response', async response => {
        if (response.status() === 200 && response.url() === api + '/api/v1/auth/login') {
          ordinaryToken = (await response.json()).access_token;
        }
        if (response.status() === 200 && response.url() === health + endpoint + '/session') {
          healthToken = (await response.json()).access_token;
        }
      });
      const pass = scenario => results.push({ viewport: label, scenario, status: 'PASS' });
      const reference = page.getByRole('region', { name: 'Referência de poupança mensal' });
      const copy = reference.getByRole('button', { name: 'Usar como referência no orçamento', exact: true });
      const budget = page.getByLabel('Orçamento mensal', { exact: true });
      const date = page.getByLabel('Data-base (opcional)', { exact: true });
      async function ordinaryLogin() {
        await page.goto(base + '/login');
        await page.locator('input[type=text]').fill('planning-demo@example.test');
        await page.locator('input[type=password]').fill(demoPassword);
        await page.getByRole('button', { name: 'Entrar', exact: true }).click();
        await page.waitForURL(base + '/');
      }
      async function planning() {
        await page.goto(base + '/wealth-intelligence/planning');
        await page.getByRole('tab', { name: 'Objetivo', exact: true }).click();
        await page.getByRole('tab', { name: 'Meta cadastrada', exact: true }).click();
        await page.getByRole('button', { name: 'Distribuir orçamento', exact: true }).click();
        await page.getByText('Data-base e convenções', { exact: true }).click();
        await date.fill('31/10/2026');
      }
      async function connect(password = demoPassword, query = true) {
        await reference.getByRole('button', { name: 'Conectar Health local' }).click();
        await reference.getByLabel('Identificador do login FinAnalytics').fill('planning-demo@example.test');
        await reference.getByLabel('Senha da conta local FinAnalytics').fill(password);
        await reference.getByRole('button', { name: 'Autenticar Health', exact: true }).click();
        if (query) await reference.getByRole('button', { name: 'Consultar referência Health', exact: true }).click();
      }
      async function disconnect() {
        await reference.getByRole('button', { name: 'Desconectar Health', exact: true }).click();
        await expect(copy).toHaveCount(0);
      }
      mode('new-session'); source('ready');
      await ordinaryLogin(); await planning();
      // Initialize the private receipt using HEAD, which never enters GET.
      await page.request.head(health + endpoint);
      const initialGets = backendCounts().GET;
      const milestones = [];
      function countMilestone(stage, expected) {
        const observed = backendCounts().GET - initialGets;
        expect(observed).toBe(expected);
        milestones.push({ stage, gets: observed });
      }
      countMilestone('mount', 0);
      await expect(reference.getByLabel('Senha da conta local FinAnalytics')).toHaveCount(0);
      mode('disabled');
      await reference.getByRole('button', { name: 'Conectar Health local' }).click();
      await expect(reference.getByText('Conexão Health local indisponível ou desligada.', { exact: false })).toBeVisible();
      countMilestone('disabled HEAD', 0);
      pass('disabled session, no automatic authentication or financial read');

      mode('new-session');
      await connect('WrongSyntheticPassword', false);
      await expect(reference.getByRole('alert')).toContainText('Acesso à referência não autorizado');
      countMilestone('refused POST', 0);
      pass('wrong password refused without financial source');

      await connect(undefined, false);
      await expect(reference.getByRole('button', { name: 'Consultar referência Health' })).toBeVisible();
      countMilestone('authenticated POST', 0);
      await reference.getByRole('button', { name: 'Consultar referência Health' }).click();
      await expect(reference.getByText('R$ 150,00', { exact: true })).toBeVisible();
      await expect(copy).toBeEnabled();
      countMilestone('explicit GET', 1);
      expect(ordinaryToken).not.toBe(healthToken);
      const storage = await page.evaluate(() => ({ local: { ...localStorage }, session: { ...sessionStorage } }));
      expect(storage.local.fin_token).toBe(ordinaryToken);
      expect(JSON.stringify(storage)).not.toContain(healthToken);
      expect((await context.cookies()).some(cookie => cookie.value === healthToken)).toBe(false);
      const firstHeads = backendCounts().HEAD;
      await expect.poll(() => backendCounts().HEAD).toBeGreaterThan(firstHeads);
      countMilestone('periodic HEAD', 1);
      mode('disabled');
      await expect(reference.getByText('Conexão Health local indisponível ou desligada.', { exact: false })).toBeVisible();
      await expect(copy).toHaveCount(0);
      countMilestone('shutdown HEAD', 1);
      await page.locator('button').filter({ has: page.locator('svg.lucide-chevron-down') }).click();
      await page.getByRole('button', { name: 'Sair da conta', exact: true }).click();
      await expect(reference).toHaveCount(0);
      countMilestone('logout', 1);
      countEvidence.push({ viewport: label, flow: 'single explicit GET then HEAD and shutdown', milestones });
      pass('backend receipt proves zero GET at mount, HEAD and POST, one after query, one after polling/shutdown/logout');
      mode('new-session');
      await page.request.head(health + endpoint);
      await ordinaryLogin(); await planning(); await connect(); await expect(copy).toBeVisible();
      const deniedGets = backendCounts().GET;
      const deniedOrdinary = await page.request.get(health + endpoint + '?as_of_date=2026-10-31',
        { headers: { Authorization: 'Bearer ' + ordinaryToken } });
      expect(deniedOrdinary.status()).toBe(403);
      expect(backendCounts().GET).toBe(deniedGets + 1);
      const deniedHealth = await page.request.get(api + '/api/v1/planning/ai-lab/comparison',
        { headers: { Authorization: 'Bearer ' + healthToken } });
      expect(deniedHealth.status()).toBe(403);
      pass('real dedicated CORS, read-only login, scoped RAM token and isolated APIs');

      const beforeReplacement = backendCounts().GET;
      mode('valid');
      await page.request.head(health + endpoint);
      mode('new-session');
      await page.request.head(health + endpoint);
      await expect(reference.getByText('Sessão Health expirada ou encerrada.', { exact: false })).toBeVisible();
      await expect(copy).toHaveCount(0);
      expect(backendCounts().GET).toBe(beforeReplacement);
      await connect(); await expect(copy).toBeVisible();
      pass('new dedicated window invalidates former UI without another financial read');

      await budget.fill('100,00');
      await copy.click(); await expect(budget).toHaveValue('100,00');
      await reference.getByRole('button', { name: 'Confirmar substituição do orçamento' }).click();
      await expect(budget).toHaveValue('150,00');
      await budget.fill('200,00');
      await expect(page.getByText('Orçamento editado manualmente (USER_OVERRIDE).', { exact: false })).toBeVisible();
      await page.getByRole('checkbox', { name: 'Meta sintética de demonstração', exact: false }).check();
      await page.getByLabel('Horizonte em meses', { exact: true }).fill('12');
      await page.getByLabel('Retorno hipotético anual (%)', { exact: true }).fill('0');
      await page.getByLabel('Aporte A · Meta sintética de demonstração', { exact: true }).fill('100,00');
      await page.getByLabel('Aporte B · Meta sintética de demonstração', { exact: true }).fill('100,00');
      await page.getByRole('button', { name: 'Comparar cenários', exact: true }).click();
      await expect(page.getByRole('article', { name: 'Resultado de Meta sintética de demonstração' })).toBeVisible();
      pass('explicit replacement, USER_OVERRIDE and ordinary R6.5 A/B');

      await disconnect(); source('invalid-amount'); await connect();
      await expect(reference.getByText('Indisponível', { exact: true })).toBeVisible();
      await expect(reference.getByText('A referência de economia mensal não pôde ser utilizada porque o valor retornado pela fonte não passou na validação.', { exact: true })).toBeVisible();
      await expect(reference.getByText('Fechamento temporal não informado pela fonte.', { exact: true })).toBeVisible();
      await expect(reference.getByText('R$ 0,00', { exact: true })).toHaveCount(0);
      await expect(copy).toHaveCount(0);
      pass('INVALID_AMOUNT preserves null and unknown temporal evidence');

      await disconnect(); source('missing'); await connect();
      await expect(reference.getByText('Indisponível', { exact: true })).toBeVisible();
      await expect(copy).toHaveCount(0);
      pass('other unavailable reference permits manual budget');

      await disconnect(); source('zero'); await connect();
      await expect(reference.getByText('R$ 0,00', { exact: true })).toBeVisible();
      await expect(copy).toBeEnabled();
      pass('legitimate zero remains eligible');

      for (const denied of ['missing', 'insufficient']) {
        await disconnect(); mode(denied);
        const getsBeforeDeniedLogin = backendCounts().GET;
        await connect(undefined, false);
        await expect(reference.getByText(/Conexão Health local indisponível ou desligada\.|Acesso à referência não autorizado\./)).toBeVisible();
        await expect(copy).toHaveCount(0);
        expect(backendCounts().GET).toBe(getsBeforeDeniedLogin);
        const pierre = await page.request.get(api + '/api/v1/accounts', { headers: { Authorization: 'Bearer ' + ordinaryToken } });
        expect(pierre.status()).toBe(200);
        pass(denied + ' Health certificate has no fallback and preserves Pierre');
        mode('new-session');
        // Restore via a nonfinancial availability probe before the next explicit connection.
        await page.request.head(health + endpoint);
        source('ready'); await connect(); await expect(copy).toBeVisible();
      }

      const oldToken = healthToken;
      mode('disabled');
      await expect(reference.getByText('Conexão Health local indisponível ou desligada.', { exact: false })).toBeVisible();
      await expect(copy).toHaveCount(0);
      expect(JSON.parse(Buffer.from(oldToken.split('.')[1], 'base64url')).exp * 1000).toBeGreaterThan(Date.now());
      mode('new-session');
      const oldResponse = await page.request.get(health + endpoint + '?as_of_date=2026-10-31',
        { headers: { Authorization: 'Bearer ' + oldToken } });
      expect(oldResponse.status()).toBe(403);
      pass('shutdown clears reference with unexpired token, new session rejects old token');

      const beforeExpiration = backendCounts().GET;
      mode('short'); await connect(); await expect(copy).toBeVisible();
      await expect(reference.getByText('Sessão Health expirada ou encerrada.', { exact: false })).toBeVisible();
      await expect(copy).toHaveCount(0);
      expect(backendCounts().GET - beforeExpiration).toBe(1);
      expect((await page.request.head(health + endpoint)).status()).toBe(503);
      expect(backendCounts().GET - beforeExpiration).toBe(1);
      countEvidence.push({ viewport: label, flow: 'explicit GET then expiration', gets: 1 });
      pass('actual dedicated deadline expires browser RAM session');

      mode('new-session'); source('error');
      const beforeError = backendCounts().GET;
      await connect();
      await expect(reference.getByText('Conexão Health local indisponível ou desligada.', { exact: false })).toBeVisible();
      await page.waitForTimeout(5500);
      expect(backendCounts().GET - beforeError).toBe(1);
      await expect(copy).toHaveCount(0);
      pass('failed GET counted once with no automatic retry');

      mode('new-session'); source('ready'); await connect(); await expect(copy).toBeVisible();
      await date.fill('30/10/2026');
      await expect(copy).toHaveCount(0);
      await expect(reference.getByText('R$ 150,00', { exact: true })).toHaveCount(0);
      await connect(undefined, false);
      const pendingGet = page.waitForRequest(request => request.method() === 'GET' && request.url().startsWith(health + endpoint));
      await reference.getByRole('button', { name: 'Consultar referência Health' }).click();
      await pendingGet;
      await date.fill('29/10/2026');
      await expect(reference.getByRole('button', { name: 'Conectar Health local' })).toBeVisible();
      await page.waitForTimeout(650);
      await expect(copy).toHaveCount(0);
      pass('date change aborts in-flight source and clears former reference');

      await connect(); await expect(copy).toBeVisible();
      await reference.screenshot({ path: path.join(directory, `visual-health-${label}.png`) });
      const dimensions = await page.evaluate(() => ({ width: innerWidth, scroll: document.documentElement.scrollWidth }));
      expect(dimensions.scroll).toBeLessThanOrEqual(dimensions.width);
      expect(external).toEqual([]);
      pass('responsive layout and zero external requests');
      await page.locator('button').filter({ has: page.locator('svg.lucide-chevron-down') }).click();
      await page.getByRole('button', { name: 'Sair da conta', exact: true }).click();
      await expect(reference).toHaveCount(0);
      pass('logout discards Health UI and data');
      await context.close();
    }
    mode('disabled');
    fs.writeFileSync(path.join(directory, 'visual-results.json'), JSON.stringify({ results, countEvidence, backendTotals: backendCounts() }, null, 2));
    console.log(JSON.stringify({ passed: results.length, results, countEvidence, backendTotals: backendCounts() }));
  } finally { await browser.close(); }
})().catch(error => { mode('disabled'); console.error(error); process.exitCode = 1; });
