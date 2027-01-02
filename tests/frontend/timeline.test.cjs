// Company timeline (site/static/timeline.js): one dated list of the stock file's records, newest first.
const assert = require('node:assert');
require('../../site/static/timeline.js');
const T = globalThis.Timeline || require('../../site/static/timeline.js');

const r = {
  ev_dividends: [{ date: '2026-11-03T18:15', decision: 'dağıtım', grossPerShare: 0.26, url: 'u1' }, { date: '2026-05-01', decision: 'nakit yok', url: 'u2' }],
  ev_capital: [{ date: '2026-01-15', type: 'bedelsiz', summary: 'bedelsiz sermaye artırımı', bonusPct: 100, url: 'u3' }],
  ev_spk: [{ date: '2026-03-02', summary: 'işlem yasağı', url: 'u4' }],
  ev_funds3: [{ date: '2026-04-10', holder: 'XYZ Fon', pct: 2.5, url: 'u5' }],
  spk: [{ date: '2026-03-05', bulletin: 42, type: 'tedbir', url: 'u6' }],
  rep: { date: '2026-11-04', year: 2026, rule: '9 aylık', url: 'u7', recent: ['2026-11-04', '2026-08-14'] },
  bb: [{ d: '2026-12-01T10:00', s: 'Geri alım programı', r: 1.2, u: 'u8' }],
  ins: [{ date: '2026-11-20', who: 'Ali Veli', role: 'Yönetim Kurulu', buy: 1000, sell: 0, url: 'u9' }, { date: '2026-11-21', who: 'Ayşe', buy: 0, sell: 500, url: 'u10' }],
  ti: [{ d: '2026-11-25', b: 'Broker A', e: 10, s: 8, t: [15], u: 'u11' }],
  rp: [{ d: '2026-10-01', b: 'Broker B', t: 'ANALİZ- Örnek rapor', u: 'u12' }],
  br: { isy: { rec: 'AL', target: 12.5, date: '2026-12-17' } },
};

const rows = T.build(r);
assert.ok(rows.length >= 10);
assert.ok(rows.every(x => /^\d{4}-\d{2}-\d{2}$/.test(x.d)), 'every row has a valid day');
for (let i = 1; i < rows.length; i++) assert.ok(rows[i - 1].d >= rows[i].d, 'newest first');
assert.equal(rows.find(x => x.k === 'div' && x.d === '2026-11-03').text.includes('0,26'), true);
assert.equal(rows.find(x => x.k === 'ins' && x.d === '2026-11-20').buy, true, 'buy flag');
assert.equal(rows.find(x => x.k === 'ins' && x.d === '2026-11-21').buy, false, 'sell flag');
assert.ok(rows.filter(x => x.k === 'rep').length === 2, 'two statement notices');

// A private placement is no rights issue; a notice with both a bonus and a rights issue names both, each with its own rate.
assert.equal(T.capital({ type: 'tahsisli', privatePct: 4 }, true), 'Tahsisli (belirli alıcıya satış) %4,00');
assert.equal(T.capital({ type: 'bedelsiz', parts: ['bedelsiz', 'bedelli'], bonusPct: 100, rightsPct: 50 }, true), 'Bedelsiz %100,00 + Bedelli %50,00');
assert.equal(T.capital({ type: 'bedelli' }, true), 'Bedelli');
assert.equal(T.capital({ type: null }), 'Sermaye');

// Kinds without a date are left out, never invented; empty input gives an empty list.
const bare = T.build({ ev_dividends: [{ decision: 'dağıtım' }] });
assert.equal(bare.length, 0);
assert.deepEqual(T.build({}), []);
assert.deepEqual(T.chips([]), []);

// Chips: lowercase filter keys with counts and labels, in the fixed order kap, patron, kurum.
assert.deepEqual(T.chips(rows).map(x => x[0]), ['kap', 'patron', 'kurum']);
assert.deepEqual(T.chips(rows).map(x => x[2]), ['KAP', 'Patron', 'Kurum']);
assert.ok(T.chips(rows).every(([k, n]) => n > 0));
assert.ok(T.chips(rows)[0][1] >= 7, 'KAP group count');
// The link's label is its real source: a Foreks or Paratic page is not a KAP notice.
assert.equal(T.sourceOf('https://www.kap.org.tr/tr/Bildirim/1'), 'KAP');
assert.equal(T.sourceOf('https://www.foreks.com/haber/detay/x/'), 'Foreks');
assert.equal(T.sourceOf('https://paratic.com/x/'), 'Paratic');
assert.equal(T.sourceOf('https://kap.org.tr.example.com/'), 'Kaynak');
console.log('timeline tests passed');

// A founder's stake: the base and the side of 3% come from the notice, never assumed.
{
  const t = T.fundStake;
  assert.equal(t({ pct: 3.19, above: true, dir: 1, base: 'float' }), 'fonlarının fiili dolaşımdaki payı %3,19 düzeyine çıktı');
  assert.equal(t({ pct: 2.89, above: false, dir: -1, base: 'capital' }), 'fonlarının sermayedeki payı %2,89 düzeyine indi (%3’ün altında)');
  assert.equal(t({ pct: 5.02, above: true, dir: null, base: null }), 'fonlarının payı %5,02');
  assert.equal(t({ pct: null, above: true, dir: null, base: null }), 'fonlarının payı %3’ün üzerinde');
  assert.equal(t({ pct: null, above: false, dir: -1, base: null }), 'fonlarının payı %3’ün altına indi');
}

// A capital process that ended: the notice says so, and the older notices of that kind no longer stand.
{
  const decided = { type: 'bedelsiz', bonusPct: 300 }, back = { type: 'bedelsiz', bonusPct: 300, ended: 'withdrawn' };
  assert.equal(T.capital(back, true), 'Bedelsiz %300,00, vazgeçildi');
  assert.equal(T.capital({ type: 'tahsisli', ended: 'refused' }), 'Tahsisli (belirli alıcıya satış), SPK onaylamadı');
  assert.equal(T.standing([back, decided], 'bedelsiz').length, 0);
  assert.equal(T.standing([decided, back, decided], 'bedelsiz').length, 1);      // decided anew
  assert.equal(T.standing([{ type: 'tahsisli', ended: 'withdrawn' }, decided], 'bedelsiz').length, 1);
  assert.equal(T.standing([{ type: 'bedelsiz', parts: ['bedelsiz', 'bedelli'] }], 'bedelli').length, 1);
  assert.equal(T.standing(undefined, 'bedelsiz').length, 0);
}
