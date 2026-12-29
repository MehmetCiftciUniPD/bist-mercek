// Market strip (list view): weekly closes of indices, currencies and commodities from benchmarks.json, with a
// sparkline, the week of the close and the source, plus market breadth from the companies' latest change.
// Nothing here is real-time: the series are weekly Yahoo closes, refreshed on Saturdays.
(function (root) {
  'use strict';
  // [key, short label, decimals, kind]; kind 'yield' shows the change in basis points, not percent. Colour is
  // direction only (green up, red down), for every instrument; it does not say good or bad (the note says so).
  const INSTR = [
    ['XU100', 'BIST 100', 0, 'eq'], ['XU030', 'BIST 30', 0, 'eq'], ['XBANK', 'Banka', 0, 'eq'], ['XUSIN', 'Sınai', 0, 'eq'],
    ['USDTRY', 'USD/TRY', 2], ['EURTRY', 'EUR/TRY', 2], ['GOLD', 'Altın $/ons', 0], ['BRENT', 'Brent $', 2],
    ['VIX', 'VIX', 1], ['US10Y', 'ABD 10Y %', 2, 'yield'],
  ];
  const SPARK_WEEKS = 26;
  const STALE_DAYS = 10;   // a weekly close older than this is shown as late
  const DAY = 864e5;
  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // Last weekly close, the change from the close before it and the sparkline values. A change needs two closes at
  // most 14 days apart (otherwise it would span a gap, not a week); a non-positive close is no observation.
  function stat(series, kind) {
    if (!series || !Array.isArray(series.d) || !Array.isArray(series.c)) return null;
    const pts = [];
    for (let i = 0; i < Math.min(series.d.length, series.c.length); i++)
      if (fin(series.d[i]) && fin(series.c[i]) && series.c[i] > 0) pts.push([series.d[i], series.c[i]]);
    if (!pts.length) return null;
    const [day, last] = pts[pts.length - 1];
    const prev = pts.length > 1 && day - pts[pts.length - 2][0] <= 14 ? pts[pts.length - 2][1] : null;
    let chg = null;
    if (prev !== null) chg = kind === 'yield' ? (last - prev) * 100 : (last / prev - 1) * 100;
    return { day, last, prev, chg, unit: kind === 'yield' ? 'bp' : '%', spark: pts.slice(-SPARK_WEEKS).map(p => p[1]) };
  }

  // SVG polyline points for the sparkline; needs two values.
  function spark(values, w, h) {
    const v = (values || []).filter(fin);
    if (v.length < 2) return '';
    const lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
    return v.map((x, i) => `${(i / (v.length - 1) * w).toFixed(1)},${(h - 1 - (x - lo) / span * (h - 2)).toFixed(1)}`).join(' ');
  }

  // Up / unchanged / down / no observation. A missing change counts as no observation, never as unchanged.
  function breadth(changes) {
    const out = { up: 0, flat: 0, down: 0, none: 0 };
    for (const c of changes) {
      if (!fin(c)) out.none++;
      else if (c > 0) out.up++;
      else if (c < 0) out.down++;
      else out.flat++;
    }
    return out;
  }

  const dayText = d => new Date(d * DAY).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const fmt = (v, d) => new Intl.NumberFormat('tr-TR', { maximumFractionDigits: d, minimumFractionDigits: d }).format(v);
  const signed = (v, d) => (Math.abs(v) < 0.5 * 10 ** -d ? '' : v > 0 ? '+' : '−') + fmt(Math.abs(v), d);

  // The strip's markup. series: benchmarks.json `series`; now: ms; live: optional delayed BIST 100 {p, t (s)}.
  // The strip's markup. series: benchmarks.json `series` (weekly closes, the sparkline and the value); now: ms;
  // live: optional map of the day's quotes { XU100: {p, chg, t}, USDTRY: {...} } from the live agent — when a
  // key has one, the change shown is the DAY's (percent against the previous close; basis points for a yield),
  // otherwise the week's from the weekly series and the note says so.
  function html(series, now, live) {
    const cells = [], missing = [];
    let newest = null, daily = 0, weekly = 0, opened = false; const weekOnly = [];
    const dayOf = key => { const q = live && live[key]; return q && fin(q.p) && q.p > 0 && fin(q.chg) ? q : null; };
    // Weekly changes stand after the daily ones and say so on their own cell (2026-12-29: "Sınai −%2,2", the week's,
    // stood beside "BIST 100 +%3,7", the day's, and only the small note told them apart).
    const mixed = INSTR.some(([k]) => dayOf(k)), order = mixed ? [...INSTR].sort((a, b) => !dayOf(a[0]) - !dayOf(b[0])) : INSTR;
    for (const [key, label, dec, kind] of order) {
      const s = series?.[key], st = stat(s, kind);
      const q = dayOf(key);
      if (!st && !q) { missing.push(label); continue; }
      if (st) newest = newest === null ? st.day : Math.max(newest, st.day);
      const late = !q && st && now / DAY - st.day > STALE_DAYS;
      // The value: the day's quote when the agent has one, else the last weekly close.
      const last = q ? q.p : st.last;
      const chg = q ? q.chg : st.chg;
      const unit = kind === 'yield' ? 'bp' : '%';
      const seen = Number.isFinite(chg) ? Number(Math.abs(chg).toFixed(unit === 'bp' ? 0 : 1)) : 0;   // no arrow or colour on a move that reads 0,0
      const dir = !seen ? '' : chg > 0 ? 'up' : 'down';
      const ch = chg === null || chg === undefined ? '<span class="mc">—</span>'
        : `<span class="mc${dir ? ' ' + dir : ''}">${dir === 'up' ? '<span aria-hidden="true">▲ </span><span class="sr">+</span>' : dir === 'down' ? '<span aria-hidden="true">▼ </span><span class="sr">−</span>' : ''}${unit === 'bp' ? fmt(Math.abs(chg), 0) + ' bp' : '%' + fmt(Math.abs(chg), 1)}</span>`;
      const week = mixed && !q, first = week && !opened;   // the first weekly cell opens the group (a rule on its left)
      if (first) opened = true;
      if (q) daily++; else if (chg !== null) { weekly++; weekOnly.push(label); }
      const pts = st ? spark(st.spark, 64, 18) : '', y0 = pts ? pts.split(' ')[0].split(',')[1] : null, end = pts ? pts.split(' ').pop().split(',') : null;
      const n = st ? st.spark.length : 0, trend = n > 1 ? (st.spark[n - 1] > st.spark[0] ? ' up' : st.spark[n - 1] < st.spark[0] ? ' down' : '') : '';   // the line's own period
      const basis = q ? "günün değişimi (önceki kapanışa göre), TradingView gecikmeli" : "haftalık değişim (önceki haftanın kapanışına göre), Yahoo Finance";
      const title = `${label}: ${fmt(last, dec)} · ${basis}.` + (q ? ' Fiyat dakikalar içinde tazelenir, borsa verisi ~15 dakika gecikmeli; resmî kapanış değildir.'
        : `${st ? ` ${dayText(st.day)} haftalık kapanışı.` : ''} Çizgi son ${n} hafta.` + (late ? ' Güncel değil.' : ''));
      cells.push(`<li class="mi${week ? ' wk' : ''}${first ? ' wk1' : ''}${late ? ' late' : ''}" title="${esc(title)}"><span class="ml">${esc(label)}${week ? ' <em class="w">haftalık</em>' : ''}${late ? ' <em>eski</em>' : ''}</span><b class="mv num">${fmt(last, dec)}</b>${ch}`
        + (pts ? `<svg class="msp${trend}" viewBox="0 0 64 18" width="64" height="18" aria-hidden="true" preserveAspectRatio="none"><line class="m0" x1="0" x2="64" y1="${y0}" y2="${y0}"/><polygon class="ma" points="0,18 ${pts} 64,18"/><polyline points="${pts}"/><circle cx="${end[0]}" cy="${end[1]}" r="1.6"/></svg>` : '')
        + '</li>');
    }
    if (!cells.length) return '';
    const note = (daily && !weekly ? 'Günün değişimi, önceki kapanışa göre; kaynak TradingView (gecikmeli, ~15 dk).'
      : daily && weekly ? `Günün değişimi (TradingView, gecikmeli); ${weekOnly.map(esc).join(', ')} haftalık (Yahoo Finance).`
      : `Haftalık kapanış${newest === null ? '' : `, ${dayText(newest)}`}; kaynak Yahoo Finance; anlık değil.`)
      + (missing.length ? `<span class="mmiss"> Henüz verisi gelmeyenler: ${missing.map(esc).join(', ')}.</span>` : '');
    const more = `Günün değişimi önceki kapanışa göre, haftalık olan önceki haftanın kapanışına göre; çizgiler son ${SPARK_WEEKS} hafta. Yeşil yükseliş, kırmızı düşüş; çizginin rengi çizilen dönemin tamamına bakar. Renk iyi ya da kötü demek değildir.`;
    return `<ul class="mlist" tabindex="0" aria-label="Piyasa şeridi">${cells.join('')}</ul><p class="mnote" title="${esc(more)}">${note}</p>`;
  }

  // Breadth bar markup. b: breadth(); basis: what the change is measured from (shown); scope: what is counted (title).
  function breadthHtml(b, basis, scope) {
    const total = b.up + b.flat + b.down + b.none;
    if (!total) return '';
    const seg = (n, cls) => n ? `<span class="${cls}" style="flex:${n} 1 0"></span>` : '';   // CSS keeps a small count visible
    const pct = n => fmt(n / total * 100, 0);
    const what = [scope, basis].filter(Boolean).map(esc).join('. ');
    return `<div class="mbar" role="img" title="${what}" aria-label="Yükselen ${b.up}, değişmeyen ${b.flat}, düşen ${b.down}, gözlemi olmayan ${b.none}. ${what}">${seg(b.up, 'u')}${seg(b.flat, 'f')}${seg(b.down, 'd')}${seg(b.none, 'n')}</div>`
      + `<p class="mbt" title="${what}"><span><i class="u"></i>Yükselen <b class="num">${b.up}</b> <small>%${pct(b.up)}</small></span><span><i class="f"></i>Değişmeyen <b class="num">${b.flat}</b> <small>%${pct(b.flat)}</small></span>`
      + `<span><i class="d"></i>Düşen <b class="num">${b.down}</b> <small>%${pct(b.down)}</small></span>${b.none ? `<span><i class="n"></i>Gözlem yok <b class="num">${b.none}</b></span>` : ''}<span class="mbs">${esc(basis)}</span></p>`;
  }

  const api = { INSTR, SPARK_WEEKS, STALE_DAYS, stat, spark, breadth, html, breadthHtml };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.MarketStrip = api;
})(typeof window !== 'undefined' ? window : globalThis);
