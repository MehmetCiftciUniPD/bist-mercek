// Valuation engine against hand-computed values. Run: node tests/frontend/valuation.test.cjs
const assert = require('assert');
require('../../site/static/valuation.js');
// The repository's package.json makes .js files ES modules: the engine then registers on globalThis.
const V = globalThis.Valuation || require('../../site/static/valuation.js');
const near = (a, b, tol = 1e-6) => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${a} != ${b}`);

// No growth, 10% rate, no terminal growth: value = fcf / r (a perpetuity).
let v = V.dcf({ fcf0: 100, growth: 0, years: 5, wacc: 0.10, gTerm: 0, netDebt: 0, shares: 10 });
near(v.ev, 1000); near(v.perShare, 100);

// One explicit year, hand computed: 110/1.1 + (110*1.02/0.08)/1.1 = 100 + 1275 = 1375; minus net debt 375.
v = V.dcf({ fcf0: 100, growth: 0.10, years: 1, wacc: 0.10, gTerm: 0.02, netDebt: 375, shares: 10 });
near(v.pvExplicit, 100); near(v.pvTerminal, 1275); near(v.equity, 1000); near(v.perShare, 100);

// Terminal growth must stay below the discount rate.
assert.ok(V.dcf({ fcf0: 100, growth: 0, wacc: 0.05, gTerm: 0.05, shares: 1 }).error);
// Missing inputs give no value at all.
assert.strictEqual(V.dcf({ fcf0: NaN, growth: 0, wacc: 0.1, gTerm: 0.02, shares: 1 }), null);

// Reverse DCF recovers the growth used to build the price.
const base = { fcf0: 50, years: 5, wacc: 0.11, gTerm: 0.02, netDebt: 100, shares: 20 };
const price = V.dcf({ ...base, growth: 0.07 }).perShare;
near(V.impliedGrowth(base, price), 0.07, 1e-5);
// The ROE that today's price needs is the inverse of the justified P/B.
near(V.justifiedPB({ roe: V.impliedRoe({ price: 120, bookPerShare: 100, r: 0.4, g: 0.3 }), g: 0.3, r: 0.4, bookPerShare: 100 }).perShare, 120, 1e-9);
assert.strictEqual(V.impliedRoe({ price: 120, bookPerShare: -5, r: 0.4, g: 0.3 }), null);
// A price no growth in the range can reach: no answer instead of a wrong one.
assert.strictEqual(V.impliedGrowth(base, 1e9), null);

// Sensitivity: value falls as the discount rate rises.
const grid = V.sensitivity({ ...base, growth: 0.05 }, [0.09, 0.11, 0.13], [0.01, 0.02]);
assert.ok(grid[0][0] > grid[1][0] && grid[1][0] > grid[2][0]);

// Justified P/B: ROE 20%, cost of equity 15%, growth 5% -> 1.5x book.
near(V.justifiedPB({ roe: 0.20, g: 0.05, r: 0.15, bookPerShare: 10 }).perShare, 15);
assert.ok(V.justifiedPB({ roe: 0.2, g: 0.15, r: 0.15, bookPerShare: 1 }).error);
// ROE below growth would give a negative multiple: an explanation instead of a price.
assert.ok(V.justifiedPB({ roe: 0.25, g: 0.32, r: 0.44, bookPerShare: 100 }).error);

// Outside owners of subsidiaries: their part of the equity is not the shareholders'.
v = V.dcf({ fcf0: 100, growth: 0.10, years: 1, wacc: 0.10, gTerm: 0.02, netDebt: 375, minority: 200, shares: 10 });
near(v.equity, 800); near(v.perShare, 80);
assert.deepStrictEqual(V.owners(100, 61), { own: 61, minority: 39 });
assert.deepStrictEqual(V.owners(100, null), { own: 100, minority: 0 });
assert.deepStrictEqual(V.owners(100, 105), { own: 105, minority: 0 });
assert.deepStrictEqual(V.owners(551.6, null, 40.4, 59.1), { own: null, minority: null });
assert.deepStrictEqual(V.owners(551.6, null, 40.4, 41), { own: 551.6, minority: 0 });
assert.deepStrictEqual(V.owners(null, null), { own: null, minority: null });


// No value from a base cash flow of zero or below (ESCOM, EKIZ: 0 gave "%NaN" and -100%).
for (const fcf0 of [0, -50]) assert.ok(V.dcf({ fcf0, growth: 0, wacc: 0.11, gTerm: 0.02, netDebt: -1000, shares: 10 }).error);

// Brokers report in the industrial format, but their cash is their customers' (A1CAP): valued on equity.
assert.strictEqual(V.usesBook('XI_29', 'financial'), true);
assert.strictEqual(V.usesBook('UFRS_K', undefined), true);
assert.strictEqual(V.usesBook('XI_29', 'industrial'), false);

// More than three times the price, or less than a third of it, carries a warning.
assert.deepStrictEqual([V.far(31, 10), V.far(30, 10), V.far(3.2, 10), V.far(3.4, 10), V.far(null, 10)], [true, false, true, false, false]);

// Three-year mean in today's money: (10*4 + 20*2 + 40*1)/3; a missing or net-sale year gives none.
const flows = [{ ocf: 99, capex: 0, k: 9 }, { ocf: 15, capex: -5, k: 4 }, { ocf: 25, capex: -5, k: 2 }, { ocf: 40, capex: 0, k: 1 }];
near(V.meanCashFlow(flows), 40);
assert.strictEqual(V.meanCashFlow(flows.slice(0, 2)), null);
assert.strictEqual(V.meanCashFlow([...flows.slice(0, 3), { ocf: 40, capex: 3, k: 1 }]), null);
console.log('valuation tests passed');

{
  const { liquid } = globalThis.Valuation || (globalThis.window && globalThis.window.Valuation) || require('../../site/static/valuation.js');
  if (liquid(85, 229) !== 314 || liquid(85, null) !== 85 || liquid(null, 229) !== null) throw new Error('liquid');
}
