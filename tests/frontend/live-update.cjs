// The page during a session with the live price agent: a poll every 20 s must update prices in place. Fake clock and
// a stubbed scanner (no network); BASE_URL = a served site/dist. Run by smoke.cjs.
module.exports = async (browser, BASE, fail) => {
  const x = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const p = await x.newPage();
  p.on('pageerror', e => fail(`live prices: ${e.message}`));
  const data = await (await fetch(BASE + '/data.json')).json();
  const px = Object.fromEntries(data.companies.map(r => [r.c, r.px]));
  // The next weekday after the data's close, 15:00 Istanbul.
  let day = new Date(data.meta.priceDate + 'T12:00:00Z');
  do day = new Date(+day + 864e5); while ([0, 6].includes(day.getUTCDay()));
  day = day.toISOString().slice(0, 10);
  const bar = Date.parse(day + 'T09:00:00+03:00') / 1000, seen = data.meta.priceDate;
  let polls = 0, move = 0.01;
  await p.clock.install({ time: new Date(day + 'T15:00:00+03:00') });
  await p.route('**/live.json', r => r.fulfill({ json: { fetchedAt: seen, bars: { THYAO: { day: seen, count: 2 } }, index: {},
    prices: { THYAO: { p: px.THYAO, t: Date.parse(seen + 'T17:59:00+03:00') / 1000, s: [['17:50', px.THYAO, 1], ['17:55', px.THYAO, 1]] } } } }));
  await p.route('**/scanner.tradingview.com/**', r => {
    const list = JSON.parse(r.request().postData()).symbols.tickers;
    if (list.length > 100) polls++;
    r.fulfill({ headers: { 'access-control-allow-origin': '*' }, json: { data: list.map(s => ({ s, d: [(px[s.slice(5)] || 100) * (1 + move), move * 100, bar, 'x'] })) } });
  });
  const poll = async () => { const n = polls; for (let i = 0; i < 40 && polls === n; i++) { await p.clock.runFor(1000); await new Promise(r => setTimeout(r, 25)); } await p.clock.runFor(500); await new Promise(r => setTimeout(r, 250)); };
  await p.goto(BASE + '/#THYAO');
  await p.waitForSelector('#alarmForm', { timeout: 30000 });
  for (let i = 0; i < 20 && !polls; i++) await poll();
  await poll();
  await p.locator('#register tbody tr[data-c="THYAO"]').waitFor({ state: 'attached' });
  const list = await p.evaluate(() => { let e = document.querySelector('#register tbody tr'); while (e && !(e.scrollHeight > e.clientHeight + 200 && /auto|scroll/.test(getComputedStyle(e).overflowY))) e = e.parentElement; e = e || document.scrollingElement; window.__list = e; e.scrollTop = 5000; window.__at = e.scrollTop; return window.__at; });
  await p.evaluate(() => { window.__box = document.getElementById('proBox'); window.__lane = document.querySelector('#tape .lane'); document.getElementById('alarmPrice').value = '123'; });
  const quote = () => p.locator('#file .quote > div').first().innerText();
  const before = await quote(), stamp = await p.locator('#liveStamp').innerText();
  if (!/14:4\d/.test(stamp)) fail(`live prices: at 15:00 the 15-minute delayed quotes are stamped "${stamp}"`);
  if (!/14:4\d/.test(before)) fail(`live prices: company file says "${before}"`);
  move = 0.02;
  await poll();
  const st = await p.evaluate(() => ({ kept: window.__box.isConnected, lane: window.__lane.isConnected, typed: document.getElementById('alarmPrice').value, at: window.__list.scrollTop,
    days: [...document.querySelectorAll('#priceBox .seg button')].some(b => b.dataset.span === 'g'),
    row: document.querySelector('#register tr[data-c="THYAO"]').innerText, tape: document.querySelector('#tape a[href="#THYAO"]')?.innerText || '' }));
  const now = await quote(), want = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 2 }).format(px.THYAO * 1.02);
  // The page writes 344 for 344,00 (N2): same format here, and the whole number only, so 344 does not match 344,50.
  const shows = t => new RegExp(`(^|[^\\d.,])${want.replace(/[.]/g, '\\.')}(?![\\d]|[.,]\\d)`).test(t);
  if (now === before || !shows(now)) fail(`live prices: company file did not follow the poll ("${now}", want ${want})`);
  if (!shows(st.row)) fail(`live prices: list row did not follow the poll ("${st.row.slice(0, 90)}", want ${want})`);
  if (st.tape && !shows(st.tape)) fail(`live prices: ticker did not follow the poll ("${st.tape}")`);
  if (!st.kept || st.typed !== '123') fail('live prices: a poll rebuilt the open company file (typed alarm lost)');
  if (!st.lane) fail('live prices: a poll restarted the ticker');
  if (list > 1000 && Math.abs(st.at - list) > 60) fail(`live prices: a poll moved the list (${list} -> ${st.at})`);
  if (!st.days) fail('live prices: the 5-minute day chart is gone once the agent runs');
  await x.close();
};
if (require.main === module) (async () => {
  const b = await require('playwright').chromium.launch(); let bad = 0;
  await module.exports(b, process.env.BASE_URL, m => { bad++; console.log('FAIL', m); });
  await b.close(); console.log(bad ? `${bad} failure(s)` : 'live update test passed'); process.exit(bad ? 1 : 0);
})();
