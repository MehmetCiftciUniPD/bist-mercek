// Use only the temporary synthetic dataset produced by the tests workflow.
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
      await p.waitForSelector('#chart svg', {timeout: 10000});
      assert.equal(await p.locator('#list button').count(),2);
      assert.equal(await p.locator('#matrix tbody tr').count(),5);
      await p.selectOption('#ticker','NVDA');
      await p.click('[data-idx="4"]');
      assert.match(await p.locator('#oddsTitle').innerText(),/^20 /);
      await p.selectOption('#market','BIST');
      await p.click('[data-code="THYAO"]');
      assert.match(await p.locator('#symbol').innerText(),/^THYAO/);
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
