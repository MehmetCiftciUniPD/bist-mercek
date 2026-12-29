// Market strip (site/static/marketstrip.js): weekly change, basis points for yields, gaps, breadth, honest labels.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, JSON, Number, Object, Array, String, Intl, Date };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/marketstrip.js'), 'utf8'), context);
const M = context.module.exports;

// Weekly change from the close before; yields in basis points.
const s = M.stat({ d: [20791, 20798, 20805], c: [100, 110, 99] });
assert.equal(s.day, 20805); assert.equal(s.last, 99); assert.equal(s.prev, 110);
assert.ok(Math.abs(s.chg - (-10)) < 1e-9); assert.equal(s.unit, '%');
const y = M.stat({ d: [20798, 20805], c: [4.10, 4.25] }, 'yield');
assert.ok(Math.abs(y.chg - 15) < 1e-9); assert.equal(y.unit, 'bp');

// Missing, broken and non-positive closes are no observation; never a zero.
assert.equal(M.stat(null), null);
assert.equal(M.stat({ d: [1], c: [null] }), null);
const g = M.stat({ d: [20798, 20805], c: [0, 50] });
assert.equal(g.last, 50); assert.equal(g.prev, null); assert.equal(g.chg, null);
// A change across a gap of more than two weeks is not a weekly change.
assert.equal(M.stat({ d: [20770, 20805], c: [10, 11] }).chg, null);
// Sparkline: last 26 weeks only.
const long = { d: Array.from({ length: 40 }, (_, i) => 20000 + 7 * i), c: Array.from({ length: 40 }, (_, i) => 100 + i) };
assert.equal(M.stat(long).spark.length, M.SPARK_WEEKS);
assert.equal(M.stat(long).spark[0], 114);

// Sparkline points: two values needed, flat series stays inside the box.
assert.equal(M.spark([1], 64, 18), '');
assert.equal(M.spark([5, 5], 64, 18).split(' ').length, 2);
assert.ok(!M.spark([1, 2, 3], 64, 18).includes('NaN'));

// Breadth: missing changes are "no observation", not unchanged.
const b = M.breadth([1.2, -0.5, 0, null, undefined, NaN, 3]);
assert.equal(JSON.stringify(b), JSON.stringify({ up: 2, flat: 1, down: 1, none: 3 }));

// Markup: weekly wording, source, no "real-time"; missing series are named, not filled.
const now = (20806 + 0.5) * 864e5;
const series = { XU100: { label: 'BIST 100 endeksi', symbol: 'XU100.IS', d: [20798, 20805], c: [10800, 11010] },
                 US10Y: { label: 'ABD 10 yıllık', symbol: '^TNX', d: [20798, 20805], c: [4.1, 4.25] } };
const html = M.html(series, now, null);
assert.match(html, /Haftalık kapanış/); assert.match(html, /Yahoo Finance/);
assert.doesNotMatch(html, /gerçek zamanlı|canlı/i);
assert.match(html, /\+<\/span>15 bp/);
assert.match(html, /Henüz verisi gelmeyenler: BIST 30/);
assert.doesNotMatch(html, /late/);
// A close older than ten days is marked late.
assert.match(M.html(series, (20805 + 12) * 864e5, null), /class="mi late"/);
// With the live agent's daily quote the change shown is the DAY's (percent, previous close), labelled so.
const day = { XU100: { p: 11050.4, chg: -1.5, t: 20808 * 86400 + 11 * 3600 } };
const withDay = M.html(series, now, day);
assert.match(withDay, /günün değişimi/); assert.match(withDay, /−<\/span>%1,5/); assert.match(withDay, /11\.050/);
assert.match(withDay, /TradingView gecikmeli/);
// US10Y has no daily quote: its change stays the weekly one (basis points), and the note says both are present.
assert.match(withDay, /\+<\/span>15 bp/);
assert.match(withDay, /haftalık değişim/);
assert.match(withDay, /Günün değişimi \(TradingView, gecikmeli\); ABD 10Y % haftalık/);
// In a mixed strip every weekly cell says so and stands after the daily ones; the first opens the group.
const cellsOf = h => [...h.matchAll(/<li class="mi([^"]*)"[^>]*><span class="ml">([^<]*)(<em class="w">haftalık<\/em>)?/g)].map(m => [m[2].trim(), m[1].trim(), !!m[3]]);
const mix = M.html({ XUSIN: series.XU100, XU100: series.XU100, US10Y: series.US10Y }, now, { XU100: day.XU100, US10Y: { p: 5.064, chg: 3.8 } });
assert.equal(JSON.stringify(cellsOf(mix)), JSON.stringify([['BIST 100', '', false], ['ABD 10Y %', '', false], ['Sınai', 'wk wk1', true]]));
assert.match(mix, /\+<\/span>4 bp/);
assert.ok(cellsOf(html).every(c => !c[2]), 'all weekly: the note says it once');
// A missing/zero daily quote falls back to the weekly value, never to zero.
assert.doesNotMatch(M.html(series, now, { XU100: { p: 0, chg: -1.5 } }), /günün değişimi/);
assert.doesNotMatch(M.html(series, now, { XU100: { p: 11050, chg: null } }), /günün değişimi/);
assert.equal(M.html({}, now, null), '');

// Breadth bar text includes the basis and the "no price" count only when present.
assert.match(M.breadthHtml(b, '18 Ara kapanışı'), /Gözlem yok <b class="num">3/);
assert.doesNotMatch(M.breadthHtml({ up: 1, flat: 0, down: 0, none: 0 }, 'x'), /Gözlem yok/);
assert.equal(M.breadthHtml({ up: 0, flat: 0, down: 0, none: 0 }, 'x'), '');
// Colour is direction for every instrument, with an arrow beside it.
const vix = M.html({ VIX: { d: [20798, 20805], c: [23.25, 17.39] } }, now, null);
assert.match(vix, /class="mc down"/); assert.match(vix, /class="msp (up|down)"/); assert.match(vix, /▼ <\/span><span class="sr">−<\/span>%25,2/);
assert.match(M.html({ XU100: series.XU100 }, now, null), /class="mc up"/);
// The scope goes into the title, the basis is shown.
assert.match(M.breadthHtml(b, '18 Ara kapanışı', '607 şirket'), /title="607 şirket\. 18 Ara kapanışı"/);
// A move that reads 0,0 has no arrow and no colour.
assert.match(M.html(series, now, { XU100: { p: 11050, chg: -0.03, t: 20808 * 86400 + 11 * 3600 } }), /class="mc">%0,0</);
console.log('marketstrip tests passed');
