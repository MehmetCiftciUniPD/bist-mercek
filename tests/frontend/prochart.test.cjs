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
for (const k of ['setBarSpace', 'scrollToRealTime']) assert.ok(lib.includes(k), 'api ' + k);
console.log('prochart tests passed');
