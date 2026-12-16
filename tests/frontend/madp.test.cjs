const assert = require('node:assert/strict');
const {skill,significant,pct,candles}=require('../../site/static/madp.js');
assert.equal(skill(null),null);
assert.equal(significant({brier:[.63,.65],q:.001}),false);
assert.equal(significant({brier:[.63,.6],q:null}),false);
assert.equal(significant({brier:[.63,.6],q:.04}),true);
assert.equal(pct(null),'—');
assert.equal(pct(0),'%0,0');
assert.doesNotMatch(candles([['2024-01-02',5,5,5,5]]),/NaN|Infinity/);
