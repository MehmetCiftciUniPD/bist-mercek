// Offline: the temporary synthetic dataset of the tests workflow (two stocks). MADP_LIVE=yes: a served
// site/dist with the real index and per-stock detail files.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const base = process.env.BASE_URL || 'http://127.0.0.1:8799';
(async () => {
  const b = await chromium.launch();
  try {
    for (const [width, height] of [[1440,900],[1024,768],[390,844],[360,800]]) {
      const p = await b.newPage({ viewport: {width,height} });
      const errors = [];
      p.on('pageerror', e => errors.push(e.message));
      await p.goto(base+'/madp.html');
      await p.waitForSelector('#chart svg', {timeout: 15000});
      const live = process.env.MADP_LIVE === 'yes';
      const rows = await p.locator('#list tbody tr').count();
      assert.ok(live ? rows>=16 : rows===2, 'list rows '+rows);
      assert.equal(await p.locator('#matches tbody tr').count(),2);
      assert.equal(await p.locator('#experts tbody tr').count(),7);
      assert.match(await p.locator('#volatility').innerText(),/EGARCH/);
      assert.equal(await p.locator('#matrix tbody tr').count(),5);
      assert.match(await p.locator('#ledger').innerText(),/Defter|kayıt/);
      assert.match(await p.locator('#pooled').innerText(),/Brier|planlı/);
      if (live) assert.match(await p.locator('#status').innerText(),/hisse/);
      const codes = await p.locator('#codes option').evaluateAll(o=>o.map(x=>x.value));
      const other = codes.includes('NVDA') ? 'NVDA' : codes.at(-1);
      await p.fill('#ticker', other);
      await p.press('#ticker','Escape');
      await p.dispatchEvent('#ticker','change');
      await p.locator('#ticker').blur();
      await p.waitForFunction(c=>document.getElementById('symbol').innerText.startsWith(c) && document.querySelector('#chart svg'), other);
      await p.click('[data-idx="4"]');
      assert.match(await p.locator('#oddsTitle').innerText(),/^20 /);
      await p.selectOption('#market','BIST');
      const first=await p.locator('#list button[data-code]').first().innerText();
      await p.locator('#list button[data-code]').first().click();
      await p.waitForFunction(c=>document.getElementById('symbol').innerText.startsWith(c) && document.querySelector('#chart svg'), first);
      if (await p.locator('#more').count()) {
        const before = await p.locator('#list tbody tr').count();
        await p.click('#more');
        assert.ok(await p.locator('#list tbody tr').count() > before);
      }
      await p.fill('#filter', first.slice(0,3));
      assert.ok((await p.locator('#list tbody tr').count()) >= 1);
      await p.evaluate(()=>document.querySelectorAll('details').forEach(el=>el.open=true));
      for (let i=0;i<2;i++) {
        assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth)<=width);
        assert.doesNotMatch(await p.locator('main').innerText(), /undefined|NaN|Infinity/);
        await p.click('#theme');
      }
      assert.deepEqual(errors,[]);
      console.log('MADP',width,'passed');
      await p.close();
    }
  } finally { await b.close(); }
})().catch(err=>{console.error(err);process.exitCode=1;});
