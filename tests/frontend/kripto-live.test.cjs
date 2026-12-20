// Live prices of the Kripto page (site/static/kripto.live.js), with fake WebSocket, fetch and timers.
const assert = require('node:assert/strict');
// The app package uses ESM: evaluate the classic browser script in an isolated CommonJS context (as kripto.test.cjs).
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, Date, JSON, String, Number, Object, Array, Set, Promise, Error, encodeURIComponent, globalThis: {} };
vm.runInNewContext(fs.readFileSync(require.resolve('../../site/static/kripto.live.js'), 'utf8'), context);
const L = context.module.exports;
// objects from the script's realm: compare as JSON
assert.deepEqual = (a, b, m) => assert.equal(JSON.stringify(a), JSON.stringify(b), m);

// pair codes per exchange; KuCoin and Bybit have no browser access
assert.deepEqual(L.venueKey({ pair: 'BTCUSDT', exchange: 'binance' }), { venue: 'binance', key: 'BTCUSDT' });
assert.deepEqual(L.venueKey({ pair: 'LEOUSDT', exchange: 'okx' }), { venue: 'okx', key: 'LEO-USDT' });
assert.deepEqual(L.venueKey({ pair: 'BTWUSDT', exchange: 'gate' }), { venue: 'gate', key: 'BTW_USDT' });
assert.equal(L.venueKey({ pair: 'RAINUSDT', exchange: 'kucoin' }), null);
assert.equal(L.venueKey({ pair: 'X/USDT', exchange: 'binance' }), null);
assert.equal(L.venueKey(null), null);

// parsers keep only rows with a positive price and a time; nothing is filled in
const mini = L.parseBinanceMini([{ s: 'BTCUSDT', c: '50000.5', o: '49000', E: 1000 }, { s: 'BAD', c: '0', o: '1', E: 1 }, { s: 'NOO', c: 'x', E: 1 }, null]);
assert.deepEqual(mini, [{ key: 'BTCUSDT', price: 50000.5, open: 49000, t: 1000 }]);
assert.deepEqual(L.parseBinanceMini('nope'), []);
assert.deepEqual(L.parseBinance24h([{ symbol: 'ETHUSDT', lastPrice: '3000', openPrice: '0', closeTime: 5 }]), [{ key: 'ETHUSDT', price: 3000, open: null, t: 5 }]);
assert.deepEqual(L.parseOkx({ code: '0', data: [{ instId: 'LEO-USDT', last: '9.1', open24h: '9', ts: '7' }] }), [{ key: 'LEO-USDT', price: 9.1, open: 9, t: 7 }]);
assert.deepEqual(L.parseOkx({ code: '50011', data: [{ instId: 'LEO-USDT', last: '9', ts: '7' }] }), [], 'an OKX error reply is not a quote');
const g = L.parseGate([{ currency_pair: 'BTW_USDT', last: '3.3', change_percentage: '10' }, { currency_pair: 'Z_USDT', last: '1', change_percentage: 'NaN' }], 42);
assert.equal(g[0].key, 'BTW_USDT'); assert.equal(g[0].t, 42); assert.ok(Math.abs(g[0].open - 3) < 1e-9);
assert.equal(g[1].open, null, 'unknown 24h change: no open');

// view: change since the data's last daily close, 24h change, stale after STALE ms
const v = L.liveView({ price: 110, open: 100, t: 0 }, 100, 1000);
assert.ok(Math.abs(v.sinceClose - 0.1) < 1e-12 && Math.abs(v.chg24 - 0.1) < 1e-12 && v.stale === false);
assert.equal(L.liveView({ price: 110, open: null, t: 0 }, null, L.STALE + 1).stale, true);
assert.equal(L.liveView({ price: 110, open: null, t: 0 }, null, 0).sinceClose, null);
assert.equal(L.liveView(null, 100, 0), null);
assert.equal(L.liveView({ price: 0, t: 0 }, 100, 0), null);

// REST URLs are chunked and encoded
const urls = L.binanceUrls(Array.from({ length: 250 }, (_, i) => 'C' + i + 'USDT'));
assert.equal(urls.length, 3);
assert.match(urls[0], /symbols=%5B%22C0USDT%22/);

