"""New coins for the Kripto page (data/crypto-new.json): coins Binance listed in the last NEW_DAYS days, and coins
of CoinGecko's top TOP whose whole price history is that short.

Descriptive screening, not a forecast and not a recommendation. Sources (public, no key):
- Binance public market data (data-api.binance.vision): spot USDT pairs in TRADING status; the listing day of a
  pair is the day of its first daily kline (startTime=0); daily klines since then (the unfinished UTC day dropped);
  the last price of every pair (/ticker/price).
- CoinGecko /coins/list (symbol -> ids, read only when a new symbol has no cached id) and /coins/markets?ids=
  (market cap, fully diluted value, supply, rank, all-time high and low dates).
- CoinGecko's top TOP by market cap (/coins/markets, 2 pages): a coin whose all-time high and low both fall inside
  the window has a short history there; it is kept when its exchange series (Binance, else Bybit, OKX, KuCoin, Gate,
  as in crypto.py, with the same 5% price match) also starts inside the window. Its listing day is that
  exchange's first daily bar.

Safeguards:
- a Binance pair is matched to the CoinGecko coin with the same symbol whose price is within MATCH (5%) of
  Binance's last price (the rule of crypto.py); a pair with no such coin is skipped, so its market data and
  category are never guessed;
- coins in the categories crypto.py excludes (stablecoins, wrapped tokens, tokenized gold, commodities and
  stocks, such as Binance's "...B" stock tokens) are skipped: by crypto.json's weekly category lists and by the
  coin's own CoinGecko categories (/coins/{id}, cached GECKO_DAYS), since a stock token listed this week is not in
  last week's list; a coin whose every close is within 2% of 1 USD is skipped as a stablecoin too;
- bars must have rising dates and positive prices; values that need more bars than a coin has stay null.
The listing day is Binance's, not the day the coin launched: an older coin new to Binance (HYPE in 2026) is listed,
marked `older` when CoinGecko's all-time high or low is more than 30 days before the Binance listing.
Usage: python research/crypto-new.py [--out data] [--days 180]
"""
import argparse
import json
import math
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crypto                                                     # noqa: E402  (get, num, MATCH, SYMBOL, BINANCE, GECKO)

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'crypto-new@1'
NEW_DAYS = 180          # a pair listed within this many days of the last close is new
GECKO_DAYS = 30         # a symbol's cached CoinGecko id is re-checked after this many days
# Risk notes (descriptive thresholds, shown with their values on the page)
YOUNG = 30              # days since listing
LOW_FLOAT = .25         # circulating supply / max (or total) supply
DEEP = -.5              # close against the highest price since listing
THIN = 1e6              # mean daily USDT volume over the last 7 days
SMALL = 50e6            # market cap in USD
PEG = .02               # every close within 2% of 1 USD: a stablecoin
TOP = 500               # CoinGecko's largest coins searched for a short history
OLDER = 30              # CoinGecko price extremes this many days before the Binance listing: traded elsewhere first
# Display names of crypto.EXCLUDED in a coin's CoinGecko categories (checked 2026-12-19, /coins/categories/list)
EXCLUDED_NAMES = {'Stablecoins', 'Wrapped-Tokens', 'Tokenized Gold', 'Tokenized Silver', 'Tokenized Commodities',
                  'Tokenized Stocks', 'Tokenized Pre-IPO Stocks', 'bStocks Ecosystem', 'BackedFi xStocks Ecosystem'}
# Categories of tokens that track off-chain assets (stocks, funds, treasuries, cash), matched on the coin's own
# CoinGecko category names; broader than crypto.EXCLUDED because new listings are full of them (2026-12-19:
# Binance "...B" stock tokens, Ondo fund tokens). The umbrella "Tokenized Assets" / RWA alone does not exclude.
OFF_CHAIN = re.compile(r'stablecoin|wrapped|tokenized (?!assets$)|stocks|pre-ipo|exchange-traded|\betfs?\b|money market|treasur|t-bills'
                       r'|ondo tokenized|ondo intelligent', re.I)
URL = re.compile(r'https?://[^\s"<>]{1,300}')


