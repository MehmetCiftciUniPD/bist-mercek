// Live candlestick chart of the Kripto page (site/static/kripto.chart.js), with a fake chart library, WebSocket, fetch
// and timers.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, Date, JSON, String, Number, Object, Array, Set, Map, Promise, Error, encodeURIComponent, parseInt, globalThis: {} };
vm.runInNewContext(fs.readFileSync(require.resolve('../../site/static/kripto.chart.js'), 'utf8'), context);
const C = context.module.exports;
assert.deepEqual = (a, b, m) => assert.equal(JSON.stringify(a), JSON.stringify(b), m);

// candles: inconsistent or non-positive rows are dropped, never repaired; one per time, ascending
assert.deepEqual(C.bar(60, '1', '2', '0.5', '1.5', '10', true), { time: 60, open: 1, high: 2, low: 0.5, close: 1.5, value: 10, closed: true });
assert.equal(C.bar(60, 1, 1.2, 0.9, 1.3, 1, false), null, 'high below close');
assert.equal(C.bar(60, 1, 2, 1.1, 1.5, 1, false), null, 'low above open');
assert.equal(C.bar(60, 0, 2, 0.5, 1, 1, false), null, 'zero open');
assert.equal(C.bar(60.5, 1, 2, 0.5, 1, 1, false), null, 'time not whole seconds');
assert.equal(C.bar(60, 1, 2, 0.5, 1, 'x', false).value, null, 'unknown volume stays null');

// Binance REST: ms times, quote volume, the open candle is not closed
const now = 1797796500000;
const bk = C.parseBinanceKlines([
  [1797796440000, '46919.5', '46923.46', '46919.49', '46923.45', '0.09', 1797796499999, '4620.2', 124],
  [1797796380000, '46925.17', '46935.37', '46919.49', '46919.49', '2.2', 1797796439999, '104299.99', 1327],
  [1797796500000, '46923', '46924', '46900', '46901', '1', 1797796559999, '50', 3],
  [1797796560000, '5', '4', '6', '5', '1', 1797796619999, '1', 1],
  'junk'], now);
assert.deepEqual(bk.map(b => b.time), [1797796380, 1797796440, 1797796500], 'ascending, the inconsistent row dropped');
assert.deepEqual(bk.map(b => b.closed), [true, true, false]);
assert.equal(bk[0].value, 104299.99);
// Binance stream
assert.deepEqual(C.parseBinanceKlineMsg({ e: 'kline', k: { t: 1797796500000, o: '1', h: '2', l: '0.5', c: '1.5', q: '9', x: false } }),
  [{ time: 1797796500, open: 1, high: 2, low: 0.5, close: 1.5, value: 9, closed: false }]);
assert.deepEqual(C.parseBinanceKlineMsg({ e: 'trade' }), []);
// OKX: newest first, confirm flag, error replies are not candles
const ok = C.parseOkxCandles({ code: '0', data: [['1797796440000', '80.86', '80.86', '80.86', '80.86', '0', '0', '0', '0'], ['1797796380000', '80.87', '80.89', '80.84', '80.86', '3.1', '254.4', '254.45', '1']] });
assert.deepEqual(ok.map(b => [b.time, b.closed, b.value]), [[1797796380, true, 254.45], [1797796440, false, 0]]);
assert.deepEqual(C.parseOkxCandles({ code: '51001', data: [['1797796440000', '1', '1', '1', '1', '0', '0', '0', '1']] }), []);
// Gate: seconds, [t, quote volume, close, high, low, open, base volume, finished]
const gt = C.parseGateCandles([['1797768000', '147728634.7', '46380.7', '47434.6', '45900', '46503.4', '3165.7', 'true'], ['1797782400', '82740046.6', '46920.1', '46999.9', '46329.7', '46380.8', '1771.0', 'false']]);
assert.deepEqual(gt.map(b => [b.time, b.open, b.close, b.closed]), [[1797768000, 46503.4, 46380.7, true], [1797782400, 46380.8, 46920.1, false]]);

