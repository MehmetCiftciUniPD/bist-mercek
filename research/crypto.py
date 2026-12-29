"""Crypto technical analysis for the Kripto page (data/crypto.json and data/crypto/<SYMBOL>.json).

Descriptive technical analysis of the largest coins on daily bars, not a forecast and not a trading
system. Sources (public, no key):
- CoinGecko /coins/markets: the 250 largest coins by market cap, their ATH and supply; stablecoins, wrapped
  coins and tokenized gold, commodities and stocks (EXCLUDED categories) are left out. /global: total market cap and BTC dominance.
- Binance public market data (data-api.binance.vision): daily USDT klines. A day closes at 00:00 UTC;
  the unfinished current day is dropped.
- For coins without a Binance USDT pair, the same test is made on Bybit, OKX, KuCoin and Gate spot
  USDT pairs (checked 2026-12-18: MNT, KAS, CC, FLR, XDC, VVV on Bybit; OKB, LEO, PI, CRO on OKX; GT on Gate).
  One exchange per coin: the first (in that order) whose last price is within 5% of CoinGecko's.
- alternative.me: the Crypto Fear & Greed index (last 30 days).
- Coinbase Exchange: the BTC and ETH daily closes, to check the Binance feed.

Safeguards:
- a CoinGecko coin is matched to the Binance pair with the same ticker only when Binance's last price is
  within 5% of CoinGecko's price, so a ticker shared by two coins cannot mix up their histories;
- bars must have rising dates and positive prices, and the series ends at the last completed day;
- the BTC and ETH last closes must agree with Coinbase within 1.5% (USDT vs USD), and the run needs at least
  80% of the previous coin count; otherwise the previous files are kept and the run fails.
Indicators that need more history than a coin has stay null.
Usage: python research/crypto.py [--limit N] [--out data]
"""
import argparse
import json
import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'crypto@1'
BINANCE = 'https://data-api.binance.vision/api/v3'
GECKO = 'https://api.coingecko.com/api/v3'
SHOW = 365                     # days of chart series per coin (one more close is written: day 0 of a 365-day change)
BARS = 1000                    # daily klines fetched (Binance maximum per request)
MATCH = .05                    # Binance vs CoinGecko price tolerance
CHECK = .015                   # Binance vs Coinbase close tolerance (USDT vs USD)
COVERAGE = .8
# Not crypto-native price series: stablecoins, wrapped coins and tokens that track gold, commodities or stocks.
EXCLUDED = ('stablecoins', 'wrapped-tokens', 'tokenized-gold', 'tokenized-silver', 'tokenized-commodities',
            'tokenized-stock', 'tokenized-pre-ipo-stocks', 'bstocks-ecosystem', 'xstocks-ecosystem')
SYMBOL = re.compile('[A-Z0-9]{1,15}')   # tickers used in file names and links
# Fallback exchanges (public, keyless): coin -> candles and the 24 h ticker of every USDT pair, used only when
# Binance has no USDT pair for the coin. Among those with a matching price the one that trades most is read (`pick`).
EXCHANGES = ('bybit', 'okx', 'kucoin', 'gate')


def wait(error, attempt):
    """Seconds to wait before the next try. A rate limit (429, 503) waits as the server asks (Retry-After, at most
    90 s) or 20, 40, 60 ... s: CoinGecko's free API limits by IP and GitHub runners share IPs (2026-12-17 08:38 run)."""
    if getattr(error, 'code', None) in (429, 503):
        try:
            return min(90.0, max(1.0, float(error.headers.get('Retry-After'))))
        except (TypeError, ValueError, AttributeError):
            return 20.0 * (attempt + 1)
    return 3.0 * (attempt + 1)


def get(url, tries=6):
    for attempt in range(tries):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'Mercek research (static site)'}), timeout=30) as r:
                return json.load(r)
        except (OSError, ValueError) as e:
            if attempt == tries - 1:
                raise RuntimeError(f'{url.split("?")[0]}: {e}') from e
            time.sleep(wait(e, attempt))


# --- indicators (pure, tested offline) ------------------------------------------------------------

def wilder(x, n):
    """Wilder smoothing (RMA): alpha 1/n, first value after n observations."""
    return x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def rsi(close, n=14):
    d = close.diff()
    gain, loss = wilder(d.clip(lower=0), n), wilder(-d.clip(upper=0), n)
    out = 100 - 100 / (1 + gain / loss)
    return out.where(loss != 0, 100.0).where(gain.notna())


