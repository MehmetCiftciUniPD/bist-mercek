// Return on equity on one basis (site/static/roe.js).
const assert = require('node:assert');
require('../../site/static/roe.js');
const R = globalThis.Roe;
assert.deepEqual(R.of({ dupont: { roe: 0.1 } }), { value: 0.1, approx: false, nominal: null });
const bank = R.of({ dupont: null, bank: { roe: 0.2369, roeReal: 0.002 } });
assert.deepEqual(bank, { value: 0.002, approx: true, nominal: 0.2369 });
assert.match(R.title(bank), /%23,7/);
assert.equal(R.of({ bank: { roe: 0.2, roeReal: 0 } }).value, 0);          // zero is a value, not a gap
assert.equal(R.of({ fin: { roe: -0.1 } }).value, -0.1);                    // a broker: inflation accounting already
assert.equal(R.of({ bank: { roe: 0.2, roeReal: null } }).value, null);
assert.equal(R.of(undefined).value, null);
console.log('roe ok');
