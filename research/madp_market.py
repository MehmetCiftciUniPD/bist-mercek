"""Small two-market Yahoo feed. A quote never substitutes for an incomplete bar."""
import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, date, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
import price_checks

DATA = Path(__file__).resolve().parents[1]/'data'
EPOCH = date(1970,1,1)


def parse(chart, symbol, now):
    tr = symbol.endswith('.IS')
    tz = ZoneInfo('Europe/Istanbul' if tr else 'America/New_York')
    clock = now.astimezone(tz)
    cutoff = (18,30) if tr else (16,20)
    meta = chart['meta']
    if meta['symbol'] != symbol or meta['currency'] != ('TRY' if tr else 'USD'):
        raise ValueError('inconsistent symbol or currency')
    def day(ts):
        return datetime.fromtimestamp(ts,tz).date()
    q = chart['indicators']['quote'][0]
    bars = {}
    for i,ts in enumerate(chart['timestamp']):
        d = day(ts)
        if d>clock.date() or (d==clock.date() and (clock.hour,clock.minute)<cutoff):
            continue
        row = [q[k][i] for k in ('open','high','low','close','volume')]
        if all(v is not None and math.isfinite(v) and v>0 for v in row):
            bars[(d-EPOCH).days]=row
    days = sorted(bars)
    if len(days)<750:
        raise ValueError('short series')
    series = {'d':days,**{k:[bars[d][i] for d in days] for i,k in enumerate('ohlcv')}}
    events = (chart.get('events') or {}).get('dividends') or {}
    series['divs'] = sorted([[(day(e['date'])-EPOCH).days,float(e['amount'])]
                             for e in events.values() if e.get('amount',0)>0])
    quote = None
    p,t = meta.get('regularMarketPrice'),meta.get('regularMarketTime')
    if p and t and math.isfinite(p) and p>0 and t<=now.timestamp()+60 and (day(t)-EPOCH).days>=days[-1]:
        if not tr or abs(p/series['c'][-1]-1)<.115:
            quote = {'p':p,'t':int(t)}
    return series,quote


UNIVERSE = 'https://mehmetciftciunipd.github.io/abd-mercek/'


def us_universe():
    """S&P 500 and the Nasdaq universe (non-S&P, at least $1bn) as published by ABD Mercek.
    Returns (symbols, note); an empty list when neither list can be read."""
    out, note = [], []
    for name in ('data.json','data-nasdaq.json'):
        try:
            req = Request(UNIVERSE+name,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
            with urlopen(req, timeout=30) as resp:
                rows = json.load(resp)['rows']
            got = [r['s'] for r in rows if isinstance(r.get('s'),str)]
            out += got
            note.append(f'{name}: {len(got)}')
        except (OSError,ValueError,TypeError,KeyError) as err:
            note.append(f'{name}: {type(err).__name__}')
    return list(dict.fromkeys(out)), ', '.join(note)


def collect(bist,us,workers=3):
    now = datetime.now(timezone.utc)
    market = json.loads((DATA/'market-latest.json').read_text())
    refs = {x['code']:x.get('price') for x in market['companies']}
    refday = (date.fromisoformat(market['date'][:10])-EPOCH).days
    def get(code):
        symbol = code+'.IS' if code in bist else code.replace('.','-')
        for attempt in range(3):
            host = ['query1','query2','query1'][attempt]
            url = f'https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}?range=5y&interval=1d&events=div%7Csplits'
            try:
                req = Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
                with urlopen(req, timeout=16) as resp:
                    chart = json.load(resp)['chart']['result'][0]
                s,quote = parse(chart,symbol,now)
                if code in bist and refs.get(code) and refday in s['d']:
                    if abs(s['c'][s['d'].index(refday)]/refs[code]-1)>.03:
                        raise ValueError('Mercek reference mismatch')
                if (now.date()-EPOCH).days-s['d'][-1]>6:
                    raise ValueError('stale series')
                return code,s,quote
            except (OSError,ValueError,TypeError,KeyError,IndexError) as err:
                if attempt==2:
                    print(code, type(err).__name__, str(err)[:80],flush=True)
                else:
                    time.sleep(1+attempt)
        return code,None,None
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(get,bist+us))
    series = price_checks.trim({k:v for k,v,_ in rows if v},price_checks.load_flags())
    quotes = {k:q for k,v,q in rows if v and q}
    return series,quotes,now.isoformat(timespec='seconds')
