// Live price agent (site/static/live-agent.js): one POST for every share, prices checked against the close.
const assert = require('node:assert');
require('../../site/static/live-agent.js');
const A = globalThis.LiveAgent || require('../../site/static/live-agent.js');

// Request body: every code as BIST:CODE, the columns the scanner is read with.
const b = JSON.parse(A.body(['THYAO', 'GARAN']));
assert.deepEqual(b.symbols.tickers, ['BIST:THYAO', 'BIST:GARAN']);
assert.deepEqual(b.columns, ['close', 'change', 'time', 'update_mode']);

// Scanner answer -> the live.json shape (prices and the XU100 index), quote time carried through.
const json = { totalCount: 2, data: [
  { s: 'BIST:THYAO', d: [333.5, -1.77, 1797919200, 'delayed_streaming_900'] },
  { s: 'BIST:XU100', d: [10700, -0.5, 1797919200, 'delayed_streaming_900'] }] };
const NOW = Date.parse('2026-12-22T12:00:00+03:00');   // same Istanbul day as the bar (09:00)
const parsed = A.parse(json, ['THYAO'], NOW);
assert.deepEqual(parsed.prices.THYAO, { p: 333.5, t: Math.floor(NOW / 1000) }, 'same day: quote stamped at the receive moment');
assert.deepEqual(parsed.index.XU100, { p: 10700, t: Math.floor(NOW / 1000) });
// Another day (after midnight, or the weekend): the bar day is kept, which tells the page it is the close.
const otherDay = A.parse(json, ['THYAO'], Date.parse('2026-12-23T01:00:00+03:00'));
assert.equal(otherDay.prices.THYAO.t, 1797919200, 'different day: the session bar time stays');
assert.equal(parsed.delay, 900, 'the BIST free delay is stated, not hidden');

// A row without a positive price or a timestamp is left out, never zero-filled.
const bad = A.parse({ data: [{ s: 'BIST:A', d: [null, 0, 1, 'x'] }, { s: 'BIST:B', d: [0, 0, 1, 'x'] }, { s: 'BIST:C', d: [5, 0, null, 'x'] }] }, []);
assert.deepEqual(bad.prices, {});

// The close check: beyond the ±10% band (loose ±11%) the quote is dropped, inside it kept.
const closes = { THYAO: 333.0, GARAN: 140.0 };
const c = A.check({ prices: { THYAO: { p: 370, t: 1 }, GARAN: { p: 142, t: 1 }, OTHER: { p: 10, t: 1 } }, index: {} }, closes);
assert.deepEqual(Object.keys(c.prices).sort(), ['GARAN', 'OTHER'], 'THYAO 370 vs 333 is beyond the band; a share without a close is kept');
assert.equal(c.prices.THYAO, undefined);

// poll(): a fetch stub returns the scanner answer; a failed or malformed answer resolves to null.
const fakeFetch = async () => ({ ok: true, json: async () => json });
A.poll(['THYAO'], closes, fakeFetch).then(r => {
  assert.ok(r && r.prices.THYAO && r.prices.THYAO.p === 333.5);
});
A.poll(['THYAO'], closes, async () => ({ ok: false })).then(r => assert.equal(r, null));
A.poll([], closes, fakeFetch).then(r => assert.equal(r, null));

// Poll cadence: fast while a session can be live and the tab is visible, slow otherwise.
const at = s => Date.parse(s);
assert.equal(A.intervalFor(at('2026-12-22T11:00:00+03:00')), 20000, 'Tuesday 11:00 Istanbul: session');
assert.equal(A.intervalFor(at('2026-12-22T19:00:00+03:00')), 180000, 'after the close');
assert.equal(A.intervalFor(at('2026-12-26T11:00:00+03:00')), 180000, 'Saturday');
assert.equal(A.intervalFor(at('2026-12-22T09:00:00+03:00')), 180000, 'before the open');

console.log('live-agent tests passed');
