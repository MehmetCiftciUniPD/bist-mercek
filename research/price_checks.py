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
`split_day`, `capital_event`, `unexplained` and `source_error` are flagged. Backtests that read the daily cache call trim(): a flagged
share's series starts at its last flagged day, so no return window spans a flagged move and no
price is invented. Writes data/price-anomalies.json (with the data contract).
The site's weekly series (price-history.json) is checked against the same flags with
weekly_break(): numbers shown on the site (one-year return, 52-week high, return tables, the
strategy builder, the comparison chart) never use a window that spans a confirmed break.

Run after daily-prices.py: python research/price_checks.py
"""
import gzip
import json
import sys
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
LIMIT = 0.105            # 10% limit plus rounding of the base price
MARKET_MIN = 100         # a market day has closes for at least this many shares
EVENT_DAYS = 20
BREAK = 0.25           # beyond two limit days (1.1 x 1.1 - 1 = 21%)
FLAG = ('split_day', 'capital_event', 'unexplained', 'source_error')
SCALE_STEP = 0.025       # a change of traded / Yahoo close below this is rounding
MAX_STEPS = 12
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
        if abs(r) >= confirm and (r > 0) == (m['r'] > 0) and all(b['d'] != d[i] for b in out):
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


def bridge(series, moves, confirm=0.2):
    """The weekly series with every week that breaks only through Yahoo bad prints (source_error) bridged.

    On such a day İş Yatırım's official close moved within the limit, so the whole jump beyond that move is
    an error of scale in Yahoo's earlier (split-adjusted) closes; most are a rights or bonus issue that Yahoo
    applied some days before the real ex-date. Every close before that week is multiplied by
    (1 + Yahoo's move) / (1 + İş Yatırım's move); no price is made up. A week that holds any other flagged
    move, or a move without an official return, stays a break. Bridged weeks are recorded in 'brg'
    [[week, factor]] and never bridged twice. price-history.py keeps a bridge only when bridge_agrees()."""
    d = series.get('d') or []
    done = [list(x) for x in series.get('brg') or []]
    c = list(series.get('c') or [])
    for b in weekly_breaks(series, moves, confirm):
        i = d.index(b['d'])
        week = [m for m in moves if m['kind'] in FLAG and d[i - 1] < m['d'] <= d[i]]
        if any(x[0] == b['d'] for x in done) or not week or any(m['kind'] != 'source_error' or m.get('isy') is None for m in week):
            continue
        f = 1.0
        for m in week:
            f *= (1 + m['r']) / (1 + m['isy'])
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


def daily_moves(path=OUT, scale=DATA / 'price-scale.json'):
    """load_moves() for rescaled(), without the shares whose Yahoo series changed its scale more than MAX_STEPS times
    against the traded price: such a series is wrong throughout (KGYO, DUNYH), not half-adjusted once."""
    steps = json.loads(scale.read_text())['companies'] if scale.exists() else {}
    return {c: m for c, m in load_moves(path).items() if len((steps.get(c) or {}).get('m') or []) <= MAX_STEPS}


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


def main():
    with gzip.open(DAILY, 'rt') as f:
        series = json.load(f)
    events = json.loads((DATA / 'market-events.json').read_text()).get('events', {}) if (DATA / 'market-events.json').exists() else {}
    anomalies = classify(series, events)
    try:
        anomalies, checked = cross_check(anomalies, series=series)
    except Exception as error:      # no network or no cache directory: the classification stands as it is
        print(f'İş Yatırım karşılaştırması yapılamadı: {error}', file=sys.stderr)
        checked = 0
    last = flagged(anomalies)
    counts = {}
    for items in anomalies.values():
        for x in items:
            counts[x['kind']] = counts.get(x['kind'], 0) + 1
    newest = max(max(s['d']) for s in series.values() if s['d'])
    companies = {c: {'since': last.get(c), 'moves': items} for c, items in sorted(anomalies.items())}
    doc = {**contract.envelope('BIST', as_of=EPOCH + timedelta(days=newest), sources=['Yahoo Finance günlük kapanış', 'KAP sermaye artırımı bildirimleri', 'İş Yatırım günlük kapanış ve sermaye (HisseTekil)'],
                               coverage={'shares': len(series), 'moves': sum(counts.values()), 'flaggedShares': len(last), 'crossChecked': checked, **counts},
                               validation='passed', methodology='price-checks@4',
                               limitations=['KAP olayları son 400 günle sınırlı; daha eski bedelsiz/bedelli artırımlar İş Yatırım sermaye (SERMAYE) değişimiyle yakalanır.',
                                            'Temettü gününde baz fiyat önceki kapanış eksi temettüdür (Yahoo temettü tutarları); sınır bu baza göre sınanır.',
                                            'İşaretli her hareket İş Yatırım günlük serisiyle karşılaştırılır: sermaye değişimi capital_event, sınır içi resmî kapanış source_error, ikisi de değilse unexplained.',
                                            'Fiyat sınırı dışındaki hareket bir veri hatası ya da düzeltilmemiş bir sermaye işlemidir; seri o günden başlatılır.']),
           'limit': LIMIT, 'rule': 'flagged share series start at the last flagged day (trim)', 'companies': companies}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n')
    lost = sum(sum(1 for d in series[c]['d'] if d < day) for c, day in last.items())
    total = sum(len(s['d']) for s in series.values())
    print(f"{sum(counts.values())} sınır dışı hareket {counts} · işaretli {len(last)} hisse · "
          f"İş Yatırım ile karşılaştırılan {checked} · dışarıda kalan gözlem %{lost / total * 100:.1f}")


if __name__ == '__main__':
    main()
