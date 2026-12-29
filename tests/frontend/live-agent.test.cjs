// Live price agent (site/static/live-agent.js): one POST for every share, prices checked against the close.
const assert = require('node:assert');
require('../../site/static/live-agent.js');
require('../../site/static/freshness.js');   // half sessions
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
assert.deepEqual(parsed.prices.THYAO, { p: 333.5, t: Math.floor(NOW / 1000) - 900 }, 'in the session: 15 minutes before it was received');
assert.deepEqual(parsed.index.XU100, { p: 10700, t: Math.floor(NOW / 1000) - 900 });
// After the session (evening, after midnight, the weekend): its end, never a later moment.
const otherDay = A.parse(json, ['THYAO'], Date.parse('2026-12-23T01:00:00+03:00'));
const end = Date.parse('2026-12-22T18:10:00+03:00') / 1000;
assert.equal(otherDay.prices.THYAO.t, end);
assert.equal(A.parse(json, ['THYAO'], Date.parse('2026-12-22T23:00:00+03:00')).prices.THYAO.t, end, 'an evening poll is not a trade at 23:00');
assert.equal(A.quoteTime(1797919200, 1797919200 + 60), 1797919200, 'never before the bar itself');
const eve = Date.parse('2026-10-28T09:00:00+03:00') / 1000;
assert.equal(A.quoteTime(eve, eve + 9 * 3600), Date.parse('2026-10-28T12:40:00+03:00') / 1000, 'half session on 28 October');

// The agent's prices keep live.json's 5-minute bars; a price of a share without bars stays as it is.
const file = { prices: { THYAO: { p: 1, t: 1, s: [['10:00', 1, 0]] } }, bars: { THYAO: { day: '2026-12-22', count: 1 } } };
const both = A.withBars({ prices: { THYAO: { p: 2, t: 2 }, X: { p: 3, t: 2 } } }, file);
assert.deepEqual([both.prices.THYAO, both.prices.X, both.bars], [{ p: 2, t: 2, s: [['10:00', 1, 0]] }, { p: 3, t: 2 }, file.bars]);
assert.equal(A.withBars(both, file), both, 'the same bars again: nothing to do');
// A poll with the same prices is no news; a price, a strip quote or a new day is.
const s0 = { prices: { A: { p: 1, t: end } }, index: {}, instruments: { VIX: { p: 17, chg: 1 } } }, with_ = x => ({ ...s0, ...x });
assert.equal(A.changed(s0, with_({ prices: { A: { p: 1, t: end - 600 } } })), false);
assert.ok(A.changed(null, s0) && A.changed(s0, with_({ prices: { A: { p: 1.01, t: end } } })) && A.changed(s0, with_({ prices: { A: { p: 1, t: end + 86400 } } }))
  && A.changed(s0, with_({ instruments: { VIX: { p: 17, chg: 1.1 } } })));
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

// The market strip's instruments: one scanner group each (turkey, forex, cfd), the day's change carried.
{
  const bodies = A.instrumentBodies();
  const scans = bodies.map(g => g.scan).sort();
  assert.deepEqual(scans, ['bonds', 'cfd', 'forex', 'turkey'], 'one POST per scanner group');
  assert.ok(bodies.find(g => g.scan === 'turkey').tickers.includes('BIST:XU100'));
  assert.ok(bodies.find(g => g.scan === 'forex').tickers.includes('FX_IDC:USDTRY'));
  assert.ok(bodies.find(g => g.scan === 'cfd').tickers.includes('TVC:GOLD'));
  const fired = [];
  const fake = async (url, opts) => {
    const b = JSON.parse(opts.body); fired.push(url);
    return { ok: true, json: async () => ({ data: b.symbols.tickers.map(t => ({ s: t, d: [100, -1.5, 1797919200, 0.038] })) }) };
  };
  A.pollInstruments(fake, Date.parse('2026-12-23T01:00:00+03:00')).then(r => {
    assert.equal(fired.length, 4, 'four requests, one per group');
    assert.equal(r.XU100.chg, -1.5);
    assert.equal(r.USDTRY.p, 100);
    assert.equal(r.GOLD.kind, 'fx');
    assert.ok(Math.abs(r.US10Y.chg - 3.8) < 1e-9, 'a yield moves in basis points, not percent');
  });
  // A group that fails does not sink the others; all failing gives null.
  const halfFailed = async (url, opts) => {
    if (url.includes('/forex/')) return { ok: false };
    const b = JSON.parse(opts.body);
    return { ok: true, json: async () => ({ data: b.symbols.tickers.map(t => ({ s: t, d: [100, 1.2, 1797919200] })) }) };
  };
  A.pollInstruments(halfFailed).then(r => { assert.ok(r && r.XU100 && !r.USDTRY); });
  A.pollInstruments(async () => ({ ok: false })).then(r => assert.equal(r, null));
  // A row without a finite change is left out (never zero-filled).
  assert.deepEqual(A.parseInstruments({ data: [{ s: 'BIST:XU100', d: [100, null, 1] }, { s: 'BIST:XU030', d: [0, 1, 1] }] }, ['XU100', 'XU030'], [], 1000), {});
}
