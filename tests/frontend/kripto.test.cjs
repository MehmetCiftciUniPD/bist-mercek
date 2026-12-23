// Pure helpers of site/static/kripto.js: formatting, the scan filters and the chart (no NaN, causal hover).
const assert = require('node:assert/strict');
// The app package uses ESM: evaluate the classic browser script in an isolated CommonJS context.
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Intl, Math, Date, JSON, String, Number, Object, Array, Set, Infinity };
vm.runInNewContext(fs.readFileSync(require.resolve('../../site/static/kripto.js'), 'utf8'), context);
const k = context.module.exports;
assert.equal(k.price(44038), '44.038,00');
assert.equal(k.price(54.214), '54,21');
assert.equal(k.price(1.23456), '1,235');
assert.equal(k.price(0.00001234), '0,00001234');
assert.equal(k.price(null), '—');
assert.match(k.pct(0.123), /\+%12,3/);
assert.match(k.pct(-0.05), /−%5,0/);
assert.match(k.pct(null), /—/);
assert.equal(k.money(1.69e12), '1,69\u00a0trn\u00a0$');
assert.equal(k.esc('<b>"x"</b>'), '&lt;b&gt;&quot;x&quot;&lt;/b&gt;');
assert.equal(k.rsiZone(75), 'high'); assert.equal(k.rsiZone(30), 'low'); assert.equal(k.rsiZone(null), '');
const coins = [
  { sym: 'BTC', name: 'Bitcoin', rank: 1, trend: 'down', rsi: 27, r30: -.3 },
  { sym: 'ETH', name: 'Ethereum', rank: 2, trend: 'up', rsi: 72, r30: .1 },
  { sym: 'NEW', name: 'Yeni', rank: null, trend: 'short', rsi: null, r30: null },
];
assert.equal(k.listing(coins).map(c => c.sym).join(), 'BTC,ETH,NEW');
assert.equal(k.listing(coins, { sort: 'r30' }).map(c => c.sym).join(), 'ETH,BTC,NEW');
assert.equal(k.listing(coins, { rsi: 'low' }).map(c => c.sym).join(), 'BTC');
assert.equal(k.listing(coins, { trend: 'up' }).map(c => c.sym).join(), 'ETH');
assert.equal(k.listing(coins, { q: 'ethe' }).map(c => c.sym).join(), 'ETH');
assert.equal(k.listing(coins, { sort: 'rsiHigh' })[0].sym, 'ETH');
const n = 300, s = { d: [], o: [], h: [], l: [], c: [], v: [], sma20: [], sma50: [], sma200: [], bbUp: [], bbLo: [], rsi: [], macd: [], signal: [], hist: [] };
for (let i = 0; i < n; i++) {
  const c = 100 + 10 * Math.sin(i / 9);
  s.d.push(new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10));
  s.o.push(c - 1); s.h.push(c + 2); s.l.push(c - 2); s.c.push(c); s.v.push(1000 + i);
  s.sma20.push(i < 19 ? null : c); s.sma50.push(i < 49 ? null : c); s.sma200.push(null);
  s.bbUp.push(i < 19 ? null : c + 4); s.bbLo.push(i < 19 ? null : c - 4); s.rsi.push(i < 14 ? null : 50 + 20 * Math.sin(i / 7));
  s.macd.push(i < 26 ? null : Math.sin(i / 11)); s.signal.push(i < 34 ? null : Math.sin(i / 12)); s.hist.push(i < 34 ? null : Math.sin(i / 11) - Math.sin(i / 12));
}
for (const days of [90, 180, 365]) {
  const svg = k.chart(s, days);
  assert.ok(svg.startsWith('<svg'), 'svg');
  assert.ok(!/NaN|Infinity|undefined/.test(svg), 'no NaN in the ' + days + ' day chart');
  assert.equal((svg.match(/<g class="c[ud]"/g) || []).length, Math.min(days, n));
}
assert.ok(!/class="s200" d="[ML]/.test(k.chart(s, 180)), 'a missing 200-day average draws no line');
assert.equal(k.hoverIndex(s, 90, 0), n - 90);
assert.equal(k.hoverIndex(s, 90, 1), n - 1);
assert.equal(k.hoverIndex(s, 365, .5), Math.floor(n / 2));
// New coins and founders
assert.equal(k.safeUrl('https://ton.org/'), 'https://ton.org/');
assert.equal(k.safeUrl('javascript:alert(1)'), null);
assert.equal(k.safeUrl('https://a.org/"onmouseover="x'), null);
assert.equal(k.extLink('javascript:alert(1)', 'x'), '');
assert.equal(k.extLink('https://a.org/?q=<b>', 'x'), '', 'a URL with markup is not linked');
assert.equal(k.extLink('https://a.org/x?y=1&z=2', '<i>'), '<a href="https://a.org/x?y=1&amp;z=2" target="_blank" rel="noopener noreferrer nofollow">&lt;i&gt;</a>');
assert.equal(k.noteLabels({ notes: ['young', 'thin', 'bogus'] }, { young: 30, thin: 1e6 }).map(n => n.k).join(), 'young,thin');
assert.match(k.noteLabels({ notes: ['lowFloat'] }, { lowFloat: .25 })[0].text, /%25/);
const nc = [
  { sym: 'MON', name: 'Monad', listed: '2026-12-02', cap: 2e8, sinceListing: .06, fromHigh: -.1, seenSince: '2025-11-26' },
  { sym: 'PREDICT', name: 'Predict.fun', listed: '2026-12-11', cap: 1.2e8, sinceListing: 1.6, fromHigh: -.2, seenSince: null },
  { sym: 'bad sym', name: 'x', listed: '2026-12-12' },
];
assert.equal(k.newRows(nc).map(c => c.sym).join(), 'PREDICT,MON');
assert.equal(k.newRows(nc, { kind: 'older' }).map(c => c.sym).join(), 'MON');
assert.equal(k.newRows(nc, { kind: 'new' }).map(c => c.sym).join(), 'PREDICT');
assert.equal(k.newRows(nc, { sort: 'cap' })[0].sym, 'MON');
assert.equal(k.newRows(nc, { q: 'pred' }).map(c => c.sym).join(), 'PREDICT');
const F = {
  coins: { ripple: [{ name: 'Ripple', human: false, source: 'wikidata', url: 'https://www.wikidata.org/wiki/Q1' }, { name: 'Jed McCaleb', human: true, via: 'Ripple', source: 'wikidata', wiki: 'https://en.wikipedia.org/wiki/Jed_McCaleb' }],
    stellar: [{ name: 'Jed McCaleb', human: true, source: 'wikipedia', url: 'https://en.wikipedia.org/wiki/Stellar' }], bitcoin: [{ name: 'Satoshi Nakamoto', human: true, pseudonym: true, source: 'wikipedia', url: 'javascript:x' }] },
  people: { jedmccaleb: { name: 'Jed McCaleb', coins: ['ripple', 'stellar'], others: [{ name: 'Mt. Gox', qid: 'Q9' }] },
    satoshinakamoto: { name: 'Satoshi Nakamoto', coins: ['bitcoin'], others: [] } },
};
const jed = k.foundersOf('stellar', F)[0];
assert.equal(jed.also.map(a => a.coin || a.name).join(), 'ripple,Mt. Gox');
assert.equal(k.foundersOf('ripple', F)[0].human, false);
assert.equal(k.foundersOf('bitcoin', F)[0].url, null, 'an unsafe source URL is dropped');
assert.equal(k.foundersOf('bitcoin', F)[0].pseudonym, true);
assert.equal(k.foundersOf('dogecoin', F).length, 0);
const idx = { ripple: { sym: 'XRP', rank: 6 }, stellar: { sym: 'XLM', rank: 20 }, bitcoin: { sym: 'BTC', rank: 1 } };
assert.equal(k.peopleRows(F, idx).map(p => p.name).join(), 'Jed McCaleb,Satoshi Nakamoto');
assert.equal(k.peopleRows(F, idx, { min: 2 }).map(p => p.name).join(), 'Jed McCaleb');
assert.equal(k.peopleRows(F, idx, { q: 'btc' }).map(p => p.name).join(), 'Satoshi Nakamoto');
const idx2 = { ripple: { sym: 'XRP', rank: 6, cap: 50e9 }, stellar: { sym: 'XLM', rank: 20, cap: 8e9 }, bitcoin: { sym: 'BTC', rank: 1, cap: 900e9 } };
assert.equal(k.capOf(['ripple', 'stellar'], idx2), 58e9);
assert.equal(k.capOf(['nope'], idx2), null, 'no known cap: null, not 0');
assert.equal(k.peopleRows(F, idx2, { sort: 'cap' }).map(p => p.name).join(), 'Satoshi Nakamoto,Jed McCaleb');
assert.equal(k.peopleRows(F, idx2).map(p => p.name).join(), 'Jed McCaleb,Satoshi Nakamoto', 'default: number of projects');
const facts = k.coinFacts({ rank: 2, r365: -0.12, ath: -0.45, ta: true });
assert.equal(facts.length, 3);
assert.match(facts[0], /^2\. sıra$/);
assert.match(facts[1], /1 yıl .*%12/);
assert.match(facts[2], /^zirveden .*%45/);
assert.match(k.coinFacts({ since: 0.3, ath: -0.1, ta: false }).join(' '), /listelenmeden beri .*%30.*listelenme sonrası zirveden/);
assert.equal(k.coinFacts({ sym: 'X' }).length, 0, 'missing values are left out');
assert.equal(k.coinFacts(undefined).length, 0);
// Sources of the open coin: what is empty for want of history is said; no live venue, no claim of one.
const src = k.coinSources({ sym: 'NEW', id: 'new', pair: 'NEWUSDT', exchange: 'bybit', bars: 120, first: '2026-08-01', vs50: .1, rsi: 50, adx: 20, r90: .1, vs200: null, r365: null, hi365: null }, { asOf: '2026-12-21', fetchedAt: '2026-12-22T03:00:00+00:00' });
assert.equal(src[0].source, 'Bybit spot, NEWUSDT');
assert.match(src[0].note, /120 kapanmış gün, 01\.08\.2026/);
assert.match(src[1].note, /boş: 200 günlük ortalama, 1 yıllık getiri, 1 yıllık zirve\./);
assert.equal(src.find(x => x.what === 'Canlı fiyat').source, 'Yok');
assert.ok(!src.some(x => x.what === 'Kurucular' || x.what === 'Kapanış denetimi'));
assert.equal(k.coinSources({ sym: 'BTC', id: '"><x', pair: 'BTCUSDT', exchange: 'binance', bars: 999, first: '2024-03-28' }, {}).find(x => x.source === 'CoinGecko').url, '');
console.log('kripto tests passed');
