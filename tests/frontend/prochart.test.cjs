// BIST chart with drawing tools (site/static/prochart.js): bars, stored drawings, price decimals.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, Date, JSON, String, Number, Object, Array, Set, Map, WeakSet, Promise, Error, globalThis: {} };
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
// the page's own rise and fall colours win; a line takes the colour of its change, 0 the accent
const own = { up: '#0f0', down: '#f00', accent: '#00f', muted: '#888', line: '#ccc', grid: '#ccc' };
assert.equal(P.styles(own).candle.bar.upColor, '#0f0');
assert.deepEqual([2, -2, 0, true].map(x => P.styles(own, x).candle.area.lineColor), ['#0f0', '#f00', '#00f', '#00f']);
assert.equal(P.styles(own, 0).candle.type, 'area');

// drawing styles: known colours, widths 1-4, dashed; stored with the drawing
assert.deepEqual(JSON.parse(JSON.stringify(P.drawStyle({ color: '#f23645', size: 3, dashed: true }))), { color: '#f23645', size: 3, dashed: true });
assert.deepEqual(JSON.parse(JSON.stringify(P.drawStyle({ color: 'red', size: 9, dashed: 'yes' }))), { color: '#2962ff', size: 2, dashed: false });
const ds = P.drawStyles({ color: '#089981', size: 1, dashed: true }, '#ffffff');
assert.equal(ds.line.color, '#089981'); assert.equal(ds.line.style, 'dashed'); assert.equal(ds.point.color, '#ffffff'); assert.equal(ds.point.borderColor, '#089981');
const styled = P.cleanDrawings([{ name: 'segment', points: [{ timestamp: 1, value: 2 }], style: { color: '#ff9800', size: 4, dashed: false } }]);
assert.equal(styled[0].style.color, '#ff9800'); assert.equal(styled[0].style.size, 4);

// intervals: every interval has a label, a menu group and a library period; favourites exist
for (const d of P.IVS) { assert.ok(d[1] && d[2] && d[3] && d[6] && d[6].type, 'interval ' + d[0]); }
for (const k of P.FAV) assert.ok(P.IVS.some(d => d[0] === k), 'favourite ' + k);
assert.ok(lib.includes('"minute"') && lib.includes('"hour"') && lib.includes('"year"'), 'library periods');

// quarterly and yearly candles from daily bars
const yrs = [Date.UTC(2024, 0, 2), Date.UTC(2024, 4, 2), Date.UTC(2024, 11, 30), Date.UTC(2025, 1, 3)].map((t, i) => ({ timestamp: t, open: 10 + i, high: 12 + i, low: 9 + i, close: 11 + i, volume: 100 }));
const q = P.aggregate(yrs, 'quarter'), y = P.aggregate(yrs, 'year');
assert.equal(q.length, 4); assert.equal(y.length, 2);
assert.deepEqual([y[0].open, y[0].high, y[0].low, y[0].close, y[0].volume], [10, 14, 9, 13, 300]);

// dates: intraday times in Istanbul (UTC+3)
const t930 = Date.UTC(2026, 11, 18, 6, 30);   // 09:30 Istanbul
assert.equal(P.formatDate({ timestamp: t930, template: 'HH:mm', type: 'xAxis' }), '09:30');
assert.equal(P.formatDate({ timestamp: t930, template: 'YYYY-MM-DD HH:mm', type: 'crosshair' }), '18.12.2026 09:30');
// Drawing labels ask for 'HH:mm' on daily bars too: a daily bar (UTC midnight) shows no time.
assert.equal(P.formatDate({ timestamp: Date.UTC(2026, 11, 18), template: 'YYYY-MM-DD HH:mm', type: 'crosshair' }), '18.12.2026');
// Compact times: t0 (seconds) and minutes since the previous bar.
assert.deepEqual(P.intraBars({ t0: 600, dt: [60, 15], o: [1, 1, 1], h: [1, 1, 1], l: [1, 1, 1], c: [1, 1, 1] }).map(b => b.timestamp), [600000, 4200000, 5100000]);
assert.deepEqual(P.intraBars({ t0: 600 }), []);