def indicators(df):
    """df: daily o, h, l, c, v (index: dates). Returns a frame of indicator columns, causal at each row."""
    c, h, l = df.c, df.h, df.l
    out = pd.DataFrame(index=df.index)
    for n in (20, 50, 200):
        out[f'sma{n}'] = c.rolling(n, min_periods=n).mean()
    sd = c.rolling(20, min_periods=20).std(ddof=0)
    out['bbUp'], out['bbLo'] = out.sma20 + 2 * sd, out.sma20 - 2 * sd
    out['bbWidth'] = (out.bbUp - out.bbLo) / out.sma20
    out['pctB'] = (c - out.bbLo) / (out.bbUp - out.bbLo)
    out['rsi'] = rsi(c)
    ema12, ema26 = c.ewm(span=12, adjust=False, min_periods=12).mean(), c.ewm(span=26, adjust=False, min_periods=26).mean()
    out['macd'] = ema12 - ema26
    out['signal'] = out.macd.ewm(span=9, adjust=False, min_periods=9).mean()
    out['hist'] = out.macd - out.signal
    prev = c.shift()
    tr = pd.concat([h - l, (h - prev).abs(), (l - prev).abs()], axis=1).max(axis=1)
    out['atr'] = wilder(tr, 14)
    up, down = h.diff(), -l.diff()
    plus = wilder(pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=df.index), 14)
    minus = wilder(pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=df.index), 14)
    di_p, di_m = 100 * plus / out.atr, 100 * minus / out.atr
    dx = 100 * (di_p - di_m).abs() / (di_p + di_m)
    out['adx'], out['diPlus'], out['diMinus'] = wilder(dx, 14), di_p, di_m
    for n in (20, 55):
        out[f'hi{n}'] = h.shift().rolling(n, min_periods=n).max()     # the n days before today
        out[f'lo{n}'] = l.shift().rolling(n, min_periods=n).min()
    out['vol30'] = np.log(c).diff().rolling(30, min_periods=30).std() * math.sqrt(365)
    return out


def last_cross(a, b, days):
    """Date and direction of the last a/b cross within the last `days` rows: (date, +1 up / -1 down) or None."""
    s = np.sign(a - b)
    s = s.where(a.notna() & b.notna())
    change = (s != s.shift()) & s.notna() & s.shift().notna() & (s != 0)
    hits = change[change].index
    if not len(hits) or hits[-1] < a.index[max(0, len(a) - days)]:
        return None
    return hits[-1], int(s[hits[-1]])


def num(x, digits=6):
    """Finite float rounded to `digits` significant digits, else None."""
    if x is None or not np.isfinite(x):
        return None
    x = float(x)
    return 0.0 if x == 0 else round(x, max(0, digits - 1 - int(math.floor(math.log10(abs(x))))))


def ret(c, n):
    return num(c.iloc[-1] / c.iloc[-1 - n] - 1, 4) if len(c) > n else None


def trend(close, ind):
    s50, s200 = ind.sma50.iloc[-1], ind.sma200.iloc[-1]
    if not np.isfinite(s200):
        return 'short'
    if close > s50 > s200:
        return 'up'
    if close < s50 < s200:
        return 'down'
    return 'mixed'


def quote_volume(df):
    """USDT volume of each day: the coin volume at the day's typical price (high, low and close)."""
    return df.v * (df.h + df.l + df.c) / 3


def all_time_high(ath, day, df):
    """Distance of the last close from the highest price known, with the same close as every other figure of the row:
    CoinGecko's record, or the exchange's highest close (or the high of the 1-year figure beside it) where that is above
    the record, which is then incomplete (TEL's starts with a new contract; KuCoin closed at four times that in 2025).
    Older intraday highs do not count: a single trade on a listing day is no price level (TAO, 2024-04-11). `athSrc` is
    'exchange' when the record is more than 1% too low."""
    if not ath:
        return dict(athPct=None, athDate=None)
    seen = df.c.copy()
    if len(df) >= SHOW:
        seen.iloc[-SHOW:] = df.h.iloc[-SHOW:]
    top, src = float(ath), None
    if seen.max() > top:
        src = 'exchange' if seen.max() > top * 1.01 else None
        top, day = float(seen.max()), seen.idxmax().date().isoformat()
    return dict(athPct=num(float(df.c.iloc[-1]) / top - 1, 5), athDate=day, **({'athSrc': src} if src else {}))


