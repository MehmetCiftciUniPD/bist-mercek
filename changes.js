'use strict';
// "Son bakışınızdan beri": what is new for the watched shares since the reader last opened the list. Kept in the browser only.
//   store = { prev, cur }, each { at: ms, s: { CODE: { p: price, b: last smart money break, e: notices on the page } } }
// Opening the list again within GAP hours belongs to the same visit: a reload does not wipe what was new.
(function () {
const GAP = 4 * 36e5, MOVE = 3;   // a price move below MOVE % alone is not news
const num = v => typeof v === 'number' && Number.isFinite(v);
const breakKey = smc => smc?.last ? `${smc.last.k}:${smc.last.dir}:${smc.last.d}` : null;
// A notice is new when the page did not have it at the last visit: one published at 17:00 may be collected at night, so
// its own time says nothing about whether the reader has seen it. events: [{ c, t, k, url }].
const noticeKey = e => `${e.k}${e.t}${String(e.url || '').replace(/\D/g, '').slice(-7)}`;
const now = (list, events, price) => Object.fromEntries(list.map(r => [r.c, { p: num(price(r)) ? price(r) : null, b: breakKey(r.smc), e: events.filter(e => e.c === r.c).map(noticeKey) }]));
function visit(store, at, list, events, price) {
  const old = store && store.cur && num(store.cur.at) && store.cur.at <= at ? store : null, s = now(list, events, price);
  if (!old) return { prev: null, cur: { at, s } };
  if (at - old.cur.at >= GAP) return { prev: old.cur, cur: { at, s } };
  return { prev: old.prev, cur: { at: old.cur.at, s: { ...s, ...old.cur.s } } };   // same visit: shares added since are noted
}
// same(r, day): whether a price of that day is on today's share basis.
function diff(prev, list, events, price, same) {
  if (!prev) return null;
  const day = new Date(prev.at + 3 * 36e5).toISOString().slice(0, 10), out = [];   // Istanbul's day
  for (const r of list) {
    const was = prev.s[r.c]; if (!was) continue;
    const p = price(r), split = !same(r, day), move = num(p) && num(was.p) && was.p > 0 && !split ? (p / was.p - 1) * 100 : null;
    const seen = new Set(was.e || []), kinds = new Map(); for (const e of events) if (e.c === r.c && !seen.has(noticeKey(e))) kinds.set(e.k, (kinds.get(e.k) || 0) + 1);
    const b = breakKey(r.smc), turn = b && b !== was.b && (!was.b || r.smc.last.d > +was.b.split(':')[2]) ? r.smc.last : null;
    const x = { c: r.c, move, split, kinds: [...kinds], turn };
    if (kinds.size || turn || split || (move !== null && Math.abs(move) >= MOVE)) out.push(x);
  }
  const weight = x => x.kinds.reduce((a, k) => a + k[1], 0) + (x.turn ? 1 : 0);
  return out.sort((a, b) => weight(b) - weight(a) || Math.abs(b.move ?? 0) - Math.abs(a.move ?? 0) || a.c.localeCompare(b.c));
}
const api = { visit, diff, MOVE };
if (typeof module !== 'undefined' && module.exports) module.exports = api;
globalThis.Changes = api;
})();
