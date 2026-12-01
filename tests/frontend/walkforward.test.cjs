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
console.log('walkforward tests passed');
