"""Price-series checks: daily moves that the exchange's price limit cannot explain.

Borsa İstanbul's daily price limit is ±10% of the base price; on an ex-dividend day the base is the
previous close minus the cash dividend (the exchange's reference price), so the limit is tested
against that base. A larger move in the daily cache (daily-prices.py, Yahoo) is classified:
  gap            the share had no close on one or more market days in between, or the market
                 itself was closed for days (February 2023): a multi-day move, kept as is
  split_day      Yahoo records a split that day but the series still jumps (wrong ratio or date)
  capital_event  a KAP capital-increase notice (bonus or rights issue) in the 20 days before
  unexplained    none of the above and at least ±25%: an unadjusted corporate action or a data error
  stale          none of the above and below ±25%: two limit days fit (at most about ±21%); such
                 moves cluster on whole-market days (a stale Yahoo close the day before), so the
                 return over a longer window is still right; recorded, not flagged
Every flagged move then gets a second opinion from İş Yatırım's official daily series (isyatirim.py,
HisseTekil: raw close and SERMAYE on the day and the day before):
  capital_event  the share count changed by more than 1%: a bonus issue, rights issue or reverse
                 split that Yahoo did not record (POLHO 2025-09-16: count x0.201, price +319%)
  source_error   the raw close moved within the limit: the jump is a Yahoo bad print and the
                 share's real series is fine (TRHOL 2025-01-10: Yahoo +10124%, İş Yatırım +2.24%)
  unexplained    İş Yatırım shows the move too and the share count did not change
A stale move is asked too: when the traded close over Yahoo's close differs before and after it (scale_change), Yahoo
divided the closes from that day on by a coming rights or bonus issue and left the older ones (SKBNK 2026-10-19: -24.6%
against -3.1% on the exchange; the issue was on 22 October). It is then a source_error. Until 2026-12-31 13 of 107
such moves passed as two limit days.
Changes of Yahoo's scale that stayed inside the limit come from price-scale.py ('x', add_hidden()).
`split_day`, `capital_event`, `unexplained` and `source_error` are flagged. Studies that read the daily cache call clean() (or
repaired(), dividends.adjust_all() and cut()): the closes before a flagged day are put on the later scale with the exchange's
adjusted return, and a share starts at the last flagged day that could not be put right, never before the day from which the
repaired series agrees with İş Yatırım's adjusted closes ('from'). Until 2026-12-31 every flagged share was cut at its last
flag (55,000 share-days of 74 shares). Writes data/price-anomalies.json (with the data contract).
The site's weekly series (price-history.json) is checked against the same flags with
weekly_break(): numbers shown on the site (one-year return, 52-week high, return tables, the
strategy builder, the comparison chart) never use a window that spans a confirmed break.

Run after daily-prices.py: python research/price_checks.py
"""
import gzip
import json
import sys
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median

import contract
import isyatirim

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
DAILY = Path('/tmp/mercek-daily.json.gz')
OUT = DATA / 'price-anomalies.json'
SCALE = DATA / 'price-scale.json'
METHOD = 'price-checks@6'
LIMIT = 0.105            # 10% limit plus rounding of the base price
MARKET_MIN = 100         # a market day has closes for at least this many shares
EVENT_DAYS = 20
BREAK = 0.25           # beyond two limit days (1.1 x 1.1 - 1 = 21%)
FLAG = ('split_day', 'capital_event', 'unexplained', 'source_error')
SCALE_STEP = 0.025       # a change of traded / Yahoo close below this is rounding
MAX_STEPS = 12
AGREE = 0.05             # a repaired series further than this from the official adjusted closes is not used
STALE_DAYS = 3
CAP_STEP = 0.01          # a share-count change above 1% is a capital event
WORKERS = 8              # İş Yatırım requests in flight (one per flagged share; ~6 s each)
EPOCH = date(1970, 1, 1)
ISTANBUL = timezone(timedelta(hours=3))


def market_days(series):
    count = {}
    for s in series.values():
        for d in s['d']:
            count[d] = count.get(d, 0) + 1
    return sorted(d for d, n in count.items() if n >= MARKET_MIN)


def on_market_days(series):
    """Series dict with bars kept only on market days. A cache fetched while Yahoo has the newest session for a
    handful of shares only would otherwise give the backtests a near-empty last session, on which every other
    share has no trade (its buys read as rejected, its sells as unsold)."""
    days = set(market_days(series))
    out = {}
    for code, s in series.items():
        keep = [i for i, d in enumerate(s['d']) if d in days]
        if len(keep) == len(s['d']):
            out[code] = s
            continue
        out[code] = {key: ([v[i] for i in keep] if isinstance(v, list) and len(v) == len(s['d']) and key not in ('splits', 'divs') else v)
                     for key, v in s.items()}
    return out


def capital_events(events):
    """code -> sorted day numbers of KAP capital-increase notices (market-events.json kind 'capital')."""
    out = {}
    for e in events.values():
        if e.get('kind') != 'capital':
            continue
        try:
            day = (date.fromisoformat(e['date'][:10]) - EPOCH).days
        except (KeyError, ValueError):
            continue
        for c in e.get('codes', []):
            out.setdefault(c, []).append(day)
    return {c: sorted(v) for c, v in out.items()}


