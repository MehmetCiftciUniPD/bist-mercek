"""Fetch delayed prices for all issuers from Yahoo Finance, with the 5-minute intraday bars.

Writes data/live.json, which is not committed: it is published with the site
only. Each price must be in TL, positive, and within BIST's daily limit band
(±10%, checked loosely at ±11%) of the last official close in
market-latest.json; anything else is dropped. Market multiples elsewhere stay
at the official close.

Each entry also carries Yahoo's 5-minute bars for the last five sessions so
the site can draw how the price moved during the day: `s` [time 'HH:MM',
close, volume] for those sessions in one flat list (time of day, Istanbul).
`bars` maps each code to its session day: `day` (its latest day with a volume
record — the bars before the session opened are zero-volume placeholders) and
`count` (how many bars of the flat list, the last ones, belong to that day;
the bars before them are the earlier sessions). `p` stays Yahoo's delayed
quote (about 15 minutes behind), `t` its timestamp.
"""
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
API = 'https://query1.finance.yahoo.com/v7/finance/spark?symbols={}&range=1d&interval=15m'
BARS = 'https://query1.finance.yahoo.com/v7/finance/spark?symbols={}&range=5d&interval=5m'
BATCH = 20
ISTANBUL = timezone(timedelta(hours=3))


def fetch(codes):
    return fetch_symbols([f'{c}.IS' for c in codes])


def fetch_symbols(symbols, url=API):
    request = Request(url.format(','.join(symbols)), headers={'User-Agent': 'Mozilla/5.0'})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response).get('spark', {}).get('result') or []
        except (OSError, ValueError):
            if attempt == 2:
                return []
            time.sleep(2 * (attempt + 1))


def bars_of(item):
    """The 5 sessions' 5-minute bars of one spark result: [[time 'HH:MM', close, volume], ...] and the Istanbul
    date ('YYYY-MM-DD') of each bar. A bar without a close yet is not a price and is left out."""
    response = (item.get('response') or [{}])[0]
    stamps = response.get('timestamp') or []          # the bars are on the response, not the spark result
    quote = (response.get('indicators') or {}).get('quote') or [{}]
    closes = quote[0].get('close') or []
    volumes = quote[0].get('volume') or []
    out, dates = [], []
    for i, stamp in enumerate(stamps):
        close = closes[i] if i < len(closes) else None
        if close is None or close <= 0:
            continue
        when = datetime.fromtimestamp(stamp, ISTANBUL)
        out.append([when.strftime('%H:%M'), round(close, 4), volumes[i] if i < len(volumes) and volumes[i] else 0])
        dates.append(when.strftime('%Y-%m-%d'))
    return out, dates


def sessions(item, today=None):
    """The flat bars and the date map for one share: its latest session with a volume record (Yahoo puts
    zero-volume bars before the session opens), the session before it (for the change base) and the plain
    date list when no bar has a volume."""
    bars, dates = bars_of(item)
    if not bars:
        return None, None
    order = list(dict.fromkeys(dates))
    with_volume = [d for d in order if any(v for dd, v in zip(dates, [b[2] for b in bars]) if dd == d)]
    day = with_volume[-1] if with_volume else order[-1]
    # bars: the whole list; count: how many of its bars belong to `day` (the rest are the sessions before)
    return bars, {'day': day, 'count': sum(1 for d in dates if d == day)}


def index_level(fetcher=None):
    """Delayed BIST 100 level {p, t}, or None. The feed compares event returns with BIST 100 from the event to now;
    the weekly index series is refreshed on Saturdays only, so without this the index would end up to four sessions
    before the share prices. Checked against the last weekly close (TRY, positive, within 15%)."""
    try:
        weekly = json.loads((DATA / 'benchmarks.json').read_text())['series']['XU100']['c'][-1]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None
    items = (fetcher or (lambda: fetch_symbols(['XU100.IS'])))()
    meta = ((items[0].get('response') or [{}])[0]).get('meta') or {} if items else {}
    price, stamp = meta.get('regularMarketPrice'), meta.get('regularMarketTime')
    if meta.get('currency') != 'TRY' or not price or price <= 0 or not stamp or abs(price / weekly - 1) > 0.15:
        return None
    return {'p': round(price, 2), 't': stamp}


def main():
    market = json.loads((DATA / 'market-latest.json').read_text())
    closes = {c['code']: c.get('price') for c in market['companies']}
    codes = [c for c, p in closes.items() if p]
    live = {}
    for start in range(0, len(codes), BATCH):
        for item in fetch(codes[start:start + BATCH]):
            meta = ((item.get('response') or [{}])[0]).get('meta') or {}
            code = (item.get('symbol') or '').removesuffix('.IS')
            price, stamp, close = meta.get('regularMarketPrice'), meta.get('regularMarketTime'), closes.get(code)
            if meta.get('currency') != 'TRY' or not price or price <= 0 or not stamp or not close:
                continue
            if abs(price / close - 1) > 0.11:
                continue
            live[code] = {'p': round(price, 4), 't': stamp}
        time.sleep(0.3)
    # Intraday bars: the five sessions' 5-minute series for the shares that kept a quote.
    sessions_map = {}
    for start in range(0, len(codes), BATCH):
        for item in fetch_symbols([f'{c}.IS' for c in codes[start:start + BATCH]], BARS):
            code = (item.get('symbol') or '').removesuffix('.IS')
            bars, info = sessions(item)
            if code in live and bars:
                live[code]['s'] = bars
                sessions_map[code] = info
        time.sleep(0.3)
    index = index_level()
    if len(live) < len(codes) * 0.7:
        sys.exit(f'Yalnızca {len(live)}/{len(codes)} gecikmeli fiyat alındı; yayımlanmadı.')
    meta = contract.envelope('BIST', as_of=datetime.now(timezone.utc).date(),
                             sources=['Yahoo Finance (yaklaşık 15 dakika gecikmeli)', 'Yahoo Finance 5 dakikalık seans içi barlar (5 gün)'],
                             coverage={'prices': len(live), 'withBars': len(sessions_map), 'rejected': len(codes) - len(live)},
                             validation='passed', methodology='live@2',
                             limitations=['Gecikmeli fiyat; resmî kapanış değildir.', '5 dakikalık barlar Yahoo intraday verisidir; fiyatla dakikaları farklı olabilir.'])
    out = {**meta, 'source': 'https://finance.yahoo.com', 'fetchedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
           'base': market['date'], 'note': 'Yaklaşık 15 dakika gecikmeli. Değişim, son resmî kapanışa göredir. s: 5 dakikalık seans içi barlar.',
           'bars': sessions_map, 'prices': live}
    if index:
        out['index'] = {'XU100': index}
    (DATA / 'live.json').write_text(json.dumps(out, separators=(',', ':')) + '\n')
    print(f'{len(live)} gecikmeli fiyat · {len(sessions_map)} tanesinde 5 dakikalık bar · {len(codes) - len(live)} reddedildi')


if __name__ == '__main__':
    main()
