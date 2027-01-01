// List columns (site/static/columns.js): presets, stored custom view, narrow-screen priority, growth rules.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, JSON, Number, Object, Array, String, Set };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/columns.js'), 'utf8'), context);
const C = context.module.exports;
const same = (a, b, m) => assert.equal(JSON.stringify(a), JSON.stringify(b), m);

// Every preset column is described; every preset starts with the company and has the price.
for (const [key, label, cols] of C.PRESETS) {
  assert.ok(label, key);
  if (!cols) continue;
  assert.equal(cols[0], 'c', key);
  assert.ok(cols.includes('px'), key);
  for (const k of cols) assert.ok(C.META[k], `${key}: ${k} has no description`);
  assert.equal(new Set(cols).size, cols.length, `${key}: duplicate column`);
}
// The overview keeps the list as it was before presets.
same(C.columns({ preset: 'genel', custom: [] }), ['c', 's', 'px', 'chg', 'mc', 'bbr', 'fhc', 'dd', 'usd', 'smcT', 'pe', 'pb', 'f', 'rev', 'ni', 'spark', 'last']);

// Stored view: broken, unknown or empty values fall back; the company column cannot be removed or repeated.
same(C.readView(null), { preset: 'genel', custom: [] });
same(C.readView('{bad'), { preset: 'genel', custom: [] });
same(C.readView({ preset: 'x', custom: ['pe', 'nope', 'pe', 'c', 3] }), { preset: 'genel', custom: ['pe'] });
same(C.columns({ preset: 'ozel', custom: [] }), C.columns({ preset: 'genel', custom: [] }));
same(C.columns({ preset: 'ozel', custom: ['pe', 'divY'] }), ['c', 'pe', 'divY']);
same(C.columns(C.readView('{"preset":"temettu"}')).slice(0, 3), ['c', 'px', 'divY']);

// Edits.
same(C.toggle(['pe'], 'pb'), ['pe', 'pb']);
same(C.toggle(['pe', 'pb'], 'pe'), ['pb']);
same(C.toggle(['pe'], 'c'), ['pe']);
same(C.toggle(['pe'], 'nope'), ['pe']);
same(C.move(['a', 'b', 'c'], 'b', -1), ['b', 'a', 'c']);
same(C.move(['a', 'b'], 'a', -1), ['a', 'b']);
same(C.move(['a', 'b'], 'b', 1), ['a', 'b']);

// Narrow screens: three always, two more from 761 px, the rest in order on a wide list.
assert.equal(C.prio(0), ''); assert.equal(C.prio(2), '');
assert.equal(C.prio(3), 'hide-s'); assert.equal(C.prio(4), 'hide-s hide-m cq1');
assert.equal(C.prio(5), 'hide-s hide-m cq2'); assert.equal(C.prio(20), 'hide-s hide-m cq9');
// Default sort: the overview by market value, a preset by its lead column.
assert.equal(C.defaultSort({ preset: 'genel', custom: [] }), 'mc');
assert.equal(C.defaultSort({ preset: 'temettu', custom: [] }), 'divY');
assert.equal(C.defaultSort({ preset: 'ozel', custom: ['beta1'] }), 'mc');

// Growth needs two positive values; a loss or a missing value gives no rate (never zero).
assert.ok(Math.abs(C.growth(100, 150) - 50) < 1e-9);
assert.equal(C.growth(-10, 20), null); assert.equal(C.growth(10, -5), null); assert.equal(C.growth(null, 5), null); assert.equal(C.growth(0, 5), null);
assert.ok(Math.abs(C.cagr(100, 200, 5) - (Math.pow(2, 0.2) - 1) * 100) < 1e-9);
assert.equal(C.cagr(100, 200, 0), null); assert.equal(C.cagr(-1, 200, 5), null);
assert.equal(C.sortDir('pe'), 1); assert.equal(C.sortDir('divY'), -1);
// Price line: 52 weeks up to the last close, after a break, positive closes only; old after 21 days.
const wk = n => ({ d: Array.from({ length: n }, (_, i) => 1000 + i * 7), c: Array.from({ length: n }, (_, i) => 10 + i) });
let pl = C.priceLine(wk(100), 1000 + 99 * 7);
assert.equal(pl.c.length, 53); assert.equal(pl.to, 1000 + 99 * 7); assert.equal(pl.from, 1000 + 47 * 7); assert.equal(pl.old, false);
assert.equal(C.priceLine(wk(100), 1000 + 99 * 7 + 22).old, true);
assert.equal(C.priceLine(wk(7), 2000), null);
const br = wk(100); br.brk = { d: 1000 + 95 * 7 }; assert.equal(C.priceLine(br, 0), null);   // 5 weeks after the break
const gap = wk(60); gap.c[58] = null; gap.c[57] = 0; pl = C.priceLine(gap, 0);
assert.ok(!pl.c.includes(null) && !pl.c.includes(0)); assert.equal(pl.c.length, 51);
// Line paths: x by date; a missing week splits the line.
const lp = C.linePaths(C.priceLine(wk(20), 0), 72, 18);
assert.equal(lp.parts.length, 1); assert.equal(lp.gaps, 0); assert.equal(lp.end[0], 72); assert.equal(lp.end[1], 1);
const holed = wk(20); holed.c[10] = null; const hp = C.linePaths(C.priceLine(holed, 0), 72, 18);
assert.equal(hp.parts.length, 2); assert.equal(hp.gaps, 1);
assert.equal(hp.parts[1].split(' ')[0].split(',')[0], String(+(11 / 19 * 72).toFixed(1)), 'x keeps the date after the gap');
assert.equal(C.linePaths(null, 72, 18), null);
assert.equal(C.priceLine(null, 0), null); assert.equal(C.priceLine({ d: [1], c: [] }, 0), null);
assert.equal(C.defaultSort({ preset: 'teknik' }), 'wk');
// Column names now also come from links (?sutun=): a name every object has is not a column.
same(C.readView({ preset: 'ozel', custom: ['constructor', '__proto__', 'pe'] }).custom, ['pe']);
console.log('columns tests passed');
// No heading or explanation names a fixed year or report: "2026/9 hasılat" would have aged with the next annual reports.
for (const [k, [label, title]] of Object.entries(C.META)) assert.ok(!/20\d\d/.test(label + title), `${k}: ${label} ${title}`);
