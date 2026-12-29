// Walk-forward engine. Run: node tests/frontend/walkforward.test.cjs
const assert = require('assert');
require('../../site/static/walkforward.js');
const WF = globalThis.WalkForward || require('../../site/static/walkforward.js');
const near = (a, b, tol = 1e-12) => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${a} != ${b}`);

// Two assets, constant returns: asset 0 +1%/week, asset 1 0%. 10 weeks, est 4, hold 3.
const X = Array.from({ length: 10 }, () => [0.01, 0]);
// No look-ahead: the fit function only ever sees rows before the rebalance date.
const seen = [];
const fit = Xe => { seen.push(Xe.length); return { equal: [0.5, 0.5], all0: [1, 0] }; };
const res = WF.run(X, fit, { est: 4, hold: 3, cost: 0 });
assert.deepStrictEqual(seen, [4, 4]);                    // rebalances at weeks 4 and 7
assert.strictEqual(res.rebalances, 2);
assert.strictEqual(res.methods.equal.returns.length, 6);   // weeks 4..9
// All in asset 0: exactly +1% every week.
res.methods.all0.returns.forEach(r => near(r, 0.01));
// Equal weight drifts towards asset 0 between rebalances: week 1 = 0.5%, week 2 = 0.505 * 1%.
near(res.methods.equal.returns[0], 0.005);
near(res.methods.equal.returns[1], 0.01 * 0.505 / (0.505 + 0.5));

// Costs: turnover at the first rebalance is 1 (from cash), charged once per rebalance.
const c = WF.run(X, fit, { est: 4, hold: 3, cost: 0.01 });
near(c.methods.all0.returns[0], 0.01 - 1 * 0.01);
near(c.methods.all0.returns[1], 0.01);
assert.strictEqual(c.methods.all0.turnover[1], 0);        // already all in asset 0: no trade
near(c.methods.equal.turnover[1], Math.abs(0.5 - 0.5 * 1.01 ** 3 / (0.5 * 1.01 ** 3 + 0.5)) * 2, 1e-12);

// Too short a sample: null, not a result.
assert.strictEqual(WF.run(X.slice(0, 5), fit, { est: 4, hold: 3 }), null);

// Stats: +1% a week for 52 weeks -> 1.01^52 - 1 a year, no drawdown, zero volatility.
const s = WF.stats(Array(52).fill(0.01));
near(s.ann, 1.01 ** 52 - 1); assert.strictEqual(s.mdd, 0); assert.strictEqual(s.sharpe, null);
assert.strictEqual(WF.stats([0.01, 0.02]), null);

// Four schedules: same weeks scored, nothing from the future, the first purchase paid by each of them.
const Y = Array.from({ length: 40 }, (_, t) => [0.01 * Math.sin(t), 0.004 * Math.cos(3 * t)]);
const opt = { est: 8, hold: 4, cost: 0.01 };
const runs = [0, 1, 2, 3].map(k => WF.schedule(Y, Xe => { assert.strictEqual(Xe.length, 8); return { a: [1, 0], b: [0, 1] }; }, k, opt));
for (const r of runs) {
  assert.strictEqual(r.methods.a.returns.length, 40 - 11);           // weeks 11..39 for every schedule
  near(r.methods.a.returns[0], Y[11][0] - 0.01, 1e-9);               // always all in asset 0: same result, entry cost paid
  near(r.methods.a.returns[28], Y[39][0], 1e-9);
}
const all = WF.combine(runs);
assert.strictEqual(all.schedules, 4);
near(all.methods.a.sharpe, WF.stats(runs[0].methods.a.returns).sharpe, 1e-9);
near(all.methods.a.sharpeMin, all.methods.a.sharpeMax, 1e-9);
assert.strictEqual(all.methods.a.turnover, 0);
assert.strictEqual(all.methods.a.best + all.methods.b.best, 4);
// A fit that depends on the window gives another result per schedule, and the mean lies between the extremes.
const pick = WF.combine([0, 1, 2, 3].map(k => WF.schedule(Y, Xe => ({ m: Xe[7][0] > Xe[7][1] ? [1, 0] : [0, 1] }), k, opt))).methods.m;
assert.ok(pick.sharpeMin < pick.sharpe && pick.sharpe < pick.sharpeMax);
assert.strictEqual(WF.needed(opt), 19);
assert.strictEqual(WF.schedule(Y.slice(0, 18), () => ({ a: [1, 0] }), 0, opt), null);
console.log('walkforward tests passed');

// The rate of the weeks covered, and every fit is told where its window starts.
assert.strictEqual(WF.meanRate([null, 40, 50, 30], [0, 1, 2]), 0.45);
assert.strictEqual(WF.meanRate(undefined, [0]), null);
const starts = []; WF.schedule(Array.from({ length: 20 }, () => [0.01, 0]), (Xe, from) => { starts.push(from); return { a: [1, 0] }; }, 1, { est: 4, hold: 3, cost: 0 });
assert.deepStrictEqual(starts, [1, 4, 7, 10, 13]);
// Fixed weights are scored on the last weeks by the same formula as the test.
assert.deepStrictEqual(WF.fixed([[0.5, 0.5], ...X], [1, 0], 10, 0.1), WF.stats(X.map(r => r[0]), 0.1));
