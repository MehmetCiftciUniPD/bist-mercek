'use strict';
// TradingView-style chart with drawing tools and indicators for a BIST share, on the site's own daily bars
// (smc/<CODE>.json: every daily open, high, low, close and volume Yahoo has since the last unadjusted jump, last close
// checked against İş Yatırım's by research/smc.py). Weekly and monthly candles are built here from the daily ones; when
// a share has no daily file the five years of weekly closes (prices/<CODE>.json) are drawn as a line. Drawn with
// KLineChart 10.1.1 (Apache 2.0, vendored as klinecharts-10.1.1.js and loaded when the chart scrolls into view).
// TradingView's free chart does not offer Borsa İstanbul symbols, so this is the BIST counterpart of the Kripto page's
// TradingView chart. Drawings are kept in this browser only (localStorage), per share.
(function () {
const LIB = 'klinecharts-10.1.1.js';
const KEY = 'mercek.cizim.';
const TOOLS = [
  ['segment', 'Trend çizgisi'], ['rayLine', 'Işın'], ['straightLine', 'Uzatılmış çizgi'], ['horizontalStraightLine', 'Yatay çizgi'],
  ['horizontalRayLine', 'Yatay ışın'], ['verticalStraightLine', 'Dikey çizgi'], ['parallelStraightLine', 'Paralel kanal'],
  ['priceChannelLine', 'Fiyat kanalı'], ['fibonacciLine', 'Fibonacci'], ['priceLine', 'Fiyat etiketi'], ['simpleAnnotation', 'Not'],
  ['brush', 'Fırça'],
];
// KLineChart's own indicators used when indicators.js is not loaded (window.MercekInd holds the full menu, the custom
// indicators and their usage notes).
const MAIN = [['MA', 'Hareketli ortalama'], ['EMA', 'Üssel ortalama'], ['BOLL', 'Bollinger'], ['SAR', 'Parabolik SAR']];
const SUB = [['VOL', 'Hacim'], ['RSI', 'RSI'], ['MACD', 'MACD'], ['KDJ', 'KDJ'], ['CCI', 'CCI'], ['OBV', 'OBV']];
const FALLBACK = MAIN.map(([k, name]) => ({ k, name, cat: 'Fiyat üzerinde', main: true, kind: 'builtin' }))
  .concat(SUB.map(([k, name]) => ({ k, name, cat: 'Alt panelde', kind: 'builtin', needs: k === 'VOL' || k === 'OBV' ? 'v' : null })));
const indDefs = () => (typeof window !== 'undefined' && window.MercekInd ? window.MercekInd.DEFS : FALLBACK);
const DEFAULT = ['VOL'];
const MARK_KIND = { F: 'Mali tablo', B: 'Bölünme ya da bedelsiz', T: 'Kâr payı bildirimi' };
const MARKS_ON = new WeakSet();   // libraries the marks indicator is registered with   // TradingView opens with volume only
const TR = {
  time: 'Zaman: ', open: 'A ', high: 'Y ', low: 'D ', close: 'K ', volume: 'Hacim ', change: 'Değişim ', turnover: 'İşlem hacmi ',
  second: 'sn', minute: 'dk', hour: 'saat', day: 'gün', week: 'hafta', month: 'ay', year: 'yıl',
};

const pos = x => typeof x === 'number' && Number.isFinite(x) && x > 0;

// smc.bars {d: epoch days, o, h, l, c, v?} -> KLineChart bars {timestamp, open, high, low, close, volume?}. A bar with a
// missing or non-positive price, or whose high/low does not contain its open and close, is dropped (never repaired);
// a missing volume stays missing. Days must ascend.
function toBars(b) {
  if (!b || !Array.isArray(b.d)) return [];
  const out = [];
  for (let i = 0; i < b.d.length; i++) {
    const d = b.d[i], o = b.o?.[i], h = b.h?.[i], l = b.l?.[i], c = b.c?.[i], v = b.v?.[i];
    if (!Number.isInteger(d) || ![o, h, l, c].every(pos) || h < Math.max(o, c, l) || l > Math.min(o, c)) continue;
    if (out.length && d * 864e5 <= out[out.length - 1].timestamp) continue;
    const bar = { timestamp: d * 864e5, open: o, high: h, low: l, close: c };
    if (typeof v === 'number' && Number.isFinite(v) && v >= 0) bar.volume = v;
    out.push(bar);
  }
  return out;
}

// Weekly closes (prices/<CODE>.json {d: epoch days, c}) -> line bars: open = high = low = close, no volume. Only a
// positive, finite close on an ascending day is kept.
function closeBars(p) {
  if (!p || !Array.isArray(p.d) || !Array.isArray(p.c)) return [];
  const out = [];
  for (let i = 0; i < p.d.length; i++) {
    const d = p.d[i], c = p.c[i];
    if (!Number.isInteger(d) || !pos(c) || (out.length && d * 864e5 <= out[out.length - 1].timestamp)) continue;
    out.push({ timestamp: d * 864e5, open: c, high: c, low: c, close: c });
  }
  return out;
}

// "#0f62fe" + alpha -> "rgba(15, 98, 254, a)"; anything else is returned unchanged.
function alpha(hex, a) {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(String(hex || '').trim());
  return m ? `rgba(${parseInt(m[1], 16)}, ${parseInt(m[2], 16)}, ${parseInt(m[3], 16)}, ${a})` : hex;
}

// Drawing colours as TradingView offers them first (blue default), widths 1-4 px, solid or dashed.
const SWATCH = ['#2962ff', '#f23645', '#089981', '#ff9800', '#9c27b0', '#787b86'];
const DRAW = { color: SWATCH[0], size: 2, dashed: false };
function drawStyle(st) {
  const x = st || {};
  return { color: SWATCH.includes(x.color) ? x.color : DRAW.color, size: [1, 2, 3, 4].includes(x.size) ? x.size : DRAW.size, dashed: x.dashed === true };
}
// KLineChart overlay styles for a drawing: TradingView's look, a line in the chosen colour, hollow round handles,
// translucent fills, labels on the colour. bg: the chart's background (handle fill).
function drawStyles(st, bg) {
  const { color, size, dashed } = drawStyle(st), fill = alpha(color, 0.08);
  const border = { borderColor: color, borderSize: 1, borderStyle: 'solid' };
  return {
    point: { color: bg, borderColor: color, borderSize: 1.5, radius: 4, activeColor: bg, activeBorderColor: color, activeBorderSize: 2.5, activeRadius: 5 },
    line: { color, size, style: dashed ? 'dashed' : 'solid', dashedValue: [6, 4] },
    rect: { style: 'stroke_fill', color: fill, ...border }, polygon: { style: 'stroke_fill', color: fill, ...border },
    circle: { style: 'stroke_fill', color: fill, ...border }, arc: { color, size },
    text: { color: '#ffffff', backgroundColor: color, borderColor: color, size: 12, family: "'IBM Plex Sans', system-ui, sans-serif", borderRadius: 2, paddingLeft: 6, paddingRight: 6, paddingTop: 3, paddingBottom: 3 },
  };
}

// Stored drawings: [{name, points: [{timestamp, value}], text?, style?}], only known tools with finite points.
function cleanDrawings(list) {
  const names = new Set(TOOLS.map(t => t[0]));
  return (Array.isArray(list) ? list : []).filter(o => o && names.has(o.name) && Array.isArray(o.points) && o.points.length && o.points.length <= 50
    && o.points.every(p => p && Number.isFinite(p.timestamp) && Number.isFinite(p.value)))
    .map(o => ({ name: o.name, points: o.points.map(p => ({ timestamp: p.timestamp, value: p.value })), ...(typeof o.text === 'string' ? { text: o.text.slice(0, 200) } : {}),
      ...(o.style && typeof o.style === 'object' ? { style: drawStyle(o.style) } : {}) }));
}
function loadDrawings(store, code) {
  try { return cleanDrawings(JSON.parse(store.getItem(KEY + code) || '[]')); } catch { return []; }
}
function saveDrawings(store, code, list) {
  try { const x = cleanDrawings(list); if (x.length) store.setItem(KEY + code, JSON.stringify(x)); else store.removeItem(KEY + code); } catch { }
}

// Price decimals as Borsa İstanbul quotes them: two, or more below 1 TL.
function precision(bars) {
  const c = bars.length ? bars[bars.length - 1].close : 1;
  return c >= 1 ? 2 : c >= 0.1 ? 3 : 4;
}

// Dates and large numbers in Turkish. Daily bars are UTC midnights of the session date; intraday bars are real
// times, shown in Istanbul time (UTC+3; Borsa İstanbul trades 09:40-18:10, the same UTC date). The library asks for
// a time (a template with HH) only on intraday intervals.
const TZ_MS = 3 * 36e5;
function formatDate({ timestamp, template, type }) {
  const d = new Date(timestamp), o = { timeZone: 'UTC' };
  if (type === 'xAxis' && /^YYYY$/.test(template)) return d.toLocaleDateString('tr-TR', { ...o, year: 'numeric' });
  if (type === 'xAxis' && /^YYYY-MM$/.test(template)) return d.toLocaleDateString('tr-TR', { ...o, month: 'short', year: 'numeric' });
  const dm = String(d.getUTCDate()).padStart(2, '0') + '.' + String(d.getUTCMonth() + 1).padStart(2, '0');
  // A time only for intraday bars: the library also asks 'HH:mm' for drawing labels on daily bars (UTC midnight).
  if (/HH/.test(template || '') && timestamp % 864e5 !== 0) {
    const l = new Date(timestamp + TZ_MS), hm = String(l.getUTCHours()).padStart(2, '0') + ':' + String(l.getUTCMinutes()).padStart(2, '0');
    return type === 'xAxis' ? hm : dm + '.' + d.getUTCFullYear() + ' ' + hm;
  }
  return type === 'xAxis' ? dm : dm + '.' + d.getUTCFullYear();
}
// The footer's date span: the bars on screen (vr: the library's visible range, {realFrom, realTo} or {from, to}, `to`
// exclusive), clamped to the data; the whole series without a range. Intraday bars of one session show the day and
// the first and last bar time (Istanbul); otherwise first and last day.
function spanText(data, vr) {
  const n = data ? data.length : 0;
  if (!n) return '';
  const f = vr ? (Number.isFinite(vr.realFrom) ? vr.realFrom : vr.from) : 0, t = vr ? (Number.isFinite(vr.realTo) ? vr.realTo : vr.to) : n;
  let a = Math.max(0, Math.floor(Number.isFinite(f) ? f : 0)), b = Math.min(n - 1, Math.ceil(Number.isFinite(t) ? t : n) - 1);
  if (b < a) { a = 0; b = n - 1; }
  const t0 = data[a].timestamp, t1 = data[b].timestamp;
  const day = x => new Date(x).toLocaleDateString('tr-TR', { timeZone: 'UTC' });
  const intra = t0 % 864e5 !== 0 || t1 % 864e5 !== 0;
  if (!intra) return t0 === t1 ? day(t0) : `${day(t0)} – ${day(t1)}`;
  const loc = x => new Date(x + TZ_MS), hm = x => { const l = loc(x); return String(l.getUTCHours()).padStart(2, '0') + ':' + String(l.getUTCMinutes()).padStart(2, '0'); };
  const lday = x => { const l = loc(x); return String(l.getUTCDate()).padStart(2, '0') + '.' + String(l.getUTCMonth() + 1).padStart(2, '0') + '.' + l.getUTCFullYear(); };
  return lday(t0) === lday(t1) ? `${lday(t0)} ${hm(t0)} – ${hm(t1)}` : `${lday(t0)} – ${lday(t1)}`;
}

function formatBigNumber(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  const a = Math.abs(n), f = (x, unit) => x.toLocaleString('tr-TR', { maximumFractionDigits: 2 }) + unit;
  return a >= 1e9 ? f(n / 1e9, ' mr') : a >= 1e6 ? f(n / 1e6, ' mn') : a >= 1e3 ? f(n / 1e3, ' bin') : f(n, '');
}

// Loads the library once (a script tag); resolves with the global or null.
let loading = null;
function loadLib(doc = document) {
  if (typeof klinecharts !== 'undefined') return Promise.resolve(klinecharts);
  if (!loading) loading = new Promise(res => {
    const s = doc.createElement('script');
    s.src = LIB;
    s.onload = () => res(typeof klinecharts !== 'undefined' ? klinecharts : null);
    s.onerror = () => { loading = null; res(null); };
    doc.head.appendChild(s);
  });
  return loading;
}

// Intervals and date ranges, with TradingView's Turkish labels: [key, label, title, group, intraday source, block
// minutes, KLineChart period]. Intraday candles come from intraday/<CODE>.json ('m': 15-minute bars of the last 60
// days, 'h': hourly bars of the last year), the others from the daily bars.
const IVS = [
  ['15m', '15dk', '15 dakikalık mum', 'Dakika', 'm', 15, { type: 'minute', span: 15 }],
  ['30m', '30dk', '30 dakikalık mum', 'Dakika', 'm', 30, { type: 'minute', span: 30 }],
  ['1h', '1sa', 'Saatlik mum', 'Saat', 'h', 60, { type: 'hour', span: 1 }],
  ['2h', '2sa', '2 saatlik mum', 'Saat', 'h', 120, { type: 'hour', span: 2 }],
  ['4h', '4sa', '4 saatlik mum', 'Saat', 'h', 240, { type: 'hour', span: 4 }],
  ['day', 'Gün', 'Günlük mum', 'Gün, hafta, ay', null, 0, { type: 'day', span: 1 }],
  ['week', 'Hft', 'Haftalık mum', 'Gün, hafta, ay', null, 0, { type: 'week', span: 1 }],
  ['month', 'Ay', 'Aylık mum', 'Gün, hafta, ay', null, 0, { type: 'month', span: 1 }],
  ['quarter', '3Ay', '3 aylık mum', 'Gün, hafta, ay', null, 0, { type: 'month', span: 3 }],
  ['year', 'Yıl', 'Yıllık mum', 'Gün, hafta, ay', null, 0, { type: 'year', span: 1 }],
];
const FAV = ['1h', '4h', 'day', 'week', 'month'];   // on the bar; every interval is in its menu
const RANGES = [['1d', '1G', 'Son seans'], ['5d', '5G', 'Son 5 seans'], ['1m', '1A', '1 ay', 30], ['3m', '3A', '3 ay', 91], ['6m', '6A', '6 ay', 182], ['ytd', 'YB', 'Yılbaşından beri'],
  ['1y', '1Y', '1 yıl', 365], ['5y', '5Y', '5 yıl', 1826], ['all', 'Tümü', 'Verinin başından bugüne']];
const RIGHT = 24;   // px left free right of the last candle

// Daily bars -> weekly (weeks start on Monday), monthly, quarterly or yearly candles: first open, highest high, lowest
// low, last close, stamped with the first session of the period. Volume is the sum only when every day has one (a
// missing day would understate it), else left out.
function aggregate(bars, iv) {
  if (!['week', 'month', 'quarter', 'year'].includes(iv)) return bars;
  const key = t => {
    if (iv === 'week') return Math.floor((Math.floor(t / 864e5) + 3) / 7);
    const d = new Date(t), y = d.getUTCFullYear(), m = d.getUTCMonth();
    return iv === 'year' ? y : iv === 'quarter' ? y * 4 + Math.floor(m / 3) : y * 12 + m;
  };
  const out = [];
  let k = null, cur = null, vol = true;
  for (const b of bars) {
    const kk = key(b.timestamp);
    if (kk !== k) {
      if (cur) { if (!vol) delete cur.volume; out.push(cur); }
      k = kk; vol = typeof b.volume === 'number';
      cur = { timestamp: b.timestamp, open: b.open, high: b.high, low: b.low, close: b.close, ...(vol ? { volume: b.volume } : {}) };
    } else {
      cur.high = Math.max(cur.high, b.high); cur.low = Math.min(cur.low, b.low); cur.close = b.close;
      if (vol && typeof b.volume === 'number') cur.volume += b.volume; else vol = false;
    }
  }
  if (cur) { if (!vol) delete cur.volume; out.push(cur); }
  return out;
}

// Intraday bars (intraday/<CODE>.json {t: unix seconds, o, h, l, c, v?}) -> KLineChart bars, checked as toBars does.
// Times are either t (epoch seconds per bar) or t0 (first bar, epoch seconds) with dt (minutes since the previous bar).
// Event marks under the candles: statements first published on KAP (F), splits or bonus issues (B), cash dividend
// notices (T). marks: [{ d: 'YYYY-MM-DD', tm?: 'HH:MM' (Istanbul), k, text }]. A mark goes on the first bar that could
// react to it: a notice at or after 18:00 (continuous trading has ended) counts from the next weekday, as does one on
// a weekend. Daily bars: the first session on or after that day (a holiday moves it on). Intraday bars: the bar
// holding the notice's minute, or the next session's first bar. Weekly, monthly, quarterly and yearly bars: the bar of
// the same calendar period, matched by period whatever day the bar is stamped with (weekly closes carry the week's
// last session, aggregated candles its first). A mark before the first bar or after the last is not shown.
// Returns Map(bar index -> marks).
const MARK_CLOSE = '18:00';
function markDay(m) {
  if (!m || typeof m.d !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(m.d)) return null;
  const tm = typeof m.tm === 'string' && /^\d{2}:\d{2}$/.test(m.tm) ? m.tm : null;
  let day = Date.parse(m.d + 'T00:00:00Z');
  if (!Number.isFinite(day)) return null;
  const at = tm ? Date.parse(`${m.d}T${tm}:00Z`) - TZ_MS : null;
  if (tm && tm >= MARK_CLOSE) day += 864e5;
  while ([0, 6].includes(new Date(day).getUTCDay())) day += 864e5;
  return { day, at: tm && day === Date.parse(m.d + 'T00:00:00Z') ? at : null };
}
const periodKey = (unit, t) => {
  if (unit === 'week') return Math.floor((Math.floor(t / 864e5) + 3) / 7);
  const d = new Date(t), y = d.getUTCFullYear(), mo = d.getUTCMonth();
  return unit === 'year' ? y : unit === 'quarter' ? y * 4 + Math.floor(mo / 3) : y * 12 + mo;
};
function placeMarks(bars, marks) {
  const out = new Map();
  if (!Array.isArray(bars) || bars.length === 0 || !Array.isArray(marks)) return out;
  const ts = bars.map(b => b.timestamp), DAY = 864e5, n = ts.length;
  const gaps = [];
  for (let i = 1; i < n; i++) gaps.push(ts[i] - ts[i - 1]);
  gaps.sort((a, b) => a - b);
  const gap = gaps.length ? gaps[gaps.length >> 1] : DAY;
  const unit = gap < 0.9 * DAY ? 'intra' : gap < 2 * DAY ? 'day' : gap < 10 * DAY ? 'week' : gap < 45 * DAY ? 'month' : gap < 120 * DAY ? 'quarter' : 'year';
  const keys = unit === 'intra' || unit === 'day' ? null : ts.map(t => periodKey(unit, t));
  for (const m of marks) {
    const e = markDay(m);
    if (!e) continue;
    let i = -1;
    if (unit === 'intra') {
      if (e.day < sessionDay(ts[0])) continue;
      if (e.at != null) {
        for (let j = 0; j < n && ts[j] <= e.at; j++) i = j;
        if (i >= 0 && sessionDay(ts[i]) !== e.day) i = -1;
        if (i < 0) i = ts.findIndex(t => t >= e.at);
      } else i = ts.findIndex(t => sessionDay(t) >= e.day);
    } else if (unit === 'day') {
      if (e.day < ts[0] - DAY / 2) continue;
      i = ts.findIndex(t => t >= e.day - DAY / 2);
    } else {
      const k = periodKey(unit, e.day);
      if (k < keys[0] || k > keys[n - 1]) continue;
      i = keys.findIndex(x => x >= k);
    }
    if (i < 0) continue;
    if (!out.has(i)) out.set(i, []);
    out.get(i).push({ k: m.k, text: m.text || '' });
  }
  return out;
}

function intraBars(x) {
  if (!x) return [];
  let ts = null;
  if (Array.isArray(x.t)) ts = x.t.map(v => v * 1000);
  else if (Number.isFinite(x.t0) && Array.isArray(x.dt)) { let t = x.t0 * 1000; ts = [t]; for (const m of x.dt) { t += Number(m) * 6e4; ts.push(t); } }
  if (!ts) return [];
  const out = [];
  for (let i = 0; i < ts.length; i++) {
    const t = ts[i], o = x.o?.[i], h = x.h?.[i], l = x.l?.[i], c = x.c?.[i], v = x.v?.[i];
    if (!Number.isFinite(t) || ![o, h, l, c].every(pos) || h < Math.max(o, c, l) || l > Math.min(o, c)) continue;
    if (out.length && t <= out[out.length - 1].timestamp) continue;
    const bar = { timestamp: t, open: o, high: h, low: l, close: c };
    if (typeof v === 'number' && Number.isFinite(v) && v >= 0) bar.volume = v;
    out.push(bar);
  }
  return out;
}

// Session minute of a bar in Istanbul time, and its session day (UTC midnight ms).
const localMin = t => { const l = new Date(t + TZ_MS); return l.getUTCHours() * 60 + l.getUTCMinutes(); };
const sessionDay = t => Math.floor((t + TZ_MS) / 864e5) * 864e5;
// Intraday bars -> candles of `min` minutes counted from `anchor` (minute of the day: 570 = 09:30, where Yahoo's
// hourly bars start, 600 = 10:00 for the 15-minute ones). Bars before the anchor (the opening session) join the
// first candle and the closing-auction bar (18:00) the last. Yahoo has the 18:00 bar only for its latest session, so
// on earlier days the last candle ends at the continuous session's last trade, not the official close.
// Yahoo gives no volume for a bar that holds only an auction (its `barMin` minutes end by 10:00, or it starts at
// 18:00): those are left out of the sum, so the volume is the continuous session's. Any other bar without a volume
// (Yahoo's hourly 09:30 bar, which also holds trading from 10:00) leaves the candle without one.
function groupIntra(bars, min, anchor, barMin = min) {
  const maxIdx = Math.max(0, Math.round((1080 - anchor) / min) - 1), out = [];
  let key = null, cur = null, vol = true, seen = false;
  const done = () => { if (cur) { if (!vol || !seen) delete cur.volume; out.push(cur); } };
  for (const b of bars) {
    const m = localMin(b.timestamp), day = sessionDay(b.timestamp);
    const idx = Math.min(maxIdx, Math.max(0, Math.floor((m - anchor) / min))), k = day + ':' + idx;
    const auction = m + barMin <= 600 || m >= 1080, hasV = typeof b.volume === 'number';
    if (k !== key) {
      done();
      key = k; vol = true; seen = false;
      cur = { timestamp: day + (anchor + idx * min) * 6e4 - TZ_MS, open: b.open, high: b.high, low: b.low, close: b.close, volume: 0 };
    } else { cur.high = Math.max(cur.high, b.high); cur.low = Math.min(cur.low, b.low); cur.close = b.close; }
    if (hasV) { cur.volume += b.volume; seen = true; } else if (!auction) vol = false;
  }
  done();
  return out;
}

// First timestamp a range shows. last: the last bar's time; bars: the shown candles (for the session ranges).
// 'all' shows everything.
function rangeStart(last, id, bars) {
  if (id === '1d' || id === '5d') {
    const want = id === '1d' ? 1 : 5, list = bars || [];
    let n = 0, day = null, from = last;
    for (let i = list.length - 1; i >= 0; i--) {
      const d = sessionDay(list[i].timestamp);
      if (d !== day) { if (++n > want) break; day = d; }
      from = list[i].timestamp;
    }
    return from;
  }
  if (id === 'ytd') return Date.UTC(new Date(last).getUTCFullYear(), 0, 1);
  const r = RANGES.find(x => x[0] === id);
  return r && r[3] ? last - r[3] * 864e5 : -Infinity;
}

// The interval a range opens with, as TradingView does: intraday candles for the short ranges when the share has them
// (have: {m, h}), daily up to a year, weekly for five years; for the whole history the finest interval whose candles
// are still at least 2 px wide on a plot `width` px wide.
function rangeInterval(id, bars, width, have = {}) {
  const pick = { '1d': ['15m', '1h'], '5d': ['30m', '1h'], '1m': ['1h', '30m'], '3m': ['2h'], '6m': ['4h'] }[id];
  if (pick) for (const k of pick) { const d = IVS.find(x => x[0] === k); if (have[d[4]]) return k; }
  if (id === '5y') return 'week';
  if (id !== 'all') return 'day';
  for (const iv of ['day', 'week']) if (aggregate(bars, iv).length * 2 <= width) return iv;
  return 'month';
}

// Prices the Turkish way: "1234.5" -> "1.234,5" (KLineChart passes its formatted number string through this).
function trNumber(str) {
  const s = String(str), m = /^(-?)(\d+)(?:\.(\d+))?(.*)$/.exec(s);
  if (!m) return s;
  return m[1] + m[2].replace(/\B(?=(\d{3})+(?!\d))/g, '.') + (m[3] !== undefined ? ',' + m[3] : '') + m[4];
}

// The site's rise and fall colours (TradingView's defaults when a page gives none); the legend shows open, high, low, close
// and the change from the previous close, coloured by the candle.
const TV = { up: '#089981', down: '#f23645' };
// area: false for candles, true or the change over the shown range for a line (coloured by its sign).
function styles(c, area = false, title = '') {
  const up = c.up || TV.up, down = c.down || TV.down, line = area > 0 && area !== true ? up : area < 0 ? down : c.accent || c.muted;
  const axis = { axisLine: { color: c.line }, tickLine: { show: false }, tickText: { color: c.muted, size: 11 } };
  const legend = ({ current }) => {
    const col = area !== false ? c.ink || c.muted : current.close >= current.open ? up : down;
    const v = t => ({ text: t, color: col });
    return area !== false ? [{ title: 'K ', value: v('{close}') }, { title: '', value: '{change}' }]
      : [{ title: 'A ', value: v('{open}') }, { title: 'Y ', value: v('{high}') }, { title: 'D ', value: v('{low}') }, { title: 'K ', value: v('{close}') }, { title: '', value: '{change}' }];
  };
  const crossText = { backgroundColor: c.ink || '#131722', borderColor: c.ink || '#131722', color: c.bg || '#fff', size: 11 };
  return {
    grid: { horizontal: { color: alpha(c.grid, 0.6) || c.grid, style: 'solid' }, vertical: { color: alpha(c.grid, 0.6) || c.grid, style: 'solid' } },
    candle: {
      type: area !== false ? 'area' : 'candle_solid',
      area: { lineSize: 2, lineColor: line, value: 'close', backgroundColor: [{ offset: 0, color: alpha(line, 0.02) }, { offset: 1, color: alpha(line, 0.22) }] },
      bar: { upColor: up, downColor: down, noChangeColor: c.muted, upBorderColor: up, downBorderColor: down, noChangeBorderColor: c.muted, upWickColor: up, downWickColor: down, noChangeWickColor: c.muted },
      priceMark: { high: { show: false }, low: { show: false }, last: { upColor: up, downColor: down, noChangeColor: c.muted, line: { style: 'dashed', dashedValue: [2, 2] }, text: { size: 11 } } },
      tooltip: { showRule: 'always', showType: 'standard', title: { show: true, template: title, color: c.ink || c.muted, size: 13, weight: '600' },
        legend: { template: legend, color: c.muted, size: 12, defaultValue: '—' } },
    },
    indicator: { tooltip: { showRule: 'always', title: { color: c.muted, size: 11 }, legend: { color: c.muted, size: 11, defaultValue: '—' } },
      bars: [{ upColor: alpha(up, 0.5), downColor: alpha(down, 0.5), noChangeColor: alpha(c.muted, 0.5) }] },
    xAxis: axis, yAxis: axis,
    separator: { color: c.line, size: 1 },
    crosshair: { horizontal: { line: { color: c.muted, style: 'dashed', dashedValue: [4, 4] }, text: crossText },
      vertical: { line: { color: c.muted, style: 'dashed', dashedValue: [4, 4] }, text: crossText } },
  };
}

// Small line icons for the drawing bar (24 px grid, stroke = currentColor).
const ICON = {
  cursor: 'M6 3l12 9-6 1 3 6-2 1-3-6-4 4z',
  segment: 'M5 19L19 5M5 19m-1.5 0a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0M19 5m-1.5 0a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0',
  rayLine: 'M5 19L21 3M5 19m-1.5 0a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0',
  straightLine: 'M2 22L22 2',
  horizontalStraightLine: 'M2 12h20',
  horizontalRayLine: 'M6 12h16M6 12m-1.5 0a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0',
  verticalStraightLine: 'M12 2v20',
  parallelStraightLine: 'M3 15L15 3M9 21L21 9',
  priceChannelLine: 'M3 12L12 3M7 16L16 7M11 20L20 11',
  fibonacciLine: 'M3 4h18M3 9h18M3 14h18M3 20h18',
  priceLine: 'M3 12h11l4-4h3v8h-3l-4-4',
  simpleAnnotation: 'M5 5h14M12 5v14',
  brush: 'M3 17c3-6 5 2 8-4s5-2 7-6M18 7l3-3',
  magnet: 'M6 3v8a6 6 0 0 0 12 0V3M6 7h4M14 7h4',
  trash: 'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14',
  pencil: 'M4 20l4-1L19 8l-3-3L5 16zM14 7l3 3',
  dash: 'M3 12h4M10 12h4M17 12h4',
  caret: 'M7 10l5 5 5-5',
  full: 'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5',
};
const svg = d => `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`;

// Builds the chart into box. opts: {code, bars (daily OHLC, KLineChart form), line (weekly close bars, used when there
// are no daily bars), intraday() (-> Promise of intraday/<CODE>.json or null), note, lineNote, start: {range, iv},
// colors(): {up, down, line, grid, muted, accent, ink, bg}, store, onChange({range, iv})}. The older form {series: [{id, bars, area}]} is still read: the first non-area series
// gives the daily bars, an area series the line. Drawings are kept per share in this browser (KEY + code), the same
// across intervals. Returns {theme(), dispose(), chart, state()} or null when the library did not load.
async function mount(box, opts) {
  const { code, store } = opts;
  const legacy = opts.series || [];
  const daily = (opts.bars || legacy.find(x => !x.area)?.bars || []).filter(Boolean);
  const weekly = opts.line || legacy.find(x => x.area)?.bars || [];
  const candles = daily.length > 1, area = !candles;
  const base = candles ? daily : weekly;
  if (base.length < 2) { box.innerHTML = '<p class="note">Grafik için yeterli fiyat yok.</p>'; return null; }
  // The intraday file is read with the library (one more small request), so the intervals it allows are known first.
  const [lib, intra] = await Promise.all([loadLib(), candles && opts.intraday ? Promise.resolve().then(opts.intraday).catch(() => null) : null]);
  if (!lib) { box.innerHTML = '<p class="note">Grafik kütüphanesi yüklenemedi.</p>'; return null; }
  const note = candles ? (opts.note || legacy.find(x => !x.area)?.note || '') : (opts.lineNote || legacy.find(x => x.area)?.note || '');
  // A series whose last bar is more than a week behind the daily bars (a file carried over while the share was
  // halted or Yahoo skipped it) is not offered: 1G / 5G would otherwise open on an old session.
  const fresh = b => b.length > 1 && b[b.length - 1].timestamp >= base[base.length - 1].timestamp - 7 * 864e5;
  const src = { m: intraBars(intra?.m), h: intraBars(intra?.h) };
  for (const k of ['m', 'h']) if (!fresh(src[k])) src[k] = [];
  const have = { m: src.m.length > 1, h: src.h.length > 1 };
  const ivDef = k => IVS.find(x => x[0] === k);
  const usable = k => { const d = ivDef(k); return !!d && (area ? k === 'week' : !d[4] || have[d[4]]); };
  const series = k => { const d = ivDef(k); return d[4] ? groupIntra(src[d[4]], d[5], d[4] === 'h' ? 570 : 600, d[4] === 'h' ? 60 : 15) : aggregate(base, k); };
  let range = RANGES.some(r => r[0] === opts.start?.range) ? opts.start.range : 'all';
  if ((range === '1d' || range === '5d') && !have.m && !have.h) range = 'all';
  // No saved scale: a whole history that grew more than 20-fold (TL inflation) opens on the log scale, so early years
  // are not a flat line; a saved choice, 'normal' included, wins.
  const grew = () => { const c = base.map(x => x.close); return Math.max(...c) / Math.min(...c) >= 20; };
  let scale = ['percentage', 'logarithm', 'normal'].includes(opts.start?.scale) ? opts.start.scale : range === 'all' && grew() ? 'logarithm' : 'normal';
  let iv = area ? 'week' : (usable(opts.start?.iv) ? opts.start.iv : null);

  box.innerHTML = '';
  const wrap = document.createElement('div'); wrap.className = 'pc';
  const top = document.createElement('div'); top.className = 'pc-top';
  const body = document.createElement('div'); body.className = 'pc-body';
  const draw = document.createElement('div'); draw.className = 'pc-draw'; draw.setAttribute('role', 'toolbar'); draw.setAttribute('aria-label', 'Çizim araçları'); draw.setAttribute('aria-orientation', 'vertical');
  const host = document.createElement('div'); host.className = 'pc-chart';
  const bot = document.createElement('div'); bot.className = 'pc-bot'; bot.setAttribute('role', 'group'); bot.setAttribute('aria-label', 'Tarih aralığı');
  const foot = document.createElement('p'); foot.className = 'note pc-foot';
  const btn = (html, data, title, cls = '') => { const b = document.createElement('button'); b.type = 'button'; b.innerHTML = html; Object.assign(b.dataset, data); if (title) { b.title = title; b.setAttribute('aria-label', title); } if (cls) b.className = cls; return b; };

  const sym = document.createElement('span'); sym.className = 'pc-sym'; sym.innerHTML = `<b></b><small>BIST</small>`; sym.querySelector('b').textContent = code;
  // Intervals: the favourites on the bar (hidden on a phone) and all of them in a menu, as TradingView lists them.
  const ivBtn = k => {
    const [, t, l, , from] = ivDef(k), b = btn(t, { iv: k }, l);
    if (!usable(k)) { b.disabled = true; b.title = area ? 'Bu hissenin günlük verisi yok; haftalık kapanış çizgisi' : `${l}: bu hisse için gün içi veri yok`; b.setAttribute('aria-label', b.title); }
    return b;
  };
  const ivg = document.createElement('div'); ivg.className = 'pc-iv'; ivg.setAttribute('role', 'group'); ivg.setAttribute('aria-label', 'Mum aralığı');
  ivg.append(...FAV.map(ivBtn));
  const ivm = document.createElement('details'); ivm.className = 'pc-ivm'; ivm.setAttribute('aria-label', 'Tüm mum aralıkları');
  ivm.innerHTML = `<summary title="Mum aralığı" aria-label="Mum aralığı"><span class="pc-ivc"></span>${svg(ICON.caret)}</summary>`;
  const ivl = document.createElement('div'); ivl.className = 'pc-menu pc-ivl';
  for (const g of [...new Set(IVS.map(x => x[3]))]) {
    const h = document.createElement('p'); h.className = 'pc-mh'; h.textContent = g; ivl.append(h);
    for (const d of IVS.filter(x => x[3] === g)) { const b = ivBtn(d[0]); b.textContent = d[2]; ivl.append(b); }
  }
  ivm.append(ivl);
  const ind = document.createElement('details'); ind.className = 'pc-ind'; ind.setAttribute('aria-label', 'Göstergeler');
  ind.innerHTML = '<summary title="Göstergeler" aria-label="Göstergeler"><span aria-hidden="true">ƒx</span><span class="pc-indt"> Göstergeler</span><span class="pc-indn"></span></summary>';
  const menu = document.createElement('div'); menu.className = 'pc-menu';
  const sect = t => { const h = document.createElement('p'); h.className = 'pc-mh'; h.textContent = t; return h; };
  const DEFS = indDefs(), MI = typeof window !== 'undefined' ? window.MercekInd : null;
  const hasVol = base.some(b => typeof b.volume === 'number');
  // Grouped like TradingView's indicator list; an indicator that needs highs and lows or volume is off on a close-only line.
  for (const cat of [...new Set(DEFS.map(d => d.cat))]) {
    menu.append(sect(cat));
    for (const d of DEFS.filter(x => x.cat === cat)) {
      const b = btn(d.name, { ind: d.k });
      const why = d.needs === 'hl' && area ? 'Haftalık kapanış çizgisinde en yüksek ve en düşük yok' : d.needs === 'v' && (area || !hasVol) ? 'Bu seride hacim yok' : '';
      if (why) { b.disabled = true; b.title = why; }
      menu.append(b);
    }
  }
  ind.append(menu);
  const gap = document.createElement('span'); gap.className = 'pc-gap';
  const fs = btn(svg(ICON.full), { fs: '1' }, 'Tam ekran', 'pc-fs');
  // On a phone the drawing bar opens from this button, so the chart keeps its width (TradingView's mobile layout).
  const drawt = btn(svg(ICON.pencil), { drawt: '1' }, 'Çizim araçları', 'pc-drawt');
  drawt.setAttribute('aria-pressed', 'false');
  top.append(sym, ivg, ivm, ind, gap, drawt, fs);

  draw.append(btn(svg(ICON.cursor), { tool: '' }, 'İmleç'), ...TOOLS.map(([k, t]) => btn(svg(ICON[k] || ICON.segment), { tool: k }, t)),
    btn(svg(ICON.magnet), { magnet: '1' }, 'Mıknatıs: çizim noktalarını mum fiyatına yapıştırır'), btn(svg(ICON.trash), { clear: '1' }, 'Çizimleri sil', 'pc-clear'));
  bot.append(...RANGES.map(([k, t, l]) => { const b = btn(t, { range: k }, l); if ((k === '1d' || k === '5d') && !have.m && !have.h) { b.disabled = true; b.title = `${l}: bu hisse için gün içi veri yok`; b.setAttribute('aria-label', b.title); } return b; }));
  const info = document.createElement('span'); info.className = 'pc-info';
  // Price scale, as on TradingView's bottom right: percent from the first visible bar, or logarithmic (long histories).
  const scales = [['percentage', '%', 'Yüzde ölçek: ilk görünen muma göre değişim'], ['logarithm', 'log', 'Logaritmik ölçek: uzun dönemde yüzde hareketler eşit boyda görünür']].map(([k, t, l]) => btn(t, { scale: k }, l, 'pc-scale'));
  bot.append(info, ...scales);
  // Edit bar of the selected drawing: colour, width, dashed, delete.
  const ed = document.createElement('div'); ed.className = 'pc-ed'; ed.hidden = true; ed.setAttribute('role', 'toolbar'); ed.setAttribute('aria-label', 'Seçili çizim');
  // Compact, as on TradingView: one colour button opens the palette, so the bar stays narrow on a phone.
  const swatches = document.createElement('div'); swatches.className = 'pc-pal'; swatches.hidden = true;
  swatches.append(...SWATCH.map((c, i) => { const b = btn('', { color: c }, ['Mavi', 'Kırmızı', 'Yeşil', 'Turuncu', 'Mor', 'Gri'][i], 'pc-sw'); b.style.setProperty('--sw', c); return b; }));
  const colorBtn = btn('<i></i>', { palette: '1' }, 'Çizim rengi', 'pc-cl'); colorBtn.setAttribute('aria-expanded', 'false');
  ed.append(swatches, colorBtn, btn('2 px', { width: '1' }, 'Çizgi kalınlığı', 'pc-w'), btn(svg(ICON.dash), { dash: '1' }, 'Kesikli çizgi'), btn(svg(ICON.trash), { del: '1' }, 'Çizimi sil'));
  const palette = open => { swatches.hidden = !open; colorBtn.setAttribute('aria-expanded', String(open)); };
  body.append(draw, host, ed);
  wrap.append(top, body, bot);
  box.append(wrap, foot);

  lib.registerLocale('tr-TR', TR);
  const titleText = () => `${code} · ${area ? 'Haftalık kapanış' : ivDef(iv)?.[2] || ''}`;
  const chart = lib.init(host, { locale: 'tr-TR', timezone: 'Europe/Istanbul', styles: styles(opts.colors(), area, ''), formatter: { formatDate, formatBigNumber },
    thousandsSeparator: { sign: '.', format: trNumber } });
  try { chart.subscribeAction('onVisibleRangeChange', () => { try { queueSpan(); } catch { } }); } catch { }
  // The library makes its canvas holder focusable with tabindex="1", which jumps the page's tab order (WCAG 2.4.3);
  // 0 keeps it reachable by keyboard in document order. It also had no name and its inline outline hid the page's
  // focus ring: named here, and the inline outline is dropped so :focus-visible shows.
  host.querySelectorAll('[tabindex]').forEach(el => {
    if (el.tabIndex > 0) el.tabIndex = 0;
    el.style.removeProperty('outline');
    if (!el.getAttribute('aria-label')) { el.setAttribute('role', 'img'); el.setAttribute('aria-label', `${opts.code || ''} fiyat grafiği; açıklaması grafiğin altında`.trim()); }
  });
  let data = base;
  // Price scale of the candle pane (KLineChart 10: the y axis is replaced by name; setPaneOptions no longer sets it).
  const axisName = name => { if (chart.overrideYAxis) chart.overrideYAxis({ paneId: 'candle_pane', name }); else chart.setPaneOptions?.({ id: 'candle_pane', axis: { name } }); };
  chart.setDataLoader({ getBars: ({ type, callback }) => { callback(type === 'init' ? data : [], false); if (type === 'init') setTimeout(() => { if (scale !== 'normal') axisName(scale); fit(); }, 0); } });
  chart.setOffsetRightDistance(RIGHT);
  chart.setSymbol({ ticker: code, pricePrecision: precision(base), volumePrecision: 0 });
  // The chosen range fills the plot: bar width = plot width / bars in the range, then the chart is scrolled to the latest
  // candle, so the first bar of the range sits at the left edge ('Tümü': the first bar of the data).
  const plotW = () => { const s = chart.getSize && chart.getSize('candle_pane', 'main'); return (s && s.width > 50 ? s.width : (host.clientWidth || 600) - 64) - RIGHT; };
  // The line's colour: up or down over the chosen range (hoisted with fit; false for candles).
  function tone() {
    if (!area) return false;
    if (!data?.length) return true;
    const from = rangeStart(data[data.length - 1].timestamp, range, data), first = data.find(b => b.timestamp >= from);
    return first ? data[data.length - 1].close - first.close : true;
  }
  function fit() {
    const from = rangeStart(data[data.length - 1].timestamp, range, data), n = Math.max(2, data.filter(b => b.timestamp >= from).length);
    if (area) chart.setStyles(styles(opts.colors(), tone(), titleText()));
    chart.setBarSpace(Math.max(1, Math.min(50, plotW() / n)));
    chart.scrollToRealTime();
  }

  // Volume bars in the candle's colour at half strength, titled in Turkish (the library's own title is "VOLUME: ").
  const volume = () => {
    const fig = [{ key: 'volume', title: '', type: 'bar', baseValue: 0,
      styles: ({ data }) => { const x = data.current; return { color: alpha(!x || x.close === x.open ? opts.colors().muted : x.close > x.open ? pal().up : pal().down, 0.5) }; } }];
    // A day without a volume stays without one (the library would count it as 0).
    return { shortName: 'Hacim', calcParams: [], figures: fig, regenerateFigures: () => fig,
      calc: list => list.map(x => ({ open: x.open, close: x.close, ...(typeof x.volume === 'number' ? { volume: x.volume } : {}) })) };
  };
  const panes = {}, on = new Set();
  const pal = () => { const c = opts.colors(); return { up: c.up || TV.up, down: c.down || TV.down, muted: c.muted, ink: c.ink || c.muted, accent: c.accent || c.muted }; };
  if (MI) MI.register(lib, pal);
  // Event marks (placeMarks): a price-pane indicator without lines, so stored drawings and the indicator menu are untouched.
  let markData = null;
  const marks = Array.isArray(opts.marks) ? opts.marks.filter(m => m && MARK_KIND[m.k]) : [];
  if (marks.length && lib.registerIndicator) {
    if (!MARKS_ON.has(lib)) {
      MARKS_ON.add(lib);
      lib.registerIndicator({ name: 'MERCEK_MARKS', shortName: 'Olay', figures: [], calcParams: [], series: 'price',
        calc: (list, ind) => { const at = placeMarks(list, ind.extendData?.marks || []); return list.map((_, i) => ({ m: at.get(i) || null })); },
        createTooltipDataSource: ({ indicator, crosshair }) => {
          const m = indicator.result?.[crosshair?.dataIndex]?.m, c = indicator.extendData?.ink || '#888';
          return { name: '', calcParamsText: '', features: [], legends: m ? m.map(x => ({ title: { text: MARK_KIND[x.k] + ': ', color: c }, value: { text: x.text, color: c } })) : [] };
        },
        draw: ({ ctx, chart: ch, indicator, bounding, xAxis }) => {
          const res = indicator.result || [], vr = ch.getVisibleRange ? ch.getVisibleRange() : { from: 0, to: res.length };
          const e = indicator.extendData || {}, S = 13;
          ctx.save(); ctx.setLineDash([]); ctx.globalAlpha = 1; ctx.font = '600 9px "IBM Plex Mono", monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
          for (let i = Math.max(0, vr.from); i < Math.min(res.length, vr.to); i++) {
            const m = res[i]?.m; if (!m) continue;
            const x = Math.round(xAxis.convertToPixel(i));
            m.forEach((it, j) => {
              const y = bounding.height - 8 - S - j * (S + 2), col = it.k === 'F' ? e.accent : it.k === 'B' ? e.ink : e.muted;
              ctx.fillStyle = e.bg; ctx.fillRect(x - S / 2, y, S, S);
              ctx.strokeStyle = col; ctx.lineWidth = 1; ctx.strokeRect(x - S / 2 + 0.5, y + 0.5, S - 1, S - 1);
              ctx.fillStyle = col; ctx.fillText(it.k, x, y + S / 2 + 0.5);
            });
          }
          ctx.restore();
          return false;
        } });
    }
    markData = () => { const c = opts.colors(); return { marks, accent: c.accent || c.muted, ink: c.ink || c.muted, muted: c.muted, bg: c.bg || '#ffffff' }; };
    try { chart.createIndicator({ name: 'MERCEK_MARKS', paneId: 'candle_pane', extendData: markData() }, true); } catch { }
    // Room under the lowest price for the marks, so they do not sit on the line.
    try { chart.setPaneOptions({ id: 'candle_pane', axis: { gap: { bottom: 30 } } }); } catch { }
    wrap.dataset.marks = String(marks.length);
  }
  const lineStyles = k => { const l = MI && MI.LINES[k]; return l ? { lines: l.map(x => ({ color: x === 'up' ? pal().up : x === 'down' ? pal().down : x })) } : undefined; };
  const setInd = (k, want) => {
    const d = DEFS.find(x => x.k === k);
    if (!d) return;
    const main = !!d.main;
    if (want) {
      // Volume as TradingView draws it: bars only, no moving averages on it. Built-in oscillators get their dashed
      // reference levels (RSI 30/70, CCI ±100) drawn by indicators.js.
      // Oscillators read with two decimals (KLineChart's own default is four); RSI's one line is titled "RSI", not "RSI1".
      // MACD, AO, ATR and the squeeze are in price units: four decimals on shares under 20 TL so small values still read.
      const osc = d.kind === 'builtin' && !main && k !== 'VOL' && k !== 'OBV';
      const priceUnits = ['MACD', 'AO', 'ATR', 'SQZ'].includes(k), last = base.length ? base[base.length - 1].close : null;
      const extra = { ...(d.params ? { calcParams: d.params } : {}), ...(lineStyles(k) ? { styles: lineStyles(k) } : {}),
        ...(osc || priceUnits ? { precision: priceUnits && last !== null && last < 20 ? 4 : 2 } : {}),
        // OBV with a missing volume left empty, not counted as 0 (indicators.js obv), and without the extra MAOBV line.
        ...(k === 'OBV' && MI ? { calcParams: [], precision: 0, shouldFormatBigNumber: true, figures: MI.OBV_FIG, regenerateFigures: () => MI.OBV_FIG, calc: list => MI.obv(list) } : {}),
        ...(k === 'MACD' && MI ? { figures: MI.macdFig(pal().up, pal().down), regenerateFigures: () => MI.macdFig(pal().up, pal().down), calc: (list, ind) => MI.macd(list, ind.calcParams) } : {}),
        ...(k === 'SAR' && MI ? { calc: (list, ind) => MI.sar(list, ind.calcParams) } : {}),
        ...(k === 'RSI' ? { regenerateFigures: () => [{ key: 'rsi1', title: 'RSI: ', type: 'line' }], figures: [{ key: 'rsi1', title: 'RSI: ', type: 'line' }] } : {}),
        ...(k === 'BENCH' ? { extendData: { line: relativeLine(data, opts.bench, opts.benchKey || 'XU100') } } : {}),
        ...(d.kind === 'builtin' && MI && MI.LEVELS[k] ? { draw: ({ ctx, bounding, yAxis }) => { MI.levels(ctx, MI.LEVELS[k], bounding, yAxis, pal()); return false; } } : {}) };
      const id = main ? chart.createIndicator({ name: k, paneId: 'candle_pane', ...extra }, true)
        : chart.createIndicator({ name: k, paneId: 'pane_' + k, ...extra, ...(k === 'VOL' ? volume() : {}) });
      if (id) { panes[k] = id; on.add(k); if (!main && chart.setPaneOptions) chart.setPaneOptions({ id: 'pane_' + k, height: k === 'VOL' ? 80 : 110 }); }
    } else { chart.removeIndicator({ id: panes[k] }); delete panes[k]; on.delete(k); }
    for (const b of menu.querySelectorAll('button[data-ind]')) b.setAttribute('aria-pressed', String(on.has(b.dataset.ind)));
    ind.querySelector('.pc-indn').textContent = on.size ? ` (${on.size})` : '';
    ind.querySelector('summary').setAttribute('aria-label', on.size ? `Göstergeler, ${on.size} açık` : 'Göstergeler');
    // Each lower pane after the first adds height, as TradingView does, so the candles keep their room.
    const subs = DEFS.filter(x => !x.main && on.has(x.k)).length;
    wrap.style.setProperty('--pc-extra', Math.max(0, subs - 1) * 100 + 'px');
    notesFor();
  };
  // Usage notes of the indicators that are on, below the chart (indicators.js HELP; also on the education page).
  const notes = document.createElement('details'); notes.className = 'pc-notes'; notes.open = true;
  const notesFor = () => {
    const list = DEFS.filter(d => on.has(d.k) && MI && MI.HELP[d.k]);
    notes.hidden = !list.length;
    notes.replaceChildren();
    if (!list.length) return;
    const sum = document.createElement('summary'); sum.textContent = `Açık göstergelerin kullanım notu (${list.length})`;
    notes.append(sum);
    const el = (tag, cls, text) => { const x = document.createElement(tag); if (cls) x.className = cls; if (text !== undefined) x.textContent = text; return x; };
    const grid = el('div', 'pc-ngrid');
    for (const d of list) {
      const h = MI.HELP[d.k], art = el('article', 'pc-note');
      const t = el('h4', '', d.name); if (d.params) t.append(el('small', '', ` (${d.params.join(', ')})`));
      art.append(t);
      for (const [lab, txt] of [['Ne gösterir', h.what], ['Nasıl okunur', h.read], ['Dikkat', h.watch]]) { const p = el('p'); p.append(el('b', '', lab + ': '), document.createTextNode(txt)); art.append(p); }
      const src = el('p', 'pc-src', 'Kaynak: ' + h.src + ' '); const a = el('a', '', 'Eğitim sayfasında ↗'); a.href = 'egitim.html#g-' + d.k; src.append(a); art.append(src);
      grid.append(art);
    }
    notes.append(grid, el('p', 'pc-src', 'Göstergeler geçmiş fiyattan hesaplanır, geleceği bilmez ve tek başına al-sat kararı için yeterli değildir; yatırım tavsiyesi değildir.'));
  };
  let indWanted = DEFAULT;
  try { const v = JSON.parse(store.getItem('mercek.gostergeler') || 'null'); if (Array.isArray(v)) indWanted = v.filter(k => DEFS.some(d => d.k === k)); } catch { }
  box.insertBefore(notes, foot);
  for (const k of indWanted) { const b = menu.querySelector(`button[data-ind="${k}"]`); if (b && !b.disabled) setInd(k, true); }
  notesFor();

  let loading = false, magnet = false;   // drawings removed while the data reloads are not saved as deletions
  // Each drawing keeps its own colour, width and dash (by overlay id); a new drawing takes the last style chosen.
  const styleOf = new Map(), bgc = () => opts.colors().bg || '#ffffff';
  let pen = DRAW, sel = null;
  try { pen = drawStyle(JSON.parse(store.getItem('mercek.cizimstil') || 'null')); } catch { }
  const save = () => { if (!loading) saveDrawings(store, code, chart.getOverlays().map(o => ({ name: o.name, points: o.points, text: o.extendData, style: styleOf.get(o.id) }))); };
  const tool = name => { for (const b of draw.querySelectorAll('button[data-tool]')) b.setAttribute('aria-pressed', String(b.dataset.tool === name)); };
  const select = id => {
    sel = id; ed.hidden = !id;
    if (!id) { palette(false); return; }
    const st = drawStyle(styleOf.get(id));
    colorBtn.style.setProperty('--sw', st.color);
    for (const b of ed.querySelectorAll('button[data-color]')) b.setAttribute('aria-pressed', String(b.dataset.color === st.color));
    const w = ed.querySelector('.pc-w'); w.textContent = st.size + ' px'; w.title = `Çizgi kalınlığı: ${st.size} px (1–4 arası değiştirir)`; w.setAttribute('aria-label', w.title);
    ed.querySelector('button[data-dash]').setAttribute('aria-pressed', String(st.dashed));
  };
  const hooks = { onDrawEnd: () => { save(); count(); tool(''); }, onPressedMoveEnd: () => save(),
    onRemoved: e => { const id = e?.overlay?.id; styleOf.delete(id); if (id && id === sel) select(null); save(); count(); },
    onSelected: e => select(e?.overlay?.id || null), onDeselected: e => { if (!e?.overlay || e.overlay.id === sel) select(null); } };
  const add = (d, extra = {}) => {
    const st = drawStyle(d.style || pen);
    const id = chart.createOverlay({ name: d.name, ...(d.points ? { points: d.points } : {}), mode: magnet ? 'weak_magnet' : 'normal', styles: drawStyles(st, bgc()), ...(d.text ? { extendData: d.text } : {}), ...hooks, ...extra });
    if (id) styleOf.set(id, st);
    return id;
  };
  const restyle = (id, change) => {
    const st = drawStyle({ ...drawStyle(styleOf.get(id)), ...change });
    styleOf.set(id, st); pen = st;
    try { store.setItem('mercek.cizimstil', JSON.stringify(st)); } catch { }
    chart.overrideOverlay({ id, styles: drawStyles(st, bgc()) });
    select(id); save();
  };
  const day = t => new Date(t).toLocaleDateString('tr-TR', { timeZone: 'UTC' });
  const touch = typeof window !== 'undefined' && window.matchMedia && window.matchMedia('(pointer: coarse)').matches;
  // Footer span follows scrolling and zooming (one update per frame).
  let spanQueued = false;
  const showSpan = () => { let vr = null; try { vr = chart.getVisibleRange(); } catch { } info.textContent = spanText(data, vr); };
  const queueSpan = () => { if (spanQueued) return; spanQueued = true; (typeof requestAnimationFrame === 'function' ? requestAnimationFrame : f => setTimeout(f, 16))(() => { spanQueued = false; showSpan(); }); };
  function count() {
    const n = chart.getOverlays().length, d = ivDef(iv), first = data[0].timestamp, end = data[data.length - 1].timestamp;
    showSpan();
    const how = touch ? 'Araç için kalem düğmesine dokunun, sonra grafikte noktalara dokunun. Çizime dokunup renk ve kalınlığını değiştirin. Parmakla kaydırın, iki parmakla yakınlaşın; bir muma basılı tutunca değerleri görünür.'
      : 'Soldan araç seçip grafiğe tıklayın; çizime tıklayıp rengini, kalınlığını değiştirin, sürükleyerek taşıyın, sağ tıkla silin. Fareyle yakınlaşın, sürükleyerek kaydırın.';
    const what = d[4] ? `${data.length} ${d[2].toLowerCase()} (Türkiye saati), ${day(first)} – ${day(end)}. Gün içi çubuklar Yahoo Finance’tan${intra?.[d[4]]?.d || intra?.date ? ', ' + day(Date.parse(intra[d[4]]?.d || intra.date)) + ' seansına kadar' : ''}; 15 dakikalık çubuklar son 60 günü, saatlik çubuklar son yılı kapsar. Kapanış seansı çubuğu yalnızca son gün için var; önceki günlerin son mumu sürekli işlemin son fiyatıyla biter, resmi kapanıştan biraz farklı olabilir. Hacim sürekli işlem hacmidir; açılış ve kapanış seansınınki dahil değil, Yahoo’nun ilk saatlik çubuğunda hacim yok.`
      : `${base.length} ${candles ? 'günlük mum' : 'haftalık kapanış'}, ${day(base[0].timestamp)} – ${day(base[base.length - 1].timestamp)}.`;
    const ml = marks.length ? ` Alttaki işaretler (KAP tarihleri): ${[...new Set(marks.map(m => m.k))].sort().map(k => `${k} ${MARK_KIND[k].toLowerCase()}`).join(', ')}; 18.00’den sonraki ya da hafta sonu bildirimi sonraki seansta gösterilir, üzerine gelince ayrıntı görünür.` : '';
    foot.textContent = `${what}${ml} ${how} ${n ? n + ' çizim bu tarayıcıda saklanıyor.' : 'Çizimler yalnızca bu tarayıcıda saklanır.'} ${d[4] ? '' : note}`.trim();
  }
  function load() {
    loading = true;
    chart.removeOverlay(); styleOf.clear(); select(null);
    data = series(iv);
    // The comparison line is aligned to the bars of the interval in view: refresh it when the interval changes.
    if (on.has('BENCH')) { try { chart.overrideIndicator({ name: 'BENCH', extendData: { line: relativeLine(data, opts.bench, opts.benchKey || 'XU100') } }); } catch { } }
    chart.setStyles(styles(opts.colors(), tone(), titleText()));
    chart.setPeriod(ivDef(iv)[6]);
    for (const d of loadDrawings(store, code)) add(d);
    loading = false;
    for (const b of top.querySelectorAll('button[data-iv]')) b.setAttribute('aria-pressed', String(b.dataset.iv === iv));
    ivm.querySelector('.pc-ivc').textContent = ivDef(iv)[1];
    ivm.querySelector('summary').setAttribute('aria-label', `Mum aralığı: ${ivDef(iv)[2]}`);
    ivm.classList.toggle('pc-on', !FAV.includes(iv));
    count();
  }
  const mark = () => { for (const b of bot.querySelectorAll('button[data-range]')) b.setAttribute('aria-pressed', String(b.dataset.range === range)); };
  const changed = () => { if (opts.onChange) opts.onChange({ range, iv, scale }); };
  const setScale = k => {
    scale = k;
    axisName(scale);
    for (const b of scales) b.setAttribute('aria-pressed', String(b.dataset.scale === scale));
  };
  setScale(scale);
  bot.addEventListener('click', e => { const b = e.target.closest('button[data-scale]'); if (b) { setScale(scale === b.dataset.scale ? 'normal' : b.dataset.scale); changed(); } });
  if (!iv) iv = area ? 'week' : rangeInterval(range, base, Math.max(300, (host.clientWidth || 600) - 64 - RIGHT), have);
  mark(); load();

  bot.addEventListener('click', e => {
    const b = e.target.closest('button[data-range]');
    if (!b || b.disabled) return;
    range = b.dataset.range; mark();
    const next = area ? 'week' : rangeInterval(range, base, plotW(), have);
    if (next !== iv) { iv = next; load(); } else fit();
    changed();
  });
  top.addEventListener('click', e => {
    if (e.target.closest('button[data-drawt]')) { const on = wrap.classList.toggle('pc-drawon'); drawt.setAttribute('aria-pressed', String(on)); return; }
    const b = e.target.closest('button[data-iv]');
    if (!b) return;
    ivm.open = false;
    if (b.disabled || b.dataset.iv === iv) return;
    iv = b.dataset.iv; load(); fit(); changed();
  });
  ed.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b || !sel) return;
    if (b.dataset.palette) palette(swatches.hidden);
    else if (b.dataset.color) { restyle(sel, { color: b.dataset.color }); palette(false); }
    else if (b.dataset.width) restyle(sel, { size: drawStyle(styleOf.get(sel)).size % 4 + 1 });
    else if (b.dataset.dash) restyle(sel, { dashed: !drawStyle(styleOf.get(sel)).dashed });
    else if (b.dataset.del) chart.removeOverlay({ id: sel });
  });
  draw.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.clear) { chart.removeOverlay(); save(); count(); return; }
    if (b.dataset.magnet) { magnet = !magnet; b.setAttribute('aria-pressed', String(magnet)); return; }
    const name = b.dataset.tool;
    if (name === undefined) return;
    tool(name);
    if (!name) return;
    const create = { name };
    if (name === 'simpleAnnotation') {
      const text = (window.prompt('Not metni', '') || '').trim().slice(0, 200);
      if (!text) { tool(''); return; }
      create.text = text;
    }
    add(create);
  });
  menu.addEventListener('click', e => {
    const b = e.target.closest('button[data-ind]');
    if (!b || b.disabled) return;
    setInd(b.dataset.ind, !on.has(b.dataset.ind));
    // Indicators switched off only because this series cannot draw them stay wanted for the next share.
    indWanted = [...on].concat(indWanted.filter(k => !on.has(k) && menu.querySelector(`button[data-ind="${k}"]`)?.disabled));
    try { store.setItem('mercek.gostergeler', JSON.stringify(indWanted)); } catch { }
  });
  // Full screen: the chart fills the window (CSS), Escape or the button leaves it.
  // The page's own layers (the moving ticker) would draw over a fixed box inside it, so the chart moves to <body> while
  // full screen and back to its place after.
  const spot = document.createComment('pc');
  const full = want => {
    if (want && !spot.parentNode) { wrap.replaceWith(spot); document.body.append(wrap); }
    else if (!want && spot.parentNode) { spot.replaceWith(wrap); }
    wrap.classList.toggle('pc-full', want); fs.setAttribute('aria-pressed', String(want)); fs.title = want ? 'Tam ekrandan çık' : 'Tam ekran'; fs.setAttribute('aria-label', fs.title); document.documentElement.classList.toggle('pc-noscroll', want); setTimeout(() => { chart.resize(); fit(); }, 0); };
  fs.addEventListener('click', () => full(!wrap.classList.contains('pc-full')));
  const esc = e => { if (e.key === 'Escape' && wrap.classList.contains('pc-full')) { e.stopPropagation(); full(false); } };
  document.addEventListener('keydown', esc, true);
  const closeMenu = e => { if (ind.open && !ind.contains(e.target)) ind.open = false; if (ivm.open && !ivm.contains(e.target)) ivm.open = false; };
  document.addEventListener('click', closeMenu);
  const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => chart.resize()) : null;
  if (ro) ro.observe(host);
  return {
    theme: () => { chart.setStyles(styles(opts.colors(), tone(), titleText())); if (markData) { try { chart.overrideIndicator({ name: 'MERCEK_MARKS', extendData: markData() }); } catch { } } for (const o of chart.getOverlays()) chart.overrideOverlay({ id: o.id, styles: drawStyles(styleOf.get(o.id), bgc()) }); },
    state: () => ({ range, iv, scale }),
    dispose: () => { if (spot.parentNode) { spot.remove(); wrap.remove(); } if (ro) ro.disconnect(); document.removeEventListener('keydown', esc, true); document.removeEventListener('click', closeMenu); document.documentElement.classList.remove('pc-noscroll'); lib.dispose(host); box.innerHTML = ''; },
    chart,
  };
}