def summary(df, ind, btc=None):
    """The list row of one coin: returns, trend, oscillators, distances. Missing inputs stay None."""
    c, last = df.c, df.index[-1]
    i = ind.iloc[-1]
    close = float(c.iloc[-1])
    row = dict(close=num(close), bars=len(df), first=df.index[0].date().isoformat(),
               r1=ret(c, 1), r7=ret(c, 7), r30=ret(c, 30), r90=ret(c, 90), r365=ret(c, 365),
               trend=trend(close, ind), rsi=num(i.rsi, 3), adx=num(i.adx, 3), pctB=num(i.pctB, 3),
               macdHist=num(i['hist'] / close, 3) if np.isfinite(i['hist']) else None,
               atrPct=num(i.atr / close, 3), vol30=num(i.vol30, 3))
    for n in (20, 50, 200):
        row[f'vs{n}'] = num(close / i[f'sma{n}'] - 1, 3) if np.isfinite(i[f'sma{n}']) else None
    year = df.iloc[-SHOW:]
    row['hi365'] = num(close / year.h.max() - 1, 3) if len(df) >= SHOW else None
    row['lo365'] = num(close / year.l.min() - 1, 3) if len(df) >= SHOW else None
    v = quote_volume(df)
    row['volRatio'] = num(v.iloc[-7:].mean() / v.iloc[-90:].mean(), 3) if len(df) >= 90 and v.iloc[-90:].mean() > 0 else None
    if btc is not None:
        both = pd.concat([c, btc], axis=1, join='inner').dropna()
        for n in (30, 90):
            if len(both) > n:
                a, b = both.iloc[:, 0], both.iloc[:, 1]
                row[f'rel{n}'] = num((a.iloc[-1] / a.iloc[-1 - n]) / (b.iloc[-1] / b.iloc[-1 - n]) - 1, 4)
    row['signals'] = signals(df, ind, last)
    return row


def signals(df, ind, last, days=30):
    """Classic chart events of the last `days` days, newest first (descriptive, not tested for skill)."""
    out = []
    add = lambda kind, when: out.append(dict(k=kind, d=when.date().isoformat()))
    x = last_cross(ind.sma50, ind.sma200, days)
    if x:
        add('golden' if x[1] > 0 else 'death', x[0])
    x = last_cross(df.c, ind.sma200, days)
    if x:
        add('above200' if x[1] > 0 else 'below200', x[0])
    x = last_cross(ind.macd, ind.signal, days)
    if x:
        add('macdUp' if x[1] > 0 else 'macdDown', x[0])
    recent = df.index[-days:]
    up = (df.c > ind.hi55).loc[recent]
    down = (df.c < ind.lo55).loc[recent]
    if up.any():
        add('break55', up[up].index[-1])
    if down.any():
        add('breakdown55', down[down].index[-1])
    r = ind.rsi
    zone = pd.Series(np.where(r > 70, 1, np.where(r < 30, -1, 0)), index=r.index).where(r.notna())
    enter = (zone != zone.shift()) & (zone != 0) & zone.notna()
    hits = enter[enter].index.intersection(recent)
    if len(hits):
        add('rsiHigh' if zone[hits[-1]] > 0 else 'rsiLow', hits[-1])
    w = ind.bbWidth
    if len(w.dropna()) >= 120 and w.iloc[-1] <= w.iloc[-120:].min():
        add('squeeze', last)
    return sorted(out, key=lambda s: s['d'], reverse=True)


def series(df, ind):
    """Chart series of the last SHOW days and the close before them: OHLCV and the indicator lines (one list per field)."""
    tail, it = df.iloc[-SHOW - 1:], ind.iloc[-SHOW - 1:]
    cols = dict(d=[d.date().isoformat() for d in tail.index], o=tail.o, h=tail.h, l=tail.l, c=tail.c, v=quote_volume(tail),
                sma20=it.sma20, sma50=it.sma50, sma200=it.sma200, bbUp=it.bbUp, bbLo=it.bbLo, rsi=it.rsi,
                macd=it.macd, signal=it.signal, hist=it['hist'])
    return {k: v if k == 'd' else [num(x, 3 if k in ('rsi', 'v') else 6) for x in v] for k, v in cols.items()}


# --- sources -----------------------------------------------------------------------------------

