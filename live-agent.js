// Live price agent: the page itself asks the source for fresh BIST quotes instead of waiting for the CI run
// that rebuilds live.json (GitHub's schedule can delay it for hours). One POST carries every listed share and
// XU100, so a poll costs a single request.
//
// Source: TradingView's public scanner (scanner.tradingview.com/turkey/scan). It answers a text/plain POST
// with Access-Control-Allow-Origin for this site, so a browser can call it directly (application/json would
// need a preflight the server does not allow). BIST data on the free source is ~15 minutes delayed
// (update_mode "delayed_streaming_900"): this makes the DELAY short again, it does not make the exchange
// real-time. The scanner gives no trade time (`time` is the day's bar, 09:00), so `t` is worked out: see quoteTime.
//
// Shape matches live.json's: { fetchedAt, source, delay, prices: {CODE: {p, t}}, index: {XU100: {p, t}} }.
// Each price is checked against the previous close (inside the ±10% band, loosely ±11%) exactly as live.py
// does; anything else is dropped, never guessed. A failed poll leaves the previous state in place.
(function (root) {
  'use strict';
  const SCAN = 'https://scanner.tradingview.com/turkey/scan';
  const SCAN_FX = 'https://scanner.tradingview.com/forex/scan';
  const SCAN_CFD = 'https://scanner.tradingview.com/cfd/scan';
  const SCAN_BONDS = 'https://scanner.tradingview.com/bonds/scan';
  const COLS = ['close', 'change', 'time', 'update_mode'];
  // The market strip's instruments on the scanner, with the ticker each one has there (`BIST:` on the turkey
  // scan, `FX_IDC:` on the forex scan, `TVC:` on the cfd and bonds scans; all four answer this site's origin). The strip
  // shows the DAY's change from `change` (percent against the previous close; basis points for a yield).
  // XUSIN is not on the scanner and stays on the weekly close (the strip marks it).
  const INSTRUMENTS = {
    XU100: ['turkey', 'BIST:XU100', 'eq'], XU030: ['turkey', 'BIST:XU030', 'eq'], XBANK: ['turkey', 'BIST:XBANK', 'eq'],
    USDTRY: ['forex', 'FX_IDC:USDTRY', 'fx'], EURTRY: ['forex', 'FX_IDC:EURTRY', 'fx'],
    GOLD: ['cfd', 'TVC:GOLD', 'fx'], BRENT: ['cfd', 'TVC:UKOIL', 'fx'], VIX: ['cfd', 'TVC:VIX', 'fx'],
    US10Y: ['bonds', 'TVC:US10Y', 'yield'],
  };
  const SCAN_FOR = { turkey: SCAN, forex: SCAN_FX, cfd: SCAN_CFD, bonds: SCAN_BONDS };
  const DELAY_SECONDS = 900;            // BIST free delay, stated by the source (update_mode delayed_streaming_900)
  const MAX_MOVE = 0.11;                // BIST daily limit ±10%, checked loosely like live.py

  const istDay = t => new Date(t * 1000 + 3 * 3600e3).toISOString().slice(0, 10);

  // tickers: ['THYAO', ...]; returns the scanner body.
  function body(tickers) {
    return JSON.stringify({ symbols: { tickers: tickers.map(c => 'BIST:' + c) }, columns: COLS });
  }

  // The time a BIST quote can stand for: 15 minutes before it was received (the source's delay), and never after its
  // session's end (18:10; 12:40 on a half day). Stamping the receive moment wrote "son işlem 23:00" on an evening and
  // let an alarm set after the close fire on a price from before it.
  function quoteTime(bar, nowSec) {
    const midnight = Date.parse(istDay(bar) + 'T00:00:00+03:00') / 1000;
    const half = root.Freshness && root.Freshness.halfDay && root.Freshness.halfDay(istDay(bar));
    return Math.max(bar, Math.min(nowSec - DELAY_SECONDS, midnight + (half ? 12 * 60 + 40 : 18 * 60 + 10) * 60));
  }

  // The 5-minute bars of the session (live.json: `s` per share, `bars`) kept on the agent's prices, which have none.
  function withBars(state, from) {
    if (!from || !from.bars || state.bars === from.bars) return state;
    const prices = {};
    for (const [c, q] of Object.entries(state.prices)) { const s = from.prices && from.prices[c] && from.prices[c].s; prices[c] = s ? { ...q, s } : q; }
    return { ...state, prices, bars: from.bars };
  }

  // Did any price, index level or strip quote change? (Times move on every poll; they alone are no news after the close.)
  function changed(a, b) {
    if (!a || !b) return true;
    const sig = d => JSON.stringify([Object.entries(d.prices || {}).map(([c, q]) => [c, q.p, istDay(q.t)]).sort((x, y) => (x[0] < y[0] ? -1 : 1)),
      Object.values(d.index || {}).map(q => q.p), Object.entries(d.instruments || {}).map(([k, q]) => [k, q.p, q.chg]).sort((x, y) => (x[0] < y[0] ? -1 : 1))]);
    return sig(a) !== sig(b);
  }

  // Scanner answer -> { prices: {CODE: {p, t}}, index: {XU100: {p, t}}, delay } (no close check here).
  function parse(json, tickers, now = Date.now()) {
    const rows = (json && json.data) || [];
    const out = { prices: {}, index: {}, delay: DELAY_SECONDS };
    const nowSec = Math.floor(now / 1000);
    for (const row of rows) {
      const sym = String(row.s || '');
      if (!sym.startsWith('BIST:')) continue;
      const code = sym.slice(5);
      const d = row.d || [];
      const p = d[0], bar = d[2];
      if (typeof p !== 'number' || !(p > 0) || typeof bar !== 'number' || !(bar > 0)) continue;
      const t = quoteTime(bar, nowSec);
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

  // Instruments for the strip: one POST per scanner group, each with that group's tickers.
  // Returns { KEY: { p, chg, t, kind } } (chg in percent, or basis points for a yield; never null-filled).
  function instrumentBodies() {
    const groups = {};
    for (const [key, [scan, ticker, kind]] of Object.entries(INSTRUMENTS)) (groups[scan] = groups[scan] || []).push([key, ticker, kind]);
    return Object.entries(groups).map(([scan, list]) => ({ scan, tickers: list.map(x => x[1]), keys: list.map(([k]) => k), kinds: list.map(x => x[2]),
      body: JSON.stringify({ symbols: { tickers: list.map(x => x[1]) }, columns: ['close', 'change', 'time', 'change_abs'] }) }));
  }

  function parseInstruments(json, keys, kinds, now = Date.now()) {
    const rows = (json && json.data) || [], out = {};
    const nowSec = Math.floor(now / 1000);
    for (const row of rows) {
      const sym = String(row.s || '');
      const key = keys.find(k => INSTRUMENTS[k][1] === sym);
      if (!key) continue;
      const kind = INSTRUMENTS[key][2], d = row.d || [];
      const p = d[0], bar = d[2];
      // A yield moves in basis points (4,98 -> 5,02 is 4 bp); its percent change would read as a price's.
      const chg = kind === 'yield' ? (typeof d[3] === 'number' ? d[3] * 100 : null) : d[1];
      if (typeof p !== 'number' || !(p > 0) || typeof chg !== 'number' || !Number.isFinite(chg)) continue;
      const t = typeof bar === 'number' && bar > 0 ? (kind === 'eq' ? quoteTime(bar, nowSec) : bar) : null;   // elsewhere: the day's bar
      out[key] = { p, chg, t, kind };
    }
    return out;
  }

  async function pollInstruments(fetchImpl, now = Date.now()) {
    const f = fetchImpl || (typeof fetch === 'function' ? fetch : null);
    if (!f) return null;
    const out = {};
    await Promise.all(instrumentBodies().map(async g => {
      try {
        const res = await f(SCAN_FOR[g.scan], { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: g.body });
        if (!res || !res.ok) return;
        Object.assign(out, parseInstruments(await res.json(), g.keys, g.kinds, now));
      } catch { /* this group failed; the others still count */ }
    }));
    return Object.keys(out).length ? out : null;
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

  const api = { SCAN, SCAN_FX, SCAN_CFD, SCAN_BONDS, COLS, DELAY_SECONDS, MAX_MOVE, INSTRUMENTS, quoteTime, withBars, changed, body, parse, check, poll, instrumentBodies, parseInstruments, pollInstruments, intervalFor, istDay };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.LiveAgent = api;
})(typeof window !== 'undefined' ? window : globalThis);
