// The stock file's return comparison: the share over 3 months, 1, 3 and 5 years in TL, in dollars, against BIST 100 and
// against gold. One year comes from the build (row.perf: from the close a year before to the newest official close, the
// figure of the list and the summary too) when it carries its two days; the others from the weekly closes, up to the last
// full week. A missing input leaves its cell empty.
(function (root) {
  'use strict';
  const SPANS = [['3 ay', 91], ['1 yıl', 364], ['3 yıl', 1092], ['5 yıl', 1820]];
  const has = v => v !== null && v !== undefined && Number.isFinite(v);

  // p: weekly closes {d, c, brk}; b: benchmark series; perf: the build's one-year return; lookup(series, day).
  function rows(p, b, perf, lookup) {
    const end = p.d[p.d.length - 1], last = p.c[p.c.length - 1];
    const gold = day => { const g = lookup(b.GOLD, day), u = lookup(b.USDTRY, day); return g && u ? g * u : null; };
    const grew = (a, z) => (a && z ? z / a : null);
    return SPANS.map(([label, days]) => {
      if (days === 364 && perf?.from && perf.to) return { label, tl: perf.tl, usd: perf.usd, rel: perf.rel, gold: has(perf.gold) ? perf.gold : null, from: perf.from, to: perf.to };
      const day = end - days;
      if (p.d[0] > day + 7) return { label, why: 'fiyat geçmişi yetmiyor' };
      if (p.brk && day + 3 < p.brk.d) return { label, why: 'serideki sıçramayı aşıyor, hesaplanmaz' };
      const own = grew(lookup(p, day), last), over = x => (own && x ? own / x - 1 : null);
      return { label, tl: own ? own - 1 : null, usd: over(grew(lookup(b.USDTRY, day), lookup(b.USDTRY, end))),
        rel: over(grew(lookup(b.XU100, day), lookup(b.XU100, end))), gold: over(grew(gold(day), gold(end))) };
    });
  }

  const api = { rows };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.Returns = api;
})(typeof window !== 'undefined' ? window : globalThis);
