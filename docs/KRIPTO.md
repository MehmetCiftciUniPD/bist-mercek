# Kripto teknik analiz (kripto.html)

The third page of the site. It is descriptive technical analysis of liquid coins. It does not test signals, does not
forecast and is not advice. Two further sections: new coins (`crypto-new.py`) and founders (`crypto-founders.py`).

## Data

`research/crypto.py` (version `crypto@1`) runs on the night duty (02:23 UTC; daily bars close at 00:00 UTC):

1. Universe: CoinGecko `/coins/markets`, top 250 by market cap. Coins in the CoinGecko categories stablecoins, wrapped
   tokens, tokenized gold, silver, commodities, stocks and pre-IPO stocks (bStocks, xStocks) are excluded.
2. Each coin must have a Binance spot `<SYMBOL>USDT` pair in TRADING status (`data-api.binance.vision`, the public
   market-data host). The symbol must be Latin letters and digits. The Binance last price must be within 5% of
   CoinGecko's price, or the pair is taken to be a different asset with the same ticker. Duplicate tickers keep the
   higher-ranked coin. When Binance has no USDT pair the same test is made on Bybit, OKX, KuCoin and Gate (public spot
   tickers); of those that pass, the one with the largest 24-hour USDT volume is read (`pick`), and last run's exchange
   stays unless another trades more than three times as much. Until 2026-12-23 the first in a fixed order was taken,
   which read pairs with about 1,000 USDT of trades a day. Bybit answers 403 to GitHub's runners (seen 2026-12-23).
   Each coin keeps one exchange (`exchange` in its row; `exchanges` counts them), and the fallback price must also be
   within 5% of CoinGecko's. Every skipped coin is listed with its reason (`skipped`).
3. Prices: 1,000 daily klines per pair on its exchange (OKX: 10 pages of 100 candles). Field orders: KuCoin `t, open,
   close, high, low, volume, turnover`; Gate `t, quote volume, close, high, low, open, volume`; volume is in the coin for all.
   `check_bars` tests the columns from the bars alone: more than 1% of bars with a high or low inside the body, or opens
   as far from the previous close as a usual day moves, stops the coin. Correction 2026-12-23: from 18 December KuCoin's
   open was read as its close and Gate's open, high and low were mixed up. After the fix the 30-day changes of the 148 coins
   differ from CoinGecko's by a median 3% (the windows end at different hours); ADX, ATR and the distance from the one-year
   high changed for about 30 coins, no Binance coin changed. The current UTC day is dropped (unfinished bar). A coin needs at least 30 bars and a last bar
   equal to the common last day, or it is skipped. The BTC/ETH Coinbase check still uses Binance bars.
   Each night `verify` also compares the two largest coins of every exchange (usual daily range at least 3%) with daily candles
   built from CoinGecko's 4-hour ones (`/coins/{id}/ohlc?days=30`): median differences up to 10% of the daily range for open and
   close and 25% for high and low pass. An exchange whose coins all fail is left out that night; the result is in `checks` and in
   the health list (`cryptocheck`), which also warns when CoinGecko gave nothing to compare with.
4. Check: BTC and ETH closes are compared with Coinbase BTC-USD / ETH-USD daily closes; more than 1.5% apart, or no
   Coinbase close, stops the run. Fewer than 80% of the previous run's coin count also stops it. In both cases the
   previous files stay.
   The category lists are kept in `crypto.json` (`excluded`, stripped from the published copy) and refreshed weekly,
   so a normal run makes 2 CoinGecko calls instead of 11 (GitHub runners share IPs and got HTTP 429). On a refresh a
   failed category keeps its previous list; with no previous list the run stops. Rate-limited calls wait as the
   server asks (Retry-After, at most 90 s) over 6 tries.
5. Market context: CoinGecko `/global` (total cap, BTC/ETH dominance) and alternative.me Fear & Greed (30 days).
   A failure here leaves those fields null; it never stops the run.

Prices are in USDT, not USD; the two can differ when USDT is off its peg.

## Indicators (computed in Python; the page only draws them)

