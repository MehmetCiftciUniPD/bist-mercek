// Market heat map (site/static/heatmap.js): treemap areas, sector grouping, colour clip, missing values.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, JSON, Number, Object, Array, String, Map };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/heatmap.js'), 'utf8'), context);
const H = context.module.exports;
const near = (a, b, m) => assert.ok(Math.abs(a - b) < 1e-6, `${m}: ${a} vs ${b}`);

// Areas are proportional to the values and fill the box; no overlap.
const vals = [6, 6, 4, 3, 2, 2, 1];
const r = H.squarify(vals, 0, 0, 6, 4);
const tot = vals.reduce((a, b) => a + b, 0);
r.forEach((x, i) => near(x.w * x.h, vals[i] / tot * 24, `area ${i}`));
near(r.reduce((a, x) => a + x.w * x.h, 0), 24, 'fills');
for (const x of r) assert.ok(x.x >= -1e-9 && x.y >= -1e-9 && x.x + x.w <= 6 + 1e-9 && x.y + x.h <= 4 + 1e-9, 'inside');
for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) {
  const a = r[i], b = r[j];
  const ov = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  assert.ok(ov < 1e-9, `overlap ${i} ${j}`);
}
// The textbook example (Bruls et al.): worst ratio stays reasonable.
assert.ok(Math.max(...r.map(x => Math.max(x.w / x.h, x.h / x.w))) < 4);
assert.equal(H.squarify([], 0, 0, 10, 10).length, 0);
assert.equal(H.squarify([1], 0, 0, 0, 10)[0], null);

// Layout: companies without a positive market value are counted, not drawn; each tile sits in its sector.
const items = [
  { code: 'A', sector: 'Banka', mc: 50, chg: 1 }, { code: 'B', sector: 'Banka', mc: 30, chg: -2 },
  { code: 'C', sector: 'Enerji', mc: 20, chg: null }, { code: 'D', sector: 'Enerji', mc: null, chg: 3 },
  { code: 'E', sector: 'Enerji', mc: 0, chg: 3 }, { code: 'F', sector: null, mc: 10, chg: 0 },
];
const L = H.layout(items, 400, 300);
assert.equal(L.missing, 2);
assert.equal(L.tiles.length, 4);
assert.equal(L.sectors.map(s => s.name).join(','), 'Banka,Enerji,Diğer');
near(L.sectors.reduce((a, s) => a + s.w * s.h, 0), 400 * 300, 'sectors fill');
for (const t of L.tiles) {
  const s = L.sectors.find(x => x.name === (t.sector || 'Diğer'));
  assert.ok(t.x >= s.x - 1e-9 && t.y >= s.y + s.head - 1e-9 && t.x + t.w <= s.x + s.w + 1e-9 && t.y + t.h <= s.y + s.h + 1e-9, t.code);
}
assert.equal(L.tiles.find(t => t.code === 'C').chg, null);   // missing change kept missing

// Colour: clipped, sign kept, missing stays null (never zero).
assert.equal(H.tone(2.5, 5), 0.5); assert.equal(H.tone(-12, 5), -1); assert.equal(H.tone(30, 5), 1);
assert.equal(H.tone(0, 5), 0); assert.equal(H.tone(null, 5), null); assert.equal(H.tone(NaN, 5), null);
assert.equal(H.PERIODS.map(p => p[0]).join(','), 'chg,wk,mo,ytd');
{
  const S = H.summary([{ code: 'A', mc: 10, chg: 1.5 }, { code: 'B', mc: 30, chg: -2 }, { code: 'C', mc: 20, chg: 0 }, { code: 'D', mc: 40, chg: null }, { code: 'E', mc: 5, chg: 3 }], 3);
  assert.equal(JSON.stringify([S.up, S.down, S.flat, S.none]), '[2,1,1,1]', 'counts; missing change counted apart');
  assert.equal(JSON.stringify(S.top), '[{"code":"D","chg":null},{"code":"B","chg":-2},{"code":"C","chg":0}]', 'largest by market value, missing stays null');
  assert.equal(H.summary([]).top.length, 0);
}
console.log('heatmap tests passed');
