// Filter panel (site/static/filters.js): grouping, help lines, search, tags.
const assert = require('node:assert');
const fs = require('node:fs'), vm = require('node:vm');
// The repository's package.json says "type": "module", so the browser script is run in a context of its own.
const context = { module: { exports: {} }, String, Object, Array, Set, Map, Math, RegExp };
vm.createContext(context);
vm.runInContext(fs.readFileSync(require.resolve('../../site/static/filters.js'), 'utf8'), context);
const F = context.module.exports;

const screens = [['bb', 'Geri alım (son 1 ay)'], ['ins', 'Patron net alımı (30 gün)'], ['risk', 'Yüksek risk'], ['lit_mom', 'Momentum 12-1']];
const groups = F.build([['Şirket olayları', ['bb', 'ins', 'nope']], ['Risk ve uyarılar', ['risk']], ['Boş', ['x']], ['Literatür · teknik', ['lit_mom']]], screens);
// keys with no screen and empty groups are left out; help lines come with each item and group
assert.deepEqual(groups.map(g => g.title), ['Şirket olayları', 'Risk ve uyarılar', 'Literatür · teknik']);
assert.deepEqual(groups[0].items.map(i => i.k), ['bb', 'ins']);
assert.ok(groups[0].help.length > 10 && groups[0].items[0].help.length > 10);
// every help line is short enough for one or two lines in the panel
for (const [k, t] of Object.entries(F.HELP)) assert.ok(t.length <= 110, k);

// panel: checked state, counts, open group when something is selected
let html = F.panel(groups, { selected: new Set(['ins']), count: k => ({ bb: 62, ins: 50, risk: 40, lit_mom: 79 })[k] });
assert.ok(/data-k="ins" checked/.test(html));
assert.ok(!/data-k="bb" checked/.test(html));
assert.ok(/<details class="fp-g" data-g="0" open>/.test(html));
assert.ok(/<details class="fp-g" data-g="1">/.test(html));
assert.ok(html.includes('1 seçili') && html.includes('>62<'));
assert.ok(html.includes('data-clear="0"') && !html.includes('data-clear="1"'));
// search matches the name or the help text, Turkish letters folded; no match says so
html = F.panel(groups, { q: 'PATRON' });
assert.ok(html.includes('data-k="ins"') && !html.includes('data-k="bb"') && !html.includes('data-k="risk"'));
assert.ok(F.panel(groups, { q: 'momentum' }).includes('data-k="lit_mom"'));
assert.ok(F.panel(groups, { q: 'ıııyok' }).includes('uyan filtre yok'));
assert.equal(F.fold('İŞ Yatırım'), 'is yatirim');
// names are escaped
assert.ok(!F.panel(F.build([['G', ['a']]], [['a', '<b>x']])).includes('<b>x'));

// tags: one per selected filter, a clear-all only when there are two or more
assert.equal(F.tags(new Set(), screens), '');
assert.ok(!F.tags(new Set(['bb']), screens).includes('data-untag="*"'));
const t = F.tags(new Set(['bb', 'risk', 'gone']), screens);
assert.equal((t.match(/class="ftag"/g) || []).length, 2);
assert.ok(t.includes('data-untag="*"') && t.includes('Yüksek risk filtresini kaldır'));
console.log('filters tests passed');
