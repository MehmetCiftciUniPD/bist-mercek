// Data freshness: has a later session closed than the one the published data were built from?
// GitHub drops many scheduled runs, so the close of a session can stay unprocessed for hours or
// a day. The delayed prices (live.json) carry each share's last trade time: trades on a day after
// the data's close date, once that session's closing auction is over, show that a newer close
// exists (`sure`). When the delayed prices are as old as the data (no run at all), the latest weekday
// whose session has ended stands in, skipping the national holidays fixed by law (Law 2429: 1 Jan, 23 Apr,
// 1 May, 19 May, 15 Jul, 30 Aug, 29 Oct); religious holidays move every year and are not known here,
// so that answer is not sure.
(function (root) {
  'use strict';

  const IST = 3 * 3600e3;          // Istanbul is UTC+3 all year (no daylight saving since 2016)
  const DONE = 18 * 60 + 30;       // minutes after Istanbul midnight: the closing auction is over
  const GRACE = 6 * 3600e3;        // a weekday close without trade evidence is flagged only this long after the auction
  const MIN_SHARES = 20;           // trades of at least this many shares mark a real session, not a stray stamp

  const FIXED_HOLIDAYS = new Set(['01-01', '04-23', '05-01', '05-19', '07-15', '08-30', '10-29']);
  // Religious holidays move every year (Diyanet calendar); Borsa İstanbul closes on the full bayram days and
  // trades a half session on the eve (arife). Only the years whose dates were published are listed; a year not
  // here falls back to the fixed-holiday answer (unsure, as the comment above says).
  const RELIGIOUS_FULL = new Set([
    '2025-03-31', '2025-04-01', '2025-06-06', '2025-06-07', '2025-06-08', '2025-06-09',   // Ramazan 2025, Kurban 2025
    '2026-03-20', '2026-03-21', '2026-03-22', '2026-05-27', '2026-05-28', '2026-05-29', '2026-05-30',   // 2026
    '2027-03-09', '2027-03-10', '2027-03-11', '2027-05-16', '2027-05-17', '2027-05-18', '2027-05-19',   // 2027 (Borsa İstanbul, 22.12.2026)
  ]);
  const RELIGIOUS_HALF = new Set(['2025-03-30', '2025-06-05', '2026-03-19', '2026-05-26', '2027-03-08', '2027-05-15']);

  // Half sessions: the eves of the religious holidays and of 29 October.
  const halfDay = day => RELIGIOUS_HALF.has(day) || day.slice(5) === '10-28';

  const istDay = ms => new Date(ms + IST).toISOString().slice(0, 10);

  // The latest Istanbul weekday, not a closed national or religious holiday, whose session has ended by `now`.
  function lastWeekdayClose(now) {
    const minutes = ((now + IST) % 864e5) / 6e4;
    let t = now - (minutes < DONE ? 864e5 : 0);
    for (let i = 0; i < 10; i++, t -= 864e5) {
      const wd = new Date(t + IST).getUTCDay();
      const day = istDay(t);
      if (wd !== 0 && wd !== 6 && !FIXED_HOLIDAYS.has(day.slice(5)) && !RELIGIOUS_FULL.has(day)) return day;
    }
    return null;
  }

  // priceDate: 'YYYY-MM-DD' of the data's close; tradeTimes: unix seconds of delayed trades; now: ms.
  // Returns {day, sure}: the latest finished session after priceDate, sure when trades show it; else null.
  function missedClose(priceDate, tradeTimes, now) {
    if (!priceDate || !Number.isFinite(now)) return null;
    const seen = tradedAfter(priceDate, Array.isArray(tradeTimes) ? tradeTimes : [], now);
    if (seen) return { day: seen, sure: true };
    const wd = lastWeekdayClose(now - GRACE);
    return wd && wd > priceDate ? { day: wd, sure: false } : null;
  }

  function tradedAfter(priceDate, tradeTimes, now) {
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

  const api = { missedClose, lastWeekdayClose, halfDay, istDay };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Freshness = api;
})(typeof window !== 'undefined' ? window : globalThis);
