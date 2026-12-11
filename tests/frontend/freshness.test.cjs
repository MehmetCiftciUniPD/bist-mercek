// Freshness.missedClose: a finished later session in the delayed prices. Run: node tests/frontend/freshness.test.cjs
const assert = require('assert');
require('../../site/static/freshness.js');
const F = globalThis.Freshness || require('../../site/static/freshness.js');

const at = (iso) => Date.parse(iso);                 // ISO with an offset
const sec = (iso) => at(iso) / 1000;
const trades = (iso, n) => Array.from({ length: n }, () => sec(iso));

// 2026-12-11: data from the 12-10 close, trades on 12-11 at 11:10 Istanbul.
const morning = trades('2026-12-11T11:10:00+03:00', 400);
assert.strictEqual(F.missedClose('2026-12-10', morning, at('2026-12-11T15:00:00+03:00')), null);          // session still open
assert.strictEqual(F.missedClose('2026-12-10', morning, at('2026-12-11T18:29:00+03:00')), null);          // auction not over
assert.strictEqual(F.missedClose('2026-12-10', morning, at('2026-12-11T18:31:00+03:00')), '2026-12-11');  // close exists, not processed
assert.strictEqual(F.missedClose('2026-12-10', morning, at('2026-12-13T10:00:00+03:00')), '2026-12-11');  // weekend after
// data already at that close: nothing missing
assert.strictEqual(F.missedClose('2026-12-11', morning, at('2026-12-12T10:00:00+03:00')), null);
// trades only up to the data's day (a holiday or a weekend after it): nothing missing
assert.strictEqual(F.missedClose('2026-12-10', trades('2026-12-10T17:59:00+03:00', 400), at('2026-12-14T09:00:00+03:00')), null);
// a few stray stamps are not a session
assert.strictEqual(F.missedClose('2026-12-10', trades('2026-12-11T11:00:00+03:00', 5), at('2026-12-12T10:00:00+03:00')), null);
// the latest finished day wins; today's running session does not count
const two = [...trades('2026-12-11T17:00:00+03:00', 50), ...trades('2026-12-14T10:30:00+03:00', 50)];
assert.strictEqual(F.missedClose('2026-12-10', two, at('2026-12-14T12:00:00+03:00')), '2026-12-11');
assert.strictEqual(F.missedClose('2026-12-10', two, at('2026-12-14T19:00:00+03:00')), '2026-12-14');
// a stamp in the future (clock skew) is ignored; missing inputs give null
assert.strictEqual(F.missedClose('2026-12-10', trades('2026-12-20T11:00:00+03:00', 50), at('2026-12-12T10:00:00+03:00')), null);
assert.strictEqual(F.missedClose(null, morning, Date.now()), null);
assert.strictEqual(F.missedClose('2026-12-10', null, Date.now()), null);
// Istanbul day boundary: 23:30 UTC is the next day in Istanbul
assert.strictEqual(F.istDay(at('2026-12-10T23:30:00Z')), '2026-12-11');
console.log('freshness tests passed');
