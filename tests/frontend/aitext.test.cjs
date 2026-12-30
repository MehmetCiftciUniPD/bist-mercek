const assert = require('assert');
require('../../site/static/aitext.js');
const { clean } = globalThis.AiText;
assert.equal(clean("hasılatını 19.893,1 mn TL'ye () ulaştırken"), "hasılatını 19.893,1 mn TL'ye ulaştırken");
assert.equal(clean('kâr arttı ( , 2026/9) ve (2025/12, )'), 'kâr arttı (2026/9) ve (2025/12)');
assert.equal(clean('marj %-12,0, nakit -14.734,0 milyon TL (-3,1)'), 'marj −%12,0, nakit −14.734,0 milyon TL (−3,1)');
assert.equal(clean('- madde\n- %5 artış\n2024-2025 ve 2026-09-30'), '- madde\n- %5 artış\n2024-2025 ve 2026-09-30');
assert.equal(clean(null), '');

// status(): what in a stored text no longer agrees with the page.
const { status, price, BASIS } = globalThis.AiText;
const py = require('fs').readFileSync(require.resolve('../../research/ai-analyses.py'), 'utf8');
assert.equal(BASIS, /^BASIS = '([^']+)'/m.exec(py)[1], 'the page and ai-analyses.py name the same basis');
assert.equal(price('Son fiyat 116,0 TL, F/K 8'), 116); assert.equal(price('hisse fiyatı 39.24 TL'), 39.24);
assert.equal(price('Fiyat: 1.234,5 TL'), 1234.5); assert.equal(price('fiyat 1.234 TL'), 1234);
assert.equal(price('Piyasa değeri 5.000,0 milyon TL'), null); assert.equal(price('fiyatlama. 12,0 TL'), null);
const row = { px: 41, h: { g: 'XI_29', p: ['2025/12', '2026/9'], v: { shortInvestments: [0, 500] } } };
const fresh = { text: 'fiyat 41,5 TL, net borç 5,0', on: '2026-12-29', basis: BASIS, periods: ['2026/9'] };
assert.deepEqual(status(fresh, row), { on: '29.12.2026', old: false, reasons: [], note: null });
const faulty = status({ ...fresh, faults: ['Metin reel rakama nominal diyor.'] }, row);
assert.ok(faulty.old && /denetimden geçmedi/.test(faulty.note) && faulty.reasons.length === 1);
assert.match(status({ ...fresh, periods: ['2026/6'], faults: ['x'] }, row).note, /^Bu metin eski/);
assert.match(status({ ...fresh, text: 'fiyat 116,0 TL' }, row).reasons[0], /fiyat 116 TL idi, son kapanış 41 TL/);
assert.match(status({ ...fresh, periods: ['2026/6'] }, row).reasons[0], /^2026\/6 dönemine kadarki/);
assert.match(status({ ...fresh, basis: undefined }, row).reasons.join(), /enflasyon düzeltmesinden önceki.*Net borç/);
assert.deepEqual(status({ ...fresh, basis: 'kap-power@2' }, row).reasons.length, 1);
// No short-term investments, or no word on net debt: the old net debt is the same figure or is not there.
assert.equal(status({ ...fresh, basis: 'kap-power@2' }, { ...row, h: { ...row.h, v: { shortInvestments: [500, 0] } } }).old, false);
assert.equal(status({ ...fresh, basis: 'kap-power@2', text: 'fiyat 41,0 TL' }, row).old, false);
assert.equal(status({ text: '', basis: BASIS }, { px: null }).old, false, 'nothing to compare: no claim');
console.log('aitext ok');
