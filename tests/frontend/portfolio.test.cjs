// Portfolio engine against hand-computed cases. Run: node tests/frontend/portfolio.test.cjs
const assert = require('assert');
require('../../site/static/portfolio.js');
const P = globalThis.Portfolio || require('../../site/static/portfolio.js');
const near = (a, b, tol = 1e-9) => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${a} != ${b}`);
const T = (date, market, code, type, qty, price, fee = 0) => ({ date, market, code, type, qty, price, fee });

// --- validation ---
assert.deepStrictEqual(P.validate(T('2026-01-02', 'BIST', 'THYAO', 'buy', 10, 300)), []);
assert.ok(P.validate(T('02.01.2026', 'BIST', 'THYAO', 'buy', 10, 300)).length);
assert.ok(P.validate(T('2026-01-02', 'LSE', 'X', 'buy', 10, 300)).length);
assert.ok(P.validate(T('2026-01-02', 'BIST', 'THYAO', 'buy', -1, 300)).length);
assert.ok(P.validate(T('2026-01-02', '', 'EUR', 'deposit', 1, 100)).length);
assert.deepStrictEqual(P.validate(T('2026-01-02', '', 'TRY', 'deposit', 1, 100)), []);

// --- FIFO lots, fees, realized gain, cash ---
const txs = [
  T('2026-01-02', '', 'TRY', 'deposit', 1, 10000),
  T('2026-01-05', 'BIST', 'ABC', 'buy', 10, 100, 5),     // unit cost 100.5
  T('2026-02-02', 'BIST', 'ABC', 'buy', 10, 120, 5),     // unit cost 120.5
  T('2026-03-02', 'BIST', 'ABC', 'sell', 15, 150, 10),   // basis 10*100.5 + 5*120.5 = 1607.5; proceeds 2240
  T('2026-03-10', 'BIST', 'ABC', 'dividend', 1, 50),
];
let L = P.ledger(txs);
const pos = L.positions['BIST:ABC'];
assert.strictEqual(pos.qty, 5); near(pos.cost, 5 * 120.5);
near(L.realized.TRY, 2240 - 1607.5);
near(L.cash.TRY, 10000 - 1005 - 1205 + 2240 + 50);
near(L.fees.TRY, 20); near(L.dividends.TRY, 50);
assert.deepStrictEqual(L.flows.map(f => f.amount), [10000]);
// Selling more than held is an error, not a short position.
L = P.ledger([...txs, T('2026-04-01', 'BIST', 'ABC', 'sell', 99, 1)]);
assert.strictEqual(L.errors.length, 1); assert.strictEqual(L.positions['BIST:ABC'].qty, 5);

// --- implicit funding: a buy without cash is an external flow ---
L = P.ledger([T('2026-01-05', 'US', 'AAPL', 'buy', 2, 100, 1)]);
assert.deepStrictEqual(L.flows, [{ day: P.day('2026-01-05'), ccy: 'USD', amount: 201, implicit: true }]);
near(L.cash.USD, 0);

// --- valuation in two currencies; a missing price gives no value (not zero) ---
const mixed = [T('2026-01-05', 'BIST', 'ABC', 'buy', 10, 100), T('2026-01-05', 'US', 'XYZ', 'buy', 1, 50)];
const st = P.ledger(mixed);
const fx = () => 40;
let v = P.value(st, P.day('2026-01-09'), k => ({ 'BIST:ABC': 110, 'US:XYZ': 60 }[k]), fx);
near(v.TRY, 10 * 110 + 60 * 40); near(v.USD, 60 + 1100 / 40);
assert.deepStrictEqual(P.value(st, P.day('2026-01-09'), k => (k === 'US:XYZ' ? null : 110), fx), { missing: ['US:XYZ'] });

// --- euro basis: TRY value / TRY per EUR; no rate -> null, never estimated ---
v = P.value(st, P.day('2026-01-09'), k => ({ 'BIST:ABC': 110, 'US:XYZ': 60 }[k]), fx, () => 50);
near(v.EUR, (10 * 110 + 60 * 40) / 50);
assert.strictEqual(P.value(st, P.day('2026-01-09'), k => ({ 'BIST:ABC': 110, 'US:XYZ': 60 }[k]), fx, () => null).EUR, null);
assert.strictEqual(P.value(st, P.day('2026-01-09'), k => ({ 'BIST:ABC': 110, 'US:XYZ': 60 }[k]), fx).EUR, null);
// A TL deposit is converted at its own week's euro rate; the euro TWR reflects the TL/EUR move.
{
  const tx = [{ date: '2026-01-05', market: '', code: 'TRY', type: 'deposit', qty: 1, price: 1000, fee: 0 }];
  const d0 = P.day('2026-01-05'), days = [d0, d0 + 7];
  const eurRate = d => (d < d0 + 7 ? 50 : 55);           // TL weakens against the euro: 50 -> 55 TL per EUR
  const se = P.series(tx, days, () => null, () => 40, eurRate);
  near(se[0].flow.EUR, 1000 / 50); near(se[1].value.EUR, 1000 / 55);
  near(P.twr(se, 'EUR'), 50 / 55 - 1); near(P.twr(se, 'TRY'), 0);
  // One missing euro week inside the period: no euro return at all.
  const gap = P.series(tx, [d0, d0 + 7, d0 + 14], () => null, () => 40, d => (d === d0 + 7 ? null : 50));
  assert.strictEqual(P.twr(gap, 'EUR'), null); near(P.twr(gap, 'TRY'), 0);
  // Without eurAt the series has no euro values and the old two-currency results are unchanged.
  const plain = P.series(tx, days, () => null, () => 40);
  assert.strictEqual(plain[1].value.EUR, null); assert.strictEqual(plain[0].flow.EUR, null);
}

// --- splits: past weeks valued at traded prices; a split without the bonus shares is reported ---
{
  const spl = [[P.day('2026-03-02'), 2]];                // 2-for-1 (100% bonus issue) on 2 March
  const trd = [[P.day('2025-01-03'), 3], [P.day('2026-01-02'), 2], [P.day('2026-03-06'), 1]];      // a rights issue (3 -> 2) before it
  near(P.tradedFactor(trd, P.day('2025-06-06')), 3); near(P.tradedFactor(trd, P.day('2026-02-27')), 2);
  near(P.tradedFactor(trd, P.day('2026-03-06')), 1); near(P.tradedFactor(null, 0), 1); near(P.tradedFactor(undefined, 5), 1);
  // Bought 100 at 50 TL (adjusted series shows 25), bonus 100 shares entered at price 0, price flat at 25 after.
  const tx = [T('2026-01-05', 'BIST', 'ABC', 'buy', 100, 50), T('2026-03-02', 'BIST', 'ABC', 'buy', 100, 0)];
  const adjusted = () => 25, traded = (k, d) => adjusted() * P.tradedFactor(trd, d);
  const days = [P.day('2026-02-27'), P.day('2026-03-06')];
  near(P.twr(P.series(tx, days, traded, () => 40), 'TRY'), 0);                 // flat: no false gain or loss
  near(P.twr(P.series(tx, days, () => 25, () => 40), 'TRY'), 1);               // adjusted prices: a false +100%
  assert.deepStrictEqual(P.missingSplits(tx, { 'BIST:ABC': spl }), []);
  assert.deepStrictEqual(P.missingSplits(tx.slice(0, 1), { 'BIST:ABC': spl }), [{ key: 'BIST:ABC', day: spl[0][0], ratio: 2 }]);
  // A split before the position was opened is not the holder's concern.
  assert.deepStrictEqual(P.missingSplits([T('2026-04-01', 'BIST', 'ABC', 'buy', 10, 30)], { 'BIST:ABC': spl }), []);
}

// --- real (CPI-deflated) TWR: flat TL value while prices rise 10% is a 9.1% real loss ---
{
  const d0 = P.day('2026-01-02'), d1 = P.day('2026-02-06'), d2 = P.day('2026-03-06');
  const flat = [{ day: d0, value: { TRY: 100 }, flow: { TRY: 100 } }, { day: d1, value: { TRY: 100 }, flow: { TRY: 0 } }, { day: d2, value: { TRY: 100 }, flow: { TRY: 0 } }];
  const cpi = { m: ['2026-01', '2026-02', '2026-03'], v: [100, 105, 110] };
  const rr = P.realTwr(flat, cpi);
  near(rr.r, 100 / 110 - 1); assert.strictEqual(rr.from, '2026-01'); assert.strictEqual(rr.through, '2026-03');
  // CPI published only to February: the March week is left out, not estimated.
  near(P.realTwr(flat, { m: ['2026-01', '2026-02'], v: [100, 105] }).r, 100 / 105 - 1);
  // A missing month inside the period: no real return.
  assert.strictEqual(P.realTwr(flat, { m: ['2026-01', '2026-03'], v: [100, 110] }), null);
  assert.strictEqual(P.realTwr(flat, null), null);
}

// --- time-weighted return removes the effect of flows; money-weighted does not ---
// Week 0: deposit 100, value 100. Week 1: value 110 (+10%), then deposit 100 -> 210. Week 2: value 189 (-10%).
const s = [
  { day: 0, value: { TRY: 100, USD: 100 }, flow: { TRY: 100, USD: 100 } },
  { day: 7, value: { TRY: 210, USD: 210 }, flow: { TRY: 100, USD: 100 } },
  { day: 14, value: { TRY: 189, USD: 189 }, flow: { TRY: 0, USD: 0 } },
];
near(P.twr(s, 'TRY'), 1.1 * 0.9 - 1);
// IRR: -100 at day 0, -100 at day 7, +189 at day 14 -> negative
const irr = P.xirr([{ day: 0, amount: -100 }, { day: 7, amount: -100 }, { day: 14, amount: 189 }]);
assert.ok(irr < 0);
near(P.xirr([{ day: 0, amount: -100 }, { day: 365.25, amount: 110 }]), 0.10, 1e-7);

// --- historical VaR / ES ---
const rets = Array.from({ length: 100 }, (_, i) => (i - 50) / 1000);    // -5.0% .. +4.9%
const ve = P.varES(rets, 0.95);
near(ve.var, 0.046); near(ve.es, (0.05 + 0.049 + 0.048 + 0.047 + 0.046) / 5);
assert.strictEqual(P.varES([0.01, 0.02]), null);

// --- risk contributions sum to 1; uncorrelated equal-vol assets split equally ---
const rc = P.riskContrib([0.5, 0.5], [[0.04, 0], [0, 0.04]]);
near(rc[0], 0.5); near(rc[0] + rc[1], 1);
const rc2 = P.riskContrib([0.5, 0.5], [[0.09, 0], [0, 0.01]]);
near(rc2[0], 0.9);

// --- CSV and JSON round trips; bad rows are reported, not guessed ---
const csv = P.toCSV(txs);
const back = P.parseCSV(csv);
assert.deepStrictEqual(back.errors, []); assert.strictEqual(back.txs.length, txs.length);
const bad = P.parseCSV('date,market,code,type,qty,price,fee\n2026-01-02,BIST,THYAO,buy,abc,300,0\n');
assert.strictEqual(bad.txs.length, 0); assert.strictEqual(bad.errors.length, 1);
assert.ok(P.parseCSV('a,b\n1,2').errors.length);
const js = P.parseJSON(P.toJSON(txs));
assert.deepStrictEqual(js.errors, []); assert.strictEqual(js.txs.length, txs.length);
assert.ok(P.parseJSON('{"x":1}').errors.length);
console.log('portfolio tests passed');
