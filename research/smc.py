"""Smart Money Concepts reading of one year of daily prices, and the full daily history for the chart.

Writes data/smc/<code>.json (every daily bar Yahoo has since the last unadjusted jump, for the site's
technical chart, and the zones read from the last year) and
data/smc-summary.json (one line per issuer for the list). Definitions follow
the widely used open implementation by LuxAlgo ("Smart Money Concepts"):

- Swing points: a bar whose high (low) is the highest (lowest) of the SWING
  bars on each side; confirmed SWING bars later.
- Structure: a close above the last unbroken swing high is a bullish break.
  It is a CHoCH (change of character) when the prevailing structure was
  bearish, otherwise a BOS (break of structure). Mirror for bearish.
- Order block: on a bullish break, the bar with the lowest low between the
  broken swing high and the break; its range is the zone. It stays active
  until a later close falls below it. Mirror for bearish.
- Fair value gap: three bars where bar 3's low is above bar 1's high (bullish)
  or bar 3's high is below bar 1's low (bearish). Open until price trades
  through the far edge. Gaps smaller than 0.3 x ATR(14) are ignored.
- Liquidity: two swing highs (lows) within 0.1 x ATR(14) of each other form
  equal highs (lows); they stay open until price trades beyond them.
- Liquidity sweep: a bar trades beyond the last unbroken swing low (high) and closes back inside; it counts until a
  later close breaks that level.
- Premium / discount: position of the last close inside the range between
  the latest swing high and swing low; above 52.5% is premium, below 47.5%
  discount, otherwise equilibrium.

Safeguards: the last daily close must match the official close in
market-latest.json within 3%, and a daily move beyond +25% / -25% (outside
BIST's price limits) is treated as an unadjusted split: bars before it are
dropped. Only a move that price_checks.py flagged and İş Yatırım's adjusted closes contradict
(a rights issue Yahoo applied to a few days only) is put right with that official return; nothing is estimated.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import close_run
import contract
import price_checks

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'smc'
# period1=0 asks for the whole daily history (range=max would come back in monthly bars).
API = 'https://query1.finance.yahoo.com/v8/finance/chart/{}.IS?period1=0&period2={}&interval=1d'
YEAR = 366   # the analysis reads the bars of the last year only, as it did with range=1y
SWING, ATR_N = 10, 14
NEW = 5       # sessions, today included, a break or a sweep counts as new in the list's filters


def fetch(code):
    request = Request(API.format(code, int(time.time())), headers={'User-Agent': 'Mozilla/5.0'})
    for attempt in range(4):
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 404 or attempt == 3:
                return None
            time.sleep(3 * (attempt + 1))
        except (OSError, ValueError, HTTPException):
            if attempt == 3:
                return None
            time.sleep(2 * (attempt + 1))


STALE = 'Yahoo\'da son seansın çubuğu yok'   # transient (smc_merge.TRANSIENT): the last published analysis stays
SETTLED = 0.005   # the close taken from Yahoo's meta must be this close to İş Yatırım's official close
FLOAT32 = 1e-6    # Yahoo stores bars as float32: a low of 3.71 comes back as 3.7100000381


def settled_close(meta, day, high, low, reference):
    """Yahoo's own last price for `day` when that day's bar came without a close, else None.
    After the close Yahoo's daily bar for the session often carries open, high and low but no close for
    hours (2026-12-07: every share at 01:06 the next day), while meta.regularMarketPrice holds the last
    price (equal to İş Yatırım's official close in a 25-share sample, stamped 17:59-18:15). The reading is
    dated only after the session has closed (prices.last_close), so a price stamped that day is its last
    trade. It is used only when stamped that day, inside the bar's range and within 0.5% of the official
    close."""
    price, stamp = meta.get('regularMarketPrice'), meta.get('regularMarketTime')
    if None in (price, stamp, high, low) or not reference or stamp // 86400 != day:
        return None
    if not low * (1 - FLOAT32) <= price <= high * (1 + FLOAT32) or abs(price / reference - 1) > SETTLED:
        return None
    return price


def bars(code, reference, reference_day, moves=(), wrong=()):
    payload = fetch(code)
    result = (((payload or {}).get('chart') or {}).get('result') or [None])[0]
    if not result or (result.get('meta') or {}).get('currency') != 'TRY':
        return None, 'Yahoo günlük veri döndürmedi'
    meta = result.get('meta') or {}
    q = (result.get('indicators', {}).get('quote') or [{}])[0]
    rows = []
    stamps = result.get('timestamp') or []
    volumes = q.get('volume') or [None] * len(stamps)
    for stamp, o, h, l, c, v in zip(stamps, q.get('open') or [], q.get('high') or [], q.get('low') or [],
                                    q.get('close') or [], volumes):
        day = stamp // 86400
        if day > reference_day:
            break
        if c is None and day == reference_day:
            c = settled_close(meta, day, h, l, reference)
            v = None   # the bar was still being written (no close yet): its volume may be partial
        if None in (o, h, l, c) or min(o, h, l, c) <= 0 or h < max(o, c) * (1 - FLOAT32) or l > min(o, c) * (1 + FLOAT32):
            continue
        if rows and day <= rows[-1][0]:
            continue
        # Volume in shares as Yahoo gives it; a missing or negative one stays None (never 0), and so does a 0 on a day the
        # price moved (SASA: 131 sessions of 2026): shares were traded, the number is not known.
        known = isinstance(v, (int, float)) and v >= 0 and not (v == 0 and h > l)
        rows.append((day, o, h, l, c, int(v) if known else None))
    rows = [(r[0], *(round(x, 4) for x in r[1:5]), *r[5:]) for r in price_checks.right_rows(rows, wrong)] if wrong else rows   # closes that are not the exchange's (2023-01-05)
    rows, _ = price_checks.rescaled(rows, moves)   # Yahoo's half-applied rights issues (SKBNK 2026-10-19: -24.6%, really -3.1%)
    for i in range(len(rows) - 1, 0, -1):
        move = rows[i][4] / rows[i - 1][4]
        if move > 1.25 or move < 0.75:
            rows = rows[i:]
            break
    if sum(1 for r in rows if r[0] > reference_day - YEAR) < 60:
        return None, 'Yeterli günlük veri yok'
    # An earlier bar is not the close of the session the reading is dated by (2026-12-07: 254 shares were
    # analysed on Friday's bars under Monday's date, because Monday's move happened to be under 3%).
    if rows[-1][0] != reference_day:
        return None, STALE
    if not reference or abs(rows[-1][4] / reference - 1) > 0.03:
        return None, 'Son günlük kapanış İş Yatırım ile tutmuyor'
    return rows, None


def structure(day, h, l, c):
    """Breaks, order blocks, swing points and sweeps, session by session: nothing at t reads a later bar (smc-study.py measures these)."""
    n = len(c)
    events, obs, highs, lows = [], [], [], []
    top = bottom = None          # last unbroken swing high / low: [price, index, broken]
    trend, sweeps = 0, []
    for t in range(n):
        i = t - SWING
        if i >= SWING:
            window = range(i - SWING, i + SWING + 1)
            if all(h[i] >= h[k] for k in window) and h[i] > max(h[k] for k in window if k != i) - 1e-12:
                top = [h[i], i, False]
                highs.append(i)
            if all(l[i] <= l[k] for k in window) and l[i] < min(l[k] for k in window if k != i) + 1e-12:
                bottom = [l[i], i, False]
                lows.append(i)
        if top and not top[2] and c[t] > top[0]:
            kind = 'CHoCH' if trend == -1 else 'BOS'
            trend, top[2] = 1, True
            events.append({'k': kind, 'dir': 1, 'level': top[0], 'from': day[top[1]], 'd': day[t]})
            j = min(range(top[1], t), key=lambda k: l[k])
            obs.append({'dir': 1, 'top': h[j], 'bot': l[j], 'd': day[j], 'i': j, 'b': t})
        elif top and not top[2] and h[t] > top[0]:
            sweeps.append((-1, t, top))
        if bottom and not bottom[2] and c[t] < bottom[0]:
            kind = 'CHoCH' if trend == 1 else 'BOS'
            trend, bottom[2] = -1, True
            events.append({'k': kind, 'dir': -1, 'level': bottom[0], 'from': day[bottom[1]], 'd': day[t]})
            j = max(range(bottom[1], t), key=lambda k: h[k])
            obs.append({'dir': -1, 'top': h[j], 'bot': l[j], 'd': day[j], 'i': j, 'b': t})
        elif bottom and not bottom[2] and l[t] < bottom[0]:
            sweeps.append((1, t, bottom))
    return events, obs, highs, lows, sweeps, trend


def analyse(rows):
    n = len(rows)
    day = [r[0] for r in rows]
    o, h, l, c = ([r[k] for r in rows] for k in (1, 2, 3, 4))
    tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, n)]
    atr = [sum(tr[max(0, i - ATR_N + 1):i + 1]) / min(i + 1, ATR_N) for i in range(n)]

    events, obs, highs, lows, sweeps, trend = structure(day, h, l, c)

    def active_ob(ob):
        # Tested: the price came back after the break. The way out of the zone counted as a test until 2026-12-29, which made
        # nearly every zone "tested".
        after, back = range(ob['i'] + 1, n), range(ob['b'] + 1, n)
        if ob['dir'] == 1:
            return not any(c[k] < ob['bot'] for k in after), any(l[k] <= ob['top'] for k in back)
        return not any(c[k] > ob['top'] for k in after), any(h[k] >= ob['bot'] for k in back)

    live_obs = []
    for ob in obs:
        alive, tested = active_ob(ob)
        if alive:
            live_obs.append({'dir': ob['dir'], 'top': ob['top'], 'bot': ob['bot'], 'd': ob['d'], 'tested': tested})

    fvgs = []
    for i in range(2, n):
        if l[i] > h[i - 2] and l[i] - h[i - 2] >= 0.3 * atr[i]:
            gap = {'dir': 1, 'top': l[i], 'bot': h[i - 2], 'd': day[i - 1]}
            if not any(l[k] < gap['bot'] for k in range(i + 1, n)):
                fvgs.append(gap)
        if h[i] < l[i - 2] and l[i - 2] - h[i] >= 0.3 * atr[i]:
            gap = {'dir': -1, 'top': l[i - 2], 'bot': h[i], 'd': day[i - 1]}
            if not any(h[k] > gap['top'] for k in range(i + 1, n)):
                fvgs.append(gap)

    liquidity = []
    for pivots, side in ((highs, 1), (lows, -1)):
        for a, b in zip(pivots, pivots[1:]):
            pa, pb = (h[a], h[b]) if side == 1 else (l[a], l[b])
            if abs(pa - pb) <= 0.1 * atr[b]:
                level = max(pa, pb) if side == 1 else min(pa, pb)
                later = range(b + SWING + 1, n)
                swept = any(h[k] > level for k in later) if side == 1 else any(l[k] < level for k in later)
                if not swept:
                    liquidity.append({'dir': side, 'level': level, 'from': day[a], 'to': day[b]})

    last = c[-1]
    rng = None
    if highs and lows:
        hi, lo = max(h[highs[-1]:]), min(l[lows[-1]:])
        hi, lo = max(hi, h[highs[-1]]), min(lo, l[lows[-1]])
        if hi > lo:
            pos = (last - lo) / (hi - lo)
            rng = {'hi': hi, 'lo': lo, 'eq': (hi + lo) / 2, 'pos': round(pos, 3),
                   'zone': 'premium' if pos > 0.525 else 'discount' if pos < 0.475 else 'eq'}

    def nearest(items, side, key):
        pick = [x for x in items if (x[key] < last if side < 0 else x[key] > last)]
        return sorted(pick, key=lambda x: abs(x[key] - last))

    zones = {
        'demand': nearest([z for z in live_obs if z['dir'] == 1], -1, 'top')[:2],
        'supply': nearest([z for z in live_obs if z['dir'] == -1], 1, 'bot')[:2],
        'fvgUp': nearest([g for g in fvgs if g['dir'] == 1], -1, 'top')[:2],
        'fvgDown': nearest([g for g in fvgs if g['dir'] == -1], 1, 'bot')[:2],
        'liqAbove': nearest([q for q in liquidity if q['dir'] == 1], 1, 'level')[:2],
        'liqBelow': nearest([q for q in liquidity if q['dir'] == -1], -1, 'level')[:2],
    }
    # Zones that contain the last close are reported as "inside".
    zones['inside'] = [z for z in live_obs + fvgs if z['bot'] <= last <= z['top']][:2]
    # The level holds while no later close is beyond it, also after a newer swing point has taken its place.
    held = [(way, t, pivot) for way, t, pivot in sweeps if all((x - pivot[0]) * way >= 0 for x in c[t:])]
    swept = [{'dir': way, 'level': pivot[0], 'd': day[t], 'n': n - 1 - t} for way, t, pivot in held[-1:]]
    # For the list's filters: how many sessions ago the last break was, whether the close still stands beyond its level, and
    # the kinds of zone the close is in (1 demand / bullish gap, -1 supply / bearish gap).
    ev = events[-1] if events else None
    marks = {'n': n - 1 - day.index(ev['d']), 'held': (last - ev['level']) * ev['dir'] >= 0} if ev else {}
    inside = lambda items: sorted({z['dir'] for z in items if z['bot'] <= last <= z['top']}, reverse=True)
    return {'trend': trend, 'events': events[-6:], 'range': rng, 'zones': zones, 'last': last, 'atr': round(atr[-1], 4),
            'sweep': swept[0] if swept else None, 'marks': {**marks, 'ob': inside(live_obs), 'fvg': inside(fvgs)}}


def brief(result):
    """One line for the list (smc-summary.json): structure, zone, last break with its age, and what the filters ask for."""
    ev, marks, sweep = (result['events'] or [None])[-1], result['marks'], result['sweep']
    line = {'trend': result['trend'], 'zone': (result['range'] or {}).get('zone'),
            'last': {'k': ev['k'], 'dir': ev['dir'], 'd': ev['d'], 'n': marks['n'], 'held': marks['held']} if ev else None}
    line.update({k: marks[k] for k in ('ob', 'fvg') if marks[k]})
    if sweep and sweep['n'] < NEW:
        line['sweep'] = {'dir': sweep['dir'], 'n': sweep['n']}
    return line


def rnd(value):
    return round(value, 2 if value >= 10 else 4)


def tidy(obj):
    if isinstance(obj, float):
        return rnd(obj)
    if isinstance(obj, dict):
        return {k: tidy(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [tidy(v) for v in obj]
    return obj


def run(code, reference, reference_day, moves=(), wrong=()):
    rows, reason = bars(code, reference, reference_day, moves, wrong)
    if not rows:
        return code, None, reason
    result = analyse([r for r in rows if r[0] > reference_day - YEAR])
    keep = rows   # the chart gets the whole series; the zones above come from the last year
    result['bars'] = {'d': [r[0] for r in keep], 'o': [rnd(r[1]) for r in keep], 'h': [rnd(r[2]) for r in keep],
                      'l': [rnd(r[3]) for r in keep], 'c': [rnd(r[4]) for r in keep]}
    if any(r[5] is not None for r in keep):
        result['bars']['v'] = [r[5] for r in keep]
    return code, tidy(result), None


def main():
    market = close_run.market(DATA)
    # The short run after the close (close_run.py) may have read today already while İş Yatırım's table still holds the day before.
    try:
        before = json.loads((DATA / 'smc-summary.json').read_text())
    except (OSError, ValueError):
        before = {}
    done = before.get('date') or ''
    # Yahoo can withdraw the session's bar hours later (ONCSM, PRKME 2026-12-30): a reading of the same session stays.
    same = before.get('companies') or {} if done == market['date'] else {}
    if done > market['date']:
        print(f"Smart Money okuması {done} kapanışına ait; {market['date']} kapanışıyla yeniden okunmadı.")
        return
    closes = {c['code']: c.get('price') for c in market['companies']}
    reference_day = int(datetime.fromisoformat(market['date']).replace(tzinfo=timezone.utc).timestamp() // 86400)
    universe = json.loads((DATA / 'kap-universe.json').read_text())['companies']
    quotes = {c['code']: c for c in market['companies']}
    codes = [max(i['codes'], key=lambda c: quotes.get(c, {}).get('marketCap') or -1) for i in universe]
    OUT.mkdir(exist_ok=True)
    moves, wrong = price_checks.daily_moves(), price_checks.load_wrong()
    summary, gaps = {}, {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(run, code, closes.get(code), reference_day, moves.get(code, ()), wrong.get(code, ())) for code in codes]
        for count, future in enumerate(as_completed(futures), start=1):
            code, result, reason = future.result()
            if result:
                (OUT / f'{code}.json').write_text(json.dumps(result, separators=(',', ':')))
                summary[code] = brief(result)
            elif code in same and reason == STALE and (OUT / f'{code}.json').exists():
                summary[code] = same[code]
            else:
                gaps[code] = reason
                (OUT / f'{code}.json').unlink(missing_ok=True)
            if count % 100 == 0 or count == len(codes):
                print(f'{count}/{len(codes)} · analiz: {len(summary)} · açık: {len(gaps)}', flush=True)
    meta = contract.envelope('BIST', as_of=market['date'], sources=['Yahoo Finance günlük çubuklar'], coverage={'analysed': len(summary), 'gaps': len(gaps)}, validation='partial' if len(gaps) > 0.1 * max(len(codes), 1) else 'passed', methodology='smc@2', limitations=['Son kapanışı resmî kapanıştan %3 fazla ayrılan hisse analiz edilmez (geçici olabilir).',
        *([f"Kapanıştan hemen sonraki okuma: {market['source']}; akşam İş Yatırım tablosuyla yeniden okunur."] if 'örnek denetimi' in (market.get('source') or '') else [])])
    (DATA / 'smc-summary.json').write_text(json.dumps({**meta,
        'date': market['date'], 'swing': SWING, 'new': NEW, 'companies': dict(sorted(summary.items())), 'gaps': dict(sorted(gaps.items()))},
        ensure_ascii=False, separators=(',', ':')) + '\n')


if __name__ == '__main__':
    main()
