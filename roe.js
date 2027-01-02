// Return on equity on one basis for the list and the compare view. Banks and insurers do not apply inflation
// accounting, so their reported ratio is nominal while the others' is real; the score card carries an approximate
// inflation-adjusted figure for them (scorecard.real_return). `value` is what is shown and sorted, `approx` marks it.
(function (root) {
  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const pct = v => `${v <= -0.0005 ? '−' : ''}%${new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(Math.abs(v * 100))}`;

  function of(sc) {
    const own = sc?.bank || sc?.fin;
    if (own && fin(own.roeReal)) return { value: own.roeReal, approx: true, nominal: fin(own.roe) ? own.roe : null };
    if (own && 'roeReal' in own) return { value: null, approx: false, nominal: null };   // cannot be put on the others' basis
    const v = [sc?.dupont?.roe, own?.roe].find(fin);
    return { value: v ?? null, approx: false, nominal: null };
  }
  const title = x => x.approx ? `Yaklaşık, enflasyondan arındırılmış. Tablodaki (nominal) oran ${fin(x.nominal) ? pct(x.nominal) : 'yok'}.` : '';

  const api = { of, title };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.Roe = api;
})(typeof window !== 'undefined' ? window : globalThis);
