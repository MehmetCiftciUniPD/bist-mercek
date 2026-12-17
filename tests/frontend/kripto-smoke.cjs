// Kripto page in a browser. Offline: the synthetic data of tests/crypto_fixture.py (4 coins, one on Bybit).
// KRIPTO_LIVE=yes: a served site/dist with the real data.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const base = process.env.BASE_URL || 'http://127.0.0.1:8803';
const live = process.env.KRIPTO_LIVE === 'yes';
(async () => {
  const b = await chromium.launch();
  try {
    for (const [width, height] of [[1440, 900], [1024, 768], [390, 844], [360, 800]]) {
      const p = await b.newPage({ viewport: { width, height } });
      const errors = [];
      p.on('pageerror', e => errors.push(e.message));
      await p.goto(base + '/kripto.html#ETH');
      await p.waitForSelector('#chart svg', { timeout: 15000 });
      assert.match(await p.locator('#coinTitle').innerText(), /ETH\/USDT/);
      const rows = await p.locator('#list tbody tr').count();
      assert.ok(live ? rows >= 50 : rows === 4, 'rows ' + rows);
      assert.match(await p.locator('#market').innerText(), /BTC hakimiyeti/);
      assert.ok(await p.locator('#summary tr').count() >= 10);
      if (!live) assert.equal(await p.locator('#list b').count(), 0, 'coin names are escaped');
      await p.locator('#periods button', { hasText: '90 gün' }).click();
      assert.match(await p.locator('#chart svg').getAttribute('aria-label'), /^90 günlük/);
      await p.locator('#show-bb').uncheck();
      assert.equal(await p.locator('#chart .bb').count(), 0);
      await p.selectOption('#rsiZone', 'high');
      await p.selectOption('#rsiZone', '');
      await p.fill('#filter', live ? 'BTC' : 'yeni');
      assert.ok(await p.locator('#list tbody tr').count() >= 1);
      await p.locator('#list tbody tr button').first().click();
      await p.waitForFunction(() => document.querySelector('#chart svg'));
      if (!live) assert.match(await p.locator('#summary').innerText(), /Kısa geçmiş/);
      await p.fill('#filter', '');
      const box = await p.locator('#chart svg').boundingBox();
      await p.mouse.move(box.x + box.width * .3, box.y + box.height * .3);
      assert.match(await p.locator('#readout').innerText(), /\d{2}\.\d{2}\.\d{4}/);
      await p.click('#theme');
      assert.equal(await p.evaluate(() => document.documentElement.classList.contains('light')), true);
      assert.equal(await p.evaluate(() => document.documentElement.scrollWidth), width, 'no horizontal page scroll');
      assert.deepEqual(errors, []);
      console.log('Kripto', width, 'passed');
      await p.close();
    }
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