SMA 20/50/200, Bollinger 20/2 (width, %B), Wilder RSI 14, MACD 12/26/9, Wilder ATR 14 and ADX 14 (+DI, −DI),
20 and 55 day highs and lows (previous days only), 30-day annualised volatility (365 days), returns over
1/7/30/90/365 days, relative return against BTC over 30 and 90 days, volume against its 30-day mean.
Every value uses only bars up to that day (tested in `tests/test_crypto.py`). Short histories leave the longer
indicators `null`.

Events (last 30 days): golden/death cross (SMA 50/200), close crossing SMA 200, MACD crossing its signal, a close above
the previous 55-day high or below the previous 55-day low, RSI above 70 or below 30, and, on the last day only, Bollinger
width at its lowest in 120 days (squeeze). Trend label: up when close > SMA 50 > SMA 200, down when close < SMA 50 < SMA 200, otherwise
mixed; "short" without 200 bars.

## Live prices (`site/static/kripto.live.js`, browser only)

The visitor's browser reads public exchange market data directly; nothing goes through a server and no key is used.

- Binance (100 of 148 coins on 2026-12-20): the 24-hour ticker of the page's pairs once at start
  (`data-api.binance.vision`), then the all-market mini ticker stream (`wss://data-stream.binance.vision`, about one
  message a second with the pairs that traded). If the stream fails, the REST ticker every 20 s and a stream retry
  after 60 s.
- OKX (all spot tickers) and Gate (each pair) every 30 s. KuCoin and Bybit send no CORS header: no live price there.
- Shown: live price, change since the data's last daily close, 24-hour change, the quote time. A quote older than 90 s
  is dimmed. A malformed or non-positive price is dropped, never filled.
- The analysis (indicators, trend, events, new-coin measures) stays on completed daily bars; live prices are never
  written into it. The feed stops while the tab is hidden and can be turned off (remembered in `localStorage`,
  `?canli=0` turns it off for one visit).
- Tests: `tests/frontend/kripto-live.test.cjs` (parsers, staleness, stream -> REST fallback, timers cleared on stop,
  with fakes) and `kripto-smoke.cjs` (REST fallback with a refused stream; live mode waits for real prices).

## TradingView chart (`site/static/kripto.tv.js`, browser only)

The owner wanted drawing tools and chart tools. The live chart section embeds TradingView's free Advanced Chart widget
(`s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js`, the official embed code): drawing tools on
the left, indicators menu, intervals, date ranges, snapshot. Symbol = the coin's own exchange and pair
(`BINANCE:`, `OKX:`, `GATEIO:`, `KUCOIN:`, `BYBIT:`), so KuCoin and Bybit coins have a chart too. RSI is added by
default; Türkiye time, Turkish, the page's theme and background; symbol change in the widget is off. Daily candles (the default
interval since 2026-12-21) open on five years (`range: '60M'`); shorter intervals open on the widget's own range.

- Data and drawing stay inside TradingView's frame; nothing from it enters the page or its analysis. The page does not
  store drawings (a coin or theme change rebuilds the widget). The "Grafik ve verisi: TradingView" credit link stays.
- Loaded only when the section first comes into view, removed when "Canlı fiyatlar" is off (not when the tab is hidden,
  so drawings survive a tab switch). The visitor's browser then talks to TradingView (stated on the page).
- When the embed script errors or no TradingView frame appears within 15 s (ad blockers often block it), the page
  shows its own chart below instead and says so; `?grafik=basit` forces the page's own chart.
- Tests: `tests/frontend/kripto-tv.test.cjs` (symbols, settings, mount, failure once, foreign frame, unmount; all three
  live scripts loaded together) and `kripto-smoke.cjs` (offline: TradingView blocked -> fallback; a stand-in embed
  script for the widget path: settings, coin switch, theme, off; live mode waits for the real TradingView frame).

## Fallback live chart (`site/static/kripto.chart.js`, browser only)

A candlestick chart of the open coin with volume, drawn with TradingView Lightweight Charts 5.3.0 (Apache 2.0,
vendored as `site/static/lightweight-charts-5.3.0.js` with `lightweight-charts-LICENSE.txt`; the library's TradingView
logo stays on the chart as its attribution). No data comes from TradingView: the "TradingView’da aç" link only opens
the pair on tradingview.com.

