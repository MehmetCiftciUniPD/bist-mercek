"""One compact, dated EMA52 screen. Rebuild after the publish script restores chart archives."""
import gzip
import json
import math
import sys
from datetime import date, timedelta
from itertools import accumulate
from pathlib import Path

EPOCH = date(1970, 1, 1)
CACHE = Path('/tmp/mercek-daily.json.gz')
SPLIT = (date(2025, 1, 1)-EPOCH).days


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


def intraday(b, minutes, day):
    # Same anchor and auction folding as prochart.groupIntra. Up to the last official session: the delayed quotes of the running one
    # miss 5-minute bars even in large shares, so most shares would look out of date beside the few without a gap.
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
    def key(n, k):
        m = anchor + k*minutes
        return f'{EPOCH+timedelta(days=n)} {m//60:02}:{m%60:02}'
    return signal({key(n, k): c for (n, k), c in list(points.items())[-500:]})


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
            yield entry, s['d'][j], float(s['c'][j]/price-1)
            entry, selling = None, False
        elif entry is None and change and states[j-1] > 0 and next_day.get(prev) == s['d'][j] and not up[j]:
            entry, price = s['d'][j], s['c'][j]


def market(series, next_day, days):
    """Log level of the plain average of every share's daily total return: what the same days gave without a rule."""
    moves = {}
    for s in series.values():
        for i in range(1, len(s['d'])):
            if next_day.get(s['d'][i-1]) == s['d'][i] and s['v'][i]:
                moves.setdefault(s['d'][i], []).append(s['c'][i]/s['c'][i-1]-1)
    level, at = 0.0, {}
    for d in days:
        if moves.get(d):
            level += math.log1p(sum(moves[d])/len(moves[d]))
        at[d] = level
    return at


def in_period(start, end, k):
    """0: every trade, 1: closed before 2025, 2: opened from 2025."""
    return k == 0 or (end < SPLIT if k == 1 else start >= SPLIT)


def study(found):
    """All trades together against the market, [(start, end, net, market)]. The t is on monthly means: trades opened together are not independent."""
    import stats
    out = []
    for k in range(3):
        rows = [x for x in found if in_period(x[0], x[1], k)]
        months = {}
        for start, _, net, same in rows:
            months.setdefault((EPOCH+timedelta(days=start)).strftime('%Y-%m'), []).append(net-same)
        t = stats.newey_west_t([sum(v)/len(v) for _, v in sorted(months.items())], 3) if len(months) >= 12 else None
        out.append({'n': len(rows), 'from': min(months) if months else None,
                    'net': round(100*sum(x[2] for x in rows)/len(rows), 2) if rows else None,
                    'market': round(100*sum(x[3] for x in rows)/len(rows), 2) if rows else None,
                    't': round(t, 2) if t is not None else None})
    return out


def history(cache):
    """({code: {asof, periods}}, study()) of the daily rule's closed trades."""
    import dividends
    import execution
    import price_checks
    import stats
    with gzip.open(cache, 'rt') as f:
        raw = price_checks.on_market_days(json.load(f))
    days = price_checks.market_days(raw)
    if not days:
        return {}, None
    next_day = dict(zip(days, days[1:]))
    adjusted, _ = dividends.adjust_all(price_checks.repaired(raw))
    series = {c: s for c, s in price_checks.cut(adjusted).items() if all(k in s for k in ('d', 'c', 'h', 'l', 'v'))}
    level = market(series, next_day, days)
    output, found = {}, []
    cost = {scn: execution.round_trip(scn) for scn in ('low', 'base', 'high')}
    for code, s in series.items():
        if len(s['d']) < 56:
            continue
        own = [(a, b, r-cost['base'], math.exp(level[b]-level[a])-1) for a, b, r in trades(s, next_day)]
        found += own
        periods = []
        for k in range(3):
            rows = [x for x in own if in_period(x[0], x[1], k)]
            gross = sum(x[2] for x in rows)/len(rows)+cost['base'] if rows else None
            over = [x[2]-x[3] for x in rows]
            periods.append({'n': len(rows), 'w': sum(1 for x in rows if x[2] > 0),
                            'means': [round(100*(gross-c), 3) for c in cost.values()] if rows else None,
                            'over': round(100*sum(over)/len(over), 3) if rows else None,
                            't': stats.newey_west_t(over) if len(rows) >= 30 else None})
        output[code] = {'asof': str(EPOCH+timedelta(days=s['d'][-1])), 'periods': periods}
    tests = [p for a in output.values() for p in a['periods']]
    for p, q in zip(tests, stats.benjamini_hochberg([stats.p_two_sided(x['t']) for x in tests])):
        p['q'] = q
    return output, study(found)


def read(path):
    try:
        return json.loads(path.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}


def build(root, previous=None, cache=CACHE):
    """Writes flip.json. `cache` None: no trade history (site.py; the publish script writes the full file after it)."""
    data = read(root/'data.json')
    day = data['meta']['priceDate']
    n = (date.fromisoformat(day)-EPOCH).days
    before = read(previous) if previous else {}
    recent, tested = history(cache) if cache and cache.exists() else ({}, None)
    items, hist = {}, {}
    for row in data['companies']:
        c = row['c']
        record = {}
        chart = read(root/'intraday'/f'{c}.json')
        for tf, key in [(15, 'm'), (60, 'h'), (240, 'h')]:
            try:
                record[str(tf)] = intraday(chart.get(key), tf, n)
            except (KeyError, ValueError, IndexError, TypeError):
                record[str(tf)] = None
        try:
            record.update(daily(read(root/'smc'/f'{c}.json').get('bars', {}), day))
        except (ValueError, TypeError, OverflowError):
            pass
        record['filing'] = row.get('fs') or read(root/'co'/f'{c}.json').get('fs')
        items[c] = record
        candidates = [x[c] for x in (recent, before.get('history', {})) if c in x and x[c]['asof'] <= day]
        if candidates:
            hist[c] = max(candidates, key=lambda a: a['asof'])   # the new calculation on a tie
    doc = dict(day=day, items=items, history=hist, study=tested or before.get('study'))
    (root/'flip.json').write_text(json.dumps(doc, separators=(',', ':'), allow_nan=False), encoding='utf8')


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
