// Frontend smoke test for the built site (site/dist served at BASE_URL).
// Exits 1 on any failure; run by .github/workflows/tests.yml after `python research/site.py`.
const { chromium } = require('playwright');
const BASE = process.env.BASE_URL || 'http://127.0.0.1:8799';
const failures = [];
const fail = msg => { failures.push(msg); console.log('FAIL', msg); };

(async () => {
  const b = await chromium.launch();
  for (const [name, vp] of [['desktop', { width: 1440, height: 900 }], ['phone', { width: 390, height: 844 }]]) {
    const p = await b.newPage({ viewport: vp });
    p.on('pageerror', e => fail(`${name}: page error ${e.message}`));
    await p.goto(BASE + '/');
    await p.waitForSelector('#register tbody tr', { timeout: 20000 });
    const rows = await p.locator('#register tbody tr').count();
    if (rows < 50) fail(`${name}: only ${rows} list rows`);
    const sw = await p.evaluate(() => document.documentElement.scrollWidth);
    if (sw > vp.width) fail(`${name}: page scrolls sideways (${sw}px)`);
    if (name === 'desktop') {
      // Every left-column screen: the badge equals the list count after clicking it.
      const keys = await p.locator('.side .chip').evaluateAll(els => els.map(e => e.dataset.k));
      for (const k of keys) {
        if (k === 'all' || k === 'watch') continue;
        const chip = p.locator(`.side .chip[data-k="${k}"]`);
        await chip.click();
        const n = (await p.locator('#count').innerText()).split(' ')[0];
        const badge = (await chip.locator('.n').innerText()).replace(/\./g, '');
        if (n.replace(/\./g, '') !== badge) fail(`screen ${k}: badge ${badge} but list ${n}`);
        await chip.click();
      }
      console.log(`screens checked: ${keys.length}`);
    }
    for (const hash of ['#/akis', '#/sektorler', '#/haftalik', '#/faktorler', '#/literatur', '#/indikator-lab', '#/portfoy-lab', '#/karsilastir', '#/strateji', '#/olay-calismasi']) {
      await p.goto(BASE + '/' + hash);
      await p.waitForTimeout(1200);
      const w = await p.evaluate(() => document.documentElement.scrollWidth);
      if (w > vp.width) fail(`${name} ${hash}: page scrolls sideways (${w}px)`);
      const text = await p.locator('main').innerText();
      if (text.trim().length < 50) fail(`${name} ${hash}: view is empty`);
    }
    // Strategy builder: the default rule runs on the default stock and reports a result table.
    await p.goto(BASE + '/#/strateji');
    await p.waitForTimeout(1200);
    await p.click('#stRun');
    await p.waitForSelector('#stOut table', { timeout: 15000 }).catch(() => fail(`${name}: strategy builder produced no result`));
    // Stock file: header, statement history from co/<CODE>.json, AI text from ai/<CODE>.json.
    await p.goto(BASE + '/#THYAO');
    await p.waitForTimeout(2500);
    await p.click('#file .tab[data-tab="file"]');   // statement history lives in the "Mali tablolar" tab
    const file = await p.locator('#file').innerText();
    if (!file.includes('THYAO')) fail(`${name}: THYAO file did not open`);
    if (!/Milyon TL/.test(file)) fail(`${name}: statement history did not load`);
    if (/yüklenemedi/i.test(file)) fail(`${name}: a detail file failed to load`);
    // Valuation tab: the DCF renders a value per share and a reverse DCF line.
    await p.click('#file .tab[data-tab="deger"]');
    const val = await p.locator('#file').innerText();
    if (!/Pay başına değer/i.test(val)) fail(`${name}: valuation tab shows no value per share`);
    await p.close();
  }
  // A failed detail request must show a message, not break the page.
  // Service workers off: a request the worker makes itself would bypass the blocked route.
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const p = await ctx.newPage();
  p.on('pageerror', e => fail(`offline detail: page error ${e.message}`));
  await p.route('**/co/*.json', r => r.abort());
  await p.goto(BASE + '/#ASELS');
  await p.waitForTimeout(2500);
  await p.click('#file .tab[data-tab="file"]');
  if (!/yüklenemedi/.test(await p.locator('#file').innerText())) fail('failed detail request shows no message');
  await ctx.close();
  // Accessibility (axe-core): every view on desktop (light) and the main ones on a phone (dark).
  // Serious and critical violations fail; moderate and minor ones are printed. Skipped when axe-core is absent.
  let axeSrc = null;
  try { axeSrc = require('fs').readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch (e) { console.log('axe-core not installed: accessibility check skipped'); }
  if (axeSrc) {
    const views = ['', '#/akis', '#/sektorler', '#/haftalik', '#/faktorler', '#/literatur', '#/indikator-lab', '#/portfoy-lab', '#/karsilastir', '#/strateji', '#/olay-calismasi', '#THYAO'];
    for (const [name, vp, scheme, list] of [['desktop', { width: 1440, height: 900 }, 'light', views], ['phone', { width: 390, height: 844 }, 'dark', ['', '#/akis', '#/portfoy-lab', '#THYAO']]]) {
      const page = await b.newPage({ viewport: vp, colorScheme: scheme });
      for (const v of list) {
        await page.goto(BASE + '/' + v);
        await page.waitForTimeout(2000);
        await page.addScriptTag({ content: axeSrc });
        const found = await page.evaluate(async () => (await axe.run(document, { resultTypes: ['violations'] })).violations.map(x => [x.impact, x.id, x.nodes.length]));
        for (const [impact, id, n] of found) {
          if (impact === 'serious' || impact === 'critical') fail(`axe ${name} ${v || '#/'}: ${impact} ${id} (${n})`);
          else console.log(`axe note ${name} ${v || '#/'}: ${impact} ${id} (${n})`);
        }
      }
      await page.close();
    }
  }
  await b.close();
  console.log(failures.length ? `${failures.length} failure(s)` : 'smoke test passed');
  process.exit(failures.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
