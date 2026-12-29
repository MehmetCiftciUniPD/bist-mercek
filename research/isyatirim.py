"""İş Yatırım daily series (HisseTekil): raw and adjusted closes, share count, XU100 and USD/TRY.

GET https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/HisseTekil
        ?hisse=CODE&startdate=DD-MM-YYYY&enddate=DD-MM-YYYY
Keyless, one share per request, up to 27 years of daily bars (checked 2026-12-17: THYAO 2000-2026,
6736 rows; 30 random codes all had data). Rows come unsorted and are sorted here by date.

Fields used:
  HGDG_TARIH    trading day (DD-MM-YYYY)
  HG_KAPANIS    raw close (as traded; jumps on a bonus issue or a reverse split)
  HGDG_KAPANIS  close adjusted for every split, bonus issue and cash dividend
  HG_AOF        raw average price, HG_MIN / HG_MAX the day's range
  HG_HACIM      TL turnover
  SERMAYE       paid-in capital (share count) on that day
  END_DEGER     XU100 close, DD_DEGER USD/TRY on that day

Why it is here: Yahoo (daily-prices.py, price-history.py) is the price source of the backtests and
the site, but it carries bad prints (TRHOL 2025-01-10 +10124% where İş Yatırım shows +2.24%) and
misses reverse splits (POLHO 2025-09-16: 4.45 -> 18.66 while SERMAYE fell from 3.77 bn to 758.5 mn).
price_checks.py asks this module for a second opinion on every flagged move; the same series is the
candidate replacement for Yahoo's daily bars (see docs/DATA_SOURCES.md).

The cache (CACHE, not committed) keeps one window per code for a day; a request inside it is served
from memory. Run as a script to print one share's series: python research/isyatirim.py THYAO 2026-12-01 2026-12-16
"""
import gzip
import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from netread import GZIP, read_all

SOURCE = 'https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/HisseTekil'
CACHE = Path('/tmp/mercek-isyatirim.json.gz')
EPOCH = date(1970, 1, 1)
ISTANBUL = timezone(timedelta(hours=3))
FRESH = 20 * 3600          # seconds a cached window is reused
WAITS = (2, 5)             # seconds before the 2nd and 3rd attempt
FIELDS = (('c', 'HG_KAPANIS'), ('a', 'HGDG_KAPANIS'), ('cap', 'SERMAYE'), ('v', 'HG_HACIM'), ('xu', 'END_DEGER'), ('usd', 'DD_DEGER'))


def day(text):
    """Day number (days since 1970-01-01) of a DD-MM-YYYY date, or None."""
    try:
        return (datetime.strptime(text, '%d-%m-%Y').date() - EPOCH).days
    except (TypeError, ValueError):
        return None


def parse(raw):
    """{'d': [...], 'c': [...], 'a': [...], 'cap': [...], 'v': [...], 'xu': [...], 'usd': [...]} sorted by day.
    Missing values are None; a row without a date or a raw close is dropped."""
    rows = []
    for r in raw or []:
        d = day(r.get('HGDG_TARIH'))
        if d is None or r.get('HG_KAPANIS') is None:
            continue
        rows.append((d, [r.get(k) for _, k in FIELDS]))
    rows.sort(key=lambda x: x[0])
    out = {'d': [d for d, _ in rows]}
    for i, (key, _) in enumerate(FIELDS):
        out[key] = [v[i] for _, v in rows]
    return out


def fetch(code, start, end, opener=urlopen, sleep=time.sleep):
    """Parsed series for one code between two dates (inclusive). Retried after WAITS; the last error is raised."""
    url = f'{SOURCE}?hisse={code}&startdate={start:%d-%m-%Y}&enddate={end:%d-%m-%Y}'
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'Accept-Language': 'tr-TR,tr;q=0.9', **GZIP})
    last = None
    for attempt, wait in enumerate((0,) + WAITS):
        if wait:
            sleep(wait)
        try:
            with opener(request, timeout=60) as response:
                body = json.loads(read_all(response, 60).decode('utf-8-sig'))
            if not body.get('ok', True):
                raise ValueError(f"İş Yatırım {code}: {body.get('errorDescription') or body.get('errorCode')}")
            return parse(body.get('value'))
        except Exception as error:      # timeout, connection error, HTML instead of JSON
            last = error
    raise last


def load(path=CACHE):
    if not path.exists():
        return {}
    try:
        with gzip.open(path, 'rt', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(cache, path=CACHE):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, 'wt', encoding='utf-8') as f:
        json.dump(cache, f, separators=(',', ':'))


def history(code, start=None, end=None, cache=None, path=CACHE, now=None, opener=urlopen, sleep=time.sleep):
    """Parsed series for one code, from the cache when it covers the window and is fresh, else fetched.

    `cache` is the dict from load() (kept in memory by the caller so one run reads the file once);
    pass a dict to have it updated in place. Returns None when the source has no rows for the code."""
    start = start or date(2000, 1, 1)
    end = end or datetime.now(ISTANBUL).date()
    now = now or time.time()
    cache = load(path) if cache is None else cache
    hit = cache.get(code)
    if hit and now - hit.get('at', 0) < FRESH and hit['from'] <= (start - EPOCH).days and hit['to'] >= (end - EPOCH).days:
        return hit['s']
    lo, hi = start, end
    if hit and now - hit.get('at', 0) < FRESH:
        lo, hi = min(start, EPOCH + timedelta(days=hit['from'])), max(end, EPOCH + timedelta(days=hit['to']))
    series = fetch(code, lo, hi, opener=opener, sleep=sleep)
    if not series['d']:
        return None
    cache[code] = {'at': now, 'from': (lo - EPOCH).days, 'to': (hi - EPOCH).days, 's': series}   # the window asked for
    return series


def move(series, d):
    """İş Yatırım's own view of the move into day `d`: {'r': raw close return, 'cap': share-count ratio,
    'a': adjusted close return} against the previous trading day in the series, or None when the day or
    the day before it has no usable close."""
    if not series:
        return None
    days = series['d']
    i = next((k for k, x in enumerate(days) if x == d), None)
    if not i:
        return None
    c0, c1 = series['c'][i - 1], series['c'][i]
    if not c0 or not c1 or c0 <= 0 or c1 <= 0:
        return None
    cap0, cap1 = series['cap'][i - 1], series['cap'][i]
    a0, a1 = series['a'][i - 1], series['a'][i]
    return {'r': round(c1 / c0 - 1, 4),
            'cap': round(cap1 / cap0, 4) if cap0 and cap1 and cap0 > 0 else None,
            'a': round(a1 / a0 - 1, 4) if a0 and a1 and a0 > 0 else None}


def main():
    code = (sys.argv[1] if len(sys.argv) > 1 else 'THYAO').upper()
    start = datetime.strptime(sys.argv[2], '%Y-%m-%d').date() if len(sys.argv) > 2 else date(2000, 1, 1)
    end = datetime.strptime(sys.argv[3], '%Y-%m-%d').date() if len(sys.argv) > 3 else None
    cache = load()
    s = history(code, start, end, cache=cache)
    if not s:
        print(f'{code}: veri yok')
        return
    save(cache)
    first, last = EPOCH + timedelta(days=s['d'][0]), EPOCH + timedelta(days=s['d'][-1])
    print(f"{code}: {len(s['d'])} gün · {first} → {last} · son kapanış {s['c'][-1]} (düzeltilmiş {s['a'][-1]}) · sermaye {s['cap'][-1]:,.0f}")


if __name__ == '__main__':
    main()