// the feed: stream first; on close it polls REST and retries the stream; OKX and Gate are polled; stop clears all
let clock = 1e6, timerId = 0;
const timers = new Map();
const env = {
  now: () => clock,
  setTimeout: (f, ms) => { timers.set(++timerId, { f, at: clock + ms, every: 0 }); return timerId; },
  setInterval: (f, ms) => { timers.set(++timerId, { f, at: clock + ms, every: ms }); return timerId; },
  clearTimeout: id => timers.delete(id), clearInterval: id => timers.delete(id),
};
const advance = async ms => {
  const end = clock + ms;
  for (;;) {
    const next = [...timers.entries()].filter(([, t]) => t.at <= end).sort((a, b) => a[1].at - b[1].at)[0];
    if (!next) break;
    const [id, t] = next;
    clock = t.at;
    if (t.every) t.at += t.every; else timers.delete(id);
    t.f();
    await new Promise(r => setImmediate(r));
  }
  clock = end;
  await new Promise(r => setImmediate(r));
};
const sockets = [];
class FakeWS { constructor(url) { this.url = url; sockets.push(this); } close() { this.closed = true; if (this.onclose) this.onclose(); } }
const calls = [];
const reply = body => Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
env.WebSocket = FakeWS;
env.fetch = url => {
  calls.push(url);
  if (url.includes('binance')) return reply([{ symbol: 'BTCUSDT', lastPrice: '51000', openPrice: '50000', closeTime: clock }]);
  if (url.includes('okx')) return reply({ code: '0', data: [{ instId: 'LEO-USDT', last: '9.5', open24h: '9', ts: String(clock) }, { instId: 'OTHER-USDT', last: '1', ts: '1' }] });
  if (url.includes('gate')) return reply([{ currency_pair: 'BTW_USDT', last: '3.5', change_percentage: '-2' }]);
  return Promise.reject(new Error('unexpected ' + url));
};
const coins = [{ sym: 'BTC', pair: 'BTCUSDT', exchange: 'binance', close: 50000 }, { sym: 'LEO', pair: 'LEOUSDT', exchange: 'okx', close: 9 },
  { sym: 'BTW', pair: 'BTWUSDT', exchange: 'gate', close: 3.4 }, { sym: 'RAIN', pair: 'RAINUSDT', exchange: 'kucoin', close: 1 }];
let paints = 0;
const live = L.createLive(coins, () => paints++, env);

(async () => {
  live.start();
  await advance(0);
  assert.equal(sockets.length, 1);
  assert.match(sockets[0].url, /^wss:\/\/data-stream\.binance\.vision\//);
  assert.equal(calls.filter(u => u.includes('okx')).length, 1);
  assert.equal(calls.filter(u => u.includes('gate')).length, 1);
  assert.equal(calls.filter(u => u.includes('binance')).length, 1, 'one REST read fills every price at start');
  assert.equal(live.view(coins[0]).price, 51000);
  // a stream message updates BTC; other symbols are ignored
  sockets[0].onmessage({ data: JSON.stringify([{ s: 'BTCUSDT', c: '50500', o: '50000', E: clock }, { s: 'XUSDT', c: '1', E: clock }]) });
  await advance(1000);
  assert.ok(paints >= 1, 'painted after quotes');
  assert.equal(live.view(coins[0]).price, 50500);
  assert.ok(Math.abs(live.view(coins[0]).sinceClose - 0.01) < 1e-12);
  assert.equal(live.view(coins[1]).price, 9.5);
  assert.equal(live.view(coins[2]).price, 3.5);
  assert.equal(live.view(coins[3]), null, 'KuCoin: no live price');
  assert.equal(live.quote({ pair: 'OTHERUSDT', exchange: 'okx' }), null, 'only the page\'s pairs are kept');
  assert.deepEqual(live.status().mode, { binance: 'stream', okx: 'poll', gate: 'poll' });
  assert.match(L.statusText(live.status(), 1, t => 'T'), /Binance 1 coin \(anlık akış\), OKX 1 coin \(yoklama\), Gate 1 coin \(yoklama\) · son fiyat T · 1 coinde canlı fiyat yok/);
  // the stream drops: REST polling starts, the stream is retried after a minute
  sockets[0].close();
  await advance(0);
  assert.equal(live.status().mode.binance, 'poll');
  assert.equal(calls.filter(u => u.includes('binance')).length, 2);
  assert.equal(live.view(coins[0]).price, 51000);
  await advance(20e3);
  assert.equal(calls.filter(u => u.includes('binance')).length, 3, 'polled every 20 s');
  await advance(40e3);
  assert.equal(sockets.length, 2, 'stream retried');
  sockets[1].onmessage({ data: JSON.stringify([{ s: 'BTCUSDT', c: '52000', o: '50000', E: clock }]) });
  const before = calls.filter(u => u.includes('binance')).length;
  await advance(60e3);
  assert.equal(calls.filter(u => u.includes('binance')).length, before, 'polling stops once the stream is back');
  // stale after 90 s without a quote
  await advance(91e3);
  assert.equal(live.view(coins[0]).stale, true);
  // stop: no timers, socket closed, nothing shown
  live.stop();
  assert.equal(timers.size, 0, 'every timer cleared');
  assert.equal(sockets[1].closed, true);
  assert.equal(live.running(), false);
  assert.deepEqual(live.status().mode, { binance: 'off', okx: 'off', gate: 'off' });
  // no WebSocket at all: REST from the start
  const env2 = { ...env, WebSocket: null };
  const l2 = L.createLive([coins[0]], () => {}, env2);
  const n0 = calls.length;
  l2.start();
  await advance(0);
  assert.ok(calls.slice(n0).some(u => u.includes('binance')));
  l2.stop();
  console.log('kripto live tests passed');
})().catch(e => { console.error(e); process.exit(1); });
