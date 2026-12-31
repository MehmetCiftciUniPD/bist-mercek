// The stock file's return comparison (site/static/returns.js).
const assert = require('node:assert');
require('../../site/static/returns.js');
const R = globalThis.Returns || require('../../site/static/returns.js');

const lookup = (s, day) => { let v = null; s.d.forEach((d, i) => { if (d <= day) v = s.c[i]; }); return v; };
const weeks = f => ({ d: Array.from({ length: 60 }, (_, i) => 7 * i), c: Array.from({ length: 60 }, (_, i) => f(i)) });
const b = { USDTRY: weeks(i => (i < 59 ? 40 : 50)), XU100: weeks(i => (i < 59 ? 100 : 125)), GOLD: weeks(() => 4000) };
const p = weeks(i => (i < 59 ? 10 : 20));
const near = (a, z) => assert.ok(Math.abs(a - z) < 1e-9, `${a} != ${z}`);

let [m3, y1, y3] = R.rows(p, b, null, lookup);
near(m3.tl, 1); near(m3.usd, 0.6); near(m3.rel, 0.6); near(m3.gold, 0.6);
near(y1.tl, 1); assert.equal(y1.to, undefined);
assert.equal(y3.why, 'fiyat geçmişi yetmiyor');
// the build's one-year return ends on the newest close and replaces only that row
const perf = { tl: 0.5, usd: 0.2, rel: 0.1, gold: -0.3, from: '2025-12-30', to: '2026-12-30' };
[m3, y1] = R.rows(p, b, perf, lookup);
assert.deepEqual(y1, { label: '1 yıl', ...perf }); near(m3.tl, 1);
assert.equal(R.rows(p, b, { ...perf, gold: undefined }, lookup)[1].gold, null);
// one measured from weekly closes carries no days: the row is computed here
near(R.rows(p, b, { tl: 0.5, usd: 0.2, rel: 0.1 }, lookup)[1].tl, 1);
// across a break nothing is computed; a missing benchmark leaves its cell empty
assert.equal(R.rows({ ...p, brk: { d: 350 } }, b, null, lookup)[1].why, 'serideki sıçramayı aşıyor, hesaplanmaz');
const bare = R.rows(p, { ...b, GOLD: { d: [], c: [] } }, null, lookup)[0];
assert.equal(bare.gold, null); near(bare.tl, 1);
console.log('returns: ok');
