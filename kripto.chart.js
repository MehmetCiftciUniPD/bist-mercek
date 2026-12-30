'use strict';
// Live candlestick chart for the Kripto page: the visitor's browser reads the open coin's candles from the exchange's
// public market data (no key, no server) and draws them with TradingView Lightweight Charts (Apache 2.0, vendored as
// lightweight-charts-5.3.0.js). The last candle is still open and changes with every update; the technical analysis of
// the page uses completed daily bars only, never this chart.
// - Binance: the last LIMIT candles once (data-api.binance.vision), then the pair's kline stream
//   (wss://data-stream.binance.vision); when the stream is not available, the last two candles every POLL ms and a
//   stream retry after RETRY_STREAM ms.
// - OKX and Gate: the last LIMIT candles once, then the last two every POLL ms.
// - KuCoin and Bybit do not allow browser requests from another site (no CORS): no live chart, only a link out.
// Candles that are not internally consistent (high below open or close, low above them, a non-positive price) are
// dropped, never repaired.

(function () {   // own scope: classic scripts share top-level names (kripto.live.js has VENUES, STALE, ...)
const POLL = 10e3, RETRY_STREAM = 60e3, RETRY_LOAD = 30e3, STALE = 90e3, MAX_BARS = 1500;
const INTERVALS = [
  { id: '1m', label: '1 dk', adj: '1 dakikalık', sec: 60 }, { id: '5m', label: '5 dk', adj: '5 dakikalık', sec: 300 },
  { id: '15m', label: '15 dk', adj: '15 dakikalık', sec: 900 }, { id: '1h', label: '1 saat', adj: '1 saatlik', sec: 3600 },
  { id: '4h', label: '4 saat', adj: '4 saatlik', sec: 14400 }, { id: '1d', label: '1 gün', adj: '1 günlük', sec: 86400 },
];
const OKX_BAR = { '1m': '1m', '5m': '5m', '15m': '15m', '1h': '1H', '4h': '4H', '1d': '1Dutc' };   // 4H starts at 00:00 UTC too
const VENUES = { binance: 'Binance', okx: 'OKX', gate: 'Gate', kucoin: 'KuCoin', bybit: 'Bybit' };
const TV_PREFIX = { binance: 'BINANCE', okx: 'OKX', gate: 'GATEIO', kucoin: 'KUCOIN', bybit: 'BYBIT' };
const LIMIT = { binance: 500, okx: 300, gate: 500 };

const num = x => { const v = typeof x === 'string' && x.trim() !== '' ? Number(x) : x; return typeof v === 'number' && Number.isFinite(v) ? v : null; };
const pos = x => { const v = num(x); return v !== null && v > 0 ? v : null; };
const interval = id => INTERVALS.find(x => x.id === id) || null;

// A candle {time (seconds, UTC), open, high, low, close, value (quote volume in USDT, null when unknown), closed},
// or null when it is not a usable candle.
function bar(time, o, h, l, c, value, closed) {
  const t = num(time), open = pos(o), high = pos(h), low = pos(l), close = pos(c);
  if (t === null || t <= 0 || !Number.isInteger(t) || !open || !high || !low || !close) return null;
  if (high < Math.max(open, close, low) || low > Math.min(open, close)) return null;
  const v = num(value);
  return { time: t, open, high, low, close, value: v !== null && v >= 0 ? v : null, closed: !!closed };
}
// Ascending by time, one candle per time (the later row wins), unusable rows dropped.
function tidy(list) {
  const byTime = new Map();
  for (const b of list) if (b) byTime.set(b.time, b);
  return [...byTime.values()].sort((a, b) => a.time - b.time);
}
const rows = x => (Array.isArray(x) ? x : []).filter(Array.isArray);

// Binance REST: [openTime ms, open, high, low, close, base volume, closeTime ms, quote volume, ...]; the last row is
// the open candle (its close time is still ahead).
function parseBinanceKlines(list, nowMs) {
  return tidy(rows(list).map(r => Number.isFinite(r[0]) && r[0] % 1000 === 0 ? bar(r[0] / 1000, r[1], r[2], r[3], r[4], r[7], num(r[6]) !== null && r[6] < nowMs) : null));
}
// Binance stream message {e: 'kline', k: {t, o, h, l, c, q, x}}.
function parseBinanceKlineMsg(msg) {
  const k = msg && msg.e === 'kline' && msg.k;
  if (!k || !Number.isFinite(k.t) || k.t % 1000 !== 0) return [];
  const b = bar(k.t / 1000, k.o, k.h, k.l, k.c, k.q, k.x === true);
  return b ? [b] : [];
}
// OKX: {code: '0', data: [[ts ms, open, high, low, close, vol, volCcy, volCcyQuote, confirm], ...]}, newest first.
function parseOkxCandles(doc) {
  const list = doc && doc.code === '0' ? rows(doc.data) : [];
  return tidy(list.map(r => { const ms = num(r[0]); return ms !== null && ms % 1000 === 0 ? bar(ms / 1000, r[1], r[2], r[3], r[4], r[7], r[8] === '1') : null; }));
}
// Gate: [[time s, quote volume, close, high, low, open, base volume, finished], ...].
function parseGateCandles(list) {
  return tidy(rows(list).map(r => bar(num(r[0]), r[5], r[3], r[4], r[2], r[1], r[7] === 'true' || r[7] === true)));
}

// The URLs of a coin's candles. vk: {venue, key} as KriptoLive.venueKey returns it.
function sources(vk, id) {
  const iv = interval(id);
  if (!vk || !iv || !LIMIT[vk.venue] || typeof vk.key !== 'string' || !/^[A-Z0-9]+[-_]?USDT$/.test(vk.key)) return null;
  const k = encodeURIComponent(vk.key);
  if (vk.venue === 'binance') {
    const rest = n => `https://data-api.binance.vision/api/v3/klines?symbol=${k}&interval=${iv.id}&limit=${n}`;
    return { venue: 'binance', history: rest(LIMIT.binance), latest: rest(2), stream: `wss://data-stream.binance.vision/ws/${vk.key.toLowerCase()}@kline_${iv.id}` };
  }
  if (vk.venue === 'okx') {
    const rest = n => `https://www.okx.com/api/v5/market/candles?instId=${k}&bar=${OKX_BAR[iv.id]}&limit=${n}`;
    return { venue: 'okx', history: rest(LIMIT.okx), latest: rest(2), stream: null };
  }
  const rest = n => `https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=${k}&interval=${iv.id}&limit=${n}`;
  return { venue: 'gate', history: rest(LIMIT.gate), latest: rest(2), stream: null };
}
function parse(venue, body, nowMs) {
  return venue === 'binance' ? parseBinanceKlines(body, nowMs) : venue === 'okx' ? parseOkxCandles(body) : parseGateCandles(body);
}

const same = (a, b) => a.open === b.open && a.high === b.high && a.low === b.low && a.close === b.close && a.value === b.value;

// Merges new candles into the series. Returns how the chart must change: 'none', 'last' (the last candle changed or
// one was appended: update it), or 'reset' (an older candle changed or several were appended: redraw all).
function merge(bars, updates) {
  let how = 'none';
  for (const u of updates) {
    const last = bars[bars.length - 1];
    if (!last || u.time > last.time) { bars.push(u); how = how === 'none' && bars.length > 1 ? 'last' : 'reset'; continue; }
    if (u.time === last.time) { bars[bars.length - 1] = u; if (how === 'none') how = 'last'; continue; }
    const i = bars.findIndex(b => b.time === u.time);
    if (i >= 0) { if (!same(bars[i], u)) how = 'reset'; bars[i] = u; }
  }
  if (bars.length > MAX_BARS) { bars.splice(0, bars.length - MAX_BARS); how = 'reset'; }
  return how;
}

// Decimal places for a price: two from 100, four from 1, otherwise enough for three significant digits.
function decimals(p) {
  if (!pos(p)) return 2;
  return p >= 100 ? 2 : p >= 1 ? 4 : Math.min(10, Math.ceil(-Math.log10(p)) + 3);
}

// TradingView's chart page for the coin's pair on its exchange (a link out; this page reads nothing from it).
function tradingViewUrl(c) {
  if (!c || !TV_PREFIX[c.exchange] || typeof c.pair !== 'string' || !/^[A-Z0-9]+USDT$/.test(c.pair)) return null;
  return 'https://www.tradingview.com/chart/?symbol=' + encodeURIComponent(TV_PREFIX[c.exchange] + ':' + c.pair);
}

// The chart controller. lib: the LightweightCharts global (null when it did not load). env: {WebSocket, fetch, now,
// setTimeout, clearTimeout, setInterval, clearInterval, colors, timeText} (the browser's by default; tests pass fakes).
// onChange(status) is called after every change of state or data.
function createLiveChart(container, lib, onChange, env = {}) {
  const E = {
    WebSocket: env.WebSocket || (typeof WebSocket !== 'undefined' ? WebSocket : null),
    fetch: env.fetch || (typeof fetch !== 'undefined' ? (u, o) => fetch(u, o) : null),
    now: env.now || (() => Date.now()),
    setTimeout: env.setTimeout || ((f, ms) => setTimeout(f, ms)), clearTimeout: env.clearTimeout || (id => clearTimeout(id)),
    setInterval: env.setInterval || ((f, ms) => setInterval(f, ms)), clearInterval: env.clearInterval || (id => clearInterval(id)),
    colors: env.colors || (() => ({ base: '#0f1620', ink: '#e0e9f2', muted: '#a9bacc', line: '#314255', up: '#54cc9e', down: '#ff818a' })),
    // kind: 'full' (crosshair), 'date' or 'time' (axis ticks)
    timeText: env.timeText || ((sec, kind) => { const t = new Date(sec * 1000).toISOString(); return kind === 'date' ? t.slice(0, 10) : kind === 'time' ? t.slice(11, 16) : t.slice(0, 16).replace('T', ' '); }),
  };
  let chart = null, candles = null, volume = null, bars = [], digits = null;
  let cur = null, gen = 0, ws = null, timers = [], mode = 'off', lastAt = null;

  const report = () => onChange && onChange(status());
  const status = () => ({ mode, venue: cur && cur.venue, key: cur && cur.vk ? cur.vk.key : null, interval: cur && cur.interval, bars: bars.length, lastAt, stale: lastAt !== null && E.now() - lastAt > STALE });
  const later = (f, ms) => { timers.push(E.setTimeout(f, ms)); };
  const every = (f, ms) => { timers.push(E.setInterval(f, ms)); };
  const clearTimers = () => { for (const t of timers) { E.clearTimeout(t); E.clearInterval(t); } timers = []; };
  const closeWs = () => { const s = ws; ws = null; if (s) { try { s.close(); } catch { } } };
  const json = url => E.fetch(url, { cache: 'no-store' }).then(r => (r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status))));

  function alpha(color, a) {
    const m = /^#([0-9a-f]{6})$/i.exec(color || '');
    if (!m) return color;
    const n = parseInt(m[1], 16);
    return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
  }
  function theme() {
    if (!chart) return;
    const c = E.colors();
    chart.applyOptions({
      layout: { background: { type: 'solid', color: c.base }, textColor: c.muted, fontFamily: "'IBM Plex Mono', Consolas, monospace" },
      grid: { vertLines: { color: alpha(c.line, 0.5) }, horzLines: { color: alpha(c.line, 0.5) } },
      rightPriceScale: { borderColor: c.line }, timeScale: { borderColor: c.line },
      crosshair: { vertLine: { labelBackgroundColor: c.line }, horzLine: { labelBackgroundColor: c.line } },
    });
    candles.applyOptions({ upColor: c.up, downColor: c.down, wickUpColor: c.up, wickDownColor: c.down, borderVisible: false });
    if (bars.length) volume.setData(bars.map(volPoint));
  }
  function volPoint(b) {
    const c = E.colors();
    return b.value === null ? { time: b.time } : { time: b.time, value: b.value, color: alpha(b.close >= b.open ? c.up : c.down, 0.35) };
  }
  function ensureChart() {
    if (chart || !lib || typeof lib.createChart !== 'function') return !!chart;
    chart = lib.createChart(container, {
      autoSize: true,
      timeScale: { timeVisible: true, secondsVisible: false, rightOffset: 4 },
      localization: { locale: 'tr-TR', timeFormatter: t => E.timeText(t, 'full') },
      handleScroll: { vertTouchDrag: false },
    });
    chart.applyOptions({ timeScale: { tickMarkFormatter: (t, type) => E.timeText(t, type < 3 ? 'date' : 'time') } });
    candles = chart.addSeries(lib.CandlestickSeries, {});
    volume = chart.addSeries(lib.HistogramSeries, { priceScaleId: '', priceFormat: { type: 'volume' }, lastValueVisible: false, priceLineVisible: false });
    candles.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.24 } });
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
    theme();
    return true;
  }
  function format() {
    const last = bars[bars.length - 1], d = decimals(last && last.close);
    if (d === digits) return;
    digits = d;
    candles.applyOptions({ priceFormat: { type: 'custom', minMove: Math.pow(10, -d), formatter: p => Number(p).toLocaleString('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d }) } });
  }
  function draw(how) {
    if (how === 'none' || !candles) return;
    format();
    if (how === 'reset') { candles.setData(bars.map(b => ({ time: b.time, open: b.open, high: b.high, low: b.low, close: b.close }))); volume.setData(bars.map(volPoint)); return; }
    const b = bars[bars.length - 1];
    candles.update({ time: b.time, open: b.open, high: b.high, low: b.low, close: b.close });
    volume.update(volPoint(b));
  }
  function take(g, list, src) {
    if (g !== gen || !list.length) return false;
    draw(merge(bars, list));
    lastAt = E.now();
    if (src === 'stream' || mode !== 'stream') mode = src;
    report();
    return true;
  }

  function poll(g, s) {
    json(s.latest).then(body => take(g, parse(s.venue, body, E.now()), 'poll'), () => { if (g === gen && mode !== 'stream') { mode = 'error'; report(); } });
  }
  let polling = null;
  function startPolling(g, s) {
    if (polling !== null || g !== gen) return;
    polling = E.setInterval(() => poll(g, s), POLL);
    if (mode !== 'stream') { mode = 'poll'; report(); }
  }
  function stopPolling() { if (polling !== null) { E.clearInterval(polling); polling = null; } }
  function openStream(g, s) {
    if (g !== gen) return;
    if (!E.WebSocket) { startPolling(g, s); return; }
    let sock;
    try { sock = new E.WebSocket(s.stream); } catch { startPolling(g, s); return; }
    ws = sock;
    sock.onmessage = e => {
      let msg;
      try { msg = JSON.parse(e.data); } catch { return; }
      if (take(g, parseBinanceKlineMsg(msg), 'stream')) stopPolling();
    };
    sock.onclose = () => {
      if (ws !== sock) return;
      ws = null;
      if (g !== gen) return;
      mode = 'poll';
      startPolling(g, s);
      later(() => { if (g === gen && !ws) openStream(g, s); }, RETRY_STREAM);
      report();
    };
    sock.onerror = () => { try { sock.close(); } catch { } };
  }
  function load(g, s) {
    json(s.history).then(body => {
      if (g !== gen) return;
      bars = parse(s.venue, body, E.now());
      if (!bars.length) throw new Error('no candles');
      digits = null;
      draw('reset');
      // the latest candles at a readable width (about 7 px each), like a trading screen; the rest by scrolling
      if (chart) { const n = bars.length, k = Math.max(40, Math.floor((container.clientWidth || 700) / 7)); chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, n - k), to: n + 3 }); }
      lastAt = E.now();
      mode = s.stream ? 'connecting' : 'poll';
      if (s.stream) openStream(g, s); else startPolling(g, s);
      report();
    }).catch(() => {
      if (g !== gen) return;
      mode = 'error';
      report();
      later(() => { if (g === gen) load(g, s); }, RETRY_LOAD);
    });
  }

  // Shows a coin at an interval and keeps it live. vk: {venue, key} or null (no live chart for this coin).
  function show(vk, id, venueName) {
    const s = sources(vk, id);
    if (cur && cur.vk && vk && cur.vk.venue === vk.venue && cur.vk.key === vk.key && cur.interval === id && mode !== 'off') return;
    halt();
    gen++;
    cur = { vk, interval: id, venue: s ? s.venue : venueName || null };
    bars = [];
    lastAt = null;
    if (candles) { candles.setData([]); volume.setData([]); }
    if (!s) { mode = 'unsupported'; report(); return; }
    if (!ensureChart() || !E.fetch) { mode = 'nolib'; report(); return; }
    mode = 'loading';
    report();
    load(gen, s);
  }
  function halt() { gen++; clearTimers(); stopPolling(); closeWs(); }
  // Stops the network; the last candles stay on the chart unless clear is true.
  function stop(clear = false) {
    halt();
    if (clear) { bars = []; lastAt = null; cur = null; if (candles) { candles.setData([]); volume.setData([]); } }
    if (clear || (mode !== 'unsupported' && mode !== 'nolib')) mode = 'off';
    report();
  }
  return { show, stop, theme, status, bars: () => bars.slice() };
}