// URLs per exchange and interval; KuCoin, Bybit and unknown intervals have none
const sb = C.sources({ venue: 'binance', key: 'BTCUSDT' }, '15m');
assert.equal(sb.history, 'https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=15m&limit=500');
assert.equal(sb.latest, 'https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=15m&limit=2');
assert.equal(sb.stream, 'wss://data-stream.binance.vision/ws/btcusdt@kline_15m');
assert.equal(C.sources({ venue: 'okx', key: 'OKB-USDT' }, '1d').history, 'https://www.okx.com/api/v5/market/candles?instId=OKB-USDT&bar=1Dutc&limit=300', 'OKX days start at 00:00 UTC');
assert.equal(C.sources({ venue: 'okx', key: 'OKB-USDT' }, '1h').latest, 'https://www.okx.com/api/v5/market/candles?instId=OKB-USDT&bar=1H&limit=2');
assert.equal(C.sources({ venue: 'gate', key: 'BTW_USDT' }, '4h').history, 'https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair=BTW_USDT&interval=4h&limit=500');
assert.equal(C.sources({ venue: 'gate', key: 'BTW_USDT' }, '4h').stream, null);
assert.equal(C.sources({ venue: 'kucoin', key: 'RAIN-USDT' }, '1m'), null);
assert.equal(C.sources({ venue: 'binance', key: 'BTCUSDT' }, '2m'), null);
assert.equal(C.sources({ venue: 'binance', key: 'BTC"USDT' }, '1m'), null);
assert.equal(C.sources(null, '1m'), null);

// merge: replace the last, append one, redraw on older changes, unchanged older candles do not redraw
const b = (t, c) => C.bar(t, c, c + 1, c - 1, c, 1, false);
const series = [b(60, 10), b(120, 11)];
assert.equal(C.merge(series, [b(120, 12)]), 'last');
assert.equal(C.merge(series, [b(180, 13)]), 'last');
assert.equal(C.merge(series, [b(180, 13), b(240, 14)]), 'reset', 'replace then append: redraw');
assert.equal(C.merge(series, [b(180, 13), b(240, 15)]), 'last', 'the previous candle unchanged, the last changed');
assert.equal(C.merge(series, [b(120, 20)]), 'reset', 'an older candle changed');
assert.equal(C.merge(series, [b(30, 5)]), 'none', 'a candle older than the series is ignored');
assert.deepEqual(series.map(x => x.time), [60, 120, 180, 240]);
assert.equal(C.merge([], [b(60, 1)]), 'reset');

// decimals and the TradingView link out
assert.equal(C.decimals(46920.1), 2); assert.equal(C.decimals(3.3), 4); assert.equal(C.decimals(0.000012345), 8); assert.equal(C.decimals(null), 2);
assert.equal(C.tradingViewUrl({ pair: 'BTWUSDT', exchange: 'gate' }), 'https://www.tradingview.com/chart/?symbol=GATEIO%3ABTWUSDT');
assert.equal(C.tradingViewUrl({ pair: 'MNTUSDT', exchange: 'bybit' }), 'https://www.tradingview.com/chart/?symbol=BYBIT%3AMNTUSDT');
assert.equal(C.tradingViewUrl({ pair: '<x>', exchange: 'binance' }), null);

