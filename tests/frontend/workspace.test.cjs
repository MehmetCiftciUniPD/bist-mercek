// Workspace helpers (site/static/workspace.js): stored preferences, splitter keys, previous / next company.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, JSON, Number, Object, Array, String, Intl };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/workspace.js'), 'utf8'), context);
const W = context.module.exports;
assert.deepEqual = (a, b, m) => assert.equal(JSON.stringify(a), JSON.stringify(b), m);

// Preferences: versioned key; broken or unknown values fall back; focus is never restored on the next visit.
assert.equal(W.WS_KEY, 'mercek.ui.v1');
assert.deepEqual(W.readPrefs(null), { mode: 'terminal', rail: false, split: W.SPLIT.def });
assert.deepEqual(W.readPrefs('{bad json'), { mode: 'terminal', rail: false, split: W.SPLIT.def });
assert.deepEqual(W.readPrefs('{"mode":"screener","rail":true,"split":0.61}'), { mode: 'screener', rail: true, split: 0.61 });
assert.equal(W.readPrefs({ mode: 'focus' }).mode, 'terminal');
assert.equal(W.readPrefs({ mode: 'x', rail: 'yes' }).rail, false);
assert.equal(W.readPrefs({ split: 2 }).split, W.SPLIT.max);
assert.equal(W.readPrefs({ split: -1 }).split, W.SPLIT.min);
assert.equal(W.readPrefs({ split: 'a' }).split, W.SPLIT.def);

// Splitter keys: arrows 2 %, page keys 10 %, Home / End limits, Enter the default, others ignored.
assert.equal(W.keySplit(0.5, 'ArrowRight'), 0.52);
assert.equal(W.keySplit(0.5, 'ArrowLeft'), 0.48);
assert.equal(W.keySplit(0.5, 'PageUp'), 0.6);
assert.equal(W.keySplit(0.74, 'ArrowRight'), W.SPLIT.max);
assert.equal(W.keySplit(0.31, 'PageDown'), W.SPLIT.min);
assert.equal(W.keySplit(0.5, 'Home'), W.SPLIT.min);
assert.equal(W.keySplit(0.5, 'End'), W.SPLIT.max);
assert.equal(W.keySplit(0.4, 'Enter'), W.SPLIT.def);
assert.equal(W.keySplit(0.5, 'a'), null);

// Neighbours follow the list as shown; ends give null; a company not in the list starts from the matching end.
const L = ['A', 'B', 'C'];
assert.equal(W.neighbour(L, 'B', 1), 'C');
assert.equal(W.neighbour(L, 'B', -1), 'A');
assert.equal(W.neighbour(L, 'C', 1), null);
assert.equal(W.neighbour(L, 'A', -1), null);
assert.equal(W.neighbour(L, 'Z', 1), 'A');
assert.equal(W.neighbour(L, 'Z', -1), 'C');
assert.equal(W.neighbour([], 'Z', 1), null);
// The default split follows the window: narrower windows give the file more room.
assert.equal(W.readPrefs(null, 1440).split, W.SPLIT.narrow);
assert.equal(W.readPrefs(null, 1920).split, W.SPLIT.def);
assert.equal(W.readPrefs({ split: 0.6 }, 1440).split, 0.6);
assert.equal(W.keySplit(0.6, 'Enter', 1280), W.SPLIT.narrow);
console.log('workspace tests passed');

// Sticky company line: delayed price says so with its time; a close says its date; no price, no numbers.
assert.equal(W.idLine('ASELS', { p: 354.25, chg: -0.8, delayed: true, time: '14:32' }),
  '<b>ASELS</b> <span class="num">354,25</span> <span class="num down">−%0,80</span> <small>gecikmeli 14:32</small>');
assert.match(W.idLine('ASELS', { p: 354.25, chg: 1.5, date: '18.12' }), /\+%1,50.*18\.12 kapanışı/);
assert.equal(W.idLine('X<', null), '<b>X&lt;</b>');
assert.equal(W.idLine('TERA', { p: 10, chg: null, date: '18.12' }), '<b>TERA</b> <span class="num">10,00</span> <small>18.12 kapanışı</small>');
console.log('idLine tests passed');