// intraday bars: checked like the daily ones
const ib = P.intraBars({ t: [100, 200, 150, 300], o: [10, 10, 10, 10], h: [11, 9, 11, 11], l: [9, 9, 9, 9], c: [10, 10, 10, 10.5], v: [5, 5, 5, null] });
assert.deepEqual(ib.map(b => b.timestamp), [100000, 150000, 300000]);   // 200 dropped (high below close)
assert.equal('volume' in ib[2], false);

// grouping: Yahoo's hourly bars (09:30 ... 17:30, 18:00) into 4-hour candles from 09:30; the closing auction joins the
// last candle; the 09:30 bar has no volume (it holds trading too), so the first candle has none; the auction bar's
// missing volume is left out of the sum.
const day18 = Date.UTC(2026, 11, 18) - 3 * 36e5;   // 00:00 Istanbul
const hours = [570, 630, 690, 750, 810, 870, 930, 990, 1050, 1080].map((m, i) => ({ timestamp: day18 + m * 6e4, open: 100 + i, high: 101 + i, low: 99 + i, close: 100.5 + i, ...(i === 0 || i === 9 ? {} : { volume: 10 }) }));
const four = P.groupIntra(hours, 240, 570, 60);
assert.equal(four.length, 2);
assert.equal(P.formatDate({ timestamp: four[1].timestamp, template: 'HH:mm', type: 'xAxis' }), '13:30');
assert.equal('volume' in four[0], false);
assert.equal(four[1].volume, 50);              // 13:30-17:30 bars, 18:00 auction skipped
assert.equal(four[1].close, 109.5);            // the day's last candle closes at the closing auction
const one = P.groupIntra(hours, 60, 570, 60);
assert.equal(one.length, 9); assert.equal(one[8].close, 109.5);
// 15-minute bars from 10:00: the 09:45 auction-only bar joins the first 30-minute candle without voiding its volume
const q15 = [585, 600, 615, 630].map((m, i) => ({ timestamp: day18 + m * 6e4, open: 10, high: 11, low: 9, close: 10, ...(i ? { volume: 7 } : {}) }));
const thirty = P.groupIntra(q15, 30, 600, 15);
assert.equal(thirty.length, 2); assert.equal(thirty[0].volume, 14); assert.equal(thirty[1].volume, 7);

// session ranges: the last one and five sessions of the shown candles
const sess = [];
for (let d = 0; d < 7; d++) for (const m of [600, 660]) sess.push({ timestamp: day18 - (6 - d) * 864e5 + m * 6e4 });
assert.equal(P.rangeStart(sess.at(-1).timestamp, '1d', sess), sess[12].timestamp);
assert.equal(P.rangeStart(sess.at(-1).timestamp, '5d', sess), sess[4].timestamp);
// short ranges open on intraday candles when the share has them
assert.equal(P.rangeInterval('1d', long, 500, { m: true, h: true }), '15m');
assert.equal(P.rangeInterval('1d', long, 500, { h: true }), '1h');
assert.equal(P.rangeInterval('3m', long, 500, { h: true }), '2h');
assert.equal(P.rangeInterval('3m', long, 500, {}), 'day');
assert.equal(P.rangeInterval('1y', long, 500, { m: true, h: true }), 'day');

