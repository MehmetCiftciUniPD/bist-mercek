'use strict';
// Education page (site/static/egitim.html + egitim.js): modules, read marks and the indicator notes.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const read = f => fs.readFileSync(require.resolve('../../site/static/' + f), 'utf8');
const context = { window: {} };
vm.createContext(context);
vm.runInContext(read('indicators.js'), context);
vm.runInContext(read('egitim.js'), context);
const E = context.window.MercekEgitim, MI = context.window.MercekInd;

// Groups keep the menu order and lose no indicator.
const g = E.groups(MI.DEFS);
assert.deepEqual(Array.from(g, x => x.cat), [...new Set(MI.DEFS.map(d => d.cat))]);
assert.equal(g.reduce((n, x) => n + x.items.length, 0), MI.DEFS.length);

// Read marks: only ids of modules on the page; broken or missing storage gives an empty list.
const mem = v => ({ v, getItem() { return this.v; }, setItem(_, x) { this.v = x; } });
assert.deepEqual(Array.from(E.loadDone(mem('["risk","yok"]'), ['risk', 'abd'])), ['risk']);
assert.deepEqual(Array.from(E.loadDone(mem('{bozuk'), ['risk'])), []);
assert.deepEqual(Array.from(E.loadDone({ getItem() { throw new Error('blocked'); } }, ['risk'])), []);
const st = mem(null); E.saveDone(st, ['abd']); assert.equal(st.v, '["abd"]');
E.saveDone({ setItem() { throw new Error('full'); } }, ['abd']);   // does not throw
assert.equal(E.progressText(3, 9), 'Okunan modül: 3 / 9');

// The page: every module has a list link, a heading, a quiz and a read button; the counter matches.
const html = read('egitim.html');
const mods = [...html.matchAll(/<section id="([a-z]+)" data-mod/g)].map(m => m[1]);
assert.ok(mods.length >= 9, 'modules');
for (const id of mods) {
  assert.ok(html.includes(`<a href="#${id}">`), 'toc ' + id);
  assert.ok(html.includes(`data-done="${id}"`), 'read button ' + id);
  const body = html.split(`<section id="${id}"`)[1].split('</section>')[0];
  assert.ok(body.includes('class="quiz"'), 'quiz ' + id);
}
assert.ok(html.includes(`Okunan modül: 0 / ${mods.length}`));
// The market switcher on every page links here, and this page marks itself.
assert.ok(html.includes('<a aria-current="page">Eğitim</a>'));
for (const f of ['kripto.html']) assert.ok(read(f).includes('href="egitim.html"'), f);
assert.ok(fs.readFileSync(require.resolve('../../site/page.html'), 'utf8').includes('href="egitim.html"'), 'page.html');
assert.ok(html.indexOf('indicators.js') < html.indexOf('egitim.js'), 'indicators.js loads first');
// Chart notes link to #g-<KEY>; the ids come from the indicator list.
const prochart = read('prochart.js');
assert.ok(prochart.includes("'egitim.html#g-' + d.k"));

console.log('egitim tests passed');