def classify(series, events):
    """{code: [{'d': day, 'r': return, 'kind': ...}]} for every move beyond the limit."""
    cal = market_days(series)
    pos = {d: i for i, d in enumerate(cal)}
    cap = capital_events(events)
    out = {}
    for code, s in series.items():
        d, c = s['d'], s['c']
        split_days = {sp[0] for sp in s.get('splits') or []}
        divs = {dv[0]: dv[1] for dv in s.get('divs') or [] if dv[1] > 0}
        for i in range(1, len(c)):
            if not (c[i - 1] and c[i]) or c[i - 1] <= 0 or c[i] <= 0:
                continue
            r = c[i] / c[i - 1] - 1
            base = c[i - 1] - divs.get(d[i], 0.0)      # ex-dividend day: reference price is the base
            if abs(c[i] / (base if base > 0 else c[i - 1]) - 1) <= LIMIT:
                continue
            a, b = pos.get(d[i - 1]), pos.get(d[i])
            skipped = (b - a - 1) if a is not None and b is not None else None
            if (skipped is not None and skipped > 0) or d[i] - d[i - 1] > 4:
                kind = 'gap'
            elif d[i] in split_days:
                kind = 'split_day'
            elif any(0 <= d[i] - e <= EVENT_DAYS for e in cap.get(code, [])):
                kind = 'capital_event'
            else:
                kind = 'unexplained' if abs(r) >= BREAK else 'stale'
            out.setdefault(code, []).append({'d': d[i], 'r': round(r, 4), 'kind': kind})
    return out


def scale_change(yahoo, official, day, near=3):
    """Traded close / Yahoo's close before `day` over the same from `day` on, each the median of up to `near` common days
    (one late or wrong close changes nothing); None without common days on both sides."""
    traded = {d: c for d, c in zip(official['d'], official['c']) if c and c > 0}
    ratio = [(d, traded[d] / c) for d, c in zip(yahoo['d'], yahoo['c']) if c and c > 0 and d in traded]
    before, after = [x for d, x in ratio if d < day][-near:], [x for d, x in ratio if d >= day][:near]
    return median(before) / median(after) if before and after else None


def official_ratio(series, official):
    """[(day, official adjusted close / the series' close)] on common days."""
    adjusted = {d: a for d, a in zip(official['d'], official['a']) if a and a > 0}
    return [(d, adjusted[d] / c) for d, c in zip(series['d'], series['c']) if c and c > 0 and d in adjusted]


def wrong_closes(series, official, m):
    """[[day, official / Yahoo close, Yahoo's return into the day(, its return over the week)], ...]: the days on which Yahoo's
    close is not the exchange's although its scale (`m`, price-scale.py) did not change. On eleven days of 2022-2025 Yahoo has an
    earlier price of the session as the close of hundreds of shares: on 2023-01-05 BIST 100 fell 7.4% on Yahoo and at the exchange,
    Yahoo's shares 3.7%; others stood still for weeks (KSTUR, RUZYE, SKYLP). Counted above 1% (and İş Yatırım's two decimals), when
    Yahoo is back on the official close afterwards and the official closes of those days moved within the limit. The last value is there on
    the last session of a week only, for the weekly series. Two errors of İş Yatırım's own table are left out: a day with no traded value there
    (it repeats the close before: MNDTR 2022-11-02), and the next session's base price instead of the close, which is the close less
    the dividend paid off that day (TOASO 2026-03-19: 290.25 for 310.25)."""
    c, traded = dict(zip(series['d'], series['c'])), dict(zip(official['d'], official['c']))
    real = official.get('a') or official['c']
    moved = {official['d'][k]: real[k] / real[k - 1] - 1 for k in range(1, len(real)) if real[k] and real[k - 1]}
    days, starts = [d for d in series['d'] if traded.get(d) and c[d]], [x[0] for x in m]
    if not days or len(m) > MAX_STEPS:
        return []
    at = [max(0, bisect_right(starts, d) - 1) for d in days]
    off = [traded[d] / (c[d] * m[k][1]) for d, k in zip(days, at)]
    bad = [abs(x - 1) > 0.01 + 0.006 / traded[d] for d, x in zip(days, off)]
    prev, after = dict(zip(series['d'][1:], series['d'])), dict(zip(series['d'], series['d'][1:]))
    idle = {d for d, v in zip(official['d'], official['v']) if not v} if official.get('v') else set()
    paid = lambda d: sum(a for x, a in series.get('divs') or [] if d < x <= after.get(d, d))
    week = lambda d: (d + 3) // 7
    out, i = [], 0
    while i < len(days):
        if not bad[i]:
            i += 1
            continue
        j = i
        while j < len(days) and bad[j]:
            j += 1
        if j < len(days) and at[max(0, i - 1)] == at[j] and all(abs(moved.get(d, 0)) <= LIMIT for d in days[i:j + 1]):
            for k in range(i, j):
                d = days[k]
                if d in idle or paid(d) and abs(off[k] - 1 + paid(d) / c[d]) <= 0.003:
                    continue
                p, w = prev.get(d), next((x for x in reversed(days[:k]) if week(x) < week(d)), None)
                last = k + 1 == len(days) or week(days[k + 1]) > week(d)
                out.append([d, round(off[k], 6), round(c[d] / c[p] - 1, 5) if p and c[p] else None, *([round(c[d] / c[w] - 1, 5)] if last and w else [])])
        i = j
    return out


