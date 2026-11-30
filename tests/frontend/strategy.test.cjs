// Strategy engine against hand-computed cases. Run: node tests/frontend/strategy.test.cjs
const assert = require('assert');
require('../../site/static/strategy.js');
const S = globalThis.Strategy || require('../../site/static/strategy.js');
const near = (a, b, tol = 1e-9) => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${a} != ${b}`);
const days = n => Array.from({ length: n }, (_, i) => 19000 + 7 * i);

// --- validation: only the fixed vocabulary passes; text is never evaluated ---
assert.ok(!S.validate({ entry: [{ a: { k: 'alert(1)' }, op: '>', b: { k: 'value', x: 1 } }], exit: [], stop: 0.1 }).ok);
assert.ok(!S.validate({ entry: [{ a: { k: 'sma', n: 0 }, op: '>', b: { k: 'price' } }], stop: 0.1 }).ok);
assert.ok(!S.validate({ entry: [{ a: { k: 'value', x: 1 }, op: '>', b: { k: 'value', x: 2 } }], stop: 0.1 }).ok);
assert.ok(!S.validate({ entry: [{ a: { k: 'price' }, op: '>', b: { k: 'sma', n: 3 } }] }).ok, 'needs some way out');
assert.ok(!S.validate({ entry: [{ a: { k: 'price' }, op: '==', b: { k: 'sma', n: 3 } }], stop: 0.1 }).ok);
const ok = S.validate({ entry: [{ a: { k: 'price' }, op: '>', b: { k: 'sma', n: '3' } }], exit: [], stop: '0.2', extra: 'ignored' });
assert.ok(ok.ok, ok.errors.join());
assert.deepStrictEqual(ok.rule, { v: 1, entry: [{ a: { k: 'price' }, op: '>', b: { k: 'sma', n: 3 } }], exit: [], stop: 0.2, maxHold: null });

// --- indicators ---
const I = S.indicators;
assert.deepStrictEqual(I.sma([1, 2, 3, 4, 5], 3), [null, null, 2, 3, 4]);
assert.deepStrictEqual(I.sma([1, 2, null, 4, 5, 6], 2), [null, 1.5, null, null, 4.5, 5.5]);
assert.deepStrictEqual(I.roc([100, 110, 121], 1).map(v => v && +v.toFixed(9)), [null, 10, 10]);
assert.deepStrictEqual(I.extreme([10, 20, 15], 2, true), [null, 0, -25]);
assert.strictEqual(I.rsi([1, 2, 3, 4], 3)[3], 100, 'only gains: RSI 100');
// Wilder RSI, n=2: changes +1, -1 -> avg gain 0.5, avg loss 0.5 -> 50; next +2 -> g=(0.5+2)/2=1.25, l=0.25 -> 100-100/6
const r = I.rsi([10, 11, 10, 12], 2);
near(r[2], 50); near(r[3], 100 - 100 / (1 + 1.25 / 0.25));
// EMA seeds with the SMA of the first n closes.
const e = I.ema([1, 2, 3, 4], 2);
assert.strictEqual(e[0], null); near(e[1], 1.5); near(e[2], 3 * (2 / 3) + 1.5 / 3);

// --- backtest: next-close fills and costs ---
// Rule: hold while price > 0 (always true) with a 2-week holding limit; no cost.
// Closes 100, 110, 121, 133.1, 146.41: signal at week 0 -> buy at week 1 (110),
// held 2 weeks -> exit signal at week 3 -> sell at week 4 (146.41). Return 146.41/110 - 1.
const always = S.validate({ entry: [{ a: { k: 'price' }, op: '>', b: { k: 'value', x: 0 } }], exit: [], maxHold: 2 }).rule;
let c = [100, 110, 121, 133.1, 146.41];
let res = S.backtest(days(5), c, always, 0);
assert.strictEqual(res.trades.length, 1);
near(res.trades[0].ret, 146.41 / 110 - 1);
assert.strictEqual(res.trades[0].weeks, 3);
near(res.eq[res.eq.length - 1], 146.41 / 110);   // the week-0 -> week-1 move is not captured (next-close fill)
near(res.bh[res.bh.length - 1], 146.41 / 100);

// Same with 1% per side: the trade pays twice, buy and hold once.
res = S.backtest(days(5), c, always, 0.01);
near(res.trades[0].ret, 146.41 / 110 * 0.99 * 0.99 - 1);
near(res.eq[res.eq.length - 1], 146.41 / 110 * 0.99 * 0.99);
near(res.bh[res.bh.length - 1], 146.41 / 100 * 0.99);

// Stop: entry at 100, close 85 breaches a 10% stop, fill at the next close (80).
const stopRule = S.validate({ entry: [{ a: { k: 'price' }, op: '>', b: { k: 'value', x: 0 } }], exit: [], stop: 0.1 }).rule;
res = S.backtest(days(5), [90, 100, 85, 80, 120], stopRule, 0);
assert.strictEqual(res.trades[0].why, 'zarar durdur');
near(res.trades[0].ret, 80 / 100 - 1);
// After the stop exit at week 3, the entry signal at week 3 re-buys at week 4; the trade stays open.
assert.ok(res.open && res.open.in === days(5)[4]);

// Cross-over is evaluated only on the bar it happens; an indicator never sees a future close.
const cross = S.validate({ entry: [{ a: { k: 'price' }, op: 'crossUp', b: { k: 'sma', n: 2 } }], exit: [{ a: { k: 'price' }, op: 'crossDown', b: { k: 'sma', n: 2 } }] }).rule;
c = [10, 9, 8, 12, 13, 9, 9, 9];
res = S.backtest(days(c.length), c, cross, 0);
// sma2: -, 9.5, 8.5, 10, 12.5, 11, 9, 9. crossUp at week 3 (8<=8.5, 12>10) -> buy week 4 (13);
// crossDown at week 5 (13>=12.5, 9<11) -> sell week 6 (9).
assert.strictEqual(res.trades.length, 1);
assert.strictEqual(res.trades[0].in, days(8)[4]);
near(res.trades[0].ret, 9 / 13 - 1);
// Changing a later close does not change an earlier decision.
const c2 = c.slice(); c2[7] = 1000;
assert.strictEqual(S.backtest(days(8), c2, cross, 0).trades[0].in, days(8)[4]);

// --- stats ---
const st = S.stats([0, 365.25, 730.5], [1, 1.21, 1.21 * 1.21]);
near(st.total, 1.4641 - 1); near(st.cagr, 0.21);
assert.strictEqual(S.stats([0, 7, 14], [1, 0.5, 1]).maxDD, -0.5);
assert.strictEqual(S.median([3, null, 1, 2, NaN]), 2);
console.log('strategy tests passed');
