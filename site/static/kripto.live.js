'use strict';
// Live prices for the Kripto page, fetched by the visitor's browser from public exchange market data (no key, no
// server). The technical analysis stays on completed daily bars; a live price is shown next to it, never mixed in.
// - Binance: the 24-hour ticker of the page's pairs once at start (data-api.binance.vision), then the all-market mini
//   ticker stream (wss://data-stream.binance.vision, about one message a second, only pairs that traded); when the
//   stream is not available, the 24-hour ticker every POLL_BINANCE ms.
// - OKX: all spot tickers every POLL_OTHER ms. Gate: each pair's ticker every POLL_OTHER ms.
// - KuCoin and Bybit do not allow browser requests from another site (no CORS): no live price for their coins.
// A quote older than STALE ms is marked stale. Nothing is filled in or guessed.

const STALE = 90e3, POLL_BINANCE = 20e3, POLL_OTHER = 30e3, RETRY_STREAM = 60e3, PAINT = 1e3;
const STREAM = 'wss://data-stream.binance.vision/ws/!miniTicker@arr';
const BINANCE = 'https://data-api.binance.vision/api/v3/ticker/24hr?symbols=';
const OKX = 'https://www.okx.com/api/v5/market/tickers?instType=SPOT';
const GATE = 'https://api.gateio.ws/api/v4/spot/tickers?currency_pair=';
const VENUES = { binance: 'Binance', okx: 'OKX', gate: 'Gate' };

const pos = x => { const v = typeof x === 'string' && x.trim() !== '' ? Number(x) : x; return typeof v === 'number' && Number.isFinite(v) && v > 0 ? v : null; };

// The exchange and its pair code for a coin of crypto.json (pair is "<SYM>USDT" on every exchange there).
function venueKey(c) {
  if (!c || typeof c.pair !== 'string' || !/^[A-Z0-9]+USDT$/.test(c.pair)) return null;
  const base = c.pair.slice(0, -4);
  if (c.exchange === 'binance') return { venue: 'binance', key: c.pair };
  if (c.exchange === 'okx') return { venue: 'okx', key: base + '-USDT' };
  if (c.exchange === 'gate') return { venue: 'gate', key: base + '_USDT' };
  return null;
}

// Each parser returns [{key, price, open, t}]: last price, price 24 hours ago (null when unknown), quote time in ms.
function parseBinanceMini(rows) {
  return (Array.isArray(rows) ? rows : []).map(r => ({ key: r && r.s, price: pos(r && r.c), open: pos(r && r.o), t: pos(r && r.E) }))
    .filter(q => typeof q.key === 'string' && q.price && q.t);
}
function parseBinance24h(rows) {
  return (Array.isArray(rows) ? rows : []).map(r => ({ key: r && r.symbol, price: pos(r && r.lastPrice), open: pos(r && r.openPrice), t: pos(r && r.closeTime) }))
    .filter(q => typeof q.key === 'string' && q.price && q.t);
}
function parseOkx(doc) {
  const rows = doc && doc.code === '0' && Array.isArray(doc.data) ? doc.data : [];
  return rows.map(r => ({ key: r && r.instId, price: pos(r && r.last), open: pos(r && r.open24h), t: pos(r && r.ts) }))
    .filter(q => typeof q.key === 'string' && q.price && q.t);
}
function parseGate(rows, now) {
  return (Array.isArray(rows) ? rows : []).map(r => {
    const price = pos(r && r.last), chg = Number(r && r.change_percentage);
    const open = price && Number.isFinite(chg) && chg > -100 ? pos(price / (1 + chg / 100)) : null;
    return { key: r && r.currency_pair, price, open, t: now, arrived: true };      // Gate's ticker has no time: the time it arrived, and the page says so
  }).filter(q => typeof q.key === 'string' && q.price);
}

// What the page shows for a coin: live price, 24-hour change, change since the last daily close of the data, age.
function liveView(q, close, now) {
  if (!q || !pos(q.price)) return null;
  return {
    price: q.price,
    chg24: pos(q.open) ? q.price / q.open - 1 : null,
    sinceClose: pos(close) ? q.price / close - 1 : null,
    t: q.t,
    ...(q.arrived ? { arrived: true } : {}),
    stale: now - q.t > STALE,
  };
}

// The Binance REST URLs for a list of pairs, at most `size` pairs a request (URL length).
function binanceUrls(keys, size = 100) {
  const out = [];
  for (let i = 0; i < keys.length; i += size) out.push(BINANCE + encodeURIComponent(JSON.stringify(keys.slice(i, i + size))));
  return out;
}

