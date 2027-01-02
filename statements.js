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
  /** Last year's figure as the company's newest year-end report gives it, where it changed it after filing
   *  (h.b, statement_basis.rebased; in the money of year-end b), else null. */
  function rebase(h, field, a, b) {
    const ends = yearEnds(h, 2), x = h?.b?.[field];
    return fin(x) && ends[0] === a && ends[1] === b ? x : null;
  }
  /** Change from period a to b in %, both positive, comparable money only; the company's own corrected base where it gives one. */
  function growth(h, field, a, b) {
    const own = rebase(h, field, a, b);
    const x = own ?? real(h, field, a), y = own === null ? real(h, field, b) : filed(h, field, b);
    return x !== null && y !== null && x > 0 && y > 0 ? (y / x - 1) * 100 : null;
  }
  /** Can the money switch change anything for this company? */
  const switchable = h => !!h && h.m === 'tms29' && (h.k || []).some(k => fin(k) && k !== 1);
  /** One column of values for the table or a chart. mode: 'real' or 'filed'. */
  const column = (h, field, mode) => h.p.map(p => mode === 'real' && switchable(h) ? real(h, field, p) : filed(h, field, p));
  /** Does the table hold this period or a newer one? */
  const reaches = (h, period) => {
    const n = p => { const [y, m] = p.split('/').map(Number); return y * 12 + m; };
    return !!h?.p?.some(p => n(p) >= n(period));
  };
  /** Periods with at least one figure in this mode (2021 and earlier have none in one purchasing power). */
  const periods = (h, mode) => h.p.filter((_, i) => Object.keys(h.v).some(f => column(h, f, mode)[i] !== null));
  /** One sentence on what the figures are. `label` formats a period. */
  function note(h, mode, label) {
    const text = moneyNote(h, mode, label);
    return text && h.fm ? `${text} Mali yıl takvim yılı değil: ${fiscalEnd(h)}.${yearMoved(h)}` : text;
  }
  const MONTHS = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
  /** h.fm: months from a period label to the real end of the period (the clubs' 2025/12 ends in May 2026). */
  function realMonth(period, shift) {
    const [y, m] = period.split('/').map(Number), n = y * 12 + m - 1 + shift;
    return `${MONTHS[n % 12]} ${Math.floor(n / 12)}`;
  }
  function fiscalEnd(h) {
    const year = [...h.p].reverse().find(p => p.endsWith('/12')), last = h.p[h.p.length - 1];
    return `${year.slice(0, 4)} yılı ${realMonth(year, h.fm)} sonunda biter${last === year ? '' : `, ${last} dönemi ${realMonth(last, h.fm)} sonunda`}`;
  }
  /** h.ym: the year before a company moved its year-end, read from the next report's comparative (BALSU). */
  function yearMoved(h) {
    return h.ym ? ` Şirket hesap yılını değiştirdi; ${h.ym.slice(0, 4)} sütunu ${realMonth(h.ym, h.fm - 11)} – ${realMonth(h.ym, h.fm)} dönemidir (sonraki yılın raporundan).` : '';
  }
  function moneyNote(h, mode, label) {
    const f = label || (x => x);
    if (!h || !h.p) return '';
    if (h.m === 'unknown') return 'Bu şirketin önceki dönemleri yeniden düzenleyip düzenlemediği KAP bildiriminden belirlenemedi; dönemler arası büyüme hesaplanmaz.';
    if (h.m === 'nominal') return h.g === 'XI_29'
      ? 'Bu şirket enflasyon muhasebesi (TMS 29) uygulamıyor; tutarlar nominal TL, büyüme oranları enflasyonu içerir.'
      : 'Tutarlar nominal TL; büyüme oranları enflasyonu içerir.';
    // A new listing's prospectus years: inflation-adjusted, but the month whose money they are in is not stated in our sources.
    const prospectus = (h.k || []).some((k, i) => k === null && h.p[i] >= '2023/12');
    const hidden = prospectus ? ' Halka arz öncesi eski yılların hangi ayın parasıyla yazıldığı bilinmediği için bu görünümde yer almazlar.'
      : ' Enflasyon muhasebesinden önceki yıllar gösterilmez.';
    if (mode === 'real') return `Bütün dönemler TÜFE ile ${h.fm ? realMonth(h.p[h.p.length - 1], h.fm) : f(h.p[h.p.length - 1]).split(' ')[0]} parasına getirildi; doğrudan kıyaslanabilir.${h.k.some(k => k === null) ? hidden : ''}`;
    return `Tutarlar her dönemin kendi raporunda yayımlandığı gibidir${h.p.includes('2022/12') && !prospectus ? '; 2022 sütunu 2023 raporundaki düzeltilmiş tutardır' : ''}. Enflasyon nedeniyle dönemler arası artış gerçek büyüme değildir.${prospectus ? ' Halka arz öncesi eski yılların hangi ayın parasıyla yazıldığı bilinmiyor.' : ''}`;
  }
  /** Twelve months to the newest period in its money: the period, plus last year, less the same period a year ago. */
  function trailing(h, field) {
    const last = h?.p?.[h.p.length - 1];
    if (!last) return null;
    const [y, m] = last.split('/');
    if (m === '12') return real(h, field, last);
    const now = real(h, field, last), year = real(h, field, `${y - 1}/12`), then = real(h, field, `${y - 1}/${m}`);
    return now === null || year === null || then === null ? null : now + year - then;
  }
  /** Where the year's profit behind a P/E comes from, when it is mostly not the company's own business. null when it is, when
   *  there is no profit, for banks and insurers (another statement) and when a figure is missing.
   *  tax: net income is a quarter or more above the pretax profit. outside: operations bring less than half of the net income. */
  function profitSource(h) {
    if (!h || h.g !== 'XI_29') return null;
    // Gross profit less expenses where every line is known; the official line also counts exchange differences.
    const core = h.v.coreOperating && trailing(h, 'coreOperating') !== null ? 'coreOperating' : 'operating';
    const fields = [core, 'pretax', 'groupNetIncome', 'netIncome'], last = h.p[h.p.length - 1];
    let from = null, sums = fields.map(f => trailing(h, f));
    if (sums[0] === null || sums[1] === null || sums[3] === null) {   // no year-ago period (TRHOL): the newest report alone
      from = last;
      sums = fields.map(f => real(h, f, last));
    }
    const [operating, pretax, group, parent] = sums;
    const net = group === null ? parent : group;       // the whole group's, as the two lines above it
    if (operating === null || pretax === null || net === null || net <= 0 || parent === null || parent <= 0) return null;
    const tax = pretax < 0.8 * net, outside = operating < 0.5 * net;
    return tax || outside ? { tax, outside, operating, pretax, net, from } : null;
  }
  /** The sentence under the ratios; money(x) formats million TL. */
  function profitNote(h, money, label) {
    const s = profitSource(h);
    if (!s) return '';
    const amount = v => (v < 0 ? 'zarar ' : 'kâr ') + money(Math.abs(v)) + ' TL';
    const why = [];
    if (s.outside) why.push(`ana işin sonucu ${amount(s.operating)}`);
    if (s.tax) why.push(`vergi öncesi sonuç ${amount(s.pretax)}`);
    const rest = s.outside && s.tax ? 'Aradaki fark yatırım, finansman ve parasal kazançlardan ve vergi gelirinden'
      : s.tax ? 'Aradaki fark vergi gelirinden (çoğunlukla ertelenmiş vergi)' : 'Aradaki fark yatırım, iştirak, finansman ve parasal kazanç gibi kalemlerden';
    return `F/K'daki kâr ${s.outside ? 'çoğunlukla ana işten gelmiyor' : 'kısmen vergi geliri'}: ${s.from ? (label ? label(s.from) : s.from) + ' raporunda' : 'son 12 ayda'} net kâr ${money(s.net)} TL, ${why.join(', ')}. ${rest} geliyor ve tekrarlanmayabilir; F/K olduğundan düşük görünebilir.`;
  }
  /** Why a company has no P/E (peWhy of the row, statement_basis.multiples): { text, title }, null when it has one or no reason is known. */
  const PE_WHY = {
    zarar: ['zarar', 'Son 12 ayda zarar var; F/K hesaplanmaz'],
    para: ['yok', 'Raporlarının hangi tarihin parasıyla yazıldığı doğrulanamadı; son 12 ayın kârı toplanamıyor, F/K hesaplanmaz'],
    donem: ['yok', 'Geçen yılın aynı dönemine ait gelir tablosu yok; son 12 ayın kârı bulunamıyor, F/K hesaplanmaz'],
    deger: ['yok', 'Piyasa değeri yok; F/K hesaplanmaz'],
    tablo: ['yok', 'Mali tablosu kaynaklarda yok; F/K hesaplanmaz'],
  };
  function peWhy(row) {
    const w = row && (row.pe === null || row.pe === undefined) && Object.hasOwn(PE_WHY, row.peWhy || '') ? PE_WHY[row.peWhy] : null;
    return w && { text: w[0], title: w[1] };
  }
  /** Why a company has no P/B (pbWhy of the row, statement_basis.multiples): { text, title } or null. */
  function pbWhy(row) {
    return row && (row.pb === null || row.pb === undefined) && row.pbWhy === 'eksi' ? { text: 'eksi', title: 'Ana ortaklığın özkaynağı eksi; PD/DD hesaplanmaz' } : null;
  }
  /** Why a company has no EV/EBITDA (val.evWhy of its score card, statement_basis.ev_ebitda): { text, title } or null. */
  const EV_WHY = {
    zarar: ['FAVÖK zararda', 'Son 12 ayın FAVÖK\'ü sıfır ya da eksi; FD/FAVÖK hesaplanmaz'],
    nakit: ['net nakit', 'Şirketin değerinin çoğu net nakit; kalan firma değeri çok küçük olduğu için FD/FAVÖK hesaplanmaz'],
    eksik: ['veri eksik', 'Piyasa değeri, borç, amortisman ya da son 12 ayın faaliyet kârı eksik ya da raporlar arasında çelişkili; FD/FAVÖK hesaplanmaz'],
  };
  function evWhy(val) {
    const w = val && (val.evEbitda === null || val.evEbitda === undefined) && Object.hasOwn(EV_WHY, val.evWhy || '') ? EV_WHY[val.evWhy] : null;
    return w && { text: w[0], title: w[1] };
  }
  /** The sentence for figures the company changed after filing (h.b), '' when there are none. money: formatter. */
  function rebasedNote(h, money) {
    const [a, b] = yearEnds(h, 2).map(y => y.slice(0, 4)), names = { revenue: 'hasılatını', netIncome: 'net kârını' };
    const fields = Object.keys(names).filter(f => fin(h?.b?.[f])), unit = h?.m === 'tms29' ? `, ${b} parasıyla` : '';
    const parts = fields.map(f => `${names[f]} (yeni rakam ${money(h.b[f])} TL${unit})`);
    const loss = fields.some(f => h.b[f] <= 0) ? ' Yeni rakam eksiyse yüzde verilmez.' : '';
    return parts.length ? `Şirket ${b} raporunda ${a} ${parts.join(' ve ')} değiştirdi (yeni sınıflama ya da düzeltme); ${b} artışı bu yeni rakama göredir, sütunlar ilk açıklanan rakamlardır.${loss}` : '';
  }
  /** h.rv: year-ends not taken from the first notice: [period, notice, day, the standalone report of a company that now files that alone]. */
  function revised(h, label = x => x) {
    const day = d => d.split('-').reverse().join('.');
    const links = rows => rows.map(([p, notice, on]) => ({ url: `https://www.kap.org.tr/tr/Bildirim/${encodeURIComponent(notice)}`, link: `${label(p)} (KAP, ${day(on)})` }));
    const rv = (h && h.rv) || [], fixed = rv.filter(x => !x[3]), alone = rv.filter(x => x[3]);
    return [
      ...(fixed.length ? [{ text: 'İlk tablo yerine şirketin sonradan düzelttiği tablo kullanıldı:', links: links(fixed) }] : []),
      ...(alone.length ? [{ text: 'Şirket artık yalnız konsolide olmayan tablo verdiği için şu yılların da konsolide olmayan tablosu kullanıldı:', links: links(alone) }] : []),
    ];
  }
  /** The `n` year-ends up to the company's own newest one, oldest first; a year without a table is in the list, its figures are then missing. */
  function yearEnds(h, n) {
    const last = [...(h?.p || [])].reverse().find(p => p.endsWith('/12'));
    return last ? Array.from({ length: n }, (_, i) => `${last.slice(0, 4) - n + 1 + i}/12`) : [];
  }
  const COUNT = { 3: 'üç', 6: 'altı', 9: 'dokuz' };
  /** What the score card (scorecard.py) was computed from, in two parts: { from: '... tablolarıyla ...', flows: '' or a sentence }.
   *  Every period comes from the card itself; `today` (YYYY-MM-DD) tells an old year-end from a new one. */
  function scoreBasis(sc, h, today) {
    if (!sc || !sc.year) return { from: '', flows: '' };
    const before = p => `${p.slice(0, 4) - 1}${p.slice(4)}`, [year, m] = sc.year.split('/'), n = COUNT[+m] || +m;
    if (m === '12') {
      const last = h?.p?.[h.p.length - 1], age = today ? today.slice(0, 4) * 12 + +today.slice(5, 7) - (year * 12 + 12) : 0;
      const why = last && last !== sc.year ? ` (karşılaştırılabilir ${before(last)} tablosu yok)` : age >= 9 ? ' (şirketin daha yeni tablosu kaynaklarda yok)' : '';
      return { from: `${year} yıl sonu tablolarıyla${sc.f && sc.prev ? `, ${sc.prev.slice(0, 4)} yıl sonuna karşı` : ''}${why}`, flows: '' };
    }
    const from = `${year} ${h?.fm ? 'hesap yılının' : 'yılının'} ilk ${n} ayının (${sc.year}) tablolarıyla${sc.f && sc.prev && !sc.fYear ? `, bir önceki yılın aynı dönemine (${sc.prev}) karşı` : ''}`;
    if (sc.stretched) return { from, flows: `Geçen yılın karşılaştırılabilir ara dönemi olmadığı için ${n} aylık kâr ve nakit akışı 12/${+m} ile yıllığa çevrildi; mevsimsellik bu çevirmeyi yanıltabilir.` };
    const f = !sc.f ? '' : sc.fYear ? `; Piotroski ${sc.fYear.slice(0, 4)} yılını ${sc.prev.slice(0, 4)} ile karşılaştırır, çünkü ${before(sc.year)} bilançosu kaynaklarda yok` : `; Piotroski ${n} ayı ${n} ayla karşılaştırır`;
    return { from, flows: `Bilanço ya da piyasa değeriyle oranlanan kâr ve nakit akışı son 12 aya aittir${f}.` };
  }
  /** The small line under a return: whose profit it is. */
  const scoreProfit = sc => (sc.stretched ? `${(COUNT[sc.months] || String(sc.months)).replace(/^./, c => c.toLocaleUpperCase('tr'))} aylık kâr yıllığa çevrildi` : sc.months < 12 ? 'Son 12 ayın kârı' : '');
  const api = { yearEnds, rebase, rebasedNote, scoreBasis, scoreProfit, revised, peWhy, pbWhy, evWhy, trailing, profitSource, profitNote, filed, real, growth, switchable, column, periods, reaches, note };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.Statements = api;
})(typeof window !== 'undefined' ? window : globalThis);