// the controller
let clock = 1797796500000, timerId = 0;
const timers = new Map();
const env = {
  now: () => clock,
  setTimeout: (f, ms) => { timers.set(++timerId, { f, at: clock + ms, every: 0 }); return timerId; },
  setInterval: (f, ms) => { timers.set(++timerId, { f, at: clock + ms, every: ms }); return timerId; },
  clearTimeout: id => timers.delete(id), clearInterval: id => timers.delete(id),
  timeText: (sec, kind) => kind + sec,
};
const tick = () => new Promise(r => setImmediate(r));
const advance = async ms => {
  const end = clock + ms;
  for (;;) {
    const next = [...timers.entries()].filter(([, t]) => t.at <= end).sort((a, b) => a[1].at - b[1].at)[0];
    if (!next) break;
    const [id, t] = next;
    clock = t.at;
    if (t.every) t.at += t.every; else timers.delete(id);
    t.f();
    await tick(); await tick();
  }
  clock = end;
  await tick(); await tick();
};
const sockets = [];
class FakeWS { constructor(url) { this.url = url; sockets.push(this); } close() { this.closed = true; if (this.onclose) this.onclose(); } }
env.WebSocket = FakeWS;
const calls = [];
let fail = false;
const reply = body => Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
const kl = (t, c) => [t * 1000, String(c), String(c + 1), String(c - 1), String(c), '1', t * 1000 + 59999, '100', 1];
env.fetch = url => {
  calls.push(url);
  if (fail) return Promise.resolve({ ok: false, status: 503 });
  if (url.includes('binance') && url.includes('limit=500')) return reply([kl(1797796380, 100), kl(1797796440, 101)]);
  if (url.includes('binance')) return reply([kl(1797796440, 101), kl(1797796500, 102)]);
  if (url.includes('gateio')) return reply([['1797796440', '5', '3.4', '3.5', '3.3', '3.35', '1', url.includes('limit=2') ? 'true' : 'false']]);
  return Promise.reject(new Error('unexpected ' + url));
};
// a fake Lightweight Charts: records what the page draws
const drawn = { set: 0, update: 0, last: null, options: [] };
const fakeSeries = () => ({
  applyOptions: o => drawn.options.push(o), setData: d => { drawn.set++; drawn.last = d; }, update: p => { drawn.update++; drawn.last = p; },
  priceScale: () => ({ applyOptions: () => {} }),
});
const lib = {
  CandlestickSeries: 'candles', HistogramSeries: 'histogram',
  createChart: (el, opts) => { drawn.created = (drawn.created || 0) + 1; drawn.opts = opts; return { applyOptions: () => {}, addSeries: () => fakeSeries(), timeScale: () => ({ setVisibleLogicalRange: r => { drawn.range = r; } }) }; },
};
const states = [];
const lc = C.createLiveChart({}, lib, st => states.push(st), env);

