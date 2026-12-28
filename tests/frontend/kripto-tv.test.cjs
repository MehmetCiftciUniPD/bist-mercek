// TradingView chart embed of the Kripto page (site/static/kripto.tv.js), with a fake document and timers.
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const context = { module: { exports: {} }, Math, Date, JSON, String, Number, Object, Array, Set, Map, Promise, Error, encodeURIComponent, parseInt, globalThis: {} };
vm.createContext(context);
// the three live scripts share the page's global scope: loading them together must not clash
for (const f of ['kripto.live.js', 'kripto.chart.js', 'kripto.tv.js']) vm.runInContext(fs.readFileSync(require.resolve('../../site/static/' + f), 'utf8'), context);
const T = context.module.exports;

// symbols on TradingView: the coin's own exchange and pair
assert.equal(T.tvSymbol({ pair: 'BTCUSDT', exchange: 'binance' }), 'BINANCE:BTCUSDT');
assert.equal(T.tvSymbol({ pair: 'BTWUSDT', exchange: 'gate' }), 'GATEIO:BTWUSDT');
assert.equal(T.tvSymbol({ pair: 'MNTUSDT', exchange: 'bybit' }), 'BYBIT:MNTUSDT');
assert.equal(T.tvSymbol({ pair: 'RAINUSDT', exchange: 'kucoin' }), 'KUCOIN:RAINUSDT');
assert.equal(T.tvSymbol({ pair: 'OKBUSDT', exchange: 'okx' }), 'OKX:OKBUSDT');
assert.equal(T.tvSymbol({ pair: 'X"USDT', exchange: 'binance' }), null);
assert.equal(T.tvSymbol({ pair: 'BTCUSDT', exchange: 'mexc' }), null);
assert.equal(T.tvSymbol(null), null);

// settings: drawing tools and the top toolbar on, Türkiye time, Turkish, the page's theme and interval
const c = T.config('BINANCE:ETHUSDT', { light: true, interval: '1h', colors: { pane: '#ffffff' } });
assert.equal(c.symbol, 'BINANCE:ETHUSDT');
assert.equal(c.interval, '60');
assert.equal(c.theme, 'light');
assert.equal(c.backgroundColor, '#ffffff');
assert.equal(c.timezone, 'Europe/Istanbul');
assert.equal(c.locale, 'tr');
assert.equal(c.hide_side_toolbar, false);
assert.equal(c.hide_top_toolbar, false);
assert.equal(c.allow_symbol_change, false);
assert.equal(c.autosize, true);
assert.equal(T.config('X:YUSDT').interval, '15');
assert.equal(T.config('X:YUSDT', { interval: '1d' }).interval, 'D');
assert.equal(T.config('X:YUSDT', { interval: '1d' }).range, '12M');   // longer than a year and TradingView draws weekly candles
assert.equal(T.config('X:YUSDT', { interval: '1h' }).range, undefined);
assert.equal(T.config('X:YUSDT').theme, 'dark');

// mount: the embed script carries its settings as text; failure when the script errors or no frame appears
class Node {
  constructor(tag) { this.tag = tag; this.children = []; this.className = ''; this._text = ''; }
  appendChild(n) { this.children.push(n); n.parent = this; return n; }
  set textContent(v) { this._text = v; if (v === '') this.children = []; }
  get textContent() { return this._text; }
  querySelector(sel) { const walk = n => { for (const ch of n.children) { if (ch.tag === sel) return ch; const f = walk(ch); if (f) return f; } return null; }; return walk(this); }
}
const doc = { createElement: tag => new Node(tag) };
let id = 0;
const timers = new Map();
const env = { document: doc, setTimeout: (f, ms) => { timers.set(++id, { f, ms }); return id; }, clearTimeout: i => timers.delete(i) };
const fire = () => { for (const [i, t] of [...timers]) { timers.delete(i); t.f(); } };

let fails = 0;
const box = new Node('div');
box.appendChild(new Node('p'));
T.mount(box, c, () => fails++, env);
assert.equal(box.children.length, 1, 'replaces what was there');
const wrap = box.children[0];
assert.equal(wrap.className, 'tradingview-widget-container');
const script = wrap.children.find(n => n.tag === 'script');
assert.equal(script.src, 'https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js');
assert.equal(JSON.parse(script.textContent).symbol, 'BINANCE:ETHUSDT');
const credit = wrap.children.find(n => n.className === 'tradingview-widget-copyright');
assert.equal(credit.children[0].href, 'https://www.tradingview.com/', 'the TradingView credit link stays');
// the widget made its frame: no failure
const frame = new Node('iframe'); frame.src = 'https://www.tradingview-widget.com/embed-widget/advanced-chart/?locale=tr';
wrap.children[0].appendChild(frame);
fire();
assert.equal(fails, 0);
script.onerror();
assert.equal(fails, 0, 'nothing after the widget has loaded');
// no frame in time: failure, once
const box2 = new Node('div');
T.mount(box2, c, () => fails++, env);
fire();
assert.equal(fails, 1);
box2.children[0].children.find(n => n.tag === 'script').onerror();
assert.equal(fails, 1, 'reported once');
// a frame from another site does not count
const box3 = new Node('div');
T.mount(box3, c, () => fails++, env);
const evil = new Node('iframe'); evil.src = 'https://tradingview.com.example.net/x';
box3.children[0].children[0].appendChild(evil);
fire();
assert.equal(fails, 2);
// script error: failure; unmount: removed, no later failure
const box4 = new Node('div');
T.mount(box4, c, () => fails++, env);
box4.children[0].children.find(n => n.tag === 'script').onerror();
assert.equal(fails, 3);
const box5 = new Node('div');
const off = T.mount(box5, c, () => fails++, env);
off();
assert.equal(box5.children.length, 0);
fire();
assert.equal(fails, 3, 'no failure after removal');
assert.equal(timers.size, 0);
console.log('kripto tv tests passed');