- Intervals 1 min, 5 min, 15 min (default, remembered in `localStorage` `mercek.kriptoIv`), 1 h, 4 h, 1 day. Days
  start at 00:00 UTC on every exchange (OKX `1Dutc`); times are shown in Türkiye time.
- Binance: the last 500 candles, then the pair's kline stream (`wss://data-stream.binance.vision/ws/<pair>@kline_<i>`);
  if the stream fails, the last two candles every 10 s and a stream retry after 60 s. OKX (last 300) and Gate (last
  500): then the last two candles every 10 s. KuCoin and Bybit (no CORS): no chart, only the link out.
- A candle whose high is below its open or close, whose low is above them, or with a non-positive price is dropped,
  never repaired. Volume is the quote volume in USDT. The last candle is open and changes with each update; the page's
  analysis never reads this chart.
- Loads when its section first comes into view; follows the "Canlı fiyatlar" switch and stops while the tab is hidden.
  Data older than 90 s is marked "(eski)". The script is wrapped in its own scope: classic scripts share top-level
  names, and `kripto.live.js` already declares some of the same ones.
- Tests: `tests/frontend/kripto-chart.test.cjs` (parsers, URLs, merge, stream -> poll fallback, stale data, retries,
  timers cleared, no library, both live scripts loaded together) and `kripto-smoke.cjs` (offline: faked Binance
  candles with a refused stream, interval switch, Bybit coin without chart; live mode waits for real candles).

## New coins (`research/crypto-new.py`, `data/crypto-new.json`, version `crypto-new@1`)

A screening list, not a recommendation. It runs on the night duty after `crypto.py`.

- Binance: every spot USDT pair in TRADING status. The listing day is the date of the pair's first daily kline
  (`startTime=0`); listing days are cached in the file, so only new pairs are read. Pairs listed in the last 180 days
  are kept when a CoinGecko coin with the same symbol is within 5% of Binance's last price (the `crypto.py` rule).
  Without such a coin the pair is skipped, so its market data are never guessed.
- CoinGecko top 500: a coin whose all-time high and low both fall in the last 180 days has a short history. It is
  kept when its exchange series (Binance, else Bybit, OKX, KuCoin, Gate, with the same 5% match) also starts in the
  window.
