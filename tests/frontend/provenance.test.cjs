// Company file "Veri ve yöntem" (site/static/provenance.js): rows need a named source; dates; escaping; https only.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, JSON, Number, Object, Array, String, Date, Intl, RegExp };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/provenance.js'), 'utf8'), context);
const P = context.module.exports;

assert.equal(P.day('2026-12-18'), '18.12.2026');
assert.match(P.day('2026-12-21T05:52+03:00'), /^21\.12\.2026 05:52$/);
assert.equal(P.day(''), ''); assert.equal(P.day('Eyl 2026'), 'Eyl 2026');

const r = P.rows([
  { what: 'Kapanış', source: 'İş Yatırım', url: 'https://www.isyatirim.com.tr/x', asOf: '2026-12-18' },
  { what: 'Yabancı payı', source: '', asOf: '2026-12-18' },          // no source: left out
  { what: 'Takas', source: 'Foreks', url: 'javascript:alert(1)' },    // not https: no link
  null,
]);
assert.equal(r.length, 2);
assert.equal(r[1].url, '');
assert.equal(r[0].asOf, '18.12.2026');

const h = P.html([{ what: 'A<b>', source: 'S"x', url: 'https://e.org/?a=1&b=2', note: 'n<i>' }], 'https://github.com/x/METHODOLOGY.md');
assert.ok(h.startsWith('<details class="prov">'));
assert.ok(h.includes('A&lt;b&gt;') && h.includes('S&quot;x') && h.includes('n&lt;i&gt;') && h.includes('a=1&amp;b=2'));
assert.ok(h.includes('yöntem belgesi'));
assert.ok(!h.includes('<b>'));
assert.equal(P.html([], 'https://x'), '');
assert.ok(!P.html([{ what: 'a', source: 'b' }], 'http://insecure').includes('yöntem belgesi'));
console.log('provenance tests passed');
