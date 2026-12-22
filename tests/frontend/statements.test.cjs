const assert = require('node:assert');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Number, Object };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/statements.js'), 'utf8'), context);
const S = context.module.exports;
// DOAS revenue as filed on KAP: 2024/12 188,375 and 2025/12 255,781 mn TL; its 2025 report shows 2024 as 246,568.
const h = { g: 'XI_29', m: 'tms29', p: ['2021/12', '2024/12', '2025/12', '2026/9'], k: [null, 1.62722, 1.24317, 1],
  v: { revenue: [24306.2, 188374.5, 255780.8, 168708.9], netIncome: [2331.6, 7592.3, 3141.1, null] } };
const g = S.growth(h, 'revenue', '2024/12', '2025/12');
assert.ok(Math.abs(g - 3.74) < 0.05, `real growth as in the company report, got ${g}`);
assert.strictEqual(S.growth(h, 'revenue', '2021/12', '2025/12'), null);          // not comparable
assert.strictEqual(S.growth(h, 'netIncome', '2025/12', '2026/9'), null);         // missing stays missing
assert.strictEqual(S.filed(h, 'revenue', '2025/12'), 255780.8);
assert.strictEqual(S.filed(h, 'revenue', '2023/12'), null);
assert.strictEqual(S.column(h, 'revenue', 'real')[0], null);
assert.strictEqual(S.column(h, 'revenue', 'filed')[0], 24306.2);
assert.strictEqual(S.column(h, 'revenue', 'real')[3], 168708.9);
assert.ok(S.switchable(h));
// A company without inflation accounting: nominal growth, nothing to switch.
const n = { g: 'XI_29', m: 'nominal', p: ['2024/12', '2025/12'], k: [1, 1], v: { revenue: [745430, 955471] } };
assert.ok(Math.abs(S.growth(n, 'revenue', '2024/12', '2025/12') - 28.2) < 0.1);
assert.ok(!S.switchable(n));
assert.match(S.note(n, 'real'), /nominal/);
const u = { g: 'XI_29', m: 'unknown', p: ['2024/12', '2025/12'], k: [null, null], v: { revenue: [1, 2] } };
assert.strictEqual(S.growth(u, 'revenue', '2024/12', '2025/12'), null);
assert.strictEqual(S.column(u, 'revenue', 'real')[1], 2);                        // shown as filed, not hidden
assert.match(S.note(h, 'filed'), /yayımlandığı/);
assert.strictEqual(S.growth(null, 'revenue', 'a', 'b'), null);
console.log('statements.js ok');
// A period without one figure in the chosen money is left out of the table and the charts.
assert.ok(S.periods(h, 'filed').length > S.periods(h, 'real').length && S.periods(h, 'real').at(-1) === h.p.at(-1));