def listing_day(pair, get=crypto.get):
    """ISO day of the pair's first daily kline on Binance, or None when Binance returns no kline."""
    rows = get(f'{crypto.BINANCE}/klines?symbol={pair}&interval=1d&startTime=0&limit=1')
    return datetime.fromtimestamp(rows[0][0] / 1000, timezone.utc).date().isoformat() if rows else None


def bars(rows, today):
    """Completed daily bars as columns {d, o, h, l, c, qv} (qv: USDT volume), oldest first; raises ValueError on
    unordered dates or a non-positive price."""
    out = {k: [] for k in ('d', 'o', 'h', 'l', 'c', 'qv')}
    last = None
    for r in rows:
        d = datetime.fromtimestamp(int(r[0]) / 1000, timezone.utc).date().isoformat()
        if d >= today:                                             # the current UTC day is not finished
            continue
        o, h, l, c, qv = (float(r[i]) for i in (1, 2, 3, 4, 7))
        if last is not None and d <= last:
            raise ValueError('bars out of order')
        if min(o, h, l, c) <= 0:
            raise ValueError('non-positive price')
        last = d
        for k, v in zip(out, (d, o, h, l, c, qv)):
            out[k].append(v)
    return out


def measures(b):
    """Price facts since listing from bars(): None when there is no completed bar."""
    n = len(b['c'])
    if not n:
        return None
    c = np.array(b['c'])
    top = int(np.argmax(b['h']))
    ret = lambda k: crypto.num(c[-1] / c[-1 - k] - 1, 4) if n > k else None
    logs = np.diff(np.log(c[-31:])) if n >= 21 else None
    return dict(firstOpen=crypto.num(b['o'][0]), close=crypto.num(c[-1]), sinceListing=crypto.num(c[-1] / b['o'][0] - 1, 4),
                high=crypto.num(b['h'][top]), highDate=b['d'][top], fromHigh=crypto.num(c[-1] / b['h'][top] - 1, 4),
                r7=ret(7), r30=ret(30), vol30=crypto.num(float(np.std(logs, ddof=1) * math.sqrt(365)), 3) if logs is not None else None,
                dv7=crypto.num(float(np.mean(b['qv'][-7:])), 4) if None not in b['qv'][-7:] else None, bars=n)


def match(candidates, binance_price):
    """The CoinGecko market row (from /coins/markets) whose price is within MATCH of Binance's last price; the
    largest by market cap when several are; None when none is."""
    ok = [m for m in candidates if m.get('current_price') and binance_price
          and abs(binance_price / m['current_price'] - 1) <= crypto.MATCH]
    return max(ok, key=lambda m: m.get('market_cap') or 0) if ok else None


def supply_facts(m):
    """Market cap, fully diluted value and float from a CoinGecko market row."""
    circ, cap = m.get('circulating_supply'), m.get('market_cap')
    full = m.get('max_supply') or m.get('total_supply')
    fdv = m.get('fully_diluted_valuation')
    return dict(cap=crypto.num(cap) if cap else None, fdv=crypto.num(fdv) if fdv else None,
                float=crypto.num(circ / full, 3) if circ and full and circ <= full * 1.001 else None,
                rank=m.get('market_cap_rank'))


def notes(row):
    """Risk notes of one coin: the thresholds above, only where the input is known."""
    out = []
    if row.get('age') is not None and row['age'] < YOUNG:
        out.append('young')
    if row.get('float') is not None and row['float'] < LOW_FLOAT:
        out.append('lowFloat')
    if row.get('fromHigh') is not None and row['fromHigh'] <= DEEP:
        out.append('deep')
    dv = row['dv7'] if row.get('dv7') is not None else row.get('dv24')
    if dv is not None and dv < THIN:
        out.append('thin')
    if row.get('cap') is not None and row['cap'] < SMALL:
        out.append('small')
    return out


def frame_bars(df):
    """bars() columns from crypto.klines' DataFrame (fallback exchanges: the volume is in the coin, so qv is the
    coin volume at the day's typical price)."""
    return dict(d=[t.date().isoformat() for t in df.index], o=df.o.tolist(), h=df.h.tolist(), l=df.l.tolist(),
                c=df.c.tolist(), qv=crypto.quote_volume(df).tolist())


