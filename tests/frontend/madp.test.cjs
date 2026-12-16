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
const {quoteFor}=context.module.exports;
const c={date:'2024-01-03',market:'BIST',quote:{t:1704283200,p:12}};
assert.equal(quoteFor(c,{t:1704283260,p:13}).p,13);
assert.equal(quoteFor({...c,market:'ABD'},{t:1704283260,p:13}).p,12);
assert.equal(quoteFor({...c,quote:null},{t:1704100000,p:15}),undefined);