def righted(series, scale=None):
    """Daily series with the closes Yahoo has wrong (price-scale.json 'z', wrong_closes()) replaced by the exchange's, before
    anything else is done with them; the day's high and low are widened to hold the close. A day on which Yahoo no longer
    shows the wrong move is left alone."""
    scale = scale or SCALE
    out = dict(series)
    for code, v in (json.loads(scale.read_text())['companies'] if scale.exists() else {}).items():
        s = series.get(code)
        if s and v.get('z') and s['d']:
            keys = [k for k in 'cohl' if k in s]
            rows = right_rows([(d, *(s[k][i] for k in keys)) for i, d in enumerate(s['d'])], v['z'], close=1 + keys.index('c'),
                              high=1 + keys.index('h') if 'h' in keys else None, low=1 + keys.index('l') if 'l' in keys else None)
            out[code] = {**s, **{k: [r[1 + n] for r in rows] for n, k in enumerate(keys)}}
    return out


def right_rows(rows, wrong, close=4, high=2, low=3):
    """righted() for one share's bars [(day, open, high, low, close, ...)]."""
    at, out = {r[0]: i for i, r in enumerate(rows)}, list(rows)
    for day, factor, r, *_ in wrong:
        i = at.get(day)
        if not i or r is None or not rows[i][close] or not rows[i - 1][close] or abs(rows[i][close] / rows[i - 1][close] - 1 - r) > 0.005:
            continue
        row = list(rows[i])
        row[close] = row[close] * factor
        if high is not None and row[high] is not None:
            row[high] = max(row[high], row[close])
        if low is not None and row[low] is not None:
            row[low] = min(row[low], row[close])
        out[i] = tuple(row)
    return out


