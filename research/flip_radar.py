"""One compact, dated EMA52 screen. Rebuild after the publish script restores chart archives."""
import gzip
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from itertools import accumulate
from pathlib import Path

EPOCH = date(1970, 1, 1)
CACHE = Path('/tmp/mercek-daily.json.gz')


def directions(closes):
    if not closes or any(not isinstance(c, (int, float)) or not math.isfinite(c) or c <= 0 for c in closes):
        return []
    e = closes[0]
    ema, states = [], []
    for i, c in enumerate(closes):
        e += (c - e) * (2 / 53)
        states.append((1 if e >= ema[-2] else -1) if i >= 2 else None)
        ema.append(e)
    return states


def signal(points):
    if len(points) < 55:
        return None
    keys = sorted(points)
    s = directions([points[k] for k in keys])
    if not s:
        return None
    i = next((i for i in range(len(s)-1, 53, -1) if s[i] != s[i-1]), None)
    return {'day': keys[-1], 'dir': s[-1], 'last': keys[i] if i else None,
            'ago': len(s)-1-i if i else None}


def daily(b, day):
    if len(b.get('d', [])) != len(b.get('c', [])):
        return {}
    cutoff = date.fromisoformat(day)
    days, weeks = {}, {}
    for n, c in zip(b.get('d', [])[-1700:], b.get('c', [])[-1700:]):
        d = EPOCH + timedelta(days=n)
        if d > cutoff:
            break
        days[d.isoformat()] = c
        friday = d + timedelta(days=4-d.weekday())
        if friday <= cutoff:
            weeks[friday.isoformat()] = c
    return {'D': signal(days), 'W': signal(weeks)}


def intraday(b, minutes, day, live, code):
    # Same anchor and auction folding as prochart.groupIntra.
    anchor = 600 if minutes == 15 else 570
    last = int((1080-anchor)/minutes + .5)-1
    if not b or len(b.get('c', [])) != 1+len(b.get('dt', [])):
        return None
    points = {}
    for t, c in zip(accumulate(b['dt'], initial=b['t0']//60+180), b['c']):
        n, m = divmod(t, 1440)
        if n > day:
            break
        points[n, min(last, max(0, (m-anchor)//minutes))] = c
    # Extend only a series ending on the previous official session, only with complete 5m groups.
    info = live.get('bars', {}).get(code) or {}
    count = info.get('count') or 0
    base = (EPOCH + timedelta(days=day)).isoformat()
    if count and points and max(points)[0] == day and live.get('base') == base and info['day'] > base:
        ticks = live['prices'][code]['s'][-count:]
        now = datetime.fromisoformat(live['fetchedAt']).astimezone(IST) - timedelta(minutes=15)
        session = date.fromisoformat(info['day'])
        until = 1440 if session < now.date() else (now.hour*60+now.minute if session == now.date() else 0)
        prices = {int(h[:2])*60+int(h[3:]): c for h, c, *_ in ticks}
        for k in range(last+1):
            start = max(600, anchor+k*minutes)
            end = 1080 if k == last else anchor+(k+1)*minutes
            if end > until or not all(i in prices for i in range(start, end, 5)):
                break
            points[(session-EPOCH).days, k] = prices[end-5]
    def key(n, k):
        m = anchor + k*minutes
        return f'{EPOCH+timedelta(days=n)} {m//60:02}:{m%60:02}'
    return signal({key(n, k): c for (n, k), c in list(points.items())[-500:]})


IST = timezone(timedelta(hours=3))


def trades(s, next_day):
    import execution
    up, down = execution.limit_locks(s['c'], s['h'], s['l'])
    states = directions(s['c'])
    entry = None
    selling = False
    for j in range(55, len(states)):
        prev = s['d'][j-1]
        change = states[j-1] != states[j-2]
        if entry is not None and change and states[j-1] < 0:
            selling = True
        if not (s['v'][j] and s['v'][j] > 0):
            continue
        if selling and not down[j]:
            yield entry, s['d'][j], s['c'][j]/price-1
            entry, selling = None, False
        elif entry is None and change and states[j-1] > 0 and next_day.get(prev) == s['d'][j] and not up[j]:
            entry, price = s['d'][j], s['c'][j]


def history(cache):
    import dividends
    import execution
    import price_checks
    import stats
    with gzip.open(cache, 'rt') as f:
        raw = price_checks.on_market_days(json.load(f))
    days = price_checks.market_days(raw)
    if not days:
        return {}
    next_day = dict(zip(days, days[1:]))
    adjusted, _ = dividends.adjust_all(price_checks.repaired(raw))
    output = {}
    split = (date(2025, 1, 1)-EPOCH).days
    for code, s in price_checks.cut(adjusted).items():
        if not all(k in s for k in ('d', 'c', 'h', 'l', 'v', 'divs')) or len(s['d']) < 56:
            continue
        pairs = list(trades(s, next_day))
        periods = []
        for gross in ([r for _, _, r in pairs], [r for _, end, r in pairs if end < split],
                      [r for start, _, r in pairs if start >= split]):
            net = [r-execution.round_trip() for r in gross]
            periods.append({'n': len(net), 'w': sum(r > 0 for r in net),
                            'means': [round(100*(sum(gross)/len(gross)-execution.round_trip(scn)), 3)
                                      for scn in ('low', 'base', 'high')] if gross else None,
                            't': stats.newey_west_t(net) if len(net) >= 30 else None})
        output[code] = {'asof': str(EPOCH+timedelta(days=s['d'][-1])), 'periods': periods}
    tests = [p for a in output.values() for p in a['periods']]
    for p, q in zip(tests, stats.benjamini_hochberg([stats.p_two_sided(x['t']) for x in tests])):
        p['q'] = q
    return output


def read(path):
    try:
        return json.loads(path.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}


def build(root, previous=None):
    data = read(root/'data.json')
    day = data['meta']['priceDate']
    live = read(root/'live.json')
    n = (date.fromisoformat(day)-EPOCH).days
    prior = read(previous).get('history', {}) if previous else {}
    recent = history(CACHE) if CACHE.exists() else {}
    items, hist = {}, {}
    for row in data['companies']:
        c = row['c']
        record = {}
        chart = read(root/'intraday'/f'{c}.json')
        for tf, key in [(15, 'm'), (60, 'h'), (240, 'h')]:
            try:
                record[str(tf)] = intraday(chart.get(key), tf, n, live, c)
            except (KeyError, ValueError, IndexError, TypeError):
                record[str(tf)] = None
        try:
            record.update(daily(read(root/'smc'/f'{c}.json').get('bars', {}), day))
        except (ValueError, TypeError, OverflowError):
            pass
        record['filing'] = row.get('fs') or read(root/'co'/f'{c}.json').get('fs')
        items[c] = record
        candidates = [x[c] for x in (prior, recent) if c in x and x[c]['asof'] <= day]
        if candidates:
            hist[c] = max(candidates, key=lambda a: a['asof'])
    doc = dict(day=day, items=items, history=hist)
    (root/'flip.json').write_text(json.dumps(doc, separators=(',', ':'), allow_nan=False), encoding='utf8')


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