// The live feed. env: {WebSocket, fetch, now, setTimeout, clearTimeout, setInterval, clearInterval} (the browser's by
// default; tests pass fakes). onChange is called at most once a PAINT ms after new quotes arrive.
function createLive(coins, onChange, env = {}) {
  const E = {
    WebSocket: env.WebSocket || (typeof WebSocket !== 'undefined' ? WebSocket : null),
    fetch: env.fetch || (typeof fetch !== 'undefined' ? (u, o) => fetch(u, o) : null),
    now: env.now || (() => Date.now()),
    // wrapped: a browser timer function called as a method of another object throws "Illegal invocation"
    setTimeout: env.setTimeout || ((f, ms) => setTimeout(f, ms)), clearTimeout: env.clearTimeout || (id => clearTimeout(id)),
    setInterval: env.setInterval || ((f, ms) => setInterval(f, ms)), clearInterval: env.clearInterval || (id => clearInterval(id)),
  };
  const want = { binance: new Set(), okx: new Set(), gate: new Set() };
  for (const c of coins || []) { const v = venueKey(c); if (v) want[v.venue].add(v.key); }
  const quotes = {}, mode = { binance: 'off', okx: 'off', gate: 'off' };
  let ws = null, timers = [], paintTimer = null, running = false, lastAt = null;

  const store = (venue, list) => {
    let n = 0;
    for (const q of list) if (want[venue].has(q.key)) { quotes[venue + ':' + q.key] = q; n++; }
    if (n) { lastAt = E.now(); schedule(); }
    return n;
  };
  const schedule = () => {
    if (paintTimer !== null) return;
    paintTimer = E.setTimeout(() => { paintTimer = null; if (running) onChange(); }, PAINT);
  };
  const json = url => E.fetch(url, { cache: 'no-store' }).then(r => (r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status))));
  const every = (ms, fn) => { fn(); timers.push(E.setInterval(fn, ms)); };

  const pollBinance = () => Promise.all(binanceUrls([...want.binance]).map(u => json(u).then(rows => store('binance', parseBinance24h(rows)))))
    .then(() => { if (mode.binance !== 'stream') mode.binance = 'poll'; }, () => { if (mode.binance !== 'stream') mode.binance = 'error'; schedule(); });
  let polling = null;
  const startPolling = () => {
    if (polling !== null || !running) return;
    pollBinance();
    polling = E.setInterval(pollBinance, POLL_BINANCE);
  };
  const stopPolling = () => { if (polling !== null) { E.clearInterval(polling); polling = null; } };
  const openStream = () => {
    if (!running || !want.binance.size) return;
    if (!E.WebSocket) { startPolling(); return; }
    let s;
    try { s = new E.WebSocket(STREAM); } catch { startPolling(); return; }
    ws = s;
    s.onmessage = e => {
      let rows;
      try { rows = JSON.parse(e.data); } catch { return; }
      store('binance', parseBinanceMini(rows));
      if (mode.binance !== 'stream') { mode.binance = 'stream'; stopPolling(); schedule(); }
    };
    s.onclose = () => {
      if (ws !== s) return;
      ws = null;
      if (!running) return;
      mode.binance = 'poll';
      startPolling();
      timers.push(E.setTimeout(openStream, RETRY_STREAM));
    };
    s.onerror = () => { try { s.close(); } catch { } };
  };

  function start() {
    if (running) return;
    running = true;
    // the stream sends only the pairs that traded in the last second: one REST read fills every price at once
    if (want.binance.size) pollBinance();
    openStream();
    if (want.okx.size) every(POLL_OTHER, () => json(OKX).then(d => { store('okx', parseOkx(d)); mode.okx = 'poll'; }, () => { mode.okx = 'error'; schedule(); }));
    if (want.gate.size) every(POLL_OTHER, () => Promise.all([...want.gate].map(k => json(GATE + encodeURIComponent(k))
      .then(rows => store('gate', parseGate(rows, E.now())))))
      .then(() => { mode.gate = 'poll'; }, () => { mode.gate = 'error'; schedule(); }));
  }
  function stop() {
    running = false;
    for (const t of timers) { E.clearInterval(t); E.clearTimeout(t); }
    timers = [];
    stopPolling();
    if (paintTimer !== null) { E.clearTimeout(paintTimer); paintTimer = null; }
    const s = ws; ws = null;
    if (s) { try { s.close(); } catch { } }
    for (const k of Object.keys(mode)) mode[k] = 'off';
  }
  return {
    start, stop,
    running: () => running,
    quote: c => { const v = venueKey(c); return v ? quotes[v.venue + ':' + v.key] || null : null; },
    view: c => { const v = venueKey(c); return v ? liveView(quotes[v.venue + ':' + v.key], c.close, E.now()) : null; },
    status: () => ({ mode: { ...mode }, counts: { binance: want.binance.size, okx: want.okx.size, gate: want.gate.size }, lastAt }),
  };
}

// One line for the page: which exchanges are live and how.
function statusText(st, unsupported, clock) {
  // One short line; why some coins have no live price (KuCoin and Bybit cannot be read from a browser) is in the method notes.
  const how = { stream: 'anlık', poll: 'yoklama', error: 'bağlantı yok', off: 'kapalı' };
  const parts = Object.keys(VENUES).filter(k => st.counts[k]).map(k => `${VENUES[k]} ${st.counts[k]} (${how[st.mode[k]] || st.mode[k]})`);
  const last = st.lastAt ? ` · son fiyat ${clock(st.lastAt)}` : '';
  const none = unsupported ? ` · ${unsupported} coinde canlı fiyat yok` : '';
  return (parts.length ? 'Canlı: ' + parts.join(', ') : 'Canlı fiyat yok') + last + none + '.';
}

const KriptoLive = { STALE, venueKey, parseBinanceMini, parseBinance24h, parseOkx, parseGate, liveView, binanceUrls, createLive, statusText, VENUES };
if (typeof window !== 'undefined') window.KriptoLive = KriptoLive;
if (typeof module !== 'undefined') module.exports = KriptoLive;
