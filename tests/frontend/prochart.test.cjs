// BIST chart with drawing tools (site/static/prochart.js): bars, stored drawings, price decimals.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, Date, JSON, String, Number, Object, Array, Set, Map, Promise, Error, globalThis: {} };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/prochart.js'), 'utf8'), context);
const P = context.module.exports;
assert.deepEqual = (a, b, m) => assert.equal(JSON.stringify(a), JSON.stringify(b), m);

// smc bars -> chart bars; inconsistent, non-positive or out-of-order bars are dropped, volume kept only when known
const bars = P.toBars({ d: [20800, 20801, 20802, 20803, 20803, 20799, 20804], o: [10, 11, 0, 12, 12, 9, 12], h: [11, 12, 1, 11, 13, 10, 13], l: [9, 10, 0.5, 11.5, 11, 8, 11.5],
  c: [10.5, 11.5, 0.8, 12, 12.5, 9.5, 12.8], v: [100, null, 5, 7, 8, 9, -1] });
assert.deepEqual(bars.map(b => b.timestamp / 864e5), [20800, 20801, 20803, 20804], 'zero price, high below open, repeat and older day dropped');
assert.equal(bars[0].volume, 100);
assert.equal('volume' in bars[1], false, 'missing volume stays missing');
assert.equal('volume' in bars[3], false, 'negative volume is not a volume');
assert.equal(bars[2].close, 12.5);
assert.deepEqual(P.toBars(null), []);
assert.deepEqual(P.toBars({ d: [1.5], o: [1], h: [1], l: [1], c: [1] }), [], 'day must be whole');

// stored drawings: known tools, finite points, notes cut to 200 characters
const clean = P.cleanDrawings([
  { name: 'segment', points: [{ timestamp: 1, value: 2, extra: 'x' }, { timestamp: 3, value: 4 }] },
  { name: 'evil', points: [{ timestamp: 1, value: 2 }] },
  { name: 'priceLine', points: [{ timestamp: 1, value: NaN }] },
  { name: 'fibonacciLine', points: [] },
  { name: 'simpleAnnotation', points: [{ timestamp: 1, value: 2 }], text: 'a'.repeat(300) },
  null]);
assert.equal(clean.length, 2);
assert.deepEqual(clean[0], { name: 'segment', points: [{ timestamp: 1, value: 2 }, { timestamp: 3, value: 4 }] });
assert.equal(clean[1].text.length, 200);
assert.deepEqual(P.cleanDrawings('nope'), []);

// storage per share; broken storage never throws
const mem = new Map();
const store = { getItem: k => (mem.has(k) ? mem.get(k) : null), setItem: (k, v) => mem.set(k, v), removeItem: k => mem.delete(k) };
P.saveDrawings(store, 'THYAO', [{ name: 'segment', points: [{ timestamp: 1, value: 2 }, { timestamp: 3, value: 4 }] }]);
assert.equal(P.loadDrawings(store, 'THYAO').length, 1);
assert.equal(P.loadDrawings(store, 'ASELS').length, 0);
P.saveDrawings(store, 'THYAO', []);
assert.equal(mem.has('mercek.cizim.THYAO'), false, 'no drawings: key removed');
mem.set('mercek.cizim.X', '{not json');
assert.deepEqual(P.loadDrawings(store, 'X'), []);
const broken = { getItem: () => { throw new Error('denied'); }, setItem: () => { throw new Error('denied'); }, removeItem: () => { throw new Error('denied'); } };
assert.deepEqual(P.loadDrawings(broken, 'X'), []);
P.saveDrawings(broken, 'X', [{ name: 'segment', points: [{ timestamp: 1, value: 2 }] }]);

