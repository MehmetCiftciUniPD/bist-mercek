const assert = require('node:assert');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Number, Object };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/statements.js'), 'utf8'), context);
const S = context.module.exports;
// DOAS revenue as filed on KAP: 2024/12 188,375 and 2025/12 255,781 mn TL; its 2025 report shows 2024 as 246,568.
const h = { g: 'XI_29', m: 'tms29', p: ['2021/12', '2024/12', '2025/12', '2026/9'], k: [null, 1.62722, 1.24317, 1],
  v: { revenue: [24306.2, 188374.5, 255780.8, 168708.9], netIncome: [2331.6, 7592.3, 3141.1, null] } };
const g = S.growth(h, 'revenue', '2024/12', '2025/12');
assert.ok(Math.abs(g - 3.74) < 0.05, `real growth as in the company report, got ${g}`);
assert.strictEqual(S.growth(h, 'revenue', '2021/12', '2025/12'), null);          // not comparable
assert.strictEqual(S.growth(h, 'netIncome', '2025/12', '2026/9'), null);         // missing stays missing
assert.strictEqual(S.filed(h, 'revenue', '2025/12'), 255780.8);
assert.strictEqual(S.filed(h, 'revenue', '2023/12'), null);
assert.strictEqual(S.column(h, 'revenue', 'real')[0], null);
assert.strictEqual(S.column(h, 'revenue', 'filed')[0], 24306.2);
assert.strictEqual(S.column(h, 'revenue', 'real')[3], 168708.9);
assert.ok(S.switchable(h));
// A company without inflation accounting: nominal growth, nothing to switch.
const n = { g: 'XI_29', m: 'nominal', p: ['2024/12', '2025/12'], k: [1, 1], v: { revenue: [745430, 955471] } };
assert.ok(Math.abs(S.growth(n, 'revenue', '2024/12', '2025/12') - 28.2) < 0.1);
assert.ok(!S.switchable(n));
assert.match(S.note(n, 'real'), /nominal/);
const u = { g: 'XI_29', m: 'unknown', p: ['2024/12', '2025/12'], k: [null, null], v: { revenue: [1, 2] } };
assert.strictEqual(S.growth(u, 'revenue', '2024/12', '2025/12'), null);
assert.strictEqual(S.column(u, 'revenue', 'real')[1], 2);                        // shown as filed, not hidden
assert.match(S.note(h, 'filed'), /yayımlandığı/);
assert.strictEqual(S.growth(null, 'revenue', 'a', 'b'), null);
console.log('statements.js ok');
// A period without one figure in the chosen money is left out of the table and the charts.
assert.ok(S.periods(h, 'filed').length > S.periods(h, 'real').length && S.periods(h, 'real').at(-1) === h.p.at(-1));
// Where the profit of the P/E comes from.
const src = (operating, pretax, netIncome, g = 'XI_29') => ({ g, m: 'tms29', p: ['2025/9', '2025/12', '2026/9'], k: [1.2, 1.1, 1],
  v: { operating: [0, 0, operating], pretax: [0, 0, pretax], netIncome: [0, 0, netIncome], groupNetIncome: [0, 0, netIncome] } });