// Event marks: the first bar that could react. Daily: the session on or after the day; an evening (18:00 or later)
// or weekend notice counts from the next weekday. Weekly / monthly: the bar of the same calendar period, whatever
// day it is stamped with. Intraday: the bar holding the minute. Outside the bars: none.
{
  const D = d => Date.parse(d + 'T00:00:00Z');
  const daily = ['2026-11-02', '2026-11-03', '2026-11-04', '2026-11-05', '2026-11-06', '2026-11-09'].map(d => ({ timestamp: D(d) }));
  const at = P.placeMarks(daily, [{ d: '2026-11-04', k: 'F', text: 'a' }, { d: '2026-11-07', k: 'T', text: 'sat' }, { d: '2026-10-01', k: 'B' }, { d: '2026-12-01', k: 'F' }, { d: 'x', k: 'F' }, { d: '2026-11-04', k: 'B', text: 'b' }]);
  assert.equal(JSON.stringify([...at.keys()]), '[2,5]', 'same day, Saturday -> Monday, outside dropped');
  assert.equal(at.get(2).length, 2);
  assert.equal(at.get(5)[0].k, 'T');
  const ev = P.placeMarks(daily, [{ d: '2026-11-04', tm: '18:20', k: 'F' }, { d: '2026-11-04', tm: '17:59', k: 'F' }, { d: '2026-11-06', tm: '19:00', k: 'F' }, { d: '2026-11-04', tm: '08:30', k: 'T' }, { d: '2026-11-09', tm: '18:30', k: 'F' }]);
  assert.equal(JSON.stringify([...ev.keys()].sort()), '[2,3,5]', 'after 18:00 -> next session; Friday evening -> Monday; pre-open same day; after the last bar: none');
  assert.equal(ev.get(2).length, 2);
  // Weekly closes stamped on the Friday (prices/<CODE>.json), aggregated weeks on the Monday: the same week either way.
  const fri = ['2026-10-30', '2026-11-06', '2026-11-13'].map(d => ({ timestamp: D(d) }));
  const wf = P.placeMarks(fri, [{ d: '2026-11-02', k: 'F' }, { d: '2026-11-08', k: 'F' }, { d: '2026-11-13', tm: '19:00', k: 'B' }, { d: '2026-10-26', k: 'T' }, { d: '2026-10-25', k: 'T' }, { d: '2026-11-06', tm: '18:30', k: 'F' }]);
  assert.equal(JSON.stringify([...wf.keys()].sort()), '[0,1,2]', 'Friday-stamped weeks');
  assert.equal(JSON.stringify(wf.get(1).map(x => x.k)), '["F"]', '2026-11-02 is in the week of the 6th');
  assert.equal(JSON.stringify(wf.get(2).map(x => x.k)), '["F","F"]', 'a Sunday and a Friday-evening notice go to the next week');
  assert.equal(JSON.stringify(wf.get(0).map(x => x.k)), '["T","T"]', '10-26 in the first week; 10-25 (Sunday) moves to Monday 10-26');
  assert.equal(wf.size, 3);
  const mon = ['2026-10-26', '2026-11-02', '2026-11-09'].map(d => ({ timestamp: D(d) }));
  const w = P.placeMarks(mon, [{ d: '2026-11-05', k: 'F' }, { d: '2026-11-13', k: 'F' }, { d: '2026-11-15', k: 'F' }, { d: '2026-11-16', k: 'F' }, { d: '2026-10-20', k: 'F' }]);
  assert.equal(JSON.stringify([...w.keys()]), '[1,2]', 'week holding the day; a Sunday notice belongs to the next week; outside: none');
  assert.equal(w.get(2).length, 1);
  // Monthly bars stamped on the last session of the month.
  const mo = ['2026-09-30', '2026-10-30', '2026-11-30'].map(d => ({ timestamp: D(d) }));
  assert.equal(JSON.stringify([...P.placeMarks(mo, [{ d: '2026-11-03', k: 'F' }, { d: '2026-12-01', k: 'F' }, { d: '2026-10-30', tm: '18:30', k: 'T' }]).keys()]), '[2]', 'month of the day; evening of the last session -> next month');
  const I = s => ({ timestamp: Date.parse(s) });
  const intra = ['2026-11-04T07:00:00Z', '2026-11-04T08:00:00Z', '2026-11-04T11:00:00Z', '2026-11-05T07:00:00Z'].map(I);
  const im = P.placeMarks(intra, [{ d: '2026-11-04', k: 'F' }, { d: '2026-11-05', k: 'T' }, { d: '2026-11-04', tm: '11:30', k: 'B' }, { d: '2026-11-04', tm: '18:40', k: 'F' }, { d: '2026-11-04', tm: '09:00', k: 'T' }]);
  assert.equal(JSON.stringify([...im.keys()].sort()), '[0,1,3]', 'intraday');
  assert.equal(JSON.stringify(im.get(1).map(x => x.k)), '["B"]', '11:30 Istanbul = 08:30 UTC -> the 08:00 UTC bar');
  assert.equal(JSON.stringify(im.get(3).map(x => x.k)), '["T","F"]', 'next day, and the evening notice');
  assert.equal(JSON.stringify(im.get(0).map(x => x.k)), '["F","T"]', 'no time -> first bar; pre-open -> first bar');
  assert.equal(P.placeMarks([], [{ d: '2026-11-04', k: 'F' }]).size, 0);
}
console.log('prochart tests passed');

