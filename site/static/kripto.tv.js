'use strict';
// TradingView's free embeddable Advanced Chart for the open coin (drawing tools, indicators, intervals), loaded from
// TradingView when the chart section first comes into view. Its data comes from TradingView, inside TradingView's own
// frame; this page reads nothing from it. When the widget cannot load (blocked script, no frame after FAIL_MS), the
// page falls back to its own chart (kripto.chart.js).
(function () {   // own scope: classic scripts share top-level names
const SCRIPT = 'https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js';
const FRAME = /^https:\/\/([a-z0-9-]+\.)?tradingview(-widget)?\.com\//;
const FAIL_MS = 15e3;
const PREFIX = { binance: 'BINANCE', okx: 'OKX', gate: 'GATEIO', kucoin: 'KUCOIN', bybit: 'BYBIT' };
const INTERVAL = { '1m': '1', '5m': '5', '15m': '15', '1h': '60', '4h': '240', '1d': 'D' };

// "EXCHANGE:PAIR" on TradingView for a coin of crypto.json, or null.
function tvSymbol(c) {
  if (!c || !PREFIX[c.exchange] || typeof c.pair !== 'string' || !/^[A-Z0-9]+USDT$/.test(c.pair)) return null;
  return PREFIX[c.exchange] + ':' + c.pair;
}

// The widget's settings. colors: {pane, line} of the page theme.
function config(symbol, { light = false, interval = '15m', colors = {} } = {}) {
  return {
    autosize: true, symbol, interval: INTERVAL[interval] || '15', timezone: 'Europe/Istanbul', locale: 'tr',
    // Daily candles open on one year: with a longer range TradingView switches to weekly candles by itself. Shorter intervals open on the widget's own default.
    ...(interval === '1d' ? { range: '12M' } : {}),
    theme: light ? 'light' : 'dark', style: '1',
    backgroundColor: colors.pane || (light ? '#ffffff' : '#151e2a'), gridColor: colors.grid || (light ? 'rgba(204,214,224,0.5)' : 'rgba(49,66,85,0.5)'),
    hide_side_toolbar: false, hide_top_toolbar: false, withdateranges: true, save_image: true, allow_symbol_change: false,
    calendar: false, details: false, hotlist: false, hide_volume: false,
    studies: ['STD;RSI'],
    support_host: 'https://www.tradingview.com',
  };
}

// Puts the widget into box (replacing what is there). onFail() when its script errors or no TradingView frame appears
// in FAIL_MS. Returns a function that removes it. doc/env are for tests.
function mount(box, cfg, onFail, env = {}) {
  const doc = env.document || document;
  const later = env.setTimeout || ((f, ms) => setTimeout(f, ms)), cancel = env.clearTimeout || (id => clearTimeout(id));
  box.textContent = '';
  const wrap = doc.createElement('div'), inner = doc.createElement('div'), s = doc.createElement('script');
  wrap.className = 'tradingview-widget-container';
  inner.className = 'tradingview-widget-container__widget';
  s.src = SCRIPT;
  s.async = true;
  s.textContent = JSON.stringify(cfg);          // the embed script reads its settings from its own text
  let done = false;
  const fail = () => { if (done) return; done = true; cancel(timer); onFail(); };
  s.onerror = fail;
  const timer = later(() => {
    const f = wrap.querySelector('iframe');
    if (!f || !FRAME.test(f.src || '')) fail(); else done = true;
  }, FAIL_MS);
  const credit = doc.createElement('div'), link = doc.createElement('a');
  credit.className = 'tradingview-widget-copyright';
  link.href = 'https://www.tradingview.com/';
  link.target = '_blank';
  link.rel = 'noopener noreferrer nofollow';
  link.textContent = 'Grafik ve verisi: TradingView';
  credit.appendChild(link);
  wrap.appendChild(inner);
  wrap.appendChild(credit);
  wrap.appendChild(s);
  box.appendChild(wrap);
  return () => { done = true; cancel(timer); box.textContent = ''; };
}

const KriptoTV = { SCRIPT, FRAME, FAIL_MS, INTERVAL, tvSymbol, config, mount };
if (typeof window !== 'undefined') window.KriptoTV = KriptoTV;
if (typeof module !== 'undefined') module.exports = KriptoTV;
})();
