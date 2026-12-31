// Research snapshot at the top of a company's Özet: six lines (quality, valuation, momentum, risk, agenda, data
// confidence), each a few figures the file already holds, with a link to the tab that explains them. Nothing is
// computed here but sector medians of the list's own P/E and P/B; a missing input leaves its figure out, and a line
// with no figure says so. Rankings (0-100) are the Quant page's factor ranks: a position in today's list, not a
// forecast or a recommendation.
(function (root) {
  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const nf = d => new Intl.NumberFormat('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const num = (v, d = 1) => nf(d).format(v);
  const book = v => num(v, v < 1 && Math.abs(v * 10 - Math.round(v * 10)) > 1e-6 ? 2 : 1);   // P/B: 0.07 and 0.14 are not both 0.1
  const signed = (v, d = 1) => `${Math.abs(v) < 0.5 * 10 ** -d ? '' : v > 0 ? '+' : '−'}%${nf(d).format(Math.abs(v))}`;
  const tone = v => (v > 0 ? 'up' : v < 0 ? 'down' : '');
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const day = s => (typeof s === 'string' && /^\d{4}-\d{2}-\d{2}/.test(s) ? s.slice(0, 10).split('-').reverse().join('.') : null);
  const PER = { 1: '3 aylık', 2: '6 aylık', 3: '9 aylık', 4: 'yıllık' };
  const ZONE = { safe: 'güvenli bölge', grey: 'gri bölge', distress: 'sıkıntı bölgesi' };

  // Median of positive, finite values; null with fewer than `min` of them.
  function median(values, min = 5) {
    const v = values.filter(x => fin(x) && x > 0).sort((a, b) => a - b);
    if (v.length < min) return null;
    const m = v.length >> 1;
    return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
  }

  // Sector medians of P/E and P/B over the list (positive values only: a loss-maker's P/E is not a multiple).
  function sectorMedians(rows) {
    const by = new Map();
    for (const r of rows || []) {
      if (!r || !r.s) continue;
      if (!by.has(r.s)) by.set(r.s, { pe: [], pb: [] });
      by.get(r.s).pe.push(r.pe); by.get(r.s).pb.push(r.pb);
    }
    const out = new Map();
    for (const [s, x] of by) out.set(s, { pe: median(x.pe), pb: median(x.pb), n: x.pe.length });
    return out;
  }

  // One item: { t: label, v: value text, c?: tone class, h?: title, s?: quiet suffix }. Figures are set in the mono
  // face; a value that does not start with a figure (words) in the text face.
  const it = (t, v, c, h, sfx) => ({ t, v, c: c || '', h: h || '', s: sfx || '' });
  const rank = (q, k) => (fin(q?.s?.[k]) ? it('Sıra', `${Math.round(q.s[k])}/100`, '', 'Quant sayfasındaki faktör sırası: bugünkü listede yüzdelik konum, öngörü değildir.') : null);

  // isyUp: İş Yatırım's target against today's price in %, as the Kurumlar tab computes it (null when the two are not comparable).
  function lines(r, med, isyUp = null) {
    if (!r) return [];
    const sc = r.sc || {}, q = r.q || {}, m = med && r.s ? med.get(r.s) : null;
    const f = sc.f && fin(sc.f.score) && fin(sc.f.n) ? sc.f : null;
    const roe = sc.dupont?.roe ?? sc.bank?.roe ?? sc.fin?.roe;   // banks and insurers have no DuPont block
    const quality = [
      f && it('F-Skor', `${f.score}/${f.n}`, '', f.n < 9 ? `${f.n} ölçüt değerlendirilebildi` : 'Piotroski, dokuz ölçüt'),
      fin(roe) && it('Özkaynak kârlılığı', signed(roe * 100)),
      fin(sc.roic) && it('ROIC', signed(sc.roic * 100), '', 'NOPAT / yatırılan sermaye (özkaynak + finansal borç − nakit ve kısa vadeli finansal yatırımlar).' + (sc.roicTax === 'statutory' ? ' Vergi oranı okunamadığı için yasal oran kullanıldı.' : ' Vergi, dönemin geçerli oranıdır.')),
      rank(q, 'quality'),
    ];
    const vs = md => (fin(md) ? `sektör ${num(md)}` : '');
    const value = [
      fin(r.pe) && r.pe > 0 && it('F/K', num(r.pe), '', 'Sektör: listedeki aynı sektör şirketlerinin pozitif F/K medyanı (en az 5 şirket).', vs(m?.pe)),
      fin(r.pb) && r.pb > 0 && it('PD/DD', book(r.pb), '', '', fin(m?.pb) ? `sektör ${book(m.pb)}` : ''),
      rank(q, 'value'),
    ];
    const off = fin(r.px) && fin(r.hi52) && r.hi52 > 0 ? (r.px / r.hi52 - 1) * 100 : null;
    const momentum = [
      fin(r.perf?.tl) && it('1 yıl', signed(r.perf.tl * 100), tone(r.perf.tl)),
      fin(r.rv20) && it('Göreli hacim', `${num(r.rv20, 1)}×`, '', 'Son seansın hacmi, önceki 20 seansın ortalamasına göre.'),
      fin(r.perf?.rel) && it('BIST 100’e göre', signed(r.perf.rel * 100), tone(r.perf.rel)),
      fin(off) && it('52 hafta zirvesinden', signed(off), tone(off), 'Son kapanışın 52 haftanın en yüksek haftalık kapanışına uzaklığı.'),
      rank(q, 'momentum'),
    ];
    const z = sc.z && fin(sc.z.z) ? sc.z : null;
    const risk = [
      fin(q.r?.vol1) && it('Oynaklık', '%' + num(q.r.vol1 * 100, 0), '', 'Son 1 yıl, yıllık.'),
      fin(q.r?.beta1) && it('Beta', num(q.r.beta1, 2), '', 'BIST 100’e göre, son 1 yıl.'),
      fin(q.r?.maxDD3) && it('3 yılda en büyük düşüş', signed(q.r.maxDD3 * 100), 'down'),
      z && it('Altman Z″', num(z.z, 2), '', '', ZONE[z.zone]),
      fin(sc.netDebtEquity) && it('Net borç/özkaynak', num(sc.netDebtEquity, 2), '', sc.investUnknown ? 'Yalnızca nakit düşüldü; kısa vadeli finansal yatırımlar okunamadı.' : ''),
    ];
    const st = Array.isArray(r.rep?.first) && r.rep.first[0];
    const dv = (r.ev_dividends || []).filter(x => x && x.decision === 'dağıtım' && x.grossPerShare > 0 && !/düzeltme/i.test(x.summary || ''))
      .sort((a, b) => String(b.date).localeCompare(String(a.date)))[0];
    const isy = r.br?.isy;
    const agenda = [
      st && day(st[0]) && it('Son mali tablo', day(st[0]), '', 'KAP’ta ilk yayım tarihi.', st[1] && PER[st[2]] ? `${st[1]} ${PER[st[2]]}` : ''),
      dv && day(dv.date) && it('Kâr payı bildirimi', `brüt ${num(dv.grossPerShare, 2)} TL/pay, ${day(dv.date)}`),
      fin(r.cb?.n30) && r.cb.n30 > 0 && it('Devre kesici', `son 30 günde ${r.cb.n30} kez`),
      isy && isy.rec && it('İş Yatırım', `${isy.rec}${fin(isy.target) ? `, hedef ${num(isy.target, 2)} TL` : ''}${fin(isyUp) ? ` (${signed(isyUp)})` : ''}`, '', isy.date ? `Görüş tarihi ${day(isy.date) || isy.date}; aracı kurum görüşüdür, Mercek’in değil.` : 'Aracı kurum görüşüdür, Mercek’in değil.'),
    ];
    const dc = r.dc && fin(r.dc.ok) ? r.dc : null;   // research/data_checks.py
    const trust = [
      dc && it('Geçen kontrol', `${dc.ok}/${dc.n}`, dc.bad ? 'down' : '', 'Verinin kendisiyle ilgilidir; yatırım puanı değildir.'),
      dc && Array.isArray(dc.r) && dc.r.length && it('Geçmeyen', dc.r.slice(0, 2).join('; ') + (dc.r.length > 2 ? ` ve ${dc.r.length - 2} not daha` : '')),
    ];
    return [
      { k: 'quality', label: 'Kalite', tab: 'score', items: quality },
      { k: 'value', label: 'Değerleme', tab: 'deger', items: value },
      { k: 'momentum', label: 'Momentum', tab: 'quant', items: momentum },
      { k: 'risk', label: 'Risk', tab: 'risk', items: risk },
      { k: 'agenda', label: 'Gündem', tab: 'kap', items: agenda },
      { k: 'trust', label: 'Veri kontrolü', tab: null, items: trust },
    ].map(l => ({ ...l, items: l.items.filter(Boolean) }));
  }

  // Markup. tabs: the tab keys the file has (a link only to a tab that exists). Items are split by a hidden "; " so a
  // screen reader pauses between them (they sit side by side on screen).
  function html(ls, tabs) {
    if (!ls || !ls.length) return '';
    const has = new Set(tabs || []);
    const row = l => {
      const body = l.items.length
        ? l.items.map(x => `<span${x.h ? ` title="${esc(x.h)}"` : ''}><small>${esc(x.t)}</small> <b class="${/^[+−\-%\d]/.test(x.v) ? 'num' : 'txt'}${x.c ? ' ' + x.c : ''}">${esc(x.v)}</b>${x.s ? ` <small>${esc(x.s)}</small>` : ''}</span>`).join('<span class="sr">; </span>')
        : '<span class="none">veri yok</span>';
      const go = l.tab && has.has(l.tab) ? `<button type="button" class="snap-go" data-snap-tab="${esc(l.tab)}" aria-label="${esc(l.label)}: ayrıntı sekmesi">Ayrıntı</button>` : '';
      return `<div class="snap-l" data-snap="${esc(l.k)}"><dt><span>${esc(l.label)}</span>${go}</dt><dd>${body}</dd></div>`;
    };
    return `<section class="snapshot" aria-labelledby="snapT"><h3 id="snapT">Araştırma özeti</h3><dl>${ls.map(row).join('')}</dl>`
      + '<p class="note">Dosyadaki rakamlar; sıralar bugünkü listede yüzdelik konumdur. Yatırım tavsiyesi değildir.</p></section>';
  }

  const api = { lines, html, sectorMedians, median };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.Snapshot = api;
})(typeof window !== 'undefined' ? window : globalThis);
