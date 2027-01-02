// Company timeline: one dated list of everything the stock file holds about a company — KAP notices (capital
// events, dividends, SPK measures, fund sales), insider trades, buybacks, statements, broker targets and
// reports. Each record keeps its own date and kind; the list is sorted newest first. Missing dates are left
// out (never invented), and the markup escapes text. Pure data in, rows out, so it can be tested in node.
(function (root) {
  'use strict';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const nf = d => new Intl.NumberFormat('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const num = (v, d = 2) => nf(d).format(v);
  const day = t => (typeof t === 'string' && /^\d{4}-\d{2}-\d{2}/.test(t) ? t.slice(0, 10) : null);

  // Kinds, in the order they are shown in the legend; `tag` is the label, group is the filter chip.
  const KINDS = {
    kap: { label: 'KAP bildirimi', chip: 'KAP' },
    capital: { label: 'Sermaye işlemi', chip: 'KAP' },
    div: { label: 'Kâr payı', chip: 'KAP' },
    spk: { label: 'SPK tedbiri', chip: 'KAP' },
    funds3: { label: 'Fon payı %3 eşiği', chip: 'KAP' },
    rep: { label: 'Mali tablo', chip: 'KAP' },
    bb: { label: 'Geri alım', chip: 'Patron' },
    ins: { label: 'Patron işlemi', chip: 'Patron' },
    ti: { label: 'Kurum fikri', chip: 'Kurum' },
    rp: { label: 'Kurum raporu', chip: 'Kurum' },
    tgt: { label: 'Kurum hedefi', chip: 'Kurum' },
  };
  const CHIPS = ['KAP', 'Patron', 'Kurum'];

  // A capital notice in words: a private placement ("tahsisli") is sold to named buyers, so it is no rights issue; one
  // notice can hold a bonus and a rights issue. The rate stands beside its own part, only when the notice gives it.
  const CAPITAL = { bedelsiz: ['Bedelsiz', 'bonusPct'], bedelli: ['Bedelli', 'rightsPct'], tahsisli: ['Tahsisli (belirli alıcıya satış)', 'privatePct'], 'halka arz': ['Halka arz yoluyla artırım', 'publicPct'], 'azaltım': ['Sermaye azaltımı', null] };
  function capital(x, rates = false) {
    const parts = (x.parts?.length ? x.parts : [x.type]).filter(p => CAPITAL[p]);
    const end = ENDED[x.ended] ? `, ${ENDED[x.ended]}` : '';
    if (!parts.length) return 'Sermaye' + end;
    return parts.map(p => { const [label, key] = CAPITAL[p]; return label + (rates && key && x[key] != null ? ` %${num(x[key])}` : ''); }).join(' + ') + end;
  }
  // A process that ended without new shares, as its last notice says.
  const ENDED = { withdrawn: 'vazgeçildi', refused: 'SPK onaylamadı', struck: 'başvuru işlemden kaldırıldı' };
  // The notices of one kind ('bedelsiz') that still stand: those after the newest one that ended the process. events: newest first.
  function standing(events, kind) {
    const own = (events || []).filter(x => x.type === kind || (x.parts || []).includes(kind));
    const end = own.findIndex(x => x.ended);
    return end < 0 ? own : own.slice(0, end);
  }

  // A fund founder's notice: the stake of its funds together, of the free float or of the capital (the notice says which;
  // null when it does not), and the side of 3% it leaves them on.
  function fundStake(x) {
    const of = x.base === 'float' ? 'fiili dolaşımdaki payı' : x.base === 'capital' ? 'sermayedeki payı' : 'payı';
    if (x.pct == null) return `fonlarının ${of} %3’ün ${x.above ? 'üzerinde' : 'altına indi'}`;
    const way = x.dir > 0 ? ' düzeyine çıktı' : x.dir < 0 ? ' düzeyine indi' : '';
    return `fonlarının ${of} %${num(x.pct)}${way}${!x.above ? ' (%3’ün altında)' : ''}`;
  }

  // rows: { d, k, text, url, buy? } sorted newest first. Missing or invalid dates are left out; text is plain.
  function build(r) {
    const out = [];
    const add = (d, k, text, url, extra) => { const dd = day(d); if (dd) out.push({ d: dd, k, text: String(text ?? ''), url: url || '', ...(extra || {}) }); };
    for (const x of r.ev_capital || []) add(x.date, 'capital', `${capital(x)}${x.summary ? ': ' + x.summary : ''}`, x.url);
    for (const x of r.ev_dividends || []) add(x.date, 'div', `${x.decision === 'dağıtım' ? 'Nakit kâr payı' : 'Kâr payı kararı'}${x.grossPerShare > 0 ? `, pay başına brüt ${num(x.grossPerShare)} TL` : ''}`, x.url);
    for (const x of r.ev_spk || []) add(x.date, 'spk', x.summary || 'SPK tedbir kararı', x.url);
    for (const x of r.ev_funds3 || []) add(x.date, 'funds3', `${x.holder || 'Fon'}: ${fundStake(x)}`, x.url);
    for (const x of r.spk || []) add(x.date, 'spk', `Bülten ${x.bulletin}: ${x.type || ''}`, x.url);
    for (const d of r.rep?.recent || []) add(d, 'rep', `Mali tablo (${r.rep.year || ''} ${r.rep.rule || ''})`.replace(' )', ')'), d === r.rep.date ? r.rep.url : '');
    for (const x of r.bb || []) add(x.d, 'bb', `${x.s || 'Geri alım'}${x.r != null ? ` (toplam %${num(x.r)})` : ''}`, x.u);
    for (const x of r.ins || []) {
      const buy = (x.buy || 0) >= (x.sell || 0), q = Math.max(x.buy || 0, x.sell || 0);
      add(x.date, 'ins', `${buy ? 'Alış' : 'Satış'}: ${x.who || 'patron'} ${nf(0).format(q)} adet${x.role ? ` (${x.role})` : ''}`, x.url, { buy });
    }
    for (const x of r.ti || []) add(x.d, 'ti', `${x.b || 'Kurum'}: ${x.t?.length ? 'hedef ' + num(x.t[0]) + ' TL' : x.e != null ? 'giriş ' + num(x.e) + ' TL' : 'fikir'}${x.e != null && x.t?.length ? `, giriş ${num(x.e)} TL` : ''}${x.s != null ? `, stop ${num(x.s)} TL` : ''}`, x.u);
    for (const x of r.rp || []) add(x.d, 'rp', `${x.b || 'Kurum'}: ${(x.t || '').replace(/^ANALİZ-\s*/, '')}`, x.u);
    if (r.br?.isy?.date && r.br.isy.target != null) add(r.br.isy.date, 'tgt', `İş Yatırım hedefi ${num(r.br.isy.target)} TL (${r.br.isy.rec || '—'})`, '');
    return out.sort((a, b) => b.d.localeCompare(a.d));
  }

  // Chips: counts by group, in the fixed order kap, patron, kurum; an empty group has no chip.
  // A group's label is its chip name in KINDS (KAP, Kurum, Patron); the filter key is lowercase.
  function chips(rows) {
    const by = {};
    for (const x of rows) { const g = KINDS[x.k]?.chip; if (g) by[g] = (by[g] || 0) + 1; }
    return CHIPS.filter(c => by[c]).map(c => [c.toLowerCase(), by[c], c]);
  }

  // Where a link leads: broker ideas and reports are news pages, not KAP notices.
  const sourceOf = url => { const h = (/^https?:\/\/(?:www\.)?([^/]+)/.exec(url || '') || [])[1] || ''; return /(^|\.)kap\.org\.tr$/.test(h) ? 'KAP' : /(^|\.)spk\.gov\.tr$/.test(h) ? 'SPK' : /foreks/.test(h) ? 'Foreks' : /paratic/.test(h) ? 'Paratic' : 'Kaynak'; };

  const api = { build, chips, capital, standing, fundStake, sourceOf, KINDS, CHIPS, day };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.Timeline = api;
})(typeof window !== 'undefined' ? window : globalThis);
