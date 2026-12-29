'use strict';
// Indicator formulas and notes (site/static/indicators.js), checked against values worked out by hand.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { window: {} };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/indicators.js'), 'utf8'), context);
const I = context.window.MercekInd;
const near = (a, b, msg, eps = 1e-9) => assert.ok(a !== null && Math.abs(a - b) < eps, `${msg}: ${a} != ${b}`);

// Simple, exponential and Wilder averages: empty until the window is full; a gap empties the window.
assert.deepEqual(Array.from(I.sma([1, 2, 3, 4], 2)), [null, 1.5, 2.5, 3.5]);
assert.deepEqual(Array.from(I.sma([1, null, 3, 4, 5], 2)), [null, null, null, 3.5, 4.5]);
const e = I.ema([1, 2, 3, 4], 3);      // seed (1+2+3)/3 = 2, then 2 + 0.5·(4 − 2) = 3
assert.equal(e[1], null); near(e[2], 2, 'ema seed'); near(e[3], 3, 'ema step');
const r = I.rma([1, 2, 3, 4], 3);      // seed 2, then 2 + (4 − 2)/3
near(r[3], 2 + 2 / 3, 'rma step');
near(I.wma([1, 2, 3], 3)[2], (1 + 4 + 9) / 6, 'wma');

// RSI (Wilder): every close up → 100; a flat series → 50; first value after n changes.
const up = I.rsi([1, 2, 3, 4, 5, 6], 3);
assert.equal(up[2], null); near(up[3], 100, 'rsi all up');
near(I.rsi([5, 5, 5, 5, 5], 2)[4], 50, 'rsi flat');
const mixed = I.rsi([10, 11, 10, 12], 3);   // gains 1,0,2 → 1; losses 0,1,0 → 1/3; RS 3 → 75
near(mixed[3], 75, 'rsi mixed');

// Least squares line read at the last point: on a straight line it is the last value.
near(I.linreg([2, 4, 6, 8], 4)[3], 8, 'linreg');

const bars = (rows) => rows.map(([open, high, low, close, volume]) => ({ open, high, low, close, volume }));

// True range takes the gap from the previous close; ATR is its Wilder average.
const tb = bars([[10, 11, 9, 10], [12, 13, 12, 12.5], [12, 12.5, 11, 11]]);
assert.deepEqual(Array.from(I.trueRange(tb)), [2, 3, 1.5]);
const atr = I.CALC.ATR(tb, [2]);
near(atr[1].atr, 2.5, 'atr seed'); near(atr[2].atr, 2.5 + (1.5 - 2.5) / 2, 'atr step');

// Supertrend: a steady rise stays on the up side below the lows; a crash flips it to the down side.
const rise = bars(Array.from({ length: 30 }, (_, i) => [100 + i, 101 + i, 99 + i, 100.5 + i]));
const st = I.CALC.SUPERTREND(rise, [10, 3]);
assert.equal(st[8].dir, undefined);
assert.ok(st.slice(9).every(x => x.dir === 1 && x.up < 99 + 29), 'supertrend up');
const crash = rise.concat(bars([[129, 129, 90, 91], [91, 92, 85, 86]]));
assert.equal(I.CALC.SUPERTREND(crash, [10, 3]).at(-1).dir, -1);

// Donchian: highest high, lowest low, middle.
const dc = I.CALC.DC(tb, [2]);
assert.deepEqual({ ...dc[2] }, { up: 13, mid: 12, dn: 11 });

// Williams %R: close at the high → 0, at the low → −100.
const wr = I.CALC.WPR(bars([[1, 2, 1, 1.5], [1, 3, 1, 3], [1, 3, 1, 1]]), [2]);
near(wr[1].wr, 0, 'wr top'); near(wr[2].wr, -100, 'wr bottom');

// MFI and CMF: a missing volume empties the window instead of counting as 0.
const vb = bars([[1, 2, 1, 1.5, 100], [1, 3, 1, 2.5, 100], [1, 2, 0.5, 1, 100], [1, 4, 1, 3, 100]]);
const mfi = I.CALC.MFI(vb, [2]);   // tp 1.5, 2.1667, 1.1667, 2.6667: window 2 = up 216.67 / down 116.67 → 65
near(mfi[2].mfi, 65, 'mfi', 1e-9);
const gap = vb.map((x, i) => (i === 2 ? { ...x, volume: undefined } : x));
assert.equal(I.CALC.MFI(gap, [2])[2].mfi, null);
assert.equal(I.CALC.MFI(gap, [2])[3].mfi, null);
assert.equal(I.CALC.CMF(gap, [2])[3].cmf, null);
const cmf = I.CALC.CMF(bars([[1, 2, 0, 2, 10], [1, 2, 0, 0, 30]]), [2]);   // (+1·10 − 1·30) / 40
near(cmf[1].cmf, -0.5, 'cmf');
assert.equal(I.CALC.VWAP(gap, [2])[3].vwap, null);
near(I.CALC.VWAP(vb, [2])[1].vwap, (1.5 + 6.5 / 3) / 2, 'vwap');   // equal volumes: mean typical price