// One line under the chart.
function statusText(st, clock) {
  const iv = interval(st.interval), venue = VENUES[st.venue] || st.venue || '';
  const head = `${venue}${iv ? ' · ' + iv.adj + ' mumlar' : ''}`;
  const last = st.lastAt ? ` · son veri ${clock(st.lastAt)}${st.stale ? ' (eski)' : ''}` : '';
  switch (st.mode) {
    case 'unsupported': return `Bu coinin borsası (${venue}) tarayıcıdan okunamıyor: canlı grafik yok.`;
    case 'nolib': return 'Grafik kütüphanesi yüklenemedi: canlı grafik yok.';
    case 'loading': return `${head} · mumlar yükleniyor…`;
    case 'connecting': return `${head} · anlık akışa bağlanıyor${last}`;
    case 'stream': return `${head} · anlık akış${last}`;
    case 'poll': return `${head} · ${POLL / 1000} saniyede bir yoklama${last}`;
    case 'error': return `${head} · borsaya bağlanılamadı, yeniden denenecek${last}`;
    default: return 'Canlı fiyatlar kapalı: grafik güncellenmiyor.';
  }
}

const KriptoChart = { INTERVALS, OKX_BAR, VENUES, POLL, STALE, bar, tidy, parseBinanceKlines, parseBinanceKlineMsg, parseOkxCandles, parseGateCandles, sources, merge, decimals, tradingViewUrl, createLiveChart, statusText };
if (typeof window !== 'undefined') window.KriptoChart = KriptoChart;
if (typeof module !== 'undefined') module.exports = KriptoChart;
})();