// Footer span: the bars on screen, clamped; one intraday session shows its first and last bar time (Istanbul)
{
  const D = d => ({ timestamp: Date.parse(d + 'T00:00:00Z') });
  const days = [D('2026-12-15'), D('2026-12-16'), D('2026-12-17'), D('2026-12-18')];
  assert.equal(P.spanText(days, null), '15.12.2026 – 18.12.2026', 'no range: whole series');
  assert.equal(P.spanText(days, { realFrom: 1, realTo: 3 }), '16.12.2026 – 17.12.2026', 'to is exclusive');
  assert.equal(P.spanText(days, { realFrom: -5, realTo: 40 }), '15.12.2026 – 18.12.2026', 'clamped to the data');
  assert.equal(P.spanText(days, { from: 2, to: 3 }), '17.12.2026', 'one day');
  assert.equal(P.spanText(days, { realFrom: 3, realTo: 1 }), '15.12.2026 – 18.12.2026', 'empty range falls back to all');
  const T = s => ({ timestamp: Date.parse(s) });
  const bars = [T('2026-12-18T15:00:00Z'), T('2026-12-21T07:00:00Z'), T('2026-12-21T12:15:00Z'), T('2026-12-21T15:00:00Z')];
  assert.equal(P.spanText(bars, { realFrom: 1, realTo: 4 }), '21.12.2026 10:00 – 18:00', 'one session: Istanbul times');
  assert.equal(P.spanText(bars, null), '18.12.2026 – 21.12.2026', 'several sessions: days');
  assert.equal(P.spanText([], null), '');
}

// Benchmark comparison line: BIST 100 rebased to the share's first bar; missing benchmark days stay null.
{
  const ts = d => Date.parse(d + 'T00:00:00Z'), day = d => Math.floor(ts(d) / 864e5);
  const bars = [{ timestamp: ts('2026-01-05'), open: 100, high: 100, low: 100, close: 100 },
                { timestamp: ts('2026-01-08'), open: 110, high: 110, low: 110, close: 110 },
                { timestamp: ts('2026-01-12'), open: 120, high: 120, low: 120, close: 120 }];
  const bench = { XU100: { d: [day('2026-01-05'), day('2026-01-12')], c: [1000, 1100] } };
  const line = P.relativeLine(bars, bench, 'XU100');
  assert.equal(line.length, 3);
  assert.equal(line[0].value, 100, 'first bar: share close (benchmark base)');
  assert.equal(line[1].value, 100, 'carried from the last weekly close on or before the day');
  assert.ok(Math.abs(line[2].value - 110) < 1e-9, 'second weekly print rebases the share');
  assert.equal(P.relativeLine(bars, {}), null, 'no benchmark: no line');
  assert.equal(P.relativeLine([], bench), null);
  // A day long after the benchmark's last print (stale) gets no value rather than a flat line.
  const late = [...bars, { timestamp: ts('2026-02-01'), open: 130, high: 130, low: 130, close: 130 }];
  assert.equal(P.relativeLine(late, bench, 'XU100')[3].value, null);
  // A day before the benchmark's first print: no value, never 0.
  const early = [{ timestamp: ts('2025-12-01'), open: 90, high: 90, low: 90, close: 90 }, ...bars];
  const e = P.relativeLine(early, bench, 'XU100');
  assert.equal(e[0].value, null);
  assert.equal(e[1].value, 100);
}