- Excluded:
  - the `crypto.py` categories (crypto.json's weekly lists);
  - the coin's own CoinGecko categories (`/coins/{id}`, cached 30 days, because a stock token listed this week is not
    in last week's list), including tokenized funds, treasuries and ETFs;
  - coins whose every close is within 2% of 1 USD.
- An older coin new to Binance is marked `seenSince`/older when CoinGecko's all-time high or low is more than 30 days
  before the listing.
- Per coin:
  - listing day and age;
  - return since the first open;
  - highest close and the fall from it;
  - 7 and 30-day returns;
  - 30-day volatility (21 or more bars);
  - 7-day mean traded value;
  - market cap, fully diluted value and the circulating share of supply;
  - CoinGecko categories, homepage, GitHub and whitepaper links.
- Notes: under 30 days old; under 25% of supply circulating; more than 50% below its highest close; daily traded value
  under 1 M USDT; market cap under 50 M USD. These are facts to read, not a score.
- A failed run keeps the previous file. More than 20% of first-kline reads failing stops the run.

## Founders (`research/crypto-founders.py`, `data/crypto-founders.json`, version `crypto-founders@1`)

Sourced facts, no judgement and no score. Coins come from `crypto.json` and `crypto-new.json`.

- Wikidata (CC0, one SPARQL query): coins with a CoinMarketCap id (P5777); their founders (P112), creators (P170) or
  inventors (P61), or the founders of the organisation that develops or owns them (P178, P127). For each founder,
  everything else they founded (P112, the track record). Projects that are already one of the person's coins, or
  that coin's company, are not repeated.
- `research/crypto-founders-seed.json` (hand-made, keyed by CoinGecko id): founders as an English Wikipedia article
  names them, for coins Wikidata has none for. Every name is checked against the article text (Wikipedia API extract).
  The name must appear in the same sentence as a founding verb (found, co-found, create, launch, invent, establish,
  start, conceive); developing, designing, backing or buying a project does not count. A name that fails is not published
  (`unverified`, not in the site copy). Rule 2 (2026-12-20) replaced a 250-character window that passed a backer
  (Calvin Ayre for Bitcoin SV) and an acquirer (Luca Netz for Pudgy Penguins); checks store their rule, and a check made
  under an older rule is neither reused nor kept when Wikipedia does not answer.
  - Checks are reused for 30 days. A throttled fetch keeps the previous check; a check that found no article is asked
    again on the next run.
  - Wikimedia asks for an identifying User-Agent: the site URL is used, never an e-mail address.
- People are matched across coins by name, so one person shows every coin they founded on the page (the "N proje"
  badge). Pseudonyms (Satoshi Nakamoto) are marked.
- No record is not the same as an anonymous team; the page says so.
- Track record (page only, from the two coin files): each founder's coins on the page with rank, 1-year return and
  fall from the all-time high (for a new coin: return since listing and fall from its highest close since listing), and
  the sum of those coins' market caps (null when none is known). Sortable by number of projects or by that sum. These are
  facts about today's market, not a score of the founder; the page says so.
- A Wikidata failure keeps the previous Wikidata part.

## Comparison, sources, command palette (browser only, 2026-12-23)

- `site/static/kripto.compare.js` (test `kripto-compare.test.cjs`): up to four coins from their `crypto/<SYM>.json` files.
  Day 0 is the first day on or after `last day - period` on which all chosen coins have a close; a coin with a shorter
  history moves it and is named under the chart. A missing day breaks the line. The 90-day window equals `r90`
  and the 365-day window `r365` (both tested); for that the files hold 366 closes.
  Largest fall uses closes. Correlation with BTC uses shared daily log returns, empty under 30.
  A coin keeps its place and colour until removed; four places because a fifth line colour could not be told apart by
  colour-blind readers next to the others. The choice is in `localStorage` (`mercek.kriptoCmp`).
- "Veri ve yöntem" under the daily chart (`coinSources` in `kripto.js`, drawn by `provenance.js`): exchange and pair, bars and
  first day taken, indicators left empty for want of history, CoinGecko, the Coinbase check (BTC, ETH), live venue, founders.
- Command palette Ctrl/⌘+K on `kripto.html` and `egitim.html`: ranking in `palette.js`, dialog in `palette.box.js`, styles in
  `palette.css`. Each page passes its items. `index.html` still has its own dialog code inside the page.

## Files

- `data/crypto.json` (index, about 80 KB), `data/crypto-new.json` and `data/crypto-founders.json` are committed. The site
  copies drop the caches (`listed`, `gecko`, `meta`, `skipped`; `checks`, `wikidata`, `wikidataOthers`, `unverified`).
- `data/crypto/<SYM>.json` (366 days of OHLCV plus indicator series, about 5 MB in total) is gitignored.
  `publish-site.sh` restores published files with `crypto_merge.py` when their version and date match the index.
  `crypto` is in the publish guard's directory list.

## Limits (also on the page)

The list is today's large coins: dead and delisted coins are not in it (survivorship). One exchange, one quote
currency. The indicators describe the past; no rule here was tested for profit.

## Test

```sh
python3 -m pytest -q tests/test_crypto.py tests/test_crypto_new.py tests/test_crypto_founders.py
node tests/frontend/kripto.test.cjs
node tests/frontend/kripto-live.test.cjs
node tests/frontend/kripto-chart.test.cjs
node tests/frontend/kripto-tv.test.cjs
node tests/frontend/kripto-compare.test.cjs
python3 tests/crypto_fixture.py /tmp/kripto-input && cp site/static/kripto.* site/static/palette.* site/static/provenance.js site/static/lightweight-charts-5.3.0.js site/static/madp.css site/static/icon.svg /tmp/kripto-input/
python3 -m http.server 8803 -d /tmp/kripto-input   # then: BASE_URL=http://127.0.0.1:8803 node tests/frontend/kripto-smoke.cjs
```