// Benchmark line on the price scale: the benchmark's weekly closes, rebased to the share's first visible bar and
// carried to a value per daily bar (the last weekly close on or before that day). Weekly closes are what the
// site publishes (benchmarks.json), so the line steps at each week's print rather than moving daily; it is a
// comparison of trend, not a tradable price. A day before the benchmark's first print gets no value (never 0),
// and a day more than 10 days after the last print (the series is stale or the day is outside it) also gets none.
// Returns [{ timestamp, value }] aligned to the bars (null value = no benchmark that day) or null.
function relativeLine(bars, bench, key = 'XU100') {
  const s = bench && bench[key];
  if (!Array.isArray(bars) || !bars.length || !s || !Array.isArray(s.d) || !Array.isArray(s.c) || s.d.length < 2) return null;
  const daily = d => (d > 1e11 ? Math.floor(d / 864e5) : d);   // ms or days since the epoch
  const d = s.d.map(daily), c = s.c;
  let first = null;
  for (const b of bars) { if (b && b.close > 0) { first = b; break; } }
  if (!first) return null;
  const dayOf = t => Math.floor(t / 864e5);
  const at = (day, lo = 0) => {
    let a = lo, z = d.length - 1, best = -1;
    while (a <= z) { const m = (a + z) >> 1; if (d[m] <= day) { best = m; a = m + 1; } else z = m - 1; }
    return best;
  };
  // The rebase starts at the first bar that has a benchmark print: an earlier bar is left out (null), never 0.
  let firstAlign = -1;
  for (let k = 0; k < bars.length; k++) {
    const day = dayOf(bars[k].timestamp), i = at(day);
    if (i >= 0 && c[i] > 0 && day - d[i] <= 10) { firstAlign = k; break; }
  }
  if (firstAlign < 0) return null;
  const base = c[at(dayOf(bars[firstAlign].timestamp))], share = bars[firstAlign].close;
  let lo = at(dayOf(bars[firstAlign].timestamp));
  const out = bars.map(b => {
    const day = dayOf(b.timestamp);
    const i = at(day, lo); lo = Math.max(0, i);
    if (i < 0 || !(c[i] > 0) || day - d[i] > 10) return { timestamp: b.timestamp, value: null };
    return { timestamp: b.timestamp, value: share * (c[i] / base) };
  });
  return out.some(p => p.value !== null) ? out : null;
}

const ProChart = { spanText, placeMarks, MARK_KIND, LIB, TOOLS, IVS, FAV, RANGES, SWATCH, formatDate, formatBigNumber, MAIN, SUB, toBars, closeBars, intraBars, groupIntra, aggregate, rangeStart, rangeInterval, trNumber, alpha, styles, drawStyle, drawStyles, cleanDrawings, loadDrawings, saveDrawings, precision, relativeLine, mount };
if (typeof window !== 'undefined') window.ProChart = ProChart;
if (typeof module !== 'undefined') module.exports = ProChart;
})();