assert.strictEqual(S.trailing({ ...src(0, 0, 0), v: { x: [10, 20, 30] } }, 'x'), 30 + 22 - 12);
assert.strictEqual(S.trailing({ ...src(0, 0, 0), v: { x: [null, 20, 30] } }, 'x'), null);
assert.strictEqual(S.profitSource(src(100, 120, 90)), null);                      // an ordinary year
assert.strictEqual(S.profitSource(src(-5, 120, 90, 'UFRS')), null);               // a bank has no such line
assert.strictEqual(S.profitSource(src(-50, -40, -60)), null);                     // no profit, no P/E
const trhol = S.profitSource(src(-36.5, 5939.3, 4560.8));
assert.ok(trhol.outside && !trhol.tax);
const asgyo = S.profitSource(src(-91.2, 37.4, 5187.5));
assert.ok(asgyo.outside && asgyo.tax);
assert.match(S.profitNote(src(-36.5, 5939.3, 4560.8), v => v.toFixed(0)), /ana işten gelmiyor.*zarar 37 TL.*parasal kazanç/);
assert.match(S.profitNote(src(100, 60, 90), v => v.toFixed(0)), /kısmen vergi geliri.*vergi öncesi sonuç kâr 60 TL/);
assert.strictEqual(S.profitNote(src(100, 120, 90), String), '');
const half = { ...src(-36.5, 5939.3, 4560.8), p: ['2025/9', '2025/12', '2026/6'] };        // no 2025/6: the report alone
assert.strictEqual(S.profitSource(half).from, '2026/6');
assert.match(S.profitNote(half, String, p => p + ' dönemi'), /2026\/6 dönemi raporunda net kâr/);
// A football club's "2025" ends in May 2026.
const club = { g: 'XI_29', m: 'tms29', fm: 5, p: ['2024/12', '2025/12', '2026/3'], k: [1.39, 1.05, 1], v: { revenue: [100, 150, 40] } };
assert.match(S.note(club, 'real'), /Ağustos 2026 parasına.*2025 yılı Mayıs 2026 sonunda biter, 2026\/3 dönemi Ağustos 2026 sonunda\./);
assert.match(S.note(club, 'filed'), /2025 yılı Mayıs 2026 sonunda biter/);
assert.ok(!/Mali yıl/.test(S.note(h, 'real')) && !/değiştirdi/.test(S.note(club, 'filed')));
assert.match(S.note({ ...club, fm: 6, ym: '2024/12' }, 'filed'), /hesap yılını değiştirdi; 2024 sütunu Temmuz 2024 – Haziran 2025 dönemidir/);
assert.match(S.note({ ...club, m: 'nominal', fm: 3, k: [1, 1, 1] }, 'filed'), /enflasyon muhasebesi \(TMS 29\) uygulamıyor.*2025 yılı Mart 2026 sonunda biter/);   // MARTI
// A new listing's older years are hidden for another reason than the years before inflation accounting (AAGYO).
const listed = { g: 'XI_29', m: 'tms29', p: ['2022/12', '2024/12', '2025/12', '2026/9'], k: [null, null, 1.2432, 1], v: { assets: [1, 2, 3, 4] } };
assert.match(S.note(listed, 'real'), /Halka arz öncesi/);
assert.ok(!/önceki yıllar gösterilmez/.test(S.note(listed, 'real')) && !/2023 raporundaki/.test(S.note(listed, 'filed')));
assert.match(S.note({ ...listed, p: ['2021/12', '2022/12', '2025/12', '2026/9'], k: [null, 1.9, 1.2432, 1] }, 'real'), /önceki yıllar gösterilmez/);
// The years a company is measured over end at its own newest full year; a year without a table stays in the list, unfilled.
assert.deepEqual(S.yearEnds({ p: ['2020/12', '2024/12', '2025/12', '2026/9'] }, 3), ['2023/12', '2024/12', '2025/12']);
assert.deepEqual(S.yearEnds({ p: ['2025/12', '2026/9', '2026/12'] }, 2), ['2025/12', '2026/12']);
assert.deepEqual(S.yearEnds({ p: ['2026/6'] }, 5), []); assert.deepEqual(S.yearEnds(null, 2), []);
// The score card names its own periods: three and six months (BALSU, KONTR, MRGYO read "ilk dokuz ay" or "2025 yıl sonu" until 2027-01-01), and a new year.
const basis = (sc, p, today = '2026-12-31', more = {}) => S.scoreBasis(sc, { p, ...more }, today);
assert.equal(basis({ year: '2026/9', prev: '2025/9', months: 9, f: {} }, ['2026/9']).from, '2026 yılının ilk dokuz ayının (2026/9) tablolarıyla, bir önceki yılın aynı dönemine (2025/9) karşı');
assert.match(basis({ year: '2026/9', prev: '2025/9', months: 9, f: {} }, ['2026/9']).flows, /Piotroski dokuz ayı dokuz ayla karşılaştırır\.$/);
const kontr = basis({ year: '2026/6', prev: '2024/12', fYear: '2025/12', months: 6, f: {} }, ['2026/6']);
assert.equal(kontr.from, '2026 yılının ilk altı ayının (2026/6) tablolarıyla'); assert.match(kontr.flows, /Piotroski 2025 yılını 2024 ile karşılaştırır, çünkü 2025\/6 bilançosu kaynaklarda yok\.$/);
assert.equal(basis({ year: '2026/3', months: 3 }, ['2026/3'], '2026-12-31', { fm: 5 }).from, '2026 hesap yılının ilk üç ayının (2026/3) tablolarıyla');
assert.equal(basis({ year: '2026/6', months: 6 }, ['2026/6']).flows, 'Bilanço ya da piyasa değeriyle oranlanan kâr ve nakit akışı son 12 aya aittir.');
assert.deepEqual(basis({ year: '2026/12', prev: '2025/12', months: 12, f: {} }, ['2026/9', '2026/12'], '2027-02-20'), { from: '2026 yıl sonu tablolarıyla, 2025 yıl sonuna karşı', flows: '' });
assert.equal(basis({ year: '2025/12', months: 12 }, ['2025/12', '2026/9']).from, '2025 yıl sonu tablolarıyla (karşılaştırılabilir 2025/9 tablosu yok)');
assert.match(basis({ year: '2025/12', months: 12 }, ['2025/12']).from, /daha yeni tablosu kaynaklarda yok/);
assert.match(basis({ year: '2026/6', months: 6, stretched: true }, ['2026/6']).flows, /altı aylık kâr ve nakit akışı 12\/6 ile/);
assert.deepEqual(S.scoreBasis(null), { from: '', flows: '' });
assert.equal(S.scoreProfit({ months: 6 }), 'Son 12 ayın kârı'); assert.equal(S.scoreProfit({ months: 12 }), ''); assert.equal(S.scoreProfit({ months: 6, stretched: true }), 'Altı aylık kâr yıllığa çevrildi');
// An empty P/E has a reason; a P/E or an unknown reason gives none.
// The company changed last year's figure in its newest report (GUBRF): growth is against that, in the newest year's money.
{
  const h = { m: 'tms29', p: ['2023/12', '2024/12', '2025/12', '2026/9'], k: [2, 1.6, 1.25, 1], v: { revenue: [10, 100, 110, 90], netIncome: [1, 5, 6, 4] }, b: { revenue: 80 } };
  assert.ok(Math.abs(S.growth(h, 'revenue', '2024/12', '2025/12') - 37.5) < 1e-9);
  assert.ok(Math.abs(S.growth(h, 'netIncome', '2024/12', '2025/12') - (6 * 1.25 / (5 * 1.6) - 1) * 100) < 1e-9);
  assert.ok(Math.abs(S.growth(h, 'revenue', '2023/12', '2024/12') - 700) < 1e-9);          // another pair: as before
  assert.equal(S.growth({ ...h, b: { revenue: -3 } }, 'revenue', '2024/12', '2025/12'), null);
  assert.match(S.rebasedNote(h, String), /^Şirket 2025 raporunda 2024 hasılatını \(yeni rakam 80 TL, 2025 parasıyla\)/); assert.doesNotMatch(S.rebasedNote(h, String), /eksiyse/);
  assert.match(S.rebasedNote({ ...h, m: 'nominal', b: { netIncome: -3 } }, String), /\(yeni rakam -3 TL\).*Yeni rakam eksiyse yüzde verilmez\.$/); assert.equal(S.rebasedNote({ ...h, b: undefined }, String), '');
}
assert.equal(S.peWhy({ pe: null, peWhy: 'zarar' }).text, 'zarar'); assert.equal(S.pbWhy({ pb: null, pbWhy: 'eksi' }).text, 'eksi'); assert.equal(S.pbWhy({ pb: 2, pbWhy: 'eksi' }), null); assert.equal(S.pbWhy({}), null);
assert.equal(S.evWhy({ evEbitda: null, evWhy: 'nakit' }).text, 'net nakit'); assert.equal(S.evWhy({ evEbitda: 5, evWhy: 'nakit' }), null); assert.equal(S.evWhy({ evWhy: 'toString' }), null); assert.equal(S.evWhy(undefined), null);
assert.match(S.peWhy({ pe: null, peWhy: 'para' }).title, /parasıyla/); assert.match(S.peWhy({ peWhy: 'donem' }).title, /aynı dönem/);
assert.equal(S.peWhy({ pe: 5, peWhy: 'zarar' }), null); assert.equal(S.peWhy({ pe: null }), null); assert.equal(S.peWhy({ pe: null, peWhy: 'toString' }), null);

// A year-end from a corrected notice, or from the standalone report of a company that files that alone now, is named with its notice.
const rv = S.revised({ rv: [['2025/12', '1564696', '2026-03-02', false], ['2024/12', '7', '2025-03-08', true], ['2023/12', '8', '2024-08-23', false]] }, p => p.slice(0, 4));
assert.ok(rv.length === 2 && /düzelttiği/.test(rv[0].text) && rv[0].links.length === 2 && rv[0].links[0].link === '2025 (KAP, 02.03.2026)' && rv[0].links[0].url.endsWith('/1564696'));
assert.ok(/konsolide olmayan/.test(rv[1].text) && rv[1].links.length === 1 && S.revised({}).length === 0 && S.revised(null).length === 0);

// The fixed 2026/9 summary: months are numbers ('2026/12' sorts before '2026/9' as text).
assert.ok(S.reaches({ p: ['2026/6', '2026/12'] }, '2026/9') && S.reaches({ p: ['2026/9'] }, '2026/9'));
assert.ok(!S.reaches({ p: ['2025/12', '2026/6'] }, '2026/9') && !S.reaches(null, '2026/9'));
