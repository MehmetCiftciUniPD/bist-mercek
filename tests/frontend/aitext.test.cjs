const assert = require('assert');
require('../../site/static/aitext.js');
const { clean } = globalThis.AiText;
assert.equal(clean("hasılatını 19.893,1 mn TL'ye () ulaştırken"), "hasılatını 19.893,1 mn TL'ye ulaştırken");
assert.equal(clean('kâr arttı ( , 2026/9) ve (2025/12, )'), 'kâr arttı (2026/9) ve (2025/12)');
assert.equal(clean('marj %-12,0, nakit -14.734,0 milyon TL (-3,1)'), 'marj −%12,0, nakit −14.734,0 milyon TL (−3,1)');
assert.equal(clean('- madde\n- %5 artış\n2024-2025 ve 2026-09-30'), '- madde\n- %5 artış\n2024-2025 ve 2026-09-30');
assert.equal(clean(null), '');
console.log('aitext ok');
