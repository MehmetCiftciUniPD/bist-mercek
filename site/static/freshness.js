// Data freshness: has a later session closed than the one the published data were built from?
// GitHub drops many scheduled runs, so the close of a session can stay unprocessed for hours or
// a day. The delayed prices (live.json) carry each share's last trade time: trades on a day after
// the data's close date, once that session's closing auction is over, show that a newer close
// exists. No holiday calendar is needed: a holiday has no trades.
(function (root) {
  'use strict';

  const IST = 3 * 3600e3;          // Istanbul is UTC+3 all year (no daylight saving since 2016)
  const DONE = 18 * 60 + 30;       // minutes after Istanbul midnight: the closing auction is over
  const MIN_SHARES = 20;           // trades of at least this many shares mark a real session, not a stray stamp

  const istDay = ms => new Date(ms + IST).toISOString().slice(0, 10);

  // priceDate: 'YYYY-MM-DD' of the data's close; tradeTimes: unix seconds of delayed trades; now: ms.
  // Returns the latest Istanbul day after priceDate with a finished session, else null.
  function missedClose(priceDate, tradeTimes, now) {
    if (!priceDate || !Array.isArray(tradeTimes) || !Number.isFinite(now)) return null;
    const today = istDay(now), minutes = ((now + IST) % 864e5) / 6e4;
    const count = {};
    for (const t of tradeTimes) {
      if (!Number.isFinite(t)) continue;
      const d = istDay(t * 1000);
      if (d <= priceDate || d > today || (d === today && minutes < DONE)) continue;
      count[d] = (count[d] || 0) + 1;
    }
    const days = Object.keys(count).filter(d => count[d] >= MIN_SHARES).sort();
    return days.length ? days[days.length - 1] : null;
  }

  const api = { missedClose, istDay };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Freshness = api;
})(typeof window !== 'undefined' ? window : globalThis);