def candles(exchange, pair):
    """Daily [time (ms), o, h, l, c, volume] rows of one spot USDT pair, oldest first. 1000 days where the
    exchange allows it. The volume is in the coin everywhere (`quote_volume` turns it into USDT). Field orders as the
    exchanges document them, and as `klines` checks them: until 2026-12-23 KuCoin's open was read as its close and
    Gate's open, high and low were mixed up."""
    if exchange == 'binance':
        return get(f'{BINANCE}/klines?symbol={pair}&interval=1d&limit={BARS}')
    if exchange == 'bybit':
        rows = get(f'https://api.bybit.com/v5/market/kline?category=spot&symbol={pair}&interval=D&limit=1000')['result']['list']
        return [[int(r[0]), r[1], r[2], r[3], r[4], r[5]] for r in rows]          # open time in ms (string in the reply)
    if exchange == 'okx':
        rows, after = [], None
        for _ in range(10):                                         # 100 candles a page
            page = get('https://www.okx.com/api/v5/market/history-candles?instId=' + pair.replace('USDT', '-USDT')
                       + '&bar=1Dutc&limit=100' + (f'&after={after}' if after else ''))['data']
            if not page:
                break
            rows.extend(page)                                       # newest first from the endpoint
            after = page[-1][0]
            if len(page) < 100:
                break
        return [[int(r[0]), r[1], r[2], r[3], r[4], r[5]] for r in rows]     # t (ms), o, h, l, c, vol, volCcy, volCcyQuote, confirm
    if exchange == 'kucoin':
        now = datetime.now(timezone.utc).timestamp()
        rows = get(f'https://api.kucoin.com/api/v1/market/candles?type=1day&symbol={pair.replace("USDT", "-USDT")}'
                   f'&startAt={int(now - 1000 * 86400)}&endAt={int(now)}')['data']
        return [[int(r[0]) * 1000, r[1], r[3], r[4], r[2], r[5]] for r in rows]   # t (s), open, close, high, low, volume, turnover
    if exchange == 'gate':
        rows = get(f'https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair={pair.replace("USDT", "_USDT")}&interval=1d&limit=1000')
        return [[int(r[0]) * 1000, r[5], r[3], r[4], r[2], r[6]] for r in rows]   # t (s), quote volume, close, high, low, open, volume, closed
    raise ValueError(f'unknown exchange {exchange}')


BAD_BARS = 0.01      # share of bars with a high below, or a low above, their own open or close: more means misread fields


def check_bars(df):
    """The bars without the few impossible ones; ValueError when the columns themselves look misread. Crypto trades
    around the clock, so a day opens where the last one closed: when the typical gap between them is not well
    under the typical daily move, open and close are not what they are taken for."""
    good = (df.h >= df[['o', 'c']].max(axis=1)) & (df.l <= df[['o', 'c']].min(axis=1))
    if len(df) and (~good).mean() > BAD_BARS:
        raise ValueError(f'{int((~good).sum())} of {len(df)} bars have a high or low inside their body')
    df = df[good]
    move = (df.c / df.c.shift() - 1).abs().median()
    gap = (df.o / df.c.shift() - 1).abs().median()
    if len(df) >= 30 and move > .005 and gap > move / 2:
        raise ValueError(f'opens are {gap:.1%} from the previous close against a {move:.1%} daily move')
    return df


SAMPLE, MIN_DAYS, MIN_RANGE = 2, 20, 0.03   # coins read per exchange; days they need; usual high-low range that makes a mix-up visible
BODY_GAP, WICK_GAP = 0.10, 0.25             # largest median difference, as a share of that range: open and close, high and low


