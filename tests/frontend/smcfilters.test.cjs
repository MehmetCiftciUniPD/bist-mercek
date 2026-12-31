// Smart money filters (site/static/smcfilters.js): both directions carry the same rules, and a missing field matches nothing.
const assert = require('node:assert');
const fs = require('node:fs'), vm = require('node:vm');
const load = (name, more = {}) => { const c = vm.createContext({ module: { exports: {} }, String, Object, Array, Set, Map, Math, RegExp, Number, ...more });
  vm.runInContext(fs.readFileSync(require.resolve('../../site/static/' + name), 'utf8'), c); return c.module.exports; };
const S = load('smcfilters.js');
const same = (a, b, m) => assert.equal(JSON.stringify(a), JSON.stringify(b), m);
const hits = smc => S.SCREENS.filter(x => x[2]({ smc })).map(x => x[0]);

const brk = (dir, k, n, held = true) => ({ trend: dir, zone: 'eq', last: { k, dir, d: 20816 - n, n, held } });
same(hits(brk(1, 'CHoCH', 0)), ['smcNewUp', 'smcTurnUp', 'smcUp']);
same(hits(brk(-1, 'BOS', 4)), ['smcNewDn', 'smcBosDn', 'smcDn']);
same(hits(brk(1, 'BOS', 5)), ['smcUp'], 'five sessions ago is no longer new');
same(hits(brk(-1, 'CHoCH', 1, false)), ['smcDn'], 'a close back behind the level is not a break any more');
same(hits({ trend: 0, zone: 'discount', last: null, ob: [1, -1], fvg: [-1], sweep: { dir: 1, n: 2 } }), ['smcSweepUp', 'smcObUp', 'smcDisc', 'smcObDn', 'smcFvgDn']);
same(hits({ trend: 0, zone: 'premium', last: null, sweep: { dir: -1, n: 0 } }), ['smcSweepDn', 'smcPrem']);
// No reading, or one written before the age was known: in no "new" filter, never a guess.
same(hits(undefined), []); same(hits(null), []); same(hits({}), []);
same(hits({ trend: 1, zone: null, last: { k: 'BOS', dir: 1, d: 20816 } }), ['smcUp']);

// The two groups mirror each other and every filter has a name of its own and a help line that fits the panel.
same(S.GROUPS.map(g => g[1].length), [8, 8]);
assert.equal(new Set(S.SCREENS.map(x => x[1])).size, 16);
for (const [k, t] of Object.entries(S.HELP)) assert.ok(t.length > 20 && t.length <= 110, k);
const F = load('filters.js', { SmcFilters: S });
const groups = F.build(S.GROUPS, S.SCREENS);
assert.equal(groups.length, 2);
for (const g of groups) { assert.ok(g.help.length > 30, g.title); for (const i of g.items) assert.ok(i.help, i.k); }

// The column: direction, kind, age; the newest sorts first.
const c = S.cell(brk(1, 'CHoCH', 2));
same([c.text, c.age, c.back], ['▲ CHoCH', '2 seans önce', false]);
assert.equal(S.cell(brk(-1, 'BOS', 0)).age, 'son seans');
const gone = S.cell(brk(-1, 'BOS', 3, false));
same([gone.text, gone.age, gone.back], ['▽ BOS', '3 seans önce, geri döndü', true]);
assert.ok(gone.title.includes('3 seans önce') && gone.title.includes('gerisine döndü'));
assert.ok(S.cell(brk(1, 'BOS', 0)).sort > c.sort);
assert.equal(S.cell({ trend: 0, last: null }), null); assert.equal(S.cell(undefined), null);

// The event the chosen filters are about, and the sweep's own column: the newest sorts first.
same([S.event([]), S.event(['nope', '']), S.event(['smcNewUp']), S.event(['smcDisc']), S.event(['smcSweepUp']), S.event(['smcSweepDn', 'smcPrem']), S.event(['smcSweepUp', 'smcNewUp'])],
  [null, null, 'break', 'break', 'sweep', 'sweep', 'break']);
const sw = n => S.sweepCell({ sweep: { dir: 1, n } });
same([sw(0).text, sw(0).age, sw(2).age, sw(5)], ['▲ Dip', 'son seans', '2 seans önce', null]);
assert.ok(sw(0).sort > sw(1).sort && S.sweepCell({ sweep: { dir: -1, n: 1 } }).title.startsWith('Tepe'));
assert.equal(S.sweepCell(undefined), null);
console.log('smcfilters tests passed');
