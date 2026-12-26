// Statement figures in one purchasing power (data from research/statement_basis.py).
// h.v holds each period as the company filed it; h.k carries a period to the money of the newest period:
// a number for a company that restates (h.m 'tms29'), 1 for one that does not ('nominal'), null when the
// period cannot be compared. Growth is computed only from comparable figures.
(function (root) {
  'use strict';
  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const idx = (h, p) => h && h.p ? h.p.indexOf(p) : -1;
  /** The figure as filed. */
  function filed(h, field, period) {
    const i = idx(h, period), v = i < 0 ? null : h.v[field]?.[i];
    return fin(v) ? v : null;
  }
  /** The figure in the newest period's money; null when it cannot be carried there. */
  function real(h, field, period) {
    const v = filed(h, field, period), k = v === null ? null : h.k?.[idx(h, period)];
    return fin(k) ? v * k : null;
  }
  /** Change from period a to b in %, both positive, comparable money only. */
  function growth(h, field, a, b) {
    const x = real(h, field, a), y = real(h, field, b);
    return x !== null && y !== null && x > 0 && y > 0 ? (y / x - 1) * 100 : null;
  }
  /** Can the money switch change anything for this company? */
  const switchable = h => !!h && h.m === 'tms29' && (h.k || []).some(k => fin(k) && k !== 1);
  /** One column of values for the table or a chart. mode: 'real' or 'filed'. */
  const column = (h, field, mode) => h.p.map(p => mode === 'real' && switchable(h) ? real(h, field, p) : filed(h, field, p));
  /** Periods with at least one figure in this mode (2021 and earlier have none in one purchasing power). */
  const periods = (h, mode) => h.p.filter((_, i) => Object.keys(h.v).some(f => column(h, f, mode)[i] !== null));
  /** One sentence on what the figures are. `label` formats a period. */
  function note(h, mode, label) {
    const f = label || (x => x);
    if (!h || !h.p) return '';
    if (h.m === 'unknown') return 'Bu şirketin önceki dönemleri yeniden düzenleyip düzenlemediği KAP bildiriminden belirlenemedi; dönemler arası büyüme hesaplanmaz.';
    if (h.m === 'nominal') return h.g === 'XI_29'
      ? 'Bu şirket enflasyon muhasebesi (TMS 29) uygulamıyor; tutarlar nominal TL, büyüme oranları enflasyonu içerir.'
      : 'Tutarlar nominal TL; büyüme oranları enflasyonu içerir.';
    if (mode === 'real') return `Bütün dönemler TÜFE ile ${f(h.p[h.p.length - 1]).split(' ')[0]} parasına getirildi; doğrudan kıyaslanabilir.${h.k.some(k => k === null) ? ' Enflasyon muhasebesinden önceki yıllar gösterilmez.' : ''}`;
    return `Tutarlar her dönemin kendi raporunda yayımlandığı gibidir${h.p.includes('2022/12') ? '; 2022 sütunu 2023 raporundaki düzeltilmiş tutardır' : ''}. Enflasyon nedeniyle dönemler arası artış gerçek büyüme değildir.`;
  }
  const api = { filed, real, growth, switchable, column, periods, note };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.Statements = api;
})(typeof window !== 'undefined' ? window : globalThis);
