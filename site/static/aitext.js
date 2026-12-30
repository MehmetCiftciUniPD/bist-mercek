// Tidies the stored analysis texts for the page: brackets left empty when a source label was removed, and minus signs
// in the site's form (−%12,0, −14.734,0) instead of the model's (%-12,0, -14.734,0). Tested in tests/frontend/aitext.test.cjs.
// status() says what in a stored text no longer agrees with the page; such a text is shown folded, under these reasons.
(function (root) {
  const clean = text => String(text || '')
    .replace(/[ \t]*\(\s*[,;.]*\s*\)/g, '')
    .replace(/\(\s*[,;]\s*/g, '(').replace(/\s*[,;]\s*\)/g, ')')
    .replace(/%\s?[-−](?=\d)/g, '−%')
    .replace(/(^|[\s(:])-(?=%?\d)/gm, '$1−');
  const BASIS = 'kap-power@3';   // the same mark as BASIS in research/ai-analyses.py (a test compares them)
  const MOVED = 0.2;             // a price this far from today's makes the text's price and multiples old
  const num = v => typeof v === 'number' && Number.isFinite(v);
  const day = iso => String(iso || '').slice(0, 10).split('-').reverse().join('.');
  const tl = v => new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 2 }).format(v);

  // The share price the text quotes ("fiyat 116,0 TL", "fiyatı 39.24 TL"); null when it quotes none.
  function price(text) {
    const m = /(?:^|[^\p{L}])fiyat[ıi]?[^.\d\n]{0,25}?(\d+(?:[.,]\d+)*)\s*TL/iu.exec(String(text || ''));
    if (!m) return null;
    const turkish = m[1].includes(',') || /^\d{1,3}(\.\d{3})+$/.test(m[1]);
    const v = Number(turkish ? m[1].replace(/\./g, '').replace(',', '.') : m[1]);
    return num(v) && v > 0 ? v : null;
  }

  // meta: { text, on, basis, periods }; row: the company ({ px, h: { g, p, v } }). -> { on, old, reasons: [] }.
  function status(meta, row) {
    const reasons = [], text = String(meta.text || ''), h = row?.h || {}, last = a => (a?.length ? a[a.length - 1] : null);
    const wrote = last(meta.periods), now = last(h.p);
    if (wrote && now && wrote !== now) reasons.push(`${wrote} dönemine kadarki tablolarla yazıldı; ${now} dönemi henüz girmedi.`);
    if (!meta.basis) reasons.push('Büyüme oranları ve serbest nakit akışı, enflasyon düzeltmesinden önceki rakamlardan hesaplandı.');
    else if (meta.basis === 'kap-power@1' && h.g === 'XI_29') reasons.push('Serbest nakit akışı 27.12.2026 düzeltmesinden önceki satırdan alındı.');
    const aside = last(h.v?.shortInvestments);
    if (meta.basis !== BASIS && num(aside) && aside !== 0 && /net borç|net nakit/i.test(text)) reasons.push('Net borç, kısa vadeli finansal yatırımlar düşülmeden hesaplandı; sayfadaki oranlar düşülmüş hâlini kullanır.');
    const then = price(text);
    if (then && num(row?.px) && Math.abs(row.px / then - 1) > MOVED) reasons.push(`Yazıldığında fiyat ${tl(then)} TL idi, son kapanış ${tl(row.px)} TL.`);
    const old = reasons.length > 0, faults = (meta.faults || []).filter(x => typeof x === 'string');   // found by ai-analyses.py --check
    return { on: day(meta.on), old: old || faults.length > 0, reasons: [...reasons, ...faults],
      note: old ? `Bu metin eski (${day(meta.on)}) ve sayfadaki güncel rakamlarla uyuşmayabilir. Sırası gelince yeniden yazılacak.`
        : faults.length ? `Bu metin (${day(meta.on)}) denetimden geçmedi. Yeniden yazılacak.` : null };
  }

  const api = { clean, price, status, BASIS };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.AiText = api;
})(typeof window !== 'undefined' ? window : globalThis);
