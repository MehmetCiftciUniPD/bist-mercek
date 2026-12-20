'use strict';
// Chart with drawing tools and indicators for a BIST share, on the site's own daily bars (smc/<CODE>.json: about six
// months of open, high, low, close and volume, checked against İş Yatırım's close by research/smc.py). Drawn with
// KLineChart 10.1.1 (Apache 2.0, vendored as klinecharts-10.1.1.js and loaded only when the visitor opens this chart).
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
const MAIN = [['MA', 'Hareketli ortalama'], ['EMA', 'Üssel ortalama'], ['BOLL', 'Bollinger'], ['SAR', 'Parabolik SAR']];
const SUB = [['VOL', 'Hacim'], ['RSI', 'RSI'], ['MACD', 'MACD'], ['KDJ', 'KDJ'], ['CCI', 'CCI'], ['OBV', 'OBV']];
const DEFAULT = ['MA', 'VOL'];
const TR = {
  time: 'Zaman: ', open: 'A: ', high: 'Y: ', low: 'D: ', close: 'K: ', volume: 'Hacim: ', change: 'Değişim: ', turnover: 'İşlem hacmi: ',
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

function styles(c) {
  const axis = { axisLine: { color: c.line }, tickLine: { color: c.line }, tickText: { color: c.muted } };
  return {
    grid: { horizontal: { color: c.grid }, vertical: { color: c.grid } },
    candle: {
      bar: { upColor: c.up, downColor: c.down, noChangeColor: c.muted, upBorderColor: c.up, downBorderColor: c.down, noChangeBorderColor: c.muted, upWickColor: c.up, downWickColor: c.down, noChangeWickColor: c.muted },
      priceMark: { last: { upColor: c.up, downColor: c.down, noChangeColor: c.muted }, high: { color: c.muted }, low: { color: c.muted } },
      tooltip: { text: { color: c.muted } },
    },
    indicator: { tooltip: { text: { color: c.muted } } },
    xAxis: axis, yAxis: axis,
    separator: { color: c.line },
    crosshair: { horizontal: { line: { color: c.muted }, text: { backgroundColor: c.line, borderColor: c.line } }, vertical: { line: { color: c.muted }, text: { backgroundColor: c.line, borderColor: c.line } } },
  };
}

// Builds the chart into box. opts: {code, bars (from toBars), colors(): {up, down, line, grid, muted}, store, note}.
// Returns {theme(), dispose()} or null when the library did not load.
async function mount(box, opts) {
  const lib = await loadLib();
  if (!lib) { box.innerHTML = '<p class="note">Grafik kütüphanesi yüklenemedi.</p>'; return null; }
  const { code, bars, store } = opts;
  box.innerHTML = '';
  const bar1 = document.createElement('div'), bar2 = document.createElement('div'), host = document.createElement('div'), foot = document.createElement('p');
  bar1.className = 'pc-tools'; bar2.className = 'pc-tools'; host.className = 'pc-chart'; foot.className = 'note';
  bar1.setAttribute('role', 'group'); bar1.setAttribute('aria-label', 'Çizim araçları');
  bar2.setAttribute('role', 'group'); bar2.setAttribute('aria-label', 'Göstergeler');
  const button = (label, data, extra = '') => { const b = document.createElement('button'); b.type = 'button'; b.textContent = label; Object.assign(b.dataset, data); if (extra) b.className = extra; return b; };
  const lab = t => { const s = document.createElement('span'); s.className = 'pc-label'; s.textContent = t; return s; };
  bar1.append(lab('Çiz:'), ...TOOLS.map(([k, t]) => button(t, { tool: k })), button('Çizimleri sil', { clear: '1' }, 'pc-clear'));
  bar2.append(lab('Göstergeler:'), ...MAIN.concat(SUB).map(([k, t]) => button(t, { ind: k })));
  box.append(bar1, bar2, host, foot);

  lib.registerLocale('tr-TR', TR);
  const chart = lib.init(host, { locale: 'tr-TR', timezone: 'Europe/Istanbul', styles: styles(opts.colors()), formatter: { formatDate, formatBigNumber } });
  const p = precision(bars);
  chart.setSymbol({ ticker: code, pricePrecision: p, volumePrecision: 0 });
  chart.setPeriod({ type: 'day', span: 1 });
  chart.setDataLoader({ getBars: ({ type, callback }) => callback(type === 'init' ? bars : [], false) });

  const panes = {};
  const on = new Set();
  const setInd = (k, want) => {
    const main = MAIN.some(m => m[0] === k);
    if (want) { const id = main ? chart.createIndicator({ name: k, paneId: 'candle_pane' }, true) : chart.createIndicator(k); if (id) { panes[k] = id; on.add(k); } }
    else { chart.removeIndicator({ id: panes[k] }); delete panes[k]; on.delete(k); }
    for (const b of bar2.querySelectorAll('button[data-ind]')) b.setAttribute('aria-pressed', String(on.has(b.dataset.ind)));
  };
  let indWanted = DEFAULT;
  try { const v = JSON.parse(store.getItem('mercek.gostergeler') || 'null'); if (Array.isArray(v)) indWanted = v.filter(k => MAIN.concat(SUB).some(m => m[0] === k)); } catch { }
  for (const k of indWanted) setInd(k, true);

  const save = () => saveDrawings(store, code, chart.getOverlays().map(o => ({ name: o.name, points: o.points, text: o.extendData })));
  const hooks = { onDrawEnd: () => { save(); count(); }, onPressedMoveEnd: () => save(), onRemoved: () => { save(); count(); } };
  for (const d of loadDrawings(store, code)) chart.createOverlay({ name: d.name, points: d.points, ...(d.text ? { extendData: d.text } : {}), ...hooks });
  function count() { const n = chart.getOverlays().length; foot.textContent = `${bars.length} günlük mum (${new Date(bars[0].timestamp).toLocaleDateString('tr-TR', { timeZone: 'UTC' })} – ${new Date(bars[bars.length - 1].timestamp).toLocaleDateString('tr-TR', { timeZone: 'UTC' })}). Bir araç seçip grafiğe tıklayın; çizimi sürükleyerek taşıyın, sağ tıkla silin. ${n ? n + ' çizim bu tarayıcıda saklanıyor.' : 'Çizimler yalnızca bu tarayıcıda saklanır.'} ${opts.note || ''}`; }
  count();

  bar1.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.clear) { chart.removeOverlay(); save(); count(); return; }
    const name = b.dataset.tool;
    const create = { name, ...hooks };
    if (name === 'simpleAnnotation') {
      const text = (window.prompt('Not metni', '') || '').trim().slice(0, 200);
      if (!text) return;
      create.extendData = text;
    }
    chart.createOverlay(create);
  });
  bar2.addEventListener('click', e => {
    const b = e.target.closest('button[data-ind]');
    if (!b) return;
    setInd(b.dataset.ind, !on.has(b.dataset.ind));
    try { store.setItem('mercek.gostergeler', JSON.stringify([...on])); } catch { }
  });
  const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => chart.resize()) : null;
  if (ro) ro.observe(host);
  return {
    theme: () => chart.setStyles(styles(opts.colors())),
    dispose: () => { if (ro) ro.disconnect(); lib.dispose(host); box.innerHTML = ''; },
    chart,
  };
}

const ProChart = { LIB, TOOLS, formatDate, formatBigNumber, MAIN, SUB, toBars, cleanDrawings, loadDrawings, saveDrawings, precision, mount };
if (typeof window !== 'undefined') window.ProChart = ProChart;
if (typeof module !== 'undefined') module.exports = ProChart;
})();