(async () => {
  // unsupported coin: no request, no chart
  lc.show(null, '15m', 'kucoin');
  assert.equal(lc.status().mode, 'unsupported');
  assert.equal(calls.length, 0);
  assert.equal(drawn.created, undefined, 'no chart for a coin without a live source');
  assert.match(C.statusText(lc.status(), () => 'T'), /\(KuCoin\) tarayıcıdan okunamıyor/);
  // Binance: history, then the kline stream
  lc.show({ venue: 'binance', key: 'BTCUSDT' }, '1m');
  assert.equal(lc.status().mode, 'loading');
  await advance(0);
  assert.equal(drawn.created, 1);
  assert.equal(drawn.opts.autoSize, true);
  assert.equal(lc.bars().length, 2);
  assert.deepEqual(drawn.range, { from: 0, to: 5 }, 'the latest candles in view');
  assert.equal(sockets.length, 1);
  assert.equal(sockets[0].url, 'wss://data-stream.binance.vision/ws/btcusdt@kline_1m');
  assert.equal(lc.status().mode, 'connecting');
  assert.match(C.statusText(lc.status(), () => 'T'), /anlık akışa bağlanıyor/);
  sockets[0].onmessage({ data: JSON.stringify({ e: 'kline', k: { t: 1797796500000, o: '101', h: '103', l: '100', c: '102.5', q: '7', x: false } }) });
  assert.equal(lc.status().mode, 'stream');
  assert.equal(lc.bars().length, 3);
  assert.equal(drawn.last.time, 1797796500, 'the new candle drawn with update');
  sockets[0].onmessage({ data: 'not json' });
  sockets[0].onmessage({ data: JSON.stringify({ e: 'kline', k: { t: 1797796500000, o: '101', h: '100', l: '100', c: '102.5', q: '7', x: false } }) });
  assert.equal(lc.bars()[2].close, 102.5, 'an inconsistent candle does not change the chart');
  assert.match(C.statusText(lc.status(), () => 'T'), /^Binance · 1 dakikalık mumlar · anlık akış · son veri T$/);
  // the stream drops: polling every 10 s, stream retried after a minute
  sockets[0].close();
  assert.equal(lc.status().mode, 'poll');
  const n = calls.length;
  await advance(10e3);
  assert.equal(calls.length, n + 1);
  assert.match(calls[calls.length - 1], /limit=2$/);
  await advance(50e3);
  assert.equal(sockets.length, 2, 'stream retried');
  sockets[1].onmessage({ data: JSON.stringify({ e: 'kline', k: { t: 1797796560000, o: '102', h: '103', l: '101', c: '102', q: '1', x: false } }) });
  const m = calls.length;
  await advance(30e3);
  assert.equal(calls.length, m, 'polling stops once the stream is back');
  // stale after 90 s without data
  await advance(61e3);
  assert.equal(lc.status().stale, true);
  assert.match(C.statusText(lc.status(), () => 'T'), /\(eski\)/);
  // another coin: the old stream closes, its late messages are ignored
  lc.show({ venue: 'gate', key: 'BTW_USDT' }, '1m');
  assert.equal(sockets[1].closed, true);
  await advance(0);
  assert.equal(lc.status().mode, 'poll');
  assert.equal(lc.bars().length, 1);
  sockets[1].onmessage && sockets[1].onmessage({ data: JSON.stringify({ e: 'kline', k: { t: 1797796620000, o: '1', h: '2', l: '1', c: '1', q: '1', x: false } }) });
  assert.equal(lc.bars().length, 1, 'a message of the previous coin is ignored');
  await advance(10e3);
  assert.equal(lc.bars()[0].closed, true, 'polled candle replaces the open one');
  // the same coin and interval again: nothing restarts
  const k = calls.length;
  lc.show({ venue: 'gate', key: 'BTW_USDT' }, '1m');
  assert.equal(calls.length, k);
  // failures: error, retried; stop clears every timer
  fail = true;
  lc.show({ venue: 'gate', key: 'BTW_USDT' }, '5m');
  await advance(0);
  assert.equal(lc.status().mode, 'error');
  assert.match(C.statusText(lc.status(), () => 'T'), /bağlanılamadı/);
  fail = false;
  await advance(30e3);
  assert.equal(lc.status().mode, 'poll', 'reloaded after the retry delay');
  lc.stop();
  assert.equal(timers.size, 0, 'every timer cleared');
  assert.equal(lc.status().mode, 'off');
  assert.equal(lc.bars().length, 1, 'stop keeps the candles');
  lc.stop(true);
  assert.equal(lc.bars().length, 0, 'stop(true) clears them');
  // no chart library: no requests
  const l2 = C.createLiveChart({}, null, () => {}, env);
  const k2 = calls.length;
  l2.show({ venue: 'binance', key: 'BTCUSDT' }, '1m');
  assert.equal(l2.status().mode, 'nolib');
  assert.equal(calls.length, k2);
  assert.match(C.statusText(l2.status(), () => 'T'), /kütüphanesi yüklenemedi/);
  console.log('kripto chart tests passed');
})().catch(e => { console.error(e); process.exit(1); });

// both live scripts share the page's global scope: loading them together must not clash
{
  const ctx = { module: { exports: {} }, Math, Date, JSON, String, Number, Object, Array, Set, Map, Promise, Error, encodeURIComponent, parseInt, globalThis: {} };
  vm.createContext(ctx);
  for (const f of ['kripto.live.js', 'kripto.chart.js']) vm.runInContext(fs.readFileSync(require.resolve('../../site/static/' + f), 'utf8'), ctx);
}
