// Pure helpers of site/static/kripto.js: formatting, the scan filters and the chart (no NaN, causal hover).
const assert = require('node:assert/strict');
// The app package uses ESM: evaluate the classic browser script in an isolated CommonJS context.
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Intl, Math, Date, JSON, String, Number, Object, Array, Set, Infinity };
vm.runInNewContext(fs.readFileSync(require.resolve('../../site/static/kripto.js'), 'utf8'), context);
const k = context.module.exports;
assert.equal(k.price(44038), '44.038,00');
assert.equal(k.price(54.214), '54,21');
assert.equal(k.price(1.23456), '1,235');
assert.equal(k.price(0.00001234), '0,00001234');
assert.equal(k.price(null), '—');
assert.match(k.pct(0.123), /\+%12,3/);
assert.match(k.pct(-0.05), /−%5,0/);
assert.match(k.pct(null), /—/);
assert.equal(k.money(1.69e12), '1,69 trilyon $');
assert.equal(k.esc('<b>"x"</b>'), '&lt;b&gt;&quot;x&quot;&lt;/b&gt;');
assert.equal(k.rsiZone(75), 'high'); assert.equal(k.rsiZone(30), 'low'); assert.equal(k.rsiZone(null), '');
const coins = [
  { sym: 'BTC', name: 'Bitcoin', rank: 1, trend: 'down', rsi: 27, r30: -.3 },
  { sym: 'ETH', name: 'Ethereum', rank: 2, trend: 'up', rsi: 72, r30: .1 },
  { sym: 'NEW', name: 'Yeni', rank: null, trend: 'short', rsi: null, r30: null },
];
assert.equal(k.listing(coins).map(c => c.sym).join(), 'BTC,ETH,NEW');
assert.equal(k.listing(coins, { sort: 'r30' }).map(c => c.sym).join(), 'ETH,BTC,NEW');
assert.equal(k.listing(coins, { rsi: 'low' }).map(c => c.sym).join(), 'BTC');
assert.equal(k.listing(coins, { trend: 'up' }).map(c => c.sym).join(), 'ETH');
assert.equal(k.listing(coins, { q: 'ethe' }).map(c => c.sym).join(), 'ETH');
assert.equal(k.listing(coins, { sort: 'rsiHigh' })[0].sym, 'ETH');
const n = 300, s = { d: [], o: [], h: [], l: [], c: [], v: [], sma20: [], sma50: [], sma200: [], bbUp: [], bbLo: [], rsi: [], macd: [], signal: [], hist: [] };
for (let i = 0; i < n; i++) {
  const c = 100 + 10 * Math.sin(i / 9);
  s.d.push(new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10));
  s.o.push(c - 1); s.h.push(c + 2); s.l.push(c - 2); s.c.push(c); s.v.push(1000 + i);
  s.sma20.push(i < 19 ? null : c); s.sma50.push(i < 49 ? null : c); s.sma200.push(null);
  s.bbUp.push(i < 19 ? null : c + 4); s.bbLo.push(i < 19 ? null : c - 4); s.rsi.push(i < 14 ? null : 50 + 20 * Math.sin(i / 7));
  s.macd.push(i < 26 ? null : Math.sin(i / 11)); s.signal.push(i < 34 ? null : Math.sin(i / 12)); s.hist.push(i < 34 ? null : Math.sin(i / 11) - Math.sin(i / 12));
}
for (const days of [90, 180, 365]) {
  const svg = k.chart(s, days);
  assert.ok(svg.startsWith('<svg'), 'svg');
  assert.ok(!/NaN|Infinity|undefined/.test(svg), 'no NaN in the ' + days + ' day chart');
  assert.equal((svg.match(/<g class="c[ud]"/g) || []).length, Math.min(days, n));
}
assert.ok(!/class="s200" d="[ML]/.test(k.chart(s, 180)), 'a missing 200-day average draws no line');
assert.equal(k.hoverIndex(s, 90, 0), n - 90);
assert.equal(k.hoverIndex(s, 90, 1), n - 1);
assert.equal(k.hoverIndex(s, 365, .5), Math.floor(n / 2));
console.log('kripto tests passed');
