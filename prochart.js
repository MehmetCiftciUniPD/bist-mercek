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
const DEFAULT = ['VOL'];   // TradingView opens with volume only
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

// Stored drawings: [{name, points: [{timestamp, value}]}], only known tools with finite points.
function cleanDrawings(list) {
  const names = new Set(TOOLS.map(t => t[0]));
  return (Array.isArray(list) ? list : []).filter(o => o && names.has(o.name) && Array.isArray(o.points) && o.points.length && o.points.length <= 50
    && o.points.every(p => p && Number.isFinite(p.timestamp) && Number.isFinite(p.value)))
    .map(o => ({ name: o.name, points: o.points.map(p => ({ timestamp: p.timestamp, value: p.value })), ...(typeof o.text === 'string' ? { text: o.text.slice(0, 200) } : {}) }));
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

// Dates and large numbers in Turkish (days are UTC midnights of the session date).
function formatDate({ timestamp, template, type }) {
  const d = new Date(timestamp), o = { timeZone: 'UTC' };
  if (type === 'xAxis' && /^YYYY$/.test(template)) return d.toLocaleDateString('tr-TR', { ...o, year: 'numeric' });
  if (type === 'xAxis' && /^YYYY-MM$/.test(template)) return d.toLocaleDateString('tr-TR', { ...o, month: 'short', year: 'numeric' });
  const dm = String(d.getUTCDate()).padStart(2, '0') + '.' + String(d.getUTCMonth() + 1).padStart(2, '0');
  return type === 'xAxis' ? dm : dm + '.' + d.getUTCFullYear();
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

// Intervals and date ranges, with TradingView's Turkish labels.
const IVS = [['day', '1G', 'Günlük mum'], ['week', '1H', 'Haftalık mum'], ['month', '1A', 'Aylık mum']];
const RANGES = [['1m', '1A', '1 ay', 30], ['3m', '3A', '3 ay', 91], ['6m', '6A', '6 ay', 182], ['ytd', 'YB', 'Yılbaşından beri'],
  ['1y', '1Y', '1 yıl', 365], ['5y', '5Y', '5 yıl', 1826], ['all', 'Tümü', 'Verinin başından bugüne']];
const RIGHT = 24;   // px left free right of the last candle

// Daily bars -> weekly (weeks start on Monday) or monthly candles: first open, highest high, lowest low, last close,
// stamped with the first session of the period. Volume is the sum only when every day has one (a missing day would
// understate it), else left out.
function aggregate(bars, iv) {
  if (iv !== 'week' && iv !== 'month') return bars;
  const key = t => { if (iv === 'month') { const d = new Date(t); return d.getUTCFullYear() * 12 + d.getUTCMonth(); } return Math.floor((Math.floor(t / 864e5) + 3) / 7); };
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

// First timestamp a range shows, given the last bar's (UTC midnight of a session). 'all' shows everything.
function rangeStart(last, id) {
  if (id === 'ytd') return Date.UTC(new Date(last).getUTCFullYear(), 0, 1);
  const r = RANGES.find(x => x[0] === id);
  return r && r[3] ? last - r[3] * 864e5 : -Infinity;
}

// The interval a range opens with, as TradingView does: daily up to a year, weekly for five years; for the whole history
// the finest interval whose candles are still at least 2 px wide on a plot `width` px wide.
function rangeInterval(id, bars, width) {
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

// TradingView's default colours (teal up, red down) on the site's surfaces; the legend shows open, high, low, close
// and the change from the previous close, coloured by the candle.
const TV = { up: '#089981', down: '#f23645' };
function styles(c, area = false, title = '') {
  const line = c.accent || c.muted, up = TV.up, down = TV.down;
  const axis = { axisLine: { color: c.line }, tickLine: { show: false }, tickText: { color: c.muted, size: 11 } };
  const legend = ({ current }) => {
    const col = area ? c.ink || c.muted : current.close >= current.open ? up : down;
    const v = t => ({ text: t, color: col });
    return area ? [{ title: 'K ', value: v('{close}') }, { title: '', value: '{change}' }]
      : [{ title: 'A ', value: v('{open}') }, { title: 'Y ', value: v('{high}') }, { title: 'D ', value: v('{low}') }, { title: 'K ', value: v('{close}') }, { title: '', value: '{change}' }];
  };
  const crossText = { backgroundColor: c.ink || '#131722', borderColor: c.ink || '#131722', color: c.bg || '#fff', size: 11 };
  return {
    grid: { horizontal: { color: alpha(c.grid, 0.6) || c.grid, style: 'solid' }, vertical: { color: alpha(c.grid, 0.6) || c.grid, style: 'solid' } },
    candle: {
      type: area ? 'area' : 'candle_solid',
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
  full: 'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5',
};
const svg = d => `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`;

// Builds the chart into box. opts: {code, bars (daily OHLC, KLineChart form), line (weekly close bars, used when there
// are no daily bars), note, lineNote, start: {range, iv}, colors(): {up, down, line, grid, muted, accent, ink, bg},
// store, onChange({range, iv})}. The older form {series: [{id, bars, area}]} is still read: the first non-area series
// gives the daily bars, an area series the line. Drawings are kept per share in this browser (KEY + code), the same
// across intervals. Returns {theme(), dispose(), chart, state()} or null when the library did not load.
async function mount(box, opts) {
  const lib = await loadLib();
  if (!lib) { box.innerHTML = '<p class="note">Grafik kütüphanesi yüklenemedi.</p>'; return null; }
  const { code, store } = opts;
  const legacy = opts.series || [];
  const daily = (opts.bars || legacy.find(x => !x.area)?.bars || []).filter(Boolean);
  const weekly = opts.line || legacy.find(x => x.area)?.bars || [];
  const candles = daily.length > 1, area = !candles;
  const base = candles ? daily : weekly;
  if (base.length < 2) { box.innerHTML = '<p class="note">Grafik için yeterli fiyat yok.</p>'; return null; }
  const note = candles ? (opts.note || legacy.find(x => !x.area)?.note || '') : (opts.lineNote || legacy.find(x => x.area)?.note || '');
  const last = base[base.length - 1].timestamp;
  let range = RANGES.some(r => r[0] === opts.start?.range) ? opts.start.range : 'all';
  let scale = ['percentage', 'logarithm'].includes(opts.start?.scale) ? opts.start.scale : 'normal';
  let iv = area ? 'week' : (IVS.some(x => x[0] === opts.start?.iv) ? opts.start.iv : null);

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
  const ivg = document.createElement('div'); ivg.className = 'pc-iv'; ivg.setAttribute('role', 'group'); ivg.setAttribute('aria-label', 'Mum aralığı');
  ivg.append(...IVS.map(([k, t, l]) => { const b = btn(t, { iv: k }, l); if (area && k !== 'week') { b.disabled = true; b.title = 'Bu hissenin günlük verisi yok; haftalık kapanış çizgisi'; } return b; }));
  const ind = document.createElement('details'); ind.className = 'pc-ind';
  ind.innerHTML = '<summary title="Göstergeler"><span aria-hidden="true">ƒx</span><span class="pc-indt"> Göstergeler</span><span class="pc-indn"></span></summary>';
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
  top.append(sym, ivg, ind, gap, fs);

  draw.append(btn(svg(ICON.cursor), { tool: '' }, 'İmleç'), ...TOOLS.map(([k, t]) => btn(svg(ICON[k] || ICON.segment), { tool: k }, t)),
    btn(svg(ICON.magnet), { magnet: '1' }, 'Mıknatıs: çizim noktalarını mum fiyatına yapıştırır'), btn(svg(ICON.trash), { clear: '1' }, 'Çizimleri sil', 'pc-clear'));
  bot.append(...RANGES.map(([k, t, l]) => btn(t, { range: k }, l)));
  const info = document.createElement('span'); info.className = 'pc-info';
  // Price scale, as on TradingView's bottom right: percent from the first visible bar, or logarithmic (long histories).
  const scales = [['percentage', '%', 'Yüzde ölçek: ilk görünen muma göre değişim'], ['logarithm', 'log', 'Logaritmik ölçek: uzun dönemde yüzde hareketler eşit boyda görünür']].map(([k, t, l]) => btn(t, { scale: k }, l, 'pc-scale'));
  bot.append(info, ...scales);
  body.append(draw, host);
  wrap.append(top, body, bot);
  box.append(wrap, foot);

  lib.registerLocale('tr-TR', TR);
  const titleText = () => `${code} · ${area ? 'Haftalık kapanış' : IVS.find(x => x[0] === iv)?.[2] || ''}`;
  const chart = lib.init(host, { locale: 'tr-TR', timezone: 'Europe/Istanbul', styles: styles(opts.colors(), area, ''), formatter: { formatDate, formatBigNumber },
    thousandsSeparator: { sign: '.', format: trNumber } });
  // The library makes its canvas holder focusable with tabindex="1", which jumps the page's tab order (WCAG 2.4.3);
  // 0 keeps it reachable by keyboard in document order.
  host.querySelectorAll('[tabindex]').forEach(el => { if (el.tabIndex > 0) el.tabIndex = 0; });
  let data = base;
  chart.setDataLoader({ getBars: ({ type, callback }) => { callback(type === 'init' ? data : [], false); if (type === 'init') setTimeout(fit, 0); } });
  chart.setOffsetRightDistance(RIGHT);
  chart.setSymbol({ ticker: code, pricePrecision: precision(base), volumePrecision: 0 });
  // The chosen range fills the plot: bar width = plot width / bars in the range, then the chart is scrolled to the latest
  // candle, so the first bar of the range sits at the left edge ('Tümü': the first bar of the data).
  const plotW = () => { const s = chart.getSize && chart.getSize('candle_pane', 'main'); return (s && s.width > 50 ? s.width : (host.clientWidth || 600) - 64) - RIGHT; };
  function fit() {
    const from = rangeStart(last, range), n = Math.max(2, data.filter(b => b.timestamp >= from).length);
    chart.setBarSpace(Math.max(1, Math.min(50, plotW() / n)));
    chart.scrollToRealTime();
  }

  // Volume bars in the candle's colour at half strength, titled in Turkish (the library's own title is "VOLUME: ").
  const volume = () => {
    const fig = [{ key: 'volume', title: '', type: 'bar', baseValue: 0,
      styles: ({ data }) => { const x = data.current; return { color: alpha(!x || x.close === x.open ? opts.colors().muted : x.close > x.open ? TV.up : TV.down, 0.5) }; } }];
    // A day without a volume stays without one (the library would count it as 0).
    return { shortName: 'Hacim', calcParams: [], figures: fig, regenerateFigures: () => fig,
      calc: list => list.map(x => ({ open: x.open, close: x.close, ...(typeof x.volume === 'number' ? { volume: x.volume } : {}) })) };
  };
  const panes = {}, on = new Set();
  const pal = () => { const c = opts.colors(); return { up: TV.up, down: TV.down, muted: c.muted, ink: c.ink || c.muted, accent: c.accent || c.muted }; };
  if (MI) MI.register(lib, pal);
  const lineStyles = k => { const l = MI && MI.LINES[k]; return l ? { lines: l.map(x => ({ color: x === 'up' ? TV.up : x === 'down' ? TV.down : x })) } : undefined; };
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
        ...(k === 'RSI' ? { regenerateFigures: () => [{ key: 'rsi1', title: 'RSI: ', type: 'line' }], figures: [{ key: 'rsi1', title: 'RSI: ', type: 'line' }] } : {}),
        ...(d.kind === 'builtin' && MI && MI.LEVELS[k] ? { draw: ({ ctx, bounding, yAxis }) => { MI.levels(ctx, MI.LEVELS[k], bounding, yAxis, pal()); return false; } } : {}) };
      const id = main ? chart.createIndicator({ name: k, paneId: 'candle_pane', ...extra }, true)
        : chart.createIndicator({ name: k, paneId: 'pane_' + k, ...extra, ...(k === 'VOL' ? volume() : {}) });
      if (id) { panes[k] = id; on.add(k); if (!main && chart.setPaneOptions) chart.setPaneOptions({ id: 'pane_' + k, height: k === 'VOL' ? 80 : 110 }); }
    } else { chart.removeIndicator({ id: panes[k] }); delete panes[k]; on.delete(k); }
    for (const b of menu.querySelectorAll('button[data-ind]')) b.setAttribute('aria-pressed', String(on.has(b.dataset.ind)));
    ind.querySelector('.pc-indn').textContent = on.size ? ` (${on.size})` : '';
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
  const save = () => { if (!loading) saveDrawings(store, code, chart.getOverlays().map(o => ({ name: o.name, points: o.points, text: o.extendData }))); };
  const tool = name => { for (const b of draw.querySelectorAll('button[data-tool]')) b.setAttribute('aria-pressed', String(b.dataset.tool === name)); };
  const hooks = { onDrawEnd: () => { save(); count(); tool(''); }, onPressedMoveEnd: () => save(), onRemoved: () => { save(); count(); } };
  const day = t => new Date(t).toLocaleDateString('tr-TR', { timeZone: 'UTC' });
  function count() {
    const n = chart.getOverlays().length;
    info.textContent = `${day(base[0].timestamp)} – ${day(last)}`;
    foot.textContent = `${base.length} ${candles ? 'günlük mum' : 'haftalık kapanış'}, ${day(base[0].timestamp)} – ${day(last)}. Soldan araç seçip grafiğe tıklayın; çizimi sürükleyerek taşıyın, sağ tıkla silin. Fareyle yakınlaşın, sürükleyerek kaydırın. ${n ? n + ' çizim bu tarayıcıda saklanıyor.' : 'Çizimler yalnızca bu tarayıcıda saklanır.'} ${note}`;
  }
  function load() {
    loading = true;
    chart.removeOverlay();
    data = aggregate(base, iv);
    chart.setStyles(styles(opts.colors(), area, titleText()));
    chart.setPeriod({ type: iv, span: 1 });
    for (const d of loadDrawings(store, code)) chart.createOverlay({ name: d.name, points: d.points, mode: magnet ? 'weak_magnet' : 'normal', ...(d.text ? { extendData: d.text } : {}), ...hooks });
    loading = false;
    for (const b of ivg.querySelectorAll('button[data-iv]')) b.setAttribute('aria-pressed', String(b.dataset.iv === iv));
    count();
  }
  const mark = () => { for (const b of bot.querySelectorAll('button[data-range]')) b.setAttribute('aria-pressed', String(b.dataset.range === range)); };
  const changed = () => { if (opts.onChange) opts.onChange({ range, iv, scale }); };
  const setScale = k => {
    scale = k;
    if (chart.setPaneOptions) chart.setPaneOptions({ id: 'candle_pane', axis: { name: scale } });
    for (const b of scales) b.setAttribute('aria-pressed', String(b.dataset.scale === scale));
  };
  setScale(scale);
  bot.addEventListener('click', e => { const b = e.target.closest('button[data-scale]'); if (b) { setScale(scale === b.dataset.scale ? 'normal' : b.dataset.scale); changed(); } });
  if (!iv) iv = rangeInterval(range, base, Math.max(300, (host.clientWidth || 600) - 64 - RIGHT));
  mark(); load();

  bot.addEventListener('click', e => {
    const b = e.target.closest('button[data-range]');
    if (!b) return;
    range = b.dataset.range; mark();
    const next = area ? 'week' : rangeInterval(range, base, plotW());
    if (next !== iv) { iv = next; load(); } else fit();
    changed();
  });
  ivg.addEventListener('click', e => {
    const b = e.target.closest('button[data-iv]');
    if (!b || b.disabled || b.dataset.iv === iv) return;
    iv = b.dataset.iv; load(); changed();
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
    const create = { name, mode: magnet ? 'weak_magnet' : 'normal', ...hooks };
    if (name === 'simpleAnnotation') {
      const text = (window.prompt('Not metni', '') || '').trim().slice(0, 200);
      if (!text) { tool(''); return; }
      create.extendData = text;
    }
    chart.createOverlay(create);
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
  const closeMenu = e => { if (ind.open && !ind.contains(e.target)) ind.open = false; };
  document.addEventListener('click', closeMenu);
  const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => chart.resize()) : null;
  if (ro) ro.observe(host);
  return {
    theme: () => chart.setStyles(styles(opts.colors(), area, titleText())),
    state: () => ({ range, iv, scale }),
    dispose: () => { if (spot.parentNode) { spot.remove(); wrap.remove(); } if (ro) ro.disconnect(); document.removeEventListener('keydown', esc, true); document.removeEventListener('click', closeMenu); document.documentElement.classList.remove('pc-noscroll'); lib.dispose(host); box.innerHTML = ''; },
    chart,
  };
}

const ProChart = { LIB, TOOLS, IVS, RANGES, formatDate, formatBigNumber, MAIN, SUB, toBars, closeBars, aggregate, rangeStart, rangeInterval, trNumber, alpha, styles, cleanDrawings, loadDrawings, saveDrawings, precision, mount };
if (typeof window !== 'undefined') window.ProChart = ProChart;
if (typeof module !== 'undefined') module.exports = ProChart;
})();
