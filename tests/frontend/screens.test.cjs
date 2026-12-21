// "Benim ekranım" (site/static/screens.js): snapshot, name, de-duplication, old entries, restore checks.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, JSON, Number, Object, Array, String, Set };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/screens.js'), 'utf8'), context);
const S = context.module.exports;
const J = x => JSON.stringify(x);
const names = { preset: k => ({ temettu: 'Temettü', genel: 'Genel bakış' })[k] || k, screen: k => ({ bb: 'Geri alım', ins: 'Patron alımı' })[k] || k };

const a = S.snapshot({ screens: new Set(['ins', 'bb']), sector: 'Bankacılık', cols: { preset: 'temettu' }, sort: 'divY', dir: -1 });
assert.equal(J(a), J({ v: 2, keys: ['bb', 'ins'], sector: 'Bankacılık', cols: { preset: 'temettu' }, sort: 'divY', dir: -1 }));
assert.equal(S.label(a, names), 'Temettü · Geri alım + Patron alımı · Bankacılık');
assert.equal(S.label(S.snapshot({ screens: new Set(), cols: { preset: 'genel' }, sort: 'mc', dir: -1 }), names), 'Tüm şirketler');

// Same screen saved twice: one entry; newest eight kept.
let list = S.add([], a, names);
list = S.add(list, S.snapshot({ screens: new Set(['bb', 'ins']), sector: 'Bankacılık', cols: { preset: 'temettu' }, sort: 'divY', dir: -1 }), names);
assert.equal(list.length, 1);
for (let i = 0; i < 10; i++) list = S.add(list, S.snapshot({ screens: new Set(), sector: 'S' + i, cols: null, sort: 'mc', dir: -1 }), names);
assert.equal(list.length, S.MAX);
assert.equal(list[list.length - 1].sector, 'S9');

// Stored data: junk dropped, v1 kept as filters only.
const read = S.read([null, 5, { keys: 'x' }, { name: 'eski', keys: ['bb', 3] }, { v: 2, name: 'yeni', keys: ['ins'], sector: 9, cols: { preset: 'risk', custom: ['c', 1] }, sort: 'vol1', dir: 1 }]);
assert.equal(read.length, 2);
assert.equal(J(read[0]), J({ name: 'eski', keys: ['bb'] }));
assert.equal(read[1].sector, ''); assert.equal(J(read[1].cols), J({ preset: 'risk', custom: ['c'] }));
assert.equal(J(S.read('x')), '[]');

// Restore: unknown filters dropped; a sector that no longer exists or a sort column not in the view is not applied.
const ok = { screen: k => ['bb', 'ins'].includes(k), sector: s => s === 'Bankacılık', preset: p => ['temettu', 'risk'].includes(p), sort: (k, cols) => !!cols && k === 'divY' };
assert.equal(J(S.restore({ ...a, keys: ['bb', 'gone'] }, ok)), J({ screens: ['bb'], sector: 'Bankacılık', cols: { preset: 'temettu' }, sort: 'divY', dir: -1 }));
const r2 = S.restore({ ...a, sector: 'Kapanan', sort: 'zzz' }, ok);
assert.equal(r2.sector, undefined); assert.equal(r2.sort, undefined);
assert.equal(J(S.restore({ name: 'eski', keys: ['bb'] }, ok)), J({ screens: ['bb'] }));   // v1: filters only
console.log('screens tests passed');
