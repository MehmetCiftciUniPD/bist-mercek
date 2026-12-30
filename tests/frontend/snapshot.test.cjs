// Research snapshot (site/static/snapshot.js): figures from the file only, missing inputs left out.
const assert = require('node:assert');
require('../../site/static/snapshot.js');
const S = globalThis.Snapshot;

assert.equal(S.median([3, 1, 2, 5, 4]), 3);
assert.equal(S.median([1, 2, 3, 4, -5, null, 6, 7]), 3.5, 'negative and missing values are left out');
assert.equal(S.median([1, 2, 3, 4]), null, 'fewer than five values: no median');

const rows = [1, 2, 3, 4, 5].map(i => ({ c: 'X' + i, s: 'Ulaştırma', pe: i * 2, pb: i / 2 })).concat([{ c: 'L', s: 'Ulaştırma', pe: -4, pb: null }, { c: 'B', s: 'Banka', pe: 4, pb: 1 }]);
const med = S.sectorMedians(rows);
assert.equal(med.get('Ulaştırma').pe, 6); assert.equal(med.get('Ulaştırma').pb, 1.5); assert.equal(med.get('Banka').pe, null);

const r = {
  c: 'THYAO', s: 'Ulaştırma', px: 337.75, hi52: 347.75, pe: 3.2, pb: 0.4,
  sc: { f: { n: 9, score: 4 }, z: { z: 1.58, zone: 'grey' }, dupont: { roe: 0.0944 }, netDebtEquity: 0.8163, roic: 0.0878 },
  rv20: 0.63,
  q: { r: { vol1: 0.38, beta1: 0.874, maxDD3: -0.304 }, s: { momentum: 90, value: 81, quality: 64 } },
  perf: { tl: 0.2182, rel: -0.05 },
  rep: { first: [['2026-11-04T08:00', 2026, 3]] },
  ev_dividends: [{ date: '2026-11-03T18:15', decision: 'dağıtım', grossPerShare: 0.26, summary: 'Öneri' }, { date: '2026-11-04T18:15', decision: 'dağıtım', grossPerShare: 0.26, summary: 'Öneri (Düzeltme)' }, { date: '2026-11-05T18:15', decision: 'nakit yok' }],
  cb: { n30: 1 }, br: { isy: { rec: 'AL', target: 584.5, date: '2026-12-17' } }, dc: { ok: 7, n: 8, r: ['KAP özetiyle karşılaştırılamadı'] },
};
const L = S.lines(r, med, 75.3), by = Object.fromEntries(L.map(l => [l.k, l]));
assert.equal(L.map(l => l.k).join(), 'quality,value,momentum,risk,agenda,trust');
const txt = l => l.items.map(x => `${x.t}=${x.v}`).join(' | ');
assert.equal(txt(by.quality), 'F-Skor=4/9 | Özkaynak kârlılığı=+%9,4 | ROIC=+%8,8 | Sıra=64/100');
assert.equal(txt(by.value), 'F/K=3,2 | PD/DD=0,4 | Sıra=81/100');
assert.equal(by.value.items.map(x => x.s).join(), 'sektör 6,0,sektör 1,5,');
assert.equal(txt(by.momentum), '1 yıl=+%21,8 | Göreli hacim=0,6× | BIST 100’e göre=−%5,0 | 52 hafta zirvesinden=−%2,9 | Sıra=90/100');
assert.equal(by.momentum.items[2].c, 'down');
assert.equal(txt(by.risk), 'Oynaklık=%38 | Beta=0,87 | 3 yılda en büyük düşüş=−%30,4 | Altman Z″=1,58 | Net borç/özkaynak=0,82');
assert.equal(txt(by.agenda), 'Son mali tablo=04.11.2026 | Kâr payı bildirimi=brüt 0,26 TL/pay, 03.11.2026 | Devre kesici=son 30 günde 1 kez | İş Yatırım=AL, hedef 584,50 TL (+%75,3)');
assert.equal(by.agenda.items[0].s, '2026 9 aylık');
assert.equal(txt(by.trust), 'Geçen kontrol=7/8 | Geçmeyen=KAP özetiyle karşılaştırılamadı');
assert.equal(S.lines({ ...r, dc: { ok: 5, n: 8, r: ['a', 'b', 'c'] } }, med).find(l => l.k === 'trust').items[1].v, 'a; b ve 1 not daha');

// Missing inputs: left out, never zero; a loss-maker has no P/E; a partial F-score says how many items.
const bare = S.lines({ c: 'Y', s: 'Ulaştırma', pe: -3, pb: null, sc: { f: { n: 6, score: 3 } } }, med);
const bb = Object.fromEntries(bare.map(l => [l.k, l]));
assert.equal(bb.value.items.length, 0); assert.equal(bb.momentum.items.length, 0); assert.equal(bb.trust.items.length, 0);
assert.equal(txt(bb.quality), 'F-Skor=3/6'); assert.match(bb.quality.items[0].h, /6 ölçüt/);
assert.ok(!JSON.stringify(bare).includes('%0'), 'no zero stands in for a missing value');

// A bank has no DuPont block: its return on equity comes from the bank block.
assert.ok(S.lines({ c: 'BNK', sc: { t: 'bank', bank: { roe: 0.25 } } }, med).some(l => JSON.stringify(l).includes('Özkaynak kârlılığı')), 'bank ROE');

// Markup: escaped, "veri yok" for an empty line, a link only to a tab that exists.
const h = S.html(S.lines({ ...r, dc: { ok: 4, n: 8, r: ['<b>x</b>'] } }, med), ['score', 'deger']);
assert.ok(h.includes('&lt;b&gt;x&lt;/b&gt;') && !h.includes('<b>x</b>'));
assert.equal((h.match(/data-snap-tab=/g) || []).length, 2);
assert.ok(S.html(bare, []).includes('veri yok'));
assert.ok(h.includes('<b class="num">1,58</b> <small>gri bölge</small>'), 'zone as a quiet suffix');
assert.ok(h.includes('<b class="txt">AL, hedef'), 'words in the text face');
assert.equal(S.html([], []), '');
assert.ok(/<\/span><span class="sr">; <\/span><span/.test(h), 'items split by a hidden pause for screen readers');
assert.ok(!/<span class="sr">; <\/span><\/dd>/.test(h), 'no pause after the last item');
console.log('snapshot tests passed');