// Parabolic SAR, by hand: starts at the first low with the second bar's high as extreme (0.02 of the way, held under both lows),
// takes 0.04 after a new high, and turns to the highest high when a bar trades through the dot.
{
  const b = [[10, 9, 9.5], [11, 10, 10.8], [12, 11, 11.9], [13, 12, 12.9], [12.5, 8, 8.2], [8.5, 7, 7.2], [7.5, 6.8, 7]].map(([high, low, close]) => ({ high, low, close }));
  const s = I.sar(b), v = Array.from(s, x => x.sar);
  assert.equal(v[0], undefined);
  near(v[1], 9, 'sar 1');                                  // 9 + 0.02 x (11 - 9) = 9.04, held at the first low
  near(v[2], 9, 'sar 2');                                  // 9.04 held at the lowest of the last two lows (9)
  near(v[3], 9 + 0.04 * (12 - 9), 'sar 3');                // the day's own high (13) is not in it
  near(v[4], 13, 'sar turns');                             // 9.12 + 0.06 x 3.88 = 9.35 > 8: the stop is the highest high
  near(v[5], 13, 'sar 5');                                 // 13 + 0.02 x (8 - 13) = 12.9, held at the highest of the last two highs
  near(v[6], 13 + 0.04 * (7 - 13), 'sar 6');               // the second step of the new move
  assert.equal(Array.from(I.sar(b, [2, 2, 20]), x => x.sar)[5], v[5]);
}

// OBV: up closes add, down closes subtract; a missing volume empties that bar and the sum starts again.
const ob = I.obv(bars([[1, 1, 1, 10, 5], [1, 1, 1, 11, 3], [1, 1, 1, 9, 2], [1, 1, 1, 9, null], [1, 1, 1, 12, 4], [1, 1, 1, 13, 6]]));
assert.deepEqual(Array.from(ob, x => x.obv), [0, 3, 1, null, 0, 6]);

// Aroon: a new high on the last bar → 100 up.
const ar = I.CALC.AROON(rise, [14]);
near(ar[20].up, 100, 'aroon up'); near(ar[20].dn, 0, 'aroon down');

// Ichimoku: Span A/B are moved forward k−1 bars; Chikou is the close k−1 bars later (empty at the end).
const ich = I.CALC.ICHIMOKU(rise, [3, 5, 7]);
near(ich[10].kijun, (101 + 10 + 99 + 6) / 2, 'kijun');
near(ich[10].spanA, (ich[6].tenkan + ich[6].kijun) / 2, 'span A shift');
near(ich[0].chikou, rise[4].close, 'chikou');
assert.equal(ich.at(-1).chikou, null);

// ADX on a steady rise: +DI above −DI.
const adx = I.CALC.ADX(rise, [5, 5]);
assert.ok(adx.at(-1).pdi > adx.at(-1).mdi && adx.at(-1).adx > 25, 'adx rise');

// Squeeze: three states only; momentum positive on a rise.
const sq = I.CALC.SQZ(bars(Array.from({ length: 60 }, (_, i) => [100 + i, 101 + i, 99 + i, 100.5 + i])), [20, 2, 1.5]);
assert.equal(sq[37].mom, null);   // momentum needs 2n − 1 closes
assert.ok([0, 1, 2].includes(sq.at(-1).on)); assert.ok(sq.at(-1).mom > 0);

// Every menu entry has a usage note with a source, every custom one a formula and figures, no duplicate keys.
const keys = I.DEFS.map(d => d.k);
assert.equal(new Set(keys).size, keys.length);
for (const d of I.DEFS) {
  const h = I.HELP[d.k];
  assert.ok(h && h.what && h.read && h.watch && h.src, 'note ' + d.k);
  if (d.kind === 'custom') { assert.ok(I.CALC[d.k] && I.FIG[d.k], 'custom ' + d.k); assert.ok(Array.isArray(d.params)); }
}

// Built-in names exist in KLineChart; custom ones do not clash with them.
const lib = fs.readFileSync(require.resolve('../../site/static/klinecharts-10.1.1.js'), 'utf8');
for (const d of I.DEFS) {
  if (d.kind === 'builtin') assert.ok(lib.includes(`name:"${d.k}"`), 'builtin ' + d.k);
  else assert.ok(!lib.includes(`name:"${d.k}"`), 'custom name clash ' + d.k);
}

// register() adds each custom indicator once, with price-pane series for overlays.
const seen = [];
I.register({ registerIndicator: x => seen.push(x) }, () => ({ up: '#089981', down: '#f23645', muted: '#888888', ink: '#000000', accent: '#0f62fe' }));
I.register({ registerIndicator: x => seen.push(x) }, () => ({}));
assert.equal(seen.length, I.DEFS.filter(d => d.kind === 'custom').length);
assert.equal(seen.find(x => x.name === 'SUPERTREND').series, 'price');
assert.equal(seen.find(x => x.name === 'MFI').series, 'normal');
const calc = seen.find(x => x.name === 'DC').calc(tb, { calcParams: [2] });
assert.equal(calc[2].up, 13);

console.log('indicators tests passed');

// MACD: the histogram is the line minus its signal (the chart library draws twice that and calls it "MACD").
{
  const bars = Array.from({ length: 60 }, (_, i) => ({ close: 100 + Math.sin(i / 5) * 8 + i * 0.3 }));
  const out = I.macd(bars, [12, 26, 9]), last = out[59];
  assert.ok(out[24].dif === undefined && Number.isFinite(out[25].dif) && out[32].macd === undefined && Number.isFinite(out[33].macd));
  assert.ok(Math.abs(last.macd - (last.dif - last.dea)) < 1e-12);
  assert.deepEqual(Array.from(I.macdFig('g', 'r'), f => f.title), ['MACD: ', 'Sinyal: ', 'Histogram: ']);
}
