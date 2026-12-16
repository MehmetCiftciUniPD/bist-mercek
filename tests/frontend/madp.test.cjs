const assert = require('node:assert/strict');
// The app package uses ESM. Evaluate this classic browser script in an isolated CommonJS context.
const fs = require('node:fs');
const vm = require('node:vm');
const context = {module:{exports:{}}};
vm.runInNewContext(fs.readFileSync(require.resolve('../../site/static/madp.js'),'utf8'),context);
const {skill,significant,pct,candles}=context.module.exports;
assert.equal(skill(null),null);
assert.equal(significant({brier:[.63,.65],q:.001}),false);
assert.equal(significant({brier:[.63,.6],q:null}),false);
assert.equal(significant({brier:[.63,.6],q:.04}),true);
assert.equal(pct(null),'—');
assert.equal(pct(0),'%0,0');
assert.doesNotMatch(candles([['2024-01-02',5,5,5,5]]),/NaN|Infinity/);
