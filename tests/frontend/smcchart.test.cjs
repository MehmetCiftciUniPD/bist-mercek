// Smart money chart (site/static/smcchart.js): drawn at the pane's width, six months on a narrow pane, value gaps
// hatched apart from order blocks, premium/discount only over its own swing range.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, JSON, Number, Object, Array, String, Date, Infinity }; context.globalThis = context;
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/smcchart.js'), 'utf8'), context);
const S = context.module.exports;

// Round axis steps.
assert.deepEqual([...S.niceTicks(243.2, 351.7, 6)], [260, 280, 300, 320, 340]);
assert.deepEqual([...S.niceTicks(1.12, 1.68, 4)], [1.2, 1.4, 1.6]);
assert.deepEqual([...S.niceTicks(5, 5, 4)], []);

// 400 sessions, a rise then a pullback; the range is the last swing high and the low after it.
const n = 400, d0 = 20400, bars = { d: [], o: [], h: [], l: [], c: [] };
for (let i = 0; i < n; i++) {
  const c = 100 + i * 0.2 - (i > 360 ? (i - 360) * 0.5 : 0);
  bars.d.push(d0 + Math.floor(i * 7 / 5)); bars.o.push(c - 0.3); bars.c.push(c); bars.h.push(c + 1); bars.l.push(c - 1);
}
const hiI = 360, loI = 395;
const x = {
  bars, last: bars.c[n - 1], trend: 1,
  events: [{ k: 'BOS', dir: 1, level: 160, from: bars.d[290], d: bars.d[310] }, { k: 'CHoCH', dir: -1, level: 150, from: bars.d[50], d: bars.d[60] }],
  range: { hi: bars.h[hiI], lo: bars.l[loI], eq: (bars.h[hiI] + bars.l[loI]) / 2, pos: 0.4, zone: 'discount' },
  zones: {
    demand: [{ dir: 1, top: 150, bot: 146, d: bars.d[300], tested: true }], supply: [],
    fvgUp: [{ dir: 1, top: 158, bot: 155, d: bars.d[330] }], fvgDown: [],
    liqAbove: [{ dir: 1, level: 173, from: bars.d[340], to: bars.d[358] }], liqBelow: [], inside: [],
  },
};
assert.equal(S.rangeStart({ h: bars.h, l: bars.l }, x.range), hiI);
assert.equal(S.rangeStart({ h: bars.h, l: bars.l }, null), -1);

const wide = S.draw(x, 158, { width: 820 });
assert.match(wide, /^<svg width="820" height="320" viewBox="0 0 820 320"/);   // drawn 1:1 at the pane's width
assert.match(wide, /son bir yıl/);
const candles = s => (s.match(/class="body /g) || []).length;
const year = bars.d.filter(d => d > bars.d[n - 1] - 366).length;
assert.equal(candles(wide), year);
assert.match(wide, /class="ob up tested"/);
assert.match(wide, /class="fvg up"[^>]*>/);
assert.match(wide, /url\(#smcHatchUp\)|smcHatchUp/);
assert.match(wide, />OB</); assert.match(wide, />FVG</);
assert.match(wide, /class="liq"/); assert.match(wide, />Eşit tepeler</);
assert.match(wide, />BOS</);
assert.doesNotMatch(wide, />CHoCH</);   // that break is older than the year drawn
// Premium/discount starts at the range's first bar, not at the left edge.
const prem = wide.match(/class="pd-prem" x="([\d.]+)"/);
assert.ok(prem && +prem[1] > 600, `premium band starts at ${prem && prem[1]}`);
// Price tag present; the axis text next to it is left out when they would touch.
assert.match(wide, /class="pxtag"/);

const phone = S.draw(x, 158, { width: 360 });
assert.match(phone, /^<svg width="360" height="260"/);
assert.match(phone, /son altı ay/);
const half = bars.d.filter(d => d > bars.d[n - 1] - 183).length;
assert.equal(candles(phone), half);

// Out-of-range price: no tag. Tiny pane widths are clamped.
assert.doesNotMatch(S.draw(x, 9999, { width: 700 }), /pxtag/);
assert.match(S.draw(x, 158, { width: 100 }), /^<svg width="300"/);
console.log('smcchart ok');