// decimals
assert.equal(P.precision([{ close: 312.5 }]), 2);
assert.equal(P.precision([{ close: 0.45 }]), 3);
assert.equal(P.precision([{ close: 0.05 }]), 4);
assert.equal(P.precision([]), 2);
// Turkish dates and big numbers
assert.equal(P.formatDate({ timestamp: 20800 * 864e5, template: 'YYYY-MM-DD', type: 'tooltip' }), '13.12.2026');
assert.equal(P.formatDate({ timestamp: 20800 * 864e5, template: 'MM-DD', type: 'xAxis' }), '13.12');
assert.equal(P.formatBigNumber(1129000), '1,13 mn');
assert.equal(P.formatBigNumber(2500), '2,5 bin');
assert.equal(P.formatBigNumber('x'), 'x');
// every tool and indicator exists in KLineChart 10.1.1
const lib = fs.readFileSync(require.resolve('../../site/static/klinecharts-10.1.1.js'), 'utf8');
for (const [k] of P.TOOLS) assert.ok(lib.includes(`name:"${k}"`), 'overlay ' + k);
for (const [k] of P.MAIN.concat(P.SUB)) assert.ok(lib.includes(`name:"${k}"`), 'indicator ' + k);
// weekly closes -> line bars; bad closes and non-ascending days dropped, never repaired
const w = P.closeBars({ d: [100, 107, 107, 114, 121], c: [10, 11, 12, null, -1] });
assert.deepEqual(w.map(b => b.timestamp / 864e5), [100, 107]);
assert.deepEqual(w[1], { timestamp: 107 * 864e5, open: 11, high: 11, low: 11, close: 11 });
assert.deepEqual(P.closeBars(null), []);
assert.equal(P.alpha('#0f62fe', 0.5), 'rgba(15, 98, 254, 0.5)');
assert.equal(P.alpha('red', 0.5), 'red');
// area style for the weekly line, candles otherwise
assert.equal(P.styles({ muted: '#888', accent: '#0f62fe' }, true).candle.type, 'area');
assert.equal(P.styles({ muted: '#888' }).candle.type, 'candle_solid');
for (const k of ['setBarSpace', 'scrollToRealTime', 'setPaneOptions', 'setThousandsSeparator', 'weak_magnet', 'getSize']) assert.ok(lib.includes(k), 'api ' + k);
// weekly (Monday start) and monthly candles from daily bars: first open, max high, min low, last close
const D = (day, o, h, l, c, v) => ({ timestamp: day * 864e5, open: o, high: h, low: l, close: c, ...(v === undefined ? {} : { volume: v }) });
// 20797 = Thursday 2026-12-10 (epoch day 0 was a Thursday); 20801 = Monday 2026-12-14
const days = [D(20797, 10, 12, 9, 11, 100), D(20798, 11, 13, 10, 12, 50), D(20801, 12, 14, 11, 13, 10), D(20802, 13, 15, 8, 9, 20), D(20803, 9, 10, 8, 10)];
const wk = P.aggregate(days, 'week');
assert.equal(wk.length, 2);
assert.deepEqual(wk[0], { timestamp: 20797 * 864e5, open: 10, high: 13, low: 9, close: 12, volume: 150 });
assert.deepEqual(wk[1], { timestamp: 20801 * 864e5, open: 12, high: 15, low: 8, close: 10 });   // a day without volume: no weekly volume
assert.equal(new Date(wk[1].timestamp).getUTCDay(), 1);
assert.equal(P.aggregate(days, 'month').length, 1);
assert.equal(P.aggregate(days, 'day'), days);
// ranges: start of the visible window
const last = Date.UTC(2026, 11, 18);
assert.equal(P.rangeStart(last, 'ytd'), Date.UTC(2026, 0, 1));
assert.equal(P.rangeStart(last, '1y'), last - 365 * 864e5);
assert.equal(P.rangeStart(last, 'all'), -Infinity);
// interval per range, like TradingView: daily up to a year, weekly for 5 years, the finest that fits for all
const long = Array.from({ length: 6000 }, (_, i) => D(10000 + i + Math.floor(i / 5) * 2, 1, 1, 1, 1));
assert.equal(P.rangeInterval('6m', long, 500), 'day');
assert.equal(P.rangeInterval('5y', long, 500), 'week');
assert.equal(P.rangeInterval('all', long, 500), 'month');
assert.equal(P.rangeInterval('all', long.slice(-100), 500), 'day');
assert.equal(P.rangeInterval('all', long.slice(-600), 500), 'week');
// Turkish number format for prices and axis ticks
assert.equal(P.trNumber('1234.56'), '1.234,56');
assert.equal(P.trNumber('337.75'), '337,75');
assert.equal(P.trNumber('400'), '400');
assert.equal(P.trNumber('-1234567.5%'), '-1.234.567,5%');
assert.equal(P.trNumber('n/a'), 'n/a');
// TradingView colours and an always-on legend
const st = P.styles({ muted: '#888', line: '#ccc', grid: '#ccc', ink: '#111', bg: '#fff' }, false, 'THYAO');
assert.equal(st.candle.bar.upColor, '#089981');
assert.equal(st.candle.tooltip.showRule, 'always');
assert.equal(st.candle.priceMark.high.show, false);
const leg = st.candle.tooltip.legend.template({ current: { open: 10, close: 9 } });
assert.equal(leg[0].value.color, '#f23645');
assert.equal(leg.at(-1).value, '{change}');
console.log('prochart tests passed');
