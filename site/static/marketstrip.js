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
  const signed = (v, d) => (v > 0 ? '+' : v < 0 ? '−' : '') + fmt(Math.abs(v), d);

  // The strip's markup. series: benchmarks.json `series`; now: ms; live: optional delayed BIST 100 {p, t (s)}.
  function html(series, now, live) {
    const cells = [], missing = [];
    let newest = null;
    for (const [key, label, dec, kind] of INSTR) {
      const s = series?.[key], st = stat(s, kind);
      if (!st) { missing.push(label); continue; }
      newest = newest === null ? st.day : Math.max(newest, st.day);
      const late = now / DAY - st.day > STALE_DAYS;
      const dir = st.chg > 0 ? 'up' : st.chg < 0 ? 'down' : '';
      const ch = st.chg === null ? '<span class="mc">—</span>'
        : `<span class="mc${dir ? ' ' + dir : ''}">${dir === 'up' ? '▲' : dir === 'down' ? '▼' : ''}${signed(st.chg, st.unit === 'bp' ? 0 : 1)}${st.unit === 'bp' ? ' bp' : '%'}</span>`;
      const pts = spark(st.spark, 64, 18), y0 = pts ? pts.split(' ')[0].split(',')[1] : null, end = pts ? pts.split(' ').pop().split(',') : null;
      const n = st.spark.length, trend = n > 1 ? (st.spark[n - 1] > st.spark[0] ? ' up' : st.spark[n - 1] < st.spark[0] ? ' down' : '') : '';   // the line's own period
      const title = `${s.label || label}: ${dayText(st.day)} haftalık kapanışı${st.chg === null ? '' : st.unit === 'bp' ? ', değişim baz puan, önceki haftaya göre' : ', değişim önceki haftaya göre'}. Çizgi son ${st.spark.length} hafta, kesikli çizgi başladığı düzey; rengi bu dönemin yönü. Kaynak: Yahoo Finance ${s.symbol || ''}.${late ? ' Güncel değil.' : ''}`;
      let extra = '';
      if (key === 'XU100' && live && fin(live.p) && live.p > 0 && fin(live.t) && live.t * 1000 > (st.day + 1) * DAY) {
        const t = new Date(live.t * 1000).toLocaleString('tr-TR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Istanbul' });
        extra = `<span class="mlive" title="Yahoo Finance gecikmeli BIST 100 (yaklaşık 15 dakika); resmî kapanış değildir">gecikmeli ${fmt(live.p, 0)}, ${esc(t)}</span>`;
      }
      cells.push(`<li class="mi${late ? ' late' : ''}" title="${esc(title)}"><span class="ml">${esc(label)}${late ? ' <em>eski</em>' : ''}</span><b class="mv num">${fmt(st.last, dec)}</b>${ch}`
        + (pts ? `<svg class="msp${trend}" viewBox="0 0 64 18" width="64" height="18" aria-hidden="true" preserveAspectRatio="none"><line class="m0" x1="0" x2="64" y1="${y0}" y2="${y0}"/><polygon class="ma" points="0,18 ${pts} 64,18"/><polyline points="${pts}"/><circle cx="${end[0]}" cy="${end[1]}" r="1.6"/></svg>` : '')
        + extra + '</li>');
    }
    if (!cells.length) return '';
    const note = `Haftalık kapanış${newest === null ? '' : `, ${dayText(newest)}`}, Yahoo Finance; anlık değil.`
      + (missing.length ? `<span class="mmiss"> Henüz verisi gelmeyenler: ${missing.map(esc).join(', ')}.</span>` : '');
    const more = `Değişim önceki haftanın kapanışına göre; çizgiler son ${SPARK_WEEKS} hafta. Yeşil yükseliş, kırmızı düşüş; çizginin rengi çizilen dönemin tamamına bakar. Renk iyi ya da kötü demek değildir.`;
    return `<ul class="mlist" tabindex="0" aria-label="Haftalık kapanışlar">${cells.join('')}</ul><p class="mnote" title="${esc(more)}">${note}</p>`;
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
