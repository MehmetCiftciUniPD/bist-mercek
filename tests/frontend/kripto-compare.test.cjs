// Comparison on kripto.html (site/static/kripto.compare.js): common first day, gaps, drawdown, correlation, axis.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} } };
vm.runInNewContext(fs.readFileSync(require.resolve('../../site/static/kripto.compare.js'), 'utf8'), context);
const K = context.module.exports, plain = x => JSON.parse(JSON.stringify(x));
const near = (a, b, e = 1e-9) => assert.ok(Math.abs(a - b) < e, `${a} ≠ ${b}`);
const days = (start, n) => Array.from({ length: n }, (_, i) => new Date(Date.parse(start + 'T00:00:00Z') + i * 864e5).toISOString().slice(0, 10));

// Places: unknown and repeated codes are dropped, a coin keeps its place, a fifth is refused.
const ok = s => 'ABCDE'.includes(s);
assert.deepEqual(plain(K.clean(['A', 'x', 'A', 'B', 'C'], ok)), ['A', null, null, 'B']);
assert.deepEqual(plain(K.clean('bozuk', ok)), [null, null, null, null]);
let s = K.clean(['A', 'B'], ok);
assert.equal(K.add(s, 'A').result, 'there');
s = K.add(K.add(s, 'C').slots, 'D').slots;
assert.equal(K.add(s, 'E').result, 'full');
s = K.remove(s, 'B');
assert.deepEqual(plain(s), ['A', null, 'C', 'D']);
assert.deepEqual(plain(K.add(s, 'E').slots), ['A', 'E', 'C', 'D']);

// Window: starts `days` days before the last shared day; every line starts at zero.
const a = { sym: 'A', d: days('2026-01-01', 100), c: Array.from({ length: 100 }, (_, i) => 100 + i) };
let al = K.align([a], 30);
assert.equal(al.dates.length, 31); assert.equal(al.end, '2026-04-10'); assert.equal(al.start, '2026-03-11');
assert.equal(al.lines[0].chg[0], 0); near(al.lines[0].chg.at(-1), 199 / 169 - 1);
assert.deepEqual(plain(al.late), []);
// A shorter history moves the common first day and is named.
const b = { sym: 'B', d: days('2026-04-01', 10), c: [10, 11, 12, 13, 14, 15, 14, 13, 12, 5] };
al = K.align([a, b], 30);
assert.equal(al.start, '2026-04-01'); assert.deepEqual(plain(al.late), ['B']);
near(al.lines[1].chg.at(-1), -.5); near(al.lines[0].chg.at(-1), 199 / 190 - 1);
near(K.maxDrawdown(al.lines[1].close), 5 / 15 - 1);
// A missing day stays missing: the line breaks, nothing is filled.
const gap = { sym: 'G', d: a.d.filter((_, i) => i !== 95), c: a.c.filter((_, i) => i !== 95) };
al = K.align([a, gap], 30);
assert.equal(al.lines[1].close[26], null); assert.equal(al.lines[1].chg[26], null);
const svg = K.chart(al, () => 0, 600, 300);
assert.equal((svg.match(/class="ln k0" d="([^"]*)"/g)[1].match(/M/g) || []).length, 2);
assert.doesNotMatch(svg, /NaN|undefined|Infinity/);
// No common period, no usable price: nothing is drawn.
assert.equal(K.align([a, { sym: 'Z', d: days('2025-01-01', 5), c: [1, 2, 3, 4, 5] }], 30), null);
assert.equal(K.align([{ sym: 'Z', d: days('2025-01-01', 2), c: [null, 0] }], 30), null);
assert.equal(K.align([], 30), null);

// Correlation of daily log returns; empty under 30 shared pairs, and for a flat price.
const wave = (n, f) => Array.from({ length: n }, (_, i) => Math.exp(f * Math.sin(i * 1.3) / 10));
near(K.correlation(wave(60, 1), wave(60, 2)), 1); near(K.correlation(wave(60, 1), wave(60, -1)), -1);
assert.equal(K.correlation(wave(30, 1), wave(30, 2)), null);
assert.ok(K.correlation(wave(31, 1), wave(31, 2)) > .99);
assert.equal(K.correlation(wave(60, 1), Array(60).fill(3)), null);
assert.equal(K.maxDrawdown([5]), null); assert.equal(K.maxDrawdown([1, null, 2]), 0);

// Axis and end labels.
for (const [lo, hi] of [[-.45, .85], [-.02, .03], [-.9, 12], [0, .001]]) { const t = K.ticks(lo, hi); assert.ok(t.length >= 3 && t.length <= 8, `${lo}..${hi}: ${t.length}`); assert.ok(t.every(v => v >= lo - 1e-9 && v <= hi * 1.001 + 1e-9)); }
const y = K.spread([100, 101, 102, 280], 15, 10, 280);
for (const [i, j] of [[0, 1], [1, 2], [2, 3]]) assert.ok(y[j] - y[i] >= 15 - 1e-9);
assert.ok(Math.max(...y) <= 280);
assert.equal(K.indexAt(-50, 600, 31), 0); assert.equal(K.indexAt(9999, 600, 31), 30); assert.equal(K.indexAt(K.xAt(12, 600, 31), 600, 31), 12);
console.log('kripto-compare tests passed');