def right_weeks(points, wrong):
    """righted() for Yahoo's weekly closes [(day, close), ...]: the weeks whose last session has a wrong close."""
    fix = {(w[0] + 3) // 7: (w[1], w[3]) for w in wrong if len(w) > 3}
    out = list(points)
    for i in range(1, len(points)):
        factor, r = fix.get((points[i][0] + 3) // 7, (None, None))
        if factor and abs(points[i][1] / points[i - 1][1] - 1 - r) <= 0.005:
            out[i] = (points[i][0], round(points[i][1] * factor, 2 if points[i][1] >= 10 else 4))
    return out


def load_wrong(scale=None):
    """{code: wrong closes} of price-scale.json."""
    scale = scale or SCALE
    return {c: v['z'] for c, v in json.loads(scale.read_text())['companies'].items() if v.get('z')} if scale.exists() else {}


def hidden_steps(series, official, days):
    """[[day, the series' return, the official adjusted return, the traded return], ...] for the `days` on which Yahoo's scale
    changed (price-scale.py) by more or less than the exchange's own adjustment: half-applied rights issues whose false
    move stayed inside the daily limit (AKYHO 2024-08-28: Yahoo -8.3%, the exchange +9.9%). `series` is dividend-adjusted.
    The step must last (median of 5 days on each side) and be the day's own move, not a stale close of the day before."""
    ratio, at, out = official_ratio(series, official), {d: i for i, d in enumerate(series['d'])}, []
    for day in days:
        i, seen = at.get(day), isyatirim.move(official, day)
        before, after = [x for d, x in ratio if d < day][-5:], [x for d, x in ratio if d >= day][:5]
        if not i or not seen or seen['a'] is None or min(len(before), len(after)) < 3:
            continue
        r = float(series['c'][i] / series['c'][i - 1] - 1)
        if r == 0:      # Yahoo's close stood still (KGYO, KSTUR): no price that day, not another scale
            continue
        step, own = median(before) / median(after), (1 + r) / (1 + seen['a'])
        if abs(step - 1) > AGREE and abs(own / step - 1) <= SCALE_STEP:
            out.append([day, round(r, 4), round(seen['a'], 4), round(seen['r'], 4)])
    return out


def official_yields(series, official):
    """[[ex-dividend bar, dividend / the close before], ...] by the exchange's own adjustment, where Yahoo's share of the close
    differs from it by a tenth and 0.3 points or more. `series` is already on one scale; days on which the share count changed
    too are left out, and so are dividends İş Yatırım has on another day."""
    at, days, out = {d: i for i, d in enumerate(official['d'])}, series['d'], []
    paid = {}
    for day, amount in series.get('divs') or []:
        i = next((k for k, d in enumerate(days) if d >= day), 0)
        if i and series['c'][i - 1]:
            paid[i] = paid.get(i, 0.0) + amount / series['c'][i - 1]
    for i, y in sorted(paid.items()):
        k = at.get(days[i])
        if not k or not all(official[key][x] for key in 'ca' for x in (k - 1, k)):
            continue
        a, b = official['cap'][k - 1], official['cap'][k]
        real = 1 - (official['a'][k - 1] / official['c'][k - 1]) / (official['a'][k] / official['c'][k])
        if a and b and abs(b / a - 1) <= CAP_STEP and 0.0005 < real < 0.3 and abs(real - y) > max(0.003, 0.1 * y):
            out.append([days[i], round(real, 5)])
    return out


def add_hidden(anomalies, series, scales):
    """The hidden steps stored in price-scale.json ('x') as flagged moves, where Yahoo's series still shows them. A move of
    the same day that was taken for two limit days becomes one of them."""
    for code, v in scales.items():
        s = series.get(code)
        for day, r, adj, traded in v.get('x') or []:
            i = s['d'].index(day) if s and day in s['d'] else 0
            if not i or not s['c'][i - 1] or abs(s['c'][i] / s['c'][i - 1] - 1 - r) > 0.01:
                continue
            moves = anomalies.setdefault(code, [])
            if any(m['d'] == day and m['kind'] in FLAG for m in moves):
                continue
            kind = 'source_error' if abs(traded) <= LIMIT else 'capital_event'
            moves[:] = sorted([m for m in moves if m['d'] != day] + [{'d': day, 'r': r, 'kind': kind, 'isy': traded, 'adj': adj, 'hidden': True}], key=lambda m: m['d'])
    return anomalies


def agrees_from(series, official):
    """First day from which the series runs with İş Yatırım's adjusted closes, or None when it does throughout. Days off by
    more than AGREE count only from the fourth in a row on: a late Yahoo close is off for a day or two."""
    ratio = official_ratio(series, official)
    if len(ratio) < 20:
        return None
    level = median(x for _, x in ratio[-20:])
    off = 0
    for k in range(len(ratio) - 1, -1, -1):
        off = off + 1 if abs(ratio[k][1] / level - 1) > AGREE else 0
        if off > STALE_DAYS:
            return ratio[k + off][0] if k + off < len(ratio) else series['d'][-1]
    return None


def cross_check(anomalies, history=None, limit=LIMIT, workers=WORKERS, series=None):
    """Second opinion from İş Yatırım's official daily series (isyatirim.py) for every flagged move.

    For each flagged move the raw close and the share count (SERMAYE) of İş Yatırım are read on the
    move day and the trading day before it: a share-count change above 1% makes it a capital_event
    (with 'cap', the count ratio); a raw close move within the limit makes it a source_error (a Yahoo
    bad print); otherwise the kind stays as classified. 'isy' records İş Yatırım's own return.
    `history(code, start, end)` returns an isyatirim series or None; by default the cached fetcher is
    used. With Yahoo's daily `series`, stale moves are asked too and become a source_error when Yahoo's scale changed
    there (scale_change). A move that cannot be looked up (no data, network error) keeps its kind. Returns
    (anomalies, checked), checked being the number of moves looked at."""
    if history is None:
        cache = isyatirim.load()
        history = lambda code, start, end: isyatirim.history(code, start, end, cache=cache)
        save = lambda: isyatirim.save(cache)
    else:
        save = None
    out = {code: [dict(m) for m in items] for code, items in anomalies.items()}
    windows = {}
    for code, moves in out.items():
        days = [m['d'] for m in moves if m['kind'] in FLAG or (m['kind'] == 'stale' and code in (series or {}))]
        if days:
            windows[code] = (EPOCH + timedelta(days=min(days) - 10), EPOCH + timedelta(days=max(days) + 7))

    def look(code):
        try:
            return history(code, *windows[code])
        except Exception as error:      # one share's timeout does not lose the others
            print(f'{code}: İş Yatırım okunamadı ({error})', file=sys.stderr)
            return None

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        official = dict(zip(windows, pool.map(look, windows)))
    checked = 0
    for code, moves in out.items():
        for m in moves:
            if m['kind'] == 'stale' and official.get(code) and code in (series or {}):
                seen, scale = isyatirim.move(official[code], m['d']), scale_change(series[code], official[code], m['d'])
                if seen and scale and abs(scale - 1) > SCALE_STEP and abs(seen['r']) <= limit:
                    m['kind'], m['isy'], m['scale'] = 'source_error', seen['r'], round(scale, 4)
                    if seen['a'] is not None:
                        m['adj'] = seen['a']
                    checked += 1
                continue
            if m['kind'] not in FLAG:
                continue
            seen = isyatirim.move(official.get(code), m['d'])
            if seen is None:
                continue
            checked += 1
            m['isy'] = seen['r']
            if seen['a'] is not None:
                m['adj'] = seen['a']      # with rights and bonus issues taken out
            if seen['cap'] is not None and abs(seen['cap'] - 1) > CAP_STEP:
                m['kind'], m['cap'] = 'capital_event', seen['cap']
            elif abs(seen['r']) <= limit:
                m['kind'] = 'source_error'
    if save:
        save()
    return out, checked


def flagged(anomalies):
    """{code: last flagged day} for the kinds in FLAG."""
    last = {}
    for code, items in anomalies.items():
        days = [x['d'] for x in items if x['kind'] in FLAG]
        if days:
            last[code] = max(days)
    return last


def load_flags(path=OUT):
    """{code: every flagged day, oldest first} of price-anomalies.json ({} without the file)."""
    if not path.exists():
        return {}
    out = {}
    for code, v in json.loads(path.read_text()).get('companies', {}).items():
        days = {m['d'] for m in v.get('moves', []) if m['kind'] in FLAG}
        if v.get('since') is not None:
            days.add(v['since'])
        if days:
            out[code] = sorted(days)
    return out


def weekly_breaks(series, moves, confirm=0.2):
    """Every flagged daily move that also shows in a weekly series {d, c}, newest first.

    A flagged daily move (split day, capital event or unexplained jump) is a break in the weekly
    series when the weekly return across it has the same sign and is at least `confirm` in size;
    otherwise the weekly source is already adjusted or the daily bar was wrong. Each break is
    {'d': first weekly close after the move, 'r': weekly return across it, 'k': kind}. A return
    from a weekly close before 'd' to a later one spans the break and is not a real return."""
    d, c = series.get('d') or [], series.get('c') or []
    out = []
    for m in sorted((m for m in moves if m['kind'] in FLAG), key=lambda m: m['d'], reverse=True):
        i = next((k for k, x in enumerate(d) if x >= m['d']), None)
        if not i or not c[i - 1] or not c[i] or any(b[0] == d[i] for b in series.get('brg') or []):
            continue   # bridged weeks are no break
        r = c[i] / c[i - 1] - 1
        small = m.get('hidden') and confirm < 0.2      # a bridge must agree with the official closes anyway
        if (small or abs(r) >= confirm and (r > 0) == (m['r'] > 0)) and all(b['d'] != d[i] for b in out):
            out.append({'d': d[i], 'r': round(r, 4), 'k': m['kind']})
    return out


def rescaled(rows, moves):
    """Daily bars [(day, open, high, low, close, ...)] with the prices before each flagged move put on the scale after it:
    x (1 + Yahoo's move) / (1 + the official adjusted move, 'adj'). Only where the bars still show that move (Yahoo may
    have repaired it since) and the correction is above rounding. Returns (rows, [[day, factor], ...])."""
    done = []
    at = {r[0]: i for i, r in enumerate(rows)}
    for m in moves:
        i = at.get(m['d'])
        if m['kind'] not in FLAG or m.get('adj') is None or not i or abs(rows[i][4] / rows[i - 1][4] - 1 - m['r']) > 0.01:
            continue
        f = (1 + m['r']) / (1 + m['adj'])
        if abs(f - 1) <= SCALE_STEP:
            continue
        rows = [(r[0], *(round(x * f, 4) for x in r[1:5]), *r[5:]) if k < i else r for k, r in enumerate(rows)]
        done.append([m['d'], round(f, 6)])
    return rows, done


def real_move(m):
    """What a flagged day really was, or None: the exchange's adjusted return ('adj', rights and bonus issues taken out) when
    it is within the daily limit; without it the traded return of a Yahoo bad print, whose share count did not change."""
    if m.get('adj') is not None:
        return m['adj'] if abs(m['adj']) <= LIMIT else None
    return m.get('isy') if m['kind'] == 'source_error' else None


def bridge(series, moves, confirm=0.2):
    """The weekly series with every week bridged that breaks only through days the exchange explains (real_move()).

    On such a day İş Yatırım's adjusted close moved within the limit, so the whole jump beyond that move is
    an error of scale in Yahoo's earlier (split-adjusted) closes: a rights or bonus issue that Yahoo applied some
    days before the real ex-date, in part, or not at all (BUCIM 2026-12-10). Every close before that week is multiplied by
    (1 + Yahoo's move) / (1 + the real move); no price is made up. A week that holds a flagged move without
    one stays a break. Bridged weeks are recorded in 'brg'
    [[week, factor]] and never bridged twice. price-history.py keeps a bridge only when bridge_agrees()."""
    d = series.get('d') or []
    done = [list(x) for x in series.get('brg') or []]
    c = list(series.get('c') or [])
    for b in weekly_breaks(series, moves, confirm):
        i = d.index(b['d'])
        week = [m for m in moves if m['kind'] in FLAG and d[i - 1] < m['d'] <= d[i]]
        if any(x[0] == b['d'] for x in done) or not week or any(real_move(m) is None for m in week):
            continue
        f = 1.0
        for m in week:
            f *= (1 + m['r']) / (1 + real_move(m))
        c = [round(v * f, 4) if k < i and v is not None else v for k, v in enumerate(c)]
        done.append([b['d'], round(f, 6)])
    return {**series, 'c': c, 'brg': sorted(done)} if len(done) > len(series.get('brg') or []) else series


def bridge_agrees(series, week, official, before=3, after=4, tolerance=0.03):
    """True when the bridged series' return from `before` weeks before the bridged week to `after` weeks after it is
    within `tolerance` of the return of İş Yatırım's adjusted closes (isyatirim.py, 'a') over the same days. The window
    is wide enough to hold the real ex-date, so a wrong factor or a second unadjusted event in it shows. Checked on
    2026-12-22 over 53 bridges: 47 agree; the other 6 stay breaks."""
    d, c = series['d'], series['c']
    if not official or week not in d:
        return False
    i = d.index(week)
    j, k = max(0, i - before), min(len(d) - 1, i + after)
    at = lambda day: next((a for x, a in zip(reversed(official['d']), reversed(official['a'])) if x <= day and a), None)
    a0, a1 = at(d[j]), at(d[k])
    return bool(j < k and a0 and a1 and c[j] and abs(c[k] / c[j] - a1 / a0) <= tolerance)


def load_moves(path=OUT):
    """{code: flagged and other moves} of price-anomalies.json ({} without the file)."""
    return {c: v.get('moves', []) for c, v in json.loads(path.read_text()).get('companies', {}).items()} if path.exists() else {}


def daily_moves(path=None, scale=None):
    """load_moves() for rescaled(), without the shares whose Yahoo series changed its scale more than MAX_STEPS times
    against the traded price: such a series is wrong throughout (KGYO, DUNYH), not half-adjusted once. Nor the moves up to
    the day the repaired series starts to agree with the exchange ('from'): RUZYE's jump of 2025-05-13 ended six weeks of a
    frozen Yahoo close and is no error of scale."""
    path, scale = path or OUT, scale or SCALE
    steps = json.loads(scale.read_text())['companies'] if scale.exists() else {}
    since = agreed(path)
    return {c: [x for x in m if x['d'] > since.get(c, 0)] for c, m in load_moves(path).items() if len((steps.get(c) or {}).get('m') or []) <= MAX_STEPS}


def agreed(path=OUT):
    """{code: first day the repaired daily series agrees with the official adjusted closes}, only for shares it does not agree
    for throughout."""
    return {c: v['from'] for c, v in json.loads(path.read_text()).get('companies', {}).items() if v.get('from')} if path.exists() else {}


def mended(series, moves):
    """The daily series with every flagged move the exchange explains put right, so trim() need not cut the years before it:
    c, o, h and l before the day x (1 + the series' move) / (1 + the official adjusted return, 'adj'). `craw`, the close
    behind traded value and market cap, stays as Yahoo gives it (price-scale.json is measured on it). The days go to 'brg'
    [[day, factor]]. Left as they are, and so cut: a move whose official return is itself beyond the daily limit, one the
    series does not show (Yahoo repaired it, or a dividend fell on that day), and shares left out of `moves` (daily_moves())."""
    out = {}
    for code, s in series.items():
        out[code], done, factor = s, [], [1.0] * len(s['d'])
        at = {d: i for i, d in enumerate(s['d'])}
        for m in moves.get(code, []):
            i, adj = at.get(m['d']), m.get('adj')
            if m['kind'] not in FLAG or adj is None or abs(adj) > LIMIT or not i or not s['c'][i - 1] \
                    or abs(s['c'][i] / s['c'][i - 1] - 1 - m['r']) > 0.01:
                continue
            if any(d > s['d'][i - 1] and d <= m['d'] for d, _ in s.get('divs') or []):      # dividends.adjust() would take it off again
                continue
            f = (1 + m['r']) / (1 + adj)
            factor = [x * f if k < i else x for k, x in enumerate(factor)]
            done.append([m['d'], round(f, 6)])
        if done:
            out[code] = {**s, 'craw': s.get('craw', s['c']), 'brg': done,
                         **{k: [x * f for x, f in zip(s[k], factor)] for k in 'cohl' if k in s}}
    return out


def repaired(series, scale=None):
    """Yahoo's daily series put right before anything is computed from them, dividends included: closes that are not the
    exchange's (righted()), the flagged moves the exchange explains (mended()), and the dividends whose share of the close is not the exchange's own (price-scale.json 'y': TUPRS
    2023-09-29 and ULUFA, amounts Yahoo did not divide with a later split). Yahoo's amounts stand on its last scale, so the
    closes have to be put right first: CCOLA's dividends before 2024 were a tenth of their real share of the close."""
    scale = scale or SCALE
    out = mended(righted(series, scale), daily_moves(scale=scale))
    for code, v in (json.loads(scale.read_text())['companies'] if scale.exists() else {}).items():
        s = out.get(code)
        if not s or not v.get('y') or not s.get('divs'):
            continue
        real, divs = dict(map(tuple, v['y'])), []
        for day, amount in s['divs']:
            i = next((k for k, d in enumerate(s['d']) if d >= day), 0)
            bar = s['d'][i] if i else None
            if bar in real:             # the share of the whole day: two payments on one day count once
                amount, real[bar] = (real[bar] or 0) * s['c'][i - 1], None
            divs.append([day, amount])
        out[code] = {**s, 'divs': divs}
    return out


def cut(series):
    """Each flagged share from its last move that could not be put right, and from the first day its repaired series agrees
    with the exchange's adjusted closes."""
    flags = load_flags()
    for code, day in agreed().items():
        flags[code] = sorted({*flags.get(code, []), day})
    return trim(series, flags)


def clean(series):
    """Daily series as every study reads them. With dividends: cut(dividends.adjust_all(repaired(series))[0])."""
    return cut(repaired(series))


def weekly_break(series, moves, confirm=0.2):
    """The newest break of weekly_breaks(), or None."""
    found = weekly_breaks(series, moves, confirm)
    return found[0] if found else None


def adjusted_splits(series, splits, breaks):
    """Recorded splits [[day, ratio]] that the weekly series is adjusted for: every split except
    one inside a break week (the series still jumps there, so its prices are already the traded
    ones). A bridged week counts with the inverse of its factor, in place of a recorded split there. Multiplying a weekly close by the ratios of later adjusted splits gives the price as
    traded that week, which is what a ledger of actual buys and bonus shares needs."""
    d = series.get('d') or []
    out = []
    for day, ratio in splits or []:
        if not ratio or ratio <= 0 or ratio == 1:
            continue
        i = next((k for k, x in enumerate(d) if x >= day), None)
        if i is not None and (any(b['d'] == d[i] for b in breaks) or any(b[0] == d[i] for b in series.get('brg') or [])):
            continue
        out.append([day, ratio])
    # Yahoo sometimes divides the closes from a day before the split it records (CCOLA 2024: closes from 1 August, split
    # 13 August; ADEL: January, split September). The bridge then divided the older closes by that same split: one event.
    bridges = [[day, round(1 / f, 4)] for day, f in series.get('brg') or []
               if not any(d > day and abs(ratio * f - 1) < 0.02 for d, ratio in out)]
    return sorted(out + bridges)


def traded_scale(series, multiplier, fetched):
    """[[first bar day, factor], ...]: weekly close x factor = the price really traded that week; None when it is 1 throughout.

    `multiplier(day)` is traded close / Yahoo's daily close (point_in_time.Shares.multiplier: price-scale.json, which also
    knows the rights issues Yahoo does not record). The weekly file stands on the scale of the day it was `fetched`, so an
    event after it cancels out; closes before a bridged week also carry that bridge's factor (bridge())."""
    base = multiplier(fetched)
    out = []
    for d in series.get('d') or []:
        f = multiplier(d) / base
        for week, factor in series.get('brg') or []:
            if d < week:
                f /= factor
        if not out or abs(f / out[-1][1] - 1) > 0.005:
            out.append([d, round(f, 5)])
    return out if any(abs(f - 1) > 0.005 for _, f in out) else None


def trim(series, flags):
    """Series dict with each flagged share starting at its last flagged day that is not bridged (that day's close
    is kept as the first point, so the move into it is not a return). Unflagged shares are unchanged.

    `flags` is load_flags(): every flagged day of a share (a single day is accepted too). A flagged day is bridged
    when the first close at or after it is a week in the series' own 'brg' (bridge(): Yahoo's scale error corrected
    with the official return). Every flag counts, not only the last: a share whose last flag is bridged but which
    has an older, unbridged one (FENER 2024-12, HEKTS 2022-10) still starts at that one. Daily series carry no
    'brg' and are cut at the last flag."""
    out = {}
    for code, s in series.items():
        days = flags.get(code)
        days = [] if days is None else [days] if isinstance(days, (int, float)) else days
        bridged = {b[0] for b in s.get('brg') or []}
        k = 0
        for since in days:
            i = next((i for i, d in enumerate(s['d']) if d >= since), len(s['d']))
            if i == len(s['d']) or s['d'][i] not in bridged:
                k = max(k, i)
        out[code] = s if not k else {key: (v[k:] if isinstance(v, list) and len(v) == len(s['d']) and key not in ('splits', 'divs', 'brg') else v)
                                     for key, v in s.items()}
    return out


def agreement(series, anomalies, scales, history, workers=WORKERS):
    """{code: first day its repaired series agrees with the exchange, or None for throughout} for every flagged share that
    could be read (agrees_from(), on the dividend-adjusted series as İş Yatırım's adjusted closes are). A share that could not
    be read is left out: keep_unread() decides on it."""
    import dividends

    def look(code):
        try:
            official = history(code)
            steady = len((scales.get(code) or {}).get('m') or []) <= MAX_STEPS
            fixed = mended({code: series[code]}, {code: anomalies[code]} if steady else {})[code]
            return code, agrees_from(dividends.adjust(fixed)[0], official) if official else 0
        except Exception as error:      # one share's failure does not lose the others
            print(f'{code}: karşılaştırılamadı ({error})', file=sys.stderr)
            return code, 0
    codes = sorted(flagged(anomalies))
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        got = dict(pool.map(look, codes))
    return {c: d for c, d in got.items() if d != 0}


def keep_moves(anomalies, before):
    """A move İş Yatırım did not answer for this time keeps what an earlier run read of it (`before`: {code: company record}
    of the last price-anomalies.json), as long as Yahoo still shows the same move."""
    out = {}
    for code, moves in anomalies.items():
        known = {m['d']: m for m in (before.get(code) or {}).get('moves', []) if m.get('isy') is not None}
        out[code] = [{**m, **{k: known[m['d']][k] for k in ('kind', 'isy', 'adj', 'cap', 'scale') if k in known[m['d']]}}
                     if m.get('isy') is None and m['d'] in known and abs(known[m['d']]['r'] - m['r']) <= 0.01 else m for m in moves]
    return out


def keep_unread(since, last, before):
    """`since` (agreement()) with the flagged shares that could not be read this time: the day the last run found stays; a share
    no run has compared yet starts at its last flag. `before` is {} when the last file was written by an older method."""
    return {c: since[c] if c in since else before[c].get('from') if (before.get(c) or {}).get('since') else day for c, day in last.items()}


def main():
    with gzip.open(DAILY, 'rt') as f:
        series = righted(json.load(f))
    events = json.loads((DATA / 'market-events.json').read_text()).get('events', {}) if (DATA / 'market-events.json').exists() else {}
    scales = json.loads(SCALE.read_text())['companies'] if SCALE.exists() else {}
    anomalies = add_hidden(classify(series, events), series, scales)
    cache, since = isyatirim.load(), {}
    stored = json.loads(OUT.read_text()) if OUT.exists() else {}
    before = stored.get('companies', {}) if stored.get('methodologyVersion') == METHOD else {}

    def history(code, start, end):      # a flagged share is read once, over its whole series: agreement() needs it
        if any(m['kind'] in FLAG for m in anomalies[code]):
            start, end = EPOCH + timedelta(days=series[code]['d'][0]), None
        return isyatirim.history(code, start, end, cache=cache)
    try:
        anomalies, checked = cross_check(anomalies, history=history, series=series)
        anomalies = keep_moves(anomalies, before)
        since = agreement(series, anomalies, scales, lambda code: isyatirim.history(code, EPOCH + timedelta(days=series[code]['d'][0]), None, cache=cache))
        isyatirim.save(cache)
    except Exception as error:      # no network or no cache directory: the classification stands as it is
        print(f'İş Yatırım karşılaştırması yapılamadı: {error}', file=sys.stderr)
        checked, anomalies = 0, keep_moves(anomalies, before)
    last = flagged(anomalies)
    compared = len(since)
    since = keep_unread(since, last, before)
    counts = {}
    for items in anomalies.values():
        for x in items:
            counts[x['kind']] = counts.get(x['kind'], 0) + 1
    newest = max(max(s['d']) for s in series.values() if s['d'])
    companies = {c: {'since': last.get(c), **({'from': since[c]} if since.get(c) else {}), 'moves': items} for c, items in sorted(anomalies.items())}
    doc = {**contract.envelope('BIST', as_of=EPOCH + timedelta(days=newest), sources=['Yahoo Finance günlük kapanış', 'KAP sermaye artırımı bildirimleri', 'İş Yatırım günlük kapanış ve sermaye (HisseTekil)'],
                               coverage={'shares': len(series), 'moves': sum(counts.values()), 'flaggedShares': len(last), 'crossChecked': checked, 'compared': compared, **counts},
                               validation='passed' if compared >= 0.9 * len(last) else 'partial', methodology=METHOD,
                               limitations=['KAP olayları son 400 günle sınırlı; daha eski bedelsiz/bedelli artırımlar İş Yatırım sermaye (SERMAYE) değişimiyle yakalanır.',
                                            'Yahoo\'nun bazı günlerde seans içi fiyatı kapanış diye verdiği hisselerde o günün resmî kapanışı kullanılır (price-scale.json z).',
                                            'Temettü gününde baz fiyat önceki kapanış eksi temettüdür (Yahoo temettü tutarları); sınır bu baza göre sınanır.',
                                            'İşaretli her hareket İş Yatırım günlük serisiyle karşılaştırılır: sermaye değişimi capital_event, sınır içi resmî kapanış source_error, ikisi de değilse unexplained.',
                                            'Fiyat sınırı dışındaki hareket bir veri hatası ya da düzeltilmemiş bir sermaye işlemidir; resmî düzeltilmiş getiri sınır içindeyse önceki fiyatlar onunla düzeltilir, değilse seri o günden başlatılır. Düzeltilen seri yalnızca resmî düzeltilmiş kapanışlarla tuttuğu günden (from) itibaren kullanılır.']),
           'limit': LIMIT, 'rule': 'flagged moves are put right with the official adjusted return (mended); a series starts at the last flagged day that could not be (trim) and not before the day it agrees with the exchange (from)', 'companies': companies}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n')
    lost = sum(sum(1 for d in series[c]['d'] if d < day) for c, day in last.items())
    total = sum(len(s['d']) for s in series.values())
    print(f"{sum(counts.values())} sınır dışı hareket {counts} · işaretli {len(last)} hisse · "
          f"İş Yatırım ile karşılaştırılan {checked} · dışarıda kalan gözlem %{lost / total * 100:.1f}")


if __name__ == '__main__':
    main()
