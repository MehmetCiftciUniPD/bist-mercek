// Freshness.missedClose: a finished later session in the delayed prices. Run: node tests/frontend/freshness.test.cjs
const assert = require('assert');
require('../../site/static/freshness.js');
const F = globalThis.Freshness || require('../../site/static/freshness.js');

const at = (iso) => Date.parse(iso);                 // ISO with an offset
const sec = (iso) => at(iso) / 1000;
const trades = (iso, n) => Array.from({ length: n }, () => sec(iso));

// 2026-12-11: data from the 12-10 close, trades on 12-11 at 11:10 Istanbul.
const morning = trades('2026-12-11T11:10:00+03:00', 400);
const sure = d => ({ day: d, sure: true }), guess = d => ({ day: d, sure: false });
const eq = (a, b) => assert.deepStrictEqual(a, b);
eq(F.missedClose('2026-12-10', morning, at('2026-12-11T15:00:00+03:00')), null);          // session still open
eq(F.missedClose('2026-12-10', morning, at('2026-12-11T18:29:00+03:00')), null);          // auction not over
eq(F.missedClose('2026-12-10', morning, at('2026-12-11T18:31:00+03:00')), sure('2026-12-11'));  // close exists, not processed
eq(F.missedClose('2026-12-10', morning, at('2026-12-13T10:00:00+03:00')), sure('2026-12-11'));  // weekend after
// data already at that close: nothing missing
eq(F.missedClose('2026-12-11', morning, at('2026-12-12T10:00:00+03:00')), null);
// a few stray stamps are not a session; the weekday fallback still applies, unsure
eq(F.missedClose('2026-12-10', trades('2026-12-11T11:00:00+03:00', 5), at('2026-12-12T10:00:00+03:00')), guess('2026-12-11'));
// the latest finished day wins; today's running session does not count
const two = [...trades('2026-12-11T17:00:00+03:00', 50), ...trades('2026-12-14T10:30:00+03:00', 50)];
eq(F.missedClose('2026-12-10', two, at('2026-12-14T12:00:00+03:00')), sure('2026-12-11'));
eq(F.missedClose('2026-12-10', two, at('2026-12-14T19:00:00+03:00')), sure('2026-12-14'));
// a stamp in the future (clock skew) is ignored; missing inputs give null
eq(F.missedClose(null, morning, Date.now()), null);

// No run at all (delayed prices as old as the data): the weekday fallback, 6 hours after the auction, unsure.
const old = trades('2026-12-10T17:59:00+03:00', 400);
eq(F.missedClose('2026-12-10', old, at('2026-12-11T21:00:00+03:00')), null);              // within the grace
eq(F.missedClose('2026-12-10', old, at('2026-12-12T00:31:00+03:00')), guess('2026-12-11'));
eq(F.missedClose('2026-12-10', null, at('2026-12-13T12:00:00+03:00')), guess('2026-12-11'));  // Sunday: Friday's close
eq(F.missedClose('2026-12-11', old, at('2026-12-14T12:00:00+03:00')), null);              // Monday morning: Friday is in
eq(F.missedClose('2026-12-11', old, at('2026-12-15T01:00:00+03:00')), guess('2026-12-14'));
eq(F.lastWeekdayClose(at('2026-12-14T09:00:00+03:00')), '2026-12-11');                   // Monday before the close
// fixed national holidays are skipped: 1 Jan 2027 is a Friday, so Thursday's close is the latest
eq(F.missedClose('2026-12-31', null, at('2027-01-02T12:00:00+03:00')), null);
eq(F.lastWeekdayClose(at('2027-01-02T12:00:00+03:00')), '2026-12-31');
eq(F.missedClose('2026-12-31', null, at('2027-01-05T01:00:00+03:00')), guess('2027-01-04'));
eq(F.lastWeekdayClose(at('2027-04-23T20:00:00+03:00')), '2027-04-22');                   // 23 Apr 2027, Friday
// Istanbul day boundary: 23:30 UTC is the next day in Istanbul
assert.strictEqual(F.istDay(at('2026-12-10T23:30:00Z')), '2026-12-11');
console.log('freshness tests passed');

// 2027 religious holidays (Diyanet): Ramazan 9-11 Mart, Kurban 16-19 Mayıs; both close the exchange.
// 9 Mar 2027 is a Tuesday, so Monday 8 Mar (arife, half session) is the latest close.
eq(F.lastWeekdayClose(at('2027-03-11T20:00:00+03:00')), '2027-03-08');
eq(F.lastWeekdayClose(at('2027-05-19T20:00:00+03:00')), '2027-05-14');   // Friday before the 16-19 May break
// 2027-05-19 is a Wednesday; the break runs Sun 16 - Wed 19, so Friday 14 May is the latest session.
eq(F.lastWeekdayClose(at('2027-05-19T20:00:00+03:00')), '2027-05-14');
// 2026 Ramazan 20-22 Mar: 20 Mar 2026 is a Friday, so Thursday's close is the latest.
eq(F.lastWeekdayClose(at('2026-03-22T20:00:00+03:00')), '2026-03-19');

// One day's bars: the newest session is not always today's, and its own close is not what its change is measured from.
{
  const at = s => Date.parse(s), prev = ['18:05', 342.75];      // THYAO 2026-12-31: closed at 344 after 343, last bar of the 30th 342.75
  const base = (day, priceDate, now, p = prev, change = 0.29) => F.sessionBase(day, priceDate, 344, change, p, at(now));
  assert.deepEqual(base('2026-12-31', '2026-12-30', '2026-12-31T14:00:00+03:00'), { today: true, from: 'close', base: 344 });   // in the session
  assert.deepEqual(base('2026-12-31', '2026-12-31', '2026-12-31T21:00:00+03:00'), { today: true, from: 'before', base: 343 });  // the evening
  assert.deepEqual(base('2026-12-31', '2026-12-31', '2027-01-01T15:00:00+03:00'), { today: false, from: 'before', base: 343 }); // the holiday after it
  assert.deepEqual(base('2026-12-29', '2026-12-31', '2027-01-01T15:00:00+03:00'), { today: false, from: 'bar', base: 342.75 }); // not traded since
  assert.equal(base('2026-12-31', '2026-12-31', '2027-01-01T15:00:00+03:00', null, null).base, null);
  assert.equal(base('2027-01-04', '2026-12-31', '2027-01-04T11:00:00+03:00').base, 344);
  assert.equal(F.sessionBase('2026-12-31', '2026-12-31', 417, 2.02, null, at('2027-01-01T15:00:00+03:00')).base, 408.75);
}

// Until the new year's first close the year-to-date figures are last year's.
assert.equal(F.pastYear('2026-12-31', Date.parse('2027-01-04T12:00:00+03:00')), '2026');
assert.equal(F.pastYear('2026-12-31', Date.parse('2026-12-31T23:30:00+03:00')), null);
assert.equal(F.pastYear('2027-01-04', Date.parse('2027-01-04T21:00:00+03:00')), null);
assert.equal(F.pastYear(null, Date.now()), null);
