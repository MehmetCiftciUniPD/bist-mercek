// Kripto page in a browser. Offline: the synthetic data of tests/crypto_fixture.py (4 coins, one on Bybit).
// KRIPTO_LIVE=yes: a served site/dist with the real data.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const base = process.env.BASE_URL || 'http://127.0.0.1:8803';
const live = process.env.KRIPTO_LIVE === 'yes';
let axeSrc = null;
try { axeSrc = require('node:fs').readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch { console.log('axe-core not installed: accessibility check skipped'); }
(async () => {
  const b = await chromium.launch();
  try {
    for (const [width, height] of [[1440, 900], [1024, 768], [390, 844], [360, 800]]) {
      const p = await b.newPage({ viewport: { width, height } });
      const errors = [];
      p.on('pageerror', e => errors.push(e.message));
      if (!live) {
        // live prices offline: the Binance stream is refused, so the page falls back to the REST ticker (faked here);
        // any other exchange request fails
        await p.routeWebSocket(/data-stream\.binance\.vision/, ws => ws.close());
        await p.route(/data-api\.binance\.vision\/api\/v3\/ticker\/24hr/, r => r.fulfill({ contentType: 'application/json', headers: { 'access-control-allow-origin': '*' },
          body: JSON.stringify([{ symbol: 'ETHUSDT', lastPrice: '3300', openPrice: '3000', closeTime: Date.now() }, { symbol: 'BTCUSDT', lastPrice: '51000', openPrice: '50000', closeTime: Date.now() },
            { symbol: 'NEWUSDT', lastPrice: '<img src=x onerror=window.__xss=1>', closeTime: Date.now() }]) }));
        await p.route(/(okx\.com|gateio\.ws)/, r => r.abort());
        // TradingView's chart is blocked here (as by an ad blocker): the page falls back to its own chart
        await p.route(/tradingview/, r => r.abort());
        // live chart: the last candles of the open coin (the kline stream is refused like the ticker stream)
        await p.route(/data-api\.binance\.vision\/api\/v3\/klines/, r => {
          const u = new URL(r.request().url()), step = { '1m': 60, '15m': 900, '1h': 3600, '1d': 86400 }[u.searchParams.get('interval')] || 60;
          const t0 = Math.floor(Date.now() / 1000 / step) * step, n = +u.searchParams.get('limit');
          const rows = Array.from({ length: n }, (_, i) => { const t = t0 - (n - 1 - i) * step, c = 3000 + i; return [t * 1000, String(c), String(c + 5), String(c - 5), String(c + 1), '1', (t + step) * 1000 - 1, '1000', 1]; });
          rows.push([t0 * 1000, '9', '1', '9', '9', '1', 0, '1', 1]);       // inconsistent: dropped
          r.fulfill({ contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: JSON.stringify(rows) });
        });
      }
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
      // Live prices beside the daily analysis
      if (!live) {
        await p.locator('#ticker').fill('ETH'); await p.locator('#ticker').dispatchEvent('change');
        await p.waitForFunction(() => /Canlı \d/.test(document.querySelector('#coinLive')?.innerText || ''));
        assert.match(await p.locator('#coinLive').innerText(), /3\.300,00 · son kapanıştan .*24 saat \+%10,0 · Binance/);
        assert.match(await p.locator('#list td[data-live="BTC"]').innerText(), /51\.000,00/);
        assert.equal((await p.locator('#list td[data-live="NEW"]').innerText()).trim(), '—', 'a malformed quote is not shown');
        await p.waitForFunction(() => /Canlı: Binance 3 \(yoklama\) · son fiyat .*1 coinde canlı fiyat yok/.test(document.querySelector('#liveStatus').innerText));
        await p.locator('#liveOn').uncheck();
        assert.match(await p.locator('#coinLive').innerText(), /kapalı/);
        assert.equal((await p.locator('#list td[data-live="BTC"]').innerText()).trim(), '—');
        await p.locator('#liveOn').check();
        // live chart of the open coin (the fallback chart: TradingView is blocked)
        await p.locator('#lcBox').scrollIntoViewIfNeeded();
        await p.waitForSelector('#lcChart canvas', { timeout: 15000 });
        assert.equal(await p.locator('#tvNote').isVisible(), true, 'the fallback is explained');
        assert.equal(await p.locator('#tvChart').isHidden(), true);
        assert.match(await p.locator('#lcTitle').innerText(), /ETH\/USDT/);
        await p.waitForFunction(() => /^Binance · \d+ (dakikalık|saatlik|günlük) mumlar · 10 saniyede bir yoklama · son veri/.test(document.querySelector('#lcStatus').innerText));
        assert.equal(await p.locator('#lcTv').getAttribute('href'), 'https://www.tradingview.com/chart/?symbol=BINANCE%3AETHUSDT');
        await p.locator('#lcIntervals button', { hasText: '1 saat' }).click();
        await p.waitForFunction(() => /1 saatlik mumlar · 10 saniyede/.test(document.querySelector('#lcStatus').innerText));
        assert.equal(await p.locator('#lcIntervals button[aria-pressed="true"]').innerText(), '1 saat');
        const cb = await p.locator('#lcChart').boundingBox();
        assert.ok(cb.width > 250 && cb.height >= 300, 'chart size ' + JSON.stringify(cb));
        await p.locator('#liveOn').uncheck();
        assert.match(await p.locator('#lcStatus').innerText(), /kapalı/);
        await p.locator('#liveOn').check();
        await p.waitForFunction(() => /1 saatlik mumlar · 10 saniyede/.test(document.querySelector('#lcStatus').innerText));
      } else {
        await p.waitForFunction(() => [...document.querySelectorAll('#list td[data-live]')].some(td => /\d/.test(td.innerText)), null, { timeout: 30000 });
        await p.waitForFunction(() => /Binance \d+ \((anlık|yoklama)\)/.test(document.querySelector('#liveStatus').innerText), null, { timeout: 30000 });
        await p.locator('#lcBox').scrollIntoViewIfNeeded();
        await p.waitForSelector('#tvChart iframe[src^="https://www.tradingview-widget.com/"]', { timeout: 30000 });
        assert.match(await p.locator('#lcStatus').innerText(), /TradingView grafiği \(BINANCE:BTCUSDT\)/);
        const tb = await p.locator('#tvChart iframe').boundingBox();
        assert.ok(tb.width > 250 && tb.height >= 400, 'TradingView chart size ' + JSON.stringify(tb));
      }
      // Founders of the open coin, new coins and the people table
      await p.waitForFunction(() => !/yükleniyor/i.test(document.querySelector('#founders').innerText));
      if (!live) {
        await p.goto(base + '/kripto.html#ETH');
        await p.waitForSelector('#founders ul.founders');
        assert.match(await p.locator('#founders').innerText(), /Vitalik Buterin[\s\S]*Bitcoin Magazine/);
        assert.equal(await p.locator('#newList tbody tr').count(), 2);
        assert.equal(await p.locator('#peopleList tbody tr').count(), 4);
        await p.locator('#peopleMulti').check();
        assert.equal(await p.locator('#peopleList tbody tr').count(), 2, 'Vitalik (2 projects) and Gavin Wood (2 coins)');
        await p.selectOption('#peopleSort', 'cap');
        assert.match(await p.locator('#peopleList tbody tr').first().innerText(), /^(Vitalik Buterin|Gavin Wood)/);
        assert.match(await p.locator('#peopleList').innerText(), /2\. sıra · .*zirveden/, 'track record facts');
        await p.selectOption('#peopleSort', 'projects');
        await p.selectOption('#newKind', 'older');
        assert.equal(await p.locator('#newList tbody tr').count(), 1);
        assert.equal(await p.locator('a[href^="javascript"]').count(), 0, 'unsafe links are not rendered');
        assert.equal(await p.locator('#newList img, #newList b:not(:has(*)) script, script:not([src])').count(), 0, 'names are escaped');
        assert.equal(await p.evaluate(() => window.__xss === undefined), true);
        await p.selectOption('#newKind', '');
        await p.locator('#newList button[data-sym="NEW"]').click();
        await p.waitForFunction(() => /NEW\/USDT/.test(document.querySelector('#coinTitle').innerText));
        await p.locator('#ticker').fill('MNT'); await p.locator('#ticker').dispatchEvent('change');
        await p.waitForFunction(() => /MNT/.test(document.querySelector('#coinTitle').innerText));
        assert.match(await p.locator('#coinLive').innerText(), /Bybit\) tarayıcıdan okunamıyor/);
        assert.match(await p.locator('#lcStatus').innerText(), /\(Bybit\) tarayıcıdan okunamıyor: canlı grafik yok/);
        assert.equal(await p.locator('#lcChart').isHidden(), true);
        assert.match(await p.locator('#lcTv').getAttribute('href'), /BYBIT%3AMNTUSDT$/);
        assert.equal(await p.locator('#founders script').count(), 0);
      } else {
        assert.ok(await p.locator('#peopleList tbody tr').count() >= 10, 'founders');
        assert.match(await p.locator('#peopleList').innerText(), /1\. sıra · 1 yıl/, 'track record facts');
        assert.ok(await p.locator('#newList tbody tr').count() >= 1, 'new coins');
      }
      // Comparison, sources of the open coin and the command palette
      const say = async re => { await p.waitForFunction(x => new RegExp(x).test(document.querySelector('#cmpNote').innerText), re); };
      await p.locator('#cmpBox').scrollIntoViewIfNeeded();
      await p.waitForSelector('#cmpChart svg');
      if (!live) {
        assert.equal(await p.locator('#cmpKey .chip').count(), 2, 'BTC and ETH to start with (no SOL here)');
        await p.fill('#cmpInput', 'yok'); await p.press('#cmpInput', 'Enter'); await say('“YOK” listede yok');
        await p.fill('#cmpInput', 'new'); await p.press('#cmpInput', 'Enter'); await say('NEW eklendi');
        await p.waitForFunction(() => document.querySelectorAll('#cmpChart path.ln').length === 3);
        assert.match(await p.locator('#cmpWhy').innerText(), /NEW geçmişi daha kısa olduğu için 180 günlük dönem bu tarihten başlıyor/);
        await p.locator('#cmpDays button', { hasText: '90 gün' }).click();
        await p.waitForFunction(() => !/daha kısa/.test(document.querySelector('#cmpWhy').innerText));
        const cells = async label => p.locator('#cmpTable tr', { has: p.locator('th[scope=row]', { hasText: label }) }).first().locator('td').allInnerTexts();
        assert.deepEqual(await cells('Dönem değişimi'), await cells('90 gün'), 'the 90-day window ends in the 90-day return');
        assert.equal((await cells('BTC ile korelasyon'))[0], '—');
        assert.doesNotMatch(await p.locator('#cmpBox').innerText(), /NaN|undefined|Infinity/);
        await p.locator('#cmpChart').focus(); await p.keyboard.press('Home');
        assert.match(await p.locator('#cmpKey').innerText(), /BTC[\s\S]*%0,0/, 'every coin starts at zero');
        await p.locator('#cmpKey [data-out="ETH"]').click(); await say('ETH çıkarıldı');
        await p.waitForFunction(() => document.querySelectorAll('#cmpChart path.ln').length === 2);
        assert.equal(await p.locator('#cmpChart path.ln.k2').count(), 1, 'a coin keeps its colour when another leaves');
        await p.locator('#ticker').fill('ETH'); await p.locator('#ticker').dispatchEvent('change');
        await p.locator('#cmpAdd').click();
        assert.match(await p.locator('#cmpSaid').innerText(), /ETH eklendi/);
        await p.locator('#ticker').fill('BTC'); await p.locator('#ticker').dispatchEvent('change');
        assert.equal(await p.locator('#cmpSaid').innerText(), '', 'the note belongs to the coin it was about');
        if (width > 1000) assert.deepEqual(await (async () => { await p.locator('#cmpDays button', { hasText: '365 gün' }).click(); await p.locator('#cmpKey [data-out="NEW"]').click(); await p.waitForFunction(() => document.querySelectorAll('#cmpChart path.ln').length === 2); const a = (await cells('Dönem değişimi')), b = (await cells('1 yıl')); await p.fill('#cmpInput', 'NEW'); await p.press('#cmpInput', 'Enter'); return a.map((x, i) => x === b[i]); })(), [true, true], 'the 365-day window ends in the 1-year return');
        await p.reload(); await p.waitForSelector('#chart svg'); await p.locator('#cmpBox').scrollIntoViewIfNeeded();
        await p.waitForFunction(() => document.querySelectorAll('#cmpKey .chip').length === 3);   // the choice is kept
      }
      assert.ok(await p.locator('#sources dt').count() >= 5, 'sources of the open coin');
      await p.keyboard.press('Control+k');
      assert.equal(await p.locator('#pal').isVisible(), true, 'Ctrl+K opens the palette');
      await p.keyboard.type('ethe');
      assert.match(await p.locator('#palList [aria-selected=true]').innerText(), /ETH[\s\S]*Coin/);
      await p.keyboard.press('Enter');
      await p.waitForFunction(() => /ETH\/USDT/.test(document.querySelector('#coinTitle').innerText));
      assert.equal(await p.locator('#pal').isVisible(), false);
      await p.keyboard.press('Control+k'); await p.keyboard.type('zzqq');
      assert.match(await p.locator('#palList').innerText(), /Eşleşme yok/);
      await p.keyboard.press('Escape');
      await p.keyboard.press('Control+k'); await p.keyboard.type('dusus egilimindekiler'); await p.keyboard.press('Enter');
      assert.equal(await p.inputValue('#trend'), 'down', 'a filter from the palette');
      await p.selectOption('#trend', '');
      await p.click('#theme');
      assert.equal(await p.evaluate(() => document.documentElement.classList.contains('light')), true);
      if (axeSrc) for (const theme of ['light', 'dark']) {
        if (theme === 'dark') await p.click('#theme');
        await p.addScriptTag({ content: axeSrc });
        const found = await p.evaluate(async () => (await axe.run({ exclude: [['#tvChart'], ['#lcChart']] }, { resultTypes: ['violations'] })).violations.filter(x => ['serious', 'critical'].includes(x.impact)).map(x => [x.id, x.nodes.slice(0, 3).map(n => n.target.join(' '))]));
        assert.deepEqual(found, [], `accessibility, ${theme}, ${width}px`);
      }
      assert.equal(await p.evaluate(() => document.documentElement.scrollWidth), width, 'no horizontal page scroll');
      assert.deepEqual(errors, []);
      if (!live && width === 1440) {
        const q = await b.newPage({ viewport: { width, height } });
        q.on('pageerror', e => errors.push(e.message));
        await q.route(/(binance|okx\.com|gateio\.ws)/, r => r.abort());
        await q.route(/s3\.tradingview\.com\/external-embedding\/embed-widget-advanced-chart\.js/, r => r.fulfill({ contentType: 'text/javascript',
          body: "(function(){var s=document.currentScript,f=document.createElement('iframe');f.src='https://www.tradingview-widget.com/embed-widget/advanced-chart/#'+encodeURIComponent(s.textContent);s.parentNode.querySelector('.tradingview-widget-container__widget').appendChild(f);})();" }));
        await q.route(/tradingview-widget\.com/, r => r.fulfill({ contentType: 'text/html', body: '<!doctype html><title>tv</title>' }));
        await q.goto(base + '/kripto.html#ETH');
        await q.locator('#lcBox').scrollIntoViewIfNeeded();
        const cfg = async () => JSON.parse(decodeURIComponent((await q.locator('#tvChart iframe').getAttribute('src')).split('#')[1]));
        await q.waitForSelector('#tvChart iframe');
        assert.equal((await cfg()).symbol, 'BINANCE:ETHUSDT');
        assert.equal((await cfg()).hide_side_toolbar, false, 'drawing tools shown');
        assert.match(await q.locator('#lcStatus').innerText(), /TradingView grafiği \(BINANCE:ETHUSDT\): çizim araçları/);
        assert.equal(await q.locator('#lcTools').isHidden(), true);
        assert.equal(await q.locator('#lcChart').isHidden(), true);
        assert.equal(await q.locator('#tvChart a[href="https://www.tradingview.com/"]').count(), 1, 'TradingView credit');
        await q.locator('#ticker').fill('MNT'); await q.locator('#ticker').dispatchEvent('change');
        await q.waitForFunction(() => /BYBIT%3AMNTUSDT/.test(document.querySelector('#tvChart iframe')?.src || ''));
        assert.equal(await q.locator('#tvChart iframe').count(), 1, 'one chart at a time');
        await q.click('#theme');
        await q.waitForFunction(() => /%22theme%22%3A%22light%22/.test(document.querySelector('#tvChart iframe')?.src || ''));
        await q.locator('#liveOn').uncheck();
        assert.equal(await q.locator('#tvChart iframe').count(), 0, 'removed when live data is off');
        assert.match(await q.locator('#lcStatus').innerText(), /kapalı/);
        await q.locator('#liveOn').check();
        await q.waitForSelector('#tvChart iframe');
        await q.close();
      }
      console.log('Kripto', width, 'passed');
      await p.close();
    }
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