def daily_from(rows):
    """{UTC day number: [open, high, low, close]} of CoinGecko's 4-hour candles ([close time ms, o, h, l, c]); full days only."""
    days = {}
    for t, o, h, l, c in rows:
        days.setdefault((int(t) - 1) // 86400000, []).append((t, o, h, l, c))
    out = {}
    for day, bars in days.items():
        if len(bars) == 6:
            bars.sort()
            out[day] = [bars[0][1], max(b[2] for b in bars), min(b[3] for b in bars), bars[-1][4]]
    return out


def column_gaps(df, rows):
    """Median difference of open, high, low and close from CoinGecko's own candles, as shares of the usual daily range;
    None with fewer than MIN_DAYS common days. Measured 2026-12-23 on 11 coins with a range above MIN_RANGE or near it:
    at most 0.05 for open and close and 0.13 for high and low when read rightly; KuCoin's swap gave 0.19 and more for
    the close, Gate's mix-up about 1 for the high. The 7- and 30-day changes cannot tell a one-day shift (1.9% against 2.0%)."""
    theirs = daily_from(rows)
    own = {int(t.timestamp()) // 86400: r for t, r in zip(df.index, df[['o', 'h', 'l', 'c']].to_numpy(float))}
    common = sorted(set(theirs) & set(own))
    if len(common) < MIN_DAYS:
        return None
    a, b = np.log([theirs[d] for d in common]), np.log([own[d] for d in common])
    span = float(np.median(a[:, 1] - a[:, 2]))
    return [float(x) / span for x in np.median(abs(a - b), axis=0)] if span > 0 else None


def verify(coins, frames, fetch=None, pause=6):
    """{exchange: {ok, coins, gaps}}: the largest coins of each exchange against CoinGecko's candles. ok is False when every
    coin read disagrees (one alone may be a thin market), None when CoinGecko gave nothing to compare with."""
    fetch = fetch or (lambda cid: get(f'{GECKO}/coins/{cid}/ohlc?vs_currency=usd&days=30'))
    out = {}
    for c in coins:
        df, seen = frames.get(c['sym']), out.setdefault(c['exchange'], dict(ok=None, coins=[], gaps=[]))
        if df is None or len(seen['coins']) >= SAMPLE or len(df) < 30:
            continue
        last = df[['o', 'h', 'l', 'c']].iloc[-30:]                 # the range whatever the columns are called: they are on trial
        if np.log(last.max(axis=1) / last.min(axis=1)).median() < MIN_RANGE:
            continue
        seen['coins'].append(c['sym'])
        try:
            gaps = column_gaps(df, fetch(c['id']))
        except (RuntimeError, ValueError, TypeError) as e:
            print(f"{c['sym']}: CoinGecko mumu okunamadi ({str(e)[:60]})")
            gaps = None
        seen['gaps'].append(gaps and [num(g, 2) for g in gaps])
        if gaps:
            fits = max(gaps[0], gaps[3]) <= BODY_GAP and max(gaps[1], gaps[2]) <= WICK_GAP
            seen['ok'] = bool(seen['ok']) or fits
        time.sleep(pause)
    return out


# A coin that changed its ticker one to one trades under a new pair whose history starts that day; the old pair keeps the rest.
RENAMED = {'GRAMUSDT': 'TONUSDT'}       # Toncoin became Gram: TON's last close 1.600 (2026-06-30), GRAM's first open 1.600 (2026-07-02)
JOIN_DAYS, JOIN_GAP = 7, .05            # joined only when the two series meet: days between them, price difference


def joined(old, new):
    """The old pair's daily rows before the new pair's, or the new ones alone when the two do not meet at one price."""
    old = [r for r in old if r[0] < new[0][0]] if new else []
    if not old or new[0][0] - old[-1][0] > JOIN_DAYS * 86400000 or abs(float(new[0][1]) / float(old[-1][4]) - 1) > JOIN_GAP:
        return new
    return old + new


def klines(pair, today, exchange='binance'):
    rows = candles(exchange, pair)
    if exchange == 'binance' and pair in RENAMED:
        rows = joined(candles(exchange, RENAMED[pair]), rows)
    df = pd.DataFrame([[r[0], *map(float, r[1:6])] for r in rows], columns=['t', 'o', 'h', 'l', 'c', 'v'])
    df.index = pd.to_datetime(df.pop('t'), unit='ms', utc=True).dt.tz_localize(None)
    df = df[df.index < pd.Timestamp(today)]                         # the current UTC day is not finished
    df = df[~df.index.duplicated(keep='last')].sort_index()
    if not df.index.is_monotonic_increasing or (df[['o', 'h', 'l', 'c']] <= 0).any().any():
        raise ValueError('invalid bars')
    return check_bars(df[df.v > 0])


def others():
    """Spot USDT pairs of the fallback exchanges: {exchange: {'prices': {SYMBOL: last}, 'volume': {SYMBOL: 24 h quote}}}
    or None per exchange when its ticker call fails (then coins it alone lists are skipped as before)."""
    out = {}
    for name in EXCHANGES:
        try:
            rows = get(TICKERS[name][0])
            for key in TICKERS[name][1]:
                rows = rows[key]
            out[name] = tickers(rows, *TICKERS[name][2:])
            print(f"{name}: {len(out[name]['prices'])} USDT pairs")
        except (RuntimeError, KeyError, ValueError, TypeError) as e:
            print(f'{name}: ticker okunamadi ({str(e)[:60]})')
    return out


# Spot ticker of each fallback exchange: address, path to the list, then the fields pair, last price, 24 h USDT volume.
TICKERS = {
    'bybit': ('https://api.bybit.com/v5/market/tickers?category=spot', ('result', 'list'), 'symbol', 'lastPrice', 'turnover24h'),
    'okx': ('https://www.okx.com/api/v5/market/tickers?instType=SPOT', ('data',), 'instId', 'last', 'volCcy24h'),
    'kucoin': ('https://api.kucoin.com/api/v1/market/allTickers', ('data', 'ticker'), 'symbol', 'last', 'volValue'),
    'gate': ('https://api.gateio.ws/api/v4/spot/tickers', (), 'currency_pair', 'last', 'quote_volume'),
}


def tickers(rows, pair, last, volume):
    """{'prices': {SYMBOLUSDT: last}, 'volume': {SYMBOLUSDT: 24 h USDT volume}} of the pairs quoted in USDT. A pair
    without a price is left out by itself (2026-12-23: one empty KuCoin price dropped the whole exchange)."""
    prices, volumes = {}, {}
    for x in rows:
        name = x[pair].replace('-', '').replace('_', '')
        if not x[pair].endswith('USDT'):
            continue
        try:
            price = float(x[last])
        except (TypeError, ValueError, KeyError):
            continue
        if not price > 0:
            continue
        prices[name] = price
        try:
            volumes[name] = float(x.get(volume) or 0)
        except (TypeError, ValueError):
            volumes[name] = 0.0
    return dict(prices=prices, volume=volumes)


REFRESH_DAYS = 7     # the excluded categories change slowly: refreshed weekly, 9 of CoinGecko's 11 calls a day


def exclusions(previous, today):
    """CoinGecko ids in the EXCLUDED categories: {asOf, categories: {category: [ids]}}, kept in crypto.json.
    Reused while younger than REFRESH_DAYS (the 2026-12-17 08:38 run got HTTP 429 on these calls). On a refresh, a
    category whose call fails keeps its previous list and asOf stays old, so the next run tries again; a category
    with no previous list stops the run (no coin is let in unchecked)."""
    prev = previous or {}
    cats = prev.get('categories') or {}
    if prev.get('asOf') and all(c in cats for c in EXCLUDED) and \
            (datetime.fromisoformat(today) - datetime.fromisoformat(prev['asOf'])).days < REFRESH_DAYS:
        return prev
    out, stale = {}, False
    for category in EXCLUDED:
        try:
            out[category] = sorted({c['id'] for c in get(f'{GECKO}/coins/markets?vs_currency=usd&category={category}&per_page=250')})
        except RuntimeError:
            if category not in cats:
                raise
            out[category], stale = cats[category], True
        time.sleep(6)                                               # CoinGecko's free rate limit (shared runner IPs)
    return dict(asOf=prev['asOf'] if stale else today, categories=out)


KEEP = 3             # a coin stays on last run's exchange until another trades this many times as much


def pick(pair, ref, fallback, previous=None):
    """(exchange, price, 24 h USDT volume) of the fallback exchange to read, or (None, price or None, None): price is
    then one that does not match `ref` (another asset behind the ticker), None when no exchange lists the pair.
    A thin market leaves its last trade standing as the close (2026-12-23: 1,302 USDT a day), so the most traded
    one is taken; the previous one is kept unless clearly thinner, so a history does not change venue nightly."""
    listed = [(name, xs['prices'][pair], (xs.get('volume') or {}).get(pair) or 0.0)
              for name in EXCHANGES for xs in [fallback.get(name) or {}] if pair in xs.get('prices', {})]
    fits = [x for x in listed if x[1] and ref and abs(x[1] / ref - 1) <= MATCH]
    if not fits:
        return None, listed[0][1] if listed else None, None
    best = max(fits, key=lambda x: x[2])
    return next((x for x in fits if x[0] == previous and x[2] * KEEP >= best[2]), best)


def universe(limit, excluded, fallback=None, previous=None):
    """Coins to analyse: CoinGecko top 250 by market cap without `excluded` ids, with a matching USDT pair -
    Binance first, else the fallback exchange `pick` takes. previous: {CoinGecko id: exchange} of the last run."""
    markets = get(f'{GECKO}/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=250&page=1')
    pairs = {s['baseAsset']: s['symbol'] for s in get(f'{BINANCE}/exchangeInfo?permissions=SPOT')['symbols']
             if s['quoteAsset'] == 'USDT' and s['status'] == 'TRADING'}
    prices = {p['symbol']: float(p['price']) for p in get(f'{BINANCE}/ticker/price')}
    fallback = others() if fallback is None else fallback
    coins, skipped, seen = [], {}, set()
    for m in markets:
        sym = (m.get('symbol') or '').upper()
        if m['id'] in excluded or not sym:
            continue
        if not SYMBOL.fullmatch(sym):
            skipped[sym] = 'sembol Latin harf ve rakam değil'
            continue
        pair = pairs.get(sym)
        if sym in seen:
            skipped[f"{sym} ({m['id']})"] = 'aynı sembol daha büyük bir coinde'
            continue
        ref = m.get('current_price')
        exchange = px = None
        if pair:
            px, exchange = prices.get(pair), 'binance'
        else:                                                       # Binance has no USDT pair: try the others
            pair = sym + 'USDT'
            exchange, px, _ = pick(pair, ref, fallback, (previous or {}).get(m['id']))
            if exchange is None and px is None:
                skipped[sym] = 'USDT paritesi yok (Binance, ' + ', '.join(EXCHANGES) + ')'
                continue
        if not exchange or not px or not ref or abs(px / ref - 1) > MATCH:
            skipped[sym] = f'{exchange or "borsa"} fiyatı CoinGecko ile uyuşmuyor (başka bir coin olabilir)'
            continue
        seen.add(sym)
        coins.append(dict(sym=sym, pair=pair, exchange=exchange, id=m['id'], name=m['name'], rank=m.get('market_cap_rank'),
                          cap=m.get('market_cap'), fdv=m.get('fully_diluted_valuation'),
                          ath=num(m.get('ath')), athDate=(m.get('ath_date') or '')[:10] or None, supply=num(m.get('circulating_supply')),
                          maxSupply=num(m.get('max_supply'))))
        if len(coins) >= limit:
            break
    return coins, skipped


def coinbase_close(product, day):
    rows = get(f'https://api.exchange.coinbase.com/products/{product}/candles?granularity=86400')
    for t, low, high, open_, close, vol in rows:
        if datetime.fromtimestamp(t, timezone.utc).date().isoformat() == day:
            return close
    return None


def market():
    """Market context. A failed source leaves its fields null (the page shows a dash); it never stops the run."""
    try:
        g = get(f'{GECKO}/global')['data']
    except (RuntimeError, KeyError) as e:
        print(f'market: {e}')
        g = dict(total_market_cap={}, market_cap_percentage={})
    try:
        fng = get('https://api.alternative.me/fng/?limit=30')['data']
    except (RuntimeError, KeyError) as e:
        print(f'fear and greed: {e}')
        fng = []
    return dict(cap=num(g['total_market_cap'].get('usd')), capChange24h=num(g.get('market_cap_change_percentage_24h_usd'), 3),
                btcDominance=num(g['market_cap_percentage'].get('btc'), 3), ethDominance=num(g['market_cap_percentage'].get('eth'), 3),
                fearGreed=[dict(d=datetime.fromtimestamp(int(x['timestamp']), timezone.utc).date().isoformat(),
                                v=int(x['value']), label=x['value_classification']) for x in fng])


def breadth(rows):
    def share(key):
        vals = [r[key] for r in rows if r.get(key) is not None]
        return dict(n=len(vals), share=num(sum(v > 0 for v in vals) / len(vals), 3)) if vals else None
    rsis = [r['rsi'] for r in rows if r.get('rsi') is not None]
    return dict(above50=share('vs50'), above200=share('vs200'), rsiMedian=num(float(np.median(rsis)), 3) if rsis else None,
                up=sum(r['trend'] == 'up' for r in rows), down=sum(r['trend'] == 'down' for r in rows),
                mixed=sum(r['trend'] == 'mixed' for r in rows), short=sum(r['trend'] == 'short' for r in rows))


def build(coins, frames, day, skipped):
    """List rows and chart files of the coins whose bars end on `day` (BTC's last close)."""
    btc = frames['BTC'].c
    rows, details = [], {}
    for c in coins:
        c = {**c, 'exchange': c.get('exchange', 'binance')}      # rows written before the multi-exchange source
        df = frames.get(c['sym'])
        if df is None:
            continue
        if len(df) < 30:
            skipped[c['sym']] = f'{len(df)} günlük geçmiş (en az 30 gerekir)'
            continue
        if df.index[-1].date().isoformat() != day:
            skipped[c['sym']] = 'son gün kapanışı yok (işlem durmuş olabilir)'
            continue
        ind = indicators(df)
        rows.append({**c, **all_time_high(c.get('ath'), c.get('athDate'), df), **summary(df, ind, None if c['sym'] == 'BTC' else btc)})
        details[c['sym']] = dict(version=VERSION, sym=c['sym'], name=c['name'], pair=c['pair'], date=day, **series(df, ind))
    return rows, details


def write(path, doc):
    tmp = path.with_name('.' + path.name + '.tmp')
    tmp.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':'), allow_nan=False), encoding='utf-8')
    tmp.replace(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=150, help='largest eligible coins kept')
    ap.add_argument('--out', type=Path, default=ROOT / 'data')
    args = ap.parse_args()
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    index_path, folder = args.out / 'crypto.json', args.out / 'crypto'
    prior = json.loads(index_path.read_text(encoding='utf-8')) if index_path.exists() else {}
    excluded = exclusions(prior.get('excluded'), today)
    coins, skipped = universe(args.limit, {i for ids in excluded['categories'].values() for i in ids},
                              previous={c['id']: c.get('exchange') for c in prior.get('coins') or []})
    frames = {}
    for c in coins:
        try:
            frames[c['sym']] = klines(c['pair'], today, c['exchange'])
        except (RuntimeError, ValueError) as e:
            skipped[c['sym']] = 'mum verisi alınamadı: ' + str(e)[:80]
        time.sleep(.05)
    checks = verify(coins, frames)
    print('CoinGecko candles:', {x: v['ok'] for x, v in checks.items()})
    for c in coins:
        if checks[c['exchange']]['ok'] is False and frames.pop(c['sym'], None) is not None:
            skipped[c['sym']] = f"{c['exchange']} mumları CoinGecko ile uyuşmuyor"
    btc = frames.get('BTC')
    if btc is None or 'ETH' not in frames:
        sys.exit('BTC or ETH bars missing: previous files kept')
    day = btc.index[-1].date().isoformat()
    for sym, product in (('BTC', 'BTC-USD'), ('ETH', 'ETH-USD')):
        ref = coinbase_close(product, frames[sym].index[-1].date().isoformat())
        own = frames[sym].c.iloc[-1]
        if ref is None or abs(own / ref - 1) > CHECK:
            sys.exit(f'{sym} close {own} disagrees with Coinbase {ref}: previous files kept')
    rows, details = build(coins, frames, day, skipped)
    last = len(prior.get('coins') or [])
    if len(rows) < COVERAGE * last:
        sys.exit(f'{len(rows)} coins against {last} in the previous run: previous files kept')
    context = market()                                              # before any file is written
    folder.mkdir(parents=True, exist_ok=True)
    for sym, doc in details.items():
        write(folder / f'{sym}.json', doc)
    for old in folder.glob('*.json'):
        if old.stem not in details:
            old.unlink()
    by_exchange = {}
    for c in rows:
        by_exchange[c['exchange']] = by_exchange.get(c['exchange'], 0) + 1
    doc = dict(version=VERSION, fetchedAt=now.isoformat(timespec='seconds'), asOf=day, market=context,
               breadth=breadth(rows), coins=rows, skipped=skipped, excluded=excluded, exchanges=by_exchange, checks=checks,
               sources=dict(bars='Binance spot USDT günlük mumları (data-api.binance.vision); paritesi olmayanlarda Bybit, OKX, KuCoin, Gate spot USDT mumları',
                            universe='CoinGecko piyasa değeri sıralaması', check='Coinbase Exchange BTC-USD ve ETH-USD kapanışları',
                            sentiment='alternative.me Crypto Fear & Greed'))
    write(index_path, doc)
    print(f'{len(rows)} coins, {len(skipped)} skipped, last close {day} · by exchange: {by_exchange}')


if __name__ == '__main__':
    main()
