# Kripto teknik analiz (kripto.html)

The third page of the site. It is descriptive technical analysis of liquid coins. It does not test signals, does not
forecast and is not advice. Founder content and new-coin discovery are planned next and are not built yet.

## Data

`research/crypto.py` (version `crypto@1`) runs on the night duty (02:23 UTC; daily bars close at 00:00 UTC):

1. Universe: CoinGecko `/coins/markets`, top 250 by market cap. Coins in the CoinGecko categories stablecoins, wrapped
   tokens, tokenized gold, silver, commodities, stocks and pre-IPO stocks (bStocks, xStocks) are excluded.
2. Each coin must have a Binance spot `<SYMBOL>USDT` pair in TRADING status (`data-api.binance.vision`, the public
   market-data host). The symbol must be Latin letters and digits. The Binance last price must be within 5% of
   CoinGecko's price, or the pair is taken to be a different asset with the same ticker. Duplicate tickers keep the
   higher-ranked coin. When Binance has no USDT pair the same test is made on the fallback exchanges, in order:
   Bybit, OKX, KuCoin, Gate (public spot tickers, 2026-12-18: 113 -> 148 coins; Bybit 22, KuCoin 15, Gate 7, OKX 6).
   Each coin keeps one exchange (`exchange` in its row; `exchanges` counts them), and the fallback price must also be
   within 5% of CoinGecko's. Every skipped coin is listed with its reason (`skipped`).
3. Prices: 1,000 daily klines per pair on its exchange (OKX: 10 pages of 100 candles; KuCoin: newest first, reordered;
   Gate: volume first). The current UTC day is dropped (unfinished bar). A coin needs at least 30 bars and a last bar
   equal to the common last day, or it is skipped. The BTC/ETH Coinbase check still uses Binance bars.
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

## Files

- `data/crypto.json` (index, about 80 KB) is committed.
- `data/crypto/<SYM>.json` (365 days of OHLCV plus indicator series, about 5 MB in total) is gitignored.
  `publish-site.sh` restores published files with `crypto_merge.py` when their version and date match the index.
  `crypto` is in the publish guard's directory list.

## Limits (also on the page)

The list is today's large coins: dead and delisted coins are not in it (survivorship). One exchange, one quote
currency. The indicators describe the past; no rule here was tested for profit.

## Test

```sh
python3 -m pytest -q tests/test_crypto.py
node tests/frontend/kripto.test.cjs
python3 tests/crypto_fixture.py /tmp/kripto-input && cp site/static/kripto.* site/static/madp.css site/static/icon.svg /tmp/kripto-input/
python3 -m http.server 8803 -d /tmp/kripto-input   # then: BASE_URL=http://127.0.0.1:8803 node tests/frontend/kripto-smoke.cjs
```