def young(m, last, days):
    """True when CoinGecko's all-time high and low are both within `days` of `last` (a short CoinGecko history)."""
    ds = [d[:10] for d in (m.get('ath_date'), m.get('atl_date')) if d]
    return len(ds) == 2 and all((last - date.fromisoformat(d)).days < days for d in ds)


def pegged(b):
    """True when every close is within PEG of 1 USD (a stablecoin the categories missed, such as RWUSD)."""
    return bool(b['c']) and all(abs(c - 1) <= PEG for c in b['c'])


def older(m, listed):
    """Earliest day CoinGecko saw (its all-time high or low) when it is more than OLDER days before the Binance
    listing, else None."""
    days = [d[:10] for d in (m.get('ath_date'), m.get('atl_date')) if d]
    if not days:
        return None
    first = min(days)
    return first if (date.fromisoformat(listed) - date.fromisoformat(first)).days > OLDER else None


def link(x):
    """The first http(s) URL in a CoinGecko links value (string or list), or None."""
    for v in ([x] if isinstance(x, str) else x or []):
        if isinstance(v, str) and URL.fullmatch(v.strip()):
            return v.strip()
    return None


def details(ids, cache, today, get=crypto.get):
    """{id: {cats, home, github, paper, at}} from CoinGecko /coins/{id}; an entry younger than GECKO_DAYS is reused.
    `cache` is updated in place; an id whose call fails gets None (and the coin is skipped: its category is unknown)."""
    out = {}
    for i in ids:
        hit = cache.get(i)
        if hit and (date.fromisoformat(today) - date.fromisoformat(hit['at'])).days <= GECKO_DAYS:
            out[i] = hit
            continue
        try:
            d = get(f'{crypto.GECKO}/coins/{i}?localization=false&tickers=false&market_data=false&community_data=false&developer_data=false')
        except RuntimeError:
            out[i] = None
            continue
        links = d.get('links') or {}
        cache[i] = out[i] = dict(cats=sorted(c for c in d.get('categories') or [] if isinstance(c, str)),
                                 home=link(links.get('homepage')), github=link((links.get('repos_url') or {}).get('github')),
                                 paper=link(links.get('whitepaper')), at=today)
        time.sleep(3)                                              # CoinGecko's free rate limit
    return out


def gecko_ids(symbols, cache, today, get=crypto.get):
    """{SYMBOL: [CoinGecko ids]} for the symbols; reads /coins/list only when a symbol has no fresh cache entry.
    `cache` ({SYMBOL: {'ids': [...], 'at': day}}) is updated in place."""
    stale = [s for s in symbols if s not in cache or (date.fromisoformat(today) - date.fromisoformat(cache[s]['at'])).days > GECKO_DAYS]
    if stale:
        listing = {}
        for c in get(f'{crypto.GECKO}/coins/list'):
            listing.setdefault((c.get('symbol') or '').upper(), []).append(c['id'])
        for s in stale:
            cache[s] = dict(ids=sorted(listing.get(s, [])), at=today)
    return {s: cache[s]['ids'] for s in symbols}


