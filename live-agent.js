// Live price agent: the page itself asks the source for fresh BIST quotes instead of waiting for the CI run
// that rebuilds live.json (GitHub's schedule can delay it for hours). One POST carries every listed share and
// XU100, so a poll costs a single request.
//
// Source: TradingView's public scanner (scanner.tradingview.com/turkey/scan). It answers a text/plain POST
// with Access-Control-Allow-Origin for this site, so a browser can call it directly (application/json would
// need a preflight the server does not allow). BIST data on the free source is ~15 minutes delayed
// (update_mode "delayed_streaming_900"): this makes the DELAY short again, it does not make the exchange
// real-time. The scanner's timestamp is the quote time and is carried through as `t`.
//
// Shape matches live.json's: { fetchedAt, source, delay, prices: {CODE: {p, t}}, index: {XU100: {p, t}} }.
// Each price is checked against the previous close (inside the ±10% band, loosely ±11%) exactly as live.py
// does; anything else is dropped, never guessed. A failed poll leaves the previous state in place.
(function (root) {
  'use strict';
  const SCAN = 'https://scanner.tradingview.com/turkey/scan';
  const COLS = ['close', 'change', 'time', 'update_mode'];
  const DELAY_SECONDS = 900;            // BIST free delay, stated by the source (update_mode delayed_streaming_900)
  const MAX_MOVE = 0.11;                // BIST daily limit ±10%, checked loosely like live.py

  const istDay = t => new Date(t * 1000 + 3 * 3600e3).toISOString().slice(0, 10);

  // tickers: ['THYAO', ...]; returns the scanner body.
  function body(tickers) {
    return JSON.stringify({ symbols: { tickers: tickers.map(c => 'BIST:' + c) }, columns: COLS });
  }

  // Scanner answer -> { prices: {CODE: {p, t}}, index: {XU100: {p, t}}, delay } (no close check here).
  // TradingView's `time` is the session's bar time (09:00 Istanbul), not the last trade: when that day is today
  // (the session is under way) the quote time is stamped from the receive moment, so the page shows a time that
  // moves during the day; otherwise (weekend, after midnight) the bar day is kept, which is what decides
  // 'closed' vs 'delayed' on the page.
  function parse(json, tickers, now = Date.now()) {
    const rows = (json && json.data) || [];
    const out = { prices: {}, index: {}, delay: DELAY_SECONDS };
    const today = istDay(now / 1000), nowSec = Math.floor(now / 1000);
    for (const row of rows) {
      const sym = String(row.s || '');
      if (!sym.startsWith('BIST:')) continue;
      const code = sym.slice(5);
      const d = row.d || [];
      const p = d[0], bar = d[2];
      if (typeof p !== 'number' || !(p > 0) || typeof bar !== 'number' || !(bar > 0)) continue;
      const t = istDay(bar) === today ? nowSec : bar;
      if (code === 'XU100') out.index.XU100 = { p, t };
      else out.prices[code] = { p, t };
    }
    return out;
  }

  // Drop a quote that cannot be the share's price: not inside the ±10% band of its last official close
  // (loose ±11%), or the wrong currency's order of magnitude. Same rule as research/live.py.
  function check(parsed, closes) {
    const out = { ...parsed, prices: {} };
    for (const [code, q] of Object.entries(parsed.prices)) {
      const ref = closes && closes[code];
      if (typeof ref !== 'number' || !(ref > 0)) { out.prices[code] = q; continue; }   // no close to check against: keep
      const move = q.p / ref - 1;
      if (Math.abs(move) <= MAX_MOVE) out.prices[code] = q;
    }
    return out;
  }

  // A poll: one POST for the whole list. Resolves with the parsed (and checked) state, or null on any failure.
  async function poll(tickers, closes, fetchImpl) {
    const f = fetchImpl || (typeof fetch === 'function' ? fetch : null);
    if (!f || !tickers || !tickers.length) return null;
    try {
      const res = await f(SCAN, { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: body(tickers) });
      if (!res || !res.ok) return null;
      const json = await res.json();
      const parsed = parse(json, tickers);
      if (!Object.keys(parsed.prices).length && !parsed.index.XU100) return null;
      return check(parsed, closes);
    } catch { return null; }
  }

  // Poll cadence: every `fast` ms while the tab is visible and a session can be live, slower when hidden.
  // A session can be live on weekdays 09:45–18:15 Istanbul (the auction ends 18:00 + a margin); outside that the
  // quotes do not change and the poll backs off to `slow`.
  function intervalFor(now, fast = 20000, slow = 180000) {
    const d = new Date(now + 3 * 3600e3);   // Istanbul
    const wd = d.getUTCDay(), m = d.getUTCHours() * 60 + d.getUTCMinutes();
    const session = wd >= 1 && wd <= 5 && m >= 9 * 60 + 45 && m <= 18 * 60 + 15;
    const hidden = typeof document !== 'undefined' && document.visibilityState === 'hidden';
    return session && !hidden ? fast : slow;
  }

  const api = { SCAN, COLS, DELAY_SECONDS, MAX_MOVE, body, parse, check, poll, intervalFor, istDay };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.LiveAgent = api;
})(typeof window !== 'undefined' ? window : globalThis);
