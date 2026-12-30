'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
require('../../site/static/changes.js');
const { visit, diff } = globalThis.Changes;
const H = 36e5, T = Date.parse('2026-12-28T15:00:00Z'), price = r => r.px, same = () => true;   // 18:00 in Istanbul
const A = { c: 'A', px: 100, smc: { last: { k: 'BOS', dir: 1, d: 20800 } } }, B = { c: 'B', px: 50 };
test('a reload belongs to the same visit, the next day is a new one', () => {
  const one = visit(null, T, [A], [], price); assert.equal(one.prev, null);
  const two = visit(one, T + H, [A, B], [], price); assert.equal(two.prev, null); assert.equal(two.cur.at, T); assert.equal(two.cur.s.B.p, 50);
  const three = visit(two, T + 20 * H, [{ ...A, px: 110 }], [], price); assert.equal(three.prev.s.A.p, 100); assert.equal(three.cur.s.A.p, 110);
  assert.equal(visit(three, T + 21 * H, [{ ...A, px: 120 }], [], price).prev.s.A.p, 100);
  assert.equal(visit({ cur: { at: 'x' } }, T, [A], [], price).prev, null);
});
const old = { c: 'A', t: '2026-12-28T17:59', k: 'bb', url: 'https://x/Bildirim/1718151' };
const prev = visit(null, T, [A, B], [old], price).cur;
test('nothing new, small moves and shares added since are left out', () => {
  assert.equal(diff(null, [A], [], price, same), null);
  assert.deepEqual(diff(prev, [A, { ...B, px: 51 }, { c: 'NEW', px: 1 }], [], price, same), []);
});
test('notices the page did not have, breaks and large moves', () => {
  // published before the visit, collected after it: new
  const ev = [old, { ...old, url: 'https://x/Bildirim/1718999' }, { c: 'A', t: '2026-12-29', k: 'ins' }, { c: 'B', t: '2026-12-29', k: 'div' }].slice(0, 3);
  const out = diff(prev, [{ ...A, smc: { last: { k: 'CHoCH', dir: -1, d: 20802 } } }, { ...B, px: 45 }], ev, price, same);
  assert.deepEqual(out.map(x => x.c), ['A', 'B']);
  assert.deepEqual(out[0].kinds, [['bb', 1], ['ins', 1]]); assert.equal(out[0].turn.k, 'CHoCH');
  assert.equal(Math.round(out[1].move), -10); assert.equal(out[1].turn, null);
});
test('no price change across a split; an older break is not new', () => {
  const [x] = diff(prev, [{ ...B, px: 5 }], [], price, () => false); assert.equal(x.move, null); assert.equal(x.split, true);
  assert.deepEqual(diff(prev, [{ ...A, smc: { last: { k: 'BOS', dir: 1, d: 20700 } } }], [], price, same), []);
});