def markets(ids, get=crypto.get):
    """CoinGecko market rows of the ids, 250 a call."""
    out = []
    ids = sorted(set(ids))
    for i in range(0, len(ids), 250):
        out += get(f'{crypto.GECKO}/coins/markets?vs_currency=usd&per_page=250&ids=' + ','.join(ids[i:i + 250]))
        time.sleep(2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=ROOT / 'data')
    ap.add_argument('--days', type=int, default=NEW_DAYS)
    args = ap.parse_args()
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    path = args.out / 'crypto-new.json'
    prior = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    ta = json.loads((args.out / 'crypto.json').read_text(encoding='utf-8')) if (args.out / 'crypto.json').exists() else {}
    excluded = {i for ids in (ta.get('excluded') or {}).get('categories', {}).values() for i in ids}
    if not excluded:
        sys.exit('crypto.json has no excluded categories: run crypto.py first (previous file kept)')
    in_ta = {c['sym'] for c in ta.get('coins') or []}
    # The exchange each coin was read from: today's technical list first, so a coin is on one venue on the whole page.
    was = {c['id']: c.get('exchange') for c in (prior.get('coins') or []) + (ta.get('coins') or [])}

    pairs = {s['symbol']: s['baseAsset'] for s in crypto.get(f'{crypto.BINANCE}/exchangeInfo?permissions=SPOT')['symbols']
             if s['quoteAsset'] == 'USDT' and s['status'] == 'TRADING'}
    skipped = {p: 'sembol Latin harf ve rakam değil' for p, sym in pairs.items() if not crypto.SYMBOL.fullmatch(sym)}
    pairs = {p: sym for p, sym in pairs.items() if p not in skipped}   # never read (the API rejects such names anyway)
    listed = {p: d for p, d in (prior.get('listed') or {}).items() if p in pairs}
    failed = 0
    for pair in sorted(set(pairs) - set(listed)):                  # a listing day never changes: read once
        try:
            listed[pair] = listing_day(pair)
        except RuntimeError:
            failed += 1
        time.sleep(.05)
    if failed > .2 * len(pairs):
        sys.exit(f'{failed} of {len(pairs)} listing days could not be read: previous file kept')
    last = (now - timedelta(days=1)).date()                        # the last completed UTC day
    new = {p: d for p, d in listed.items() if d and (last - date.fromisoformat(d)).days < args.days}
    for p in [p for p in new if p in crypto.RENAMED]:              # an old coin under a new ticker is not a new listing
        del new[p]
        skipped[p] = f'yeni coin değil: {crypto.RENAMED[p]} paritesinin yeni adı'

    symbols = {pair: pairs[pair] for pair in sorted(new)}
    cache = dict(prior.get('gecko') or {})
    meta = dict(prior.get('meta') or {})
    ids = gecko_ids(sorted(set(symbols.values())), cache, today)
    rows_by_id = {m['id']: m for m in markets([i for s in symbols.values() for i in ids[s]])} if symbols else {}
    prices = {p['symbol']: float(p['price']) for p in crypto.get(f'{crypto.BINANCE}/ticker/price')}

    coins, seen = [], set()

    def evaluate(pair, exchange, m, listed_day, b, dv24=None):
        """Append the coin's row, or record why it is skipped."""
        key = pair if exchange == 'binance' else f'{pair} ({exchange})'
        if m['id'] in excluded:
            skipped[key] = 'sabit coin, sarılı token ya da hisse/emtia tokeni'
            return
        info = details([m['id']], meta, today)[m['id']]
        if info is None:
            skipped[key] = 'CoinGecko kategorileri okunamadı'
            return
        if EXCLUDED_NAMES & set(info['cats']) or any(OFF_CHAIN.search(c) for c in info['cats']):
            skipped[key] = 'sabit coin, sarılı token ya da hisse/emtia tokeni'
            return
        facts = measures(b)
        if facts is None:
            skipped[key] = 'henüz tamamlanmış gün yok'
            return
        if pegged(b):
            skipped[key] = 'fiyatı 1 dolara sabit (sabit coin gibi)'
            return
        row = dict(sym=pairs.get(pair) or pair[:-4], pair=pair, exchange=exchange, id=m['id'], name=m['name'], listed=listed_day,
                   age=(date.fromisoformat(b['d'][-1]) - date.fromisoformat(listed_day)).days, ta=(pairs.get(pair) or pair[:-4]) in in_ta,
                   seenSince=older(m, listed_day), cats=info['cats'][:6], home=info['home'], github=info['github'],
                   paper=info['paper'], dv24=crypto.num(dv24, 4) if dv24 else None, **supply_facts(m), **facts)
        row['notes'] = notes(row)
        coins.append(row)
        seen.add(m['id'])

    # 1. Pairs Binance listed within the window
    for pair, sym in symbols.items():
        m = match([rows_by_id[i] for i in ids[sym] if i in rows_by_id], prices.get(pair))
        if m is None:
            skipped[pair] = 'CoinGecko’da fiyatı eşleşen coin yok'
            continue
        try:
            b = bars(crypto.get(f'{crypto.BINANCE}/klines?symbol={pair}&interval=1d&limit=1000'), today)
        except (RuntimeError, ValueError) as e:
            skipped[pair] = 'mum verisi alınamadı: ' + str(e)[:80]
            continue
        evaluate(pair, 'binance', m, new[pair], b)
        time.sleep(.05)

    # 2. Young coins of CoinGecko's top TOP: all-time high and low both inside the window, and an exchange history
    #    (Binance, else the exchange crypto.pick takes) that starts inside it too
    top = []
    for page in range(1, TOP // 250 + 1):
        top += crypto.get(f'{crypto.GECKO}/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=250&page={page}')
        time.sleep(6)
    fallback = None
    for m in top:
        sym = (m.get('symbol') or '').upper()
        if m['id'] in seen or m['id'] in excluded or not crypto.SYMBOL.fullmatch(sym) or not young(m, last, args.days):
            continue
        pair, exchange, px, dv24 = sym + 'USDT', None, None, None
        if pair in pairs:
            exchange, px = 'binance', prices.get(pair)
        else:
            if fallback is None:                                   # without the exchanges crypto.py found misread this night
                bad = {x for x, v in (ta.get('checks') or {}).items() if v.get('ok') is False}
                fallback = {x: v for x, v in crypto.others().items() if x not in bad}
            exchange, px, dv24 = crypto.pick(pair, m.get('current_price'), fallback, was.get(m['id']))
        if exchange is None and px is None:
            skipped[f"{sym} ({m['id']})"] = 'USDT paritesi yok (Binance, ' + ', '.join(crypto.EXCHANGES) + ')'
            continue
        if not exchange or not px or not m.get('current_price') or abs(px / m['current_price'] - 1) > crypto.MATCH:
            skipped[f'{pair} ({exchange or "borsa"})'] = f'{exchange or "borsa"} fiyatı CoinGecko ile uyuşmuyor (başka bir coin olabilir)'
            continue
        try:
            if exchange == 'binance':
                b = bars(crypto.get(f'{crypto.BINANCE}/klines?symbol={pair}&interval=1d&limit=1000'), today)
                first = listed.get(pair) or (b['d'][0] if b['d'] else None)
            else:
                b = frame_bars(crypto.klines(pair, today, exchange))
                first = b['d'][0] if b['d'] else None
        except (RuntimeError, ValueError, KeyError, TypeError) as e:
            skipped[f'{pair} ({exchange})'] = 'mum verisi alınamadı: ' + str(e)[:80]
            continue
        if not first or (last - date.fromisoformat(first)).days >= args.days or len(b['d']) >= crypto.BARS:
            continue                                               # the exchange history is older than the window
        evaluate(pair, exchange, m, first, b, dv24)
        time.sleep(.05)

    coins.sort(key=lambda r: (r['listed'], r['sym']), reverse=True)
    by_exchange = {}
    for c in coins:
        by_exchange[c['exchange']] = by_exchange.get(c['exchange'], 0) + 1
    doc = dict(version=VERSION, fetchedAt=now.isoformat(timespec='seconds'), asOf=last.isoformat(), newDays=args.days, top=TOP,
               thresholds=dict(young=YOUNG, lowFloat=LOW_FLOAT, deep=DEEP, thin=THIN, small=SMALL, older=OLDER),
               coins=coins, exchanges=by_exchange, skipped=skipped, pairs=len(pairs),
               listed=dict(sorted(listed.items())), gecko=dict(sorted(cache.items())),
               meta={i: v for i, v in sorted(meta.items()) if (last - date.fromisoformat(v['at'])).days <= GECKO_DAYS},
               sources=dict(listing='Binance spot USDT paritesinin ilk günlük mumu (data-api.binance.vision); diğer borsalarda serinin ilk günü',
                            bars='Binance, Bybit, OKX, KuCoin, Gate spot USDT günlük mumları',
                            market='CoinGecko piyasa değeri, arz, sıralama, kategoriler ve bağlantılar'))
    crypto.write(path, doc)
    print(f'{len(coins)} new coins in {args.days} days {by_exchange}, {len(skipped)} skipped, {len(pairs)} Binance pairs, '
          f'{failed} listing days unread')


if __name__ == '__main__':
    main()
