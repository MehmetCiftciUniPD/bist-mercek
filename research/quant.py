"""Quantitative layer for BIST: risk metrics, factor scores and factor backtests.

Inputs already in the repository: weekly closes (data/price-history.json, split
and KAP-bonus adjusted), XU100 and USDTRY weekly (data/benchmarks.json),
multi-year statements (data/history.json) and today's quotes
(data/market-latest.json).

1. Risk per share (weekly returns): annualised volatility (1 and 3 years),
   beta and correlation to XU100, downside beta, maximum drawdown (3 years).
2. Factor scores today, as percentiles across the investable universe:
   momentum (12-1 month return), value (book/price and earnings/price),
   quality (return on equity, accruals: cash flow vs earnings), low volatility,
   size (smaller = higher), short-term reversal (last month's losers higher),
   a composite of momentum, value, quality and low volatility, and the same
   composite with value and quality ranked within each sector.
3. Factor backtests (four schedules, one starting each week; see combine): every 4 weeks the universe is sorted into quintiles on
   each factor, equal-weighted, held 4 weeks. Statements are used only after
   they would have been published (annual: from 1 April of the next year,
   9-month: from 15 November, 6-month: from 1 September). Market value in the
   past is the adjusted price times today's share count, which overstates it
   for companies that issued shares since; the universe is today's listed
   companies, so delisted names are missing (survivorship bias). The 30% with
   the lowest average daily traded value over the previous 60 sessions are left
   out at each date (from research/daily-prices.py's cache; market value is the
   fallback when the cache is missing). Returns are shown gross and net of
   trading costs (COST per side on the traded weight at each rebalance).
Output: data/quant.json.
"""
import gzip
import json
import math
import statistics
import numpy as np
from bisect import bisect_right
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import contract
import price_checks
import dividends

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'quant.json'
ISTANBUL = timezone(timedelta(hours=3))
EPOCH = date(1970, 1, 1)
STEP = 4            # weeks between rebalances
MIN_HISTORY = 56    # weeks of prices needed before a share can be ranked
LIQUIDITY_CUT = 0.30
FACTORS = ['composite', 'compositeSN', 'momentum', 'value', 'quality', 'lowvol', 'size', 'reversal']
COST = 0.002        # per side, commission + spread + slippage
DAILY = Path('/tmp/mercek-daily.json.gz')
import point_in_time  # noqa: E402
import statement_basis  # noqa: E402
import stats as inference  # noqa: E402  (quant.py has its own stats())
import execution  # noqa: E402
AVAILABILITY = point_in_time.Availability()
SHARES = None   # point_in_time.Shares, set in main() once today's share counts are known
WEEKLY_SHARES = None   # the same on the scale of the weekly closes, for days without a daily close
DAILY_CLOSE = {}   # {code: (days, closes before dividends)} of the daily cache, uncut: only for market value
AVAILABILITY_SHARES = point_in_time.Availability()   # separate counter: share lookups must not inflate statement counts


def load(name):
    return json.loads((DATA / name).read_text())


def day(n):
    return EPOCH + timedelta(days=n)


def series_on(grid, s):
    """Align a weekly series to the benchmark grid (closest date within 3 days)."""
    out, j = [None] * len(grid), 0
    for i, g in enumerate(grid):
        while j + 1 < len(s['d']) and abs(s['d'][j + 1] - g) < abs(s['d'][j] - g):
            j += 1
        if s['d'] and abs(s['d'][j] - g) <= 3:
            out[i] = s['c'][j]
    return out


def to_latest_close(grid, px, weekly, daily):
    """(grid, px) for today's scores with the last point on the newest session of the daily cache.

    The weekly file is read on Saturdays, so its last close is up to a week old. The newest session replaces the last
    weekly point when both are in the same ISO week, else it is a new week. The weekly closes are first put on the daily
    closes' split scale: a bonus issue after Saturday divides the daily ones only. A share gets no last price, and so
    no score, without a daily close in the last 6 days or without two recent weeks that give one scale (a flagged jump
    in between, a frozen series). `weekly` holds the shares' own bars {d, c}: some are dated on another weekday than the
    grid (ARMGD, Tuesdays). The backtest keeps its own weekly grid."""
    newest = max((s['d'][-1] for s in daily.values() if s['d']), default=None)
    if newest is None or newest <= grid[-1]:
        return grid, px
    same_week = day(newest).isocalendar()[:2] == day(grid[-1]).isocalendar()[:2]
    out = {}
    for code, p in px.items():
        s = daily.get(code) or {'d': [], 'c': []}
        closes = s.get('craw', s['c'])
        at = dict(zip(s['d'], closes))
        own = weekly.get(code) or {'d': [], 'c': []}
        scale = [at[g] / x for g, x in list(zip(own['d'], own['c']))[-5:] if x and at.get(g)][-3:]
        last = closes[-1] if s['d'] and newest - s['d'][-1] <= 6 else None
        if len(scale) < 2 or max(scale) / min(scale) > 1.02:
            last = None
        f = scale[-1] if scale and abs(scale[-1] - 1) > 0.02 else 1.0
        past = [x * f if x else x for x in p]
        out[code] = (past[:-1] if same_week else past) + [last]
    return (grid[:-1] if same_week else list(grid)) + [newest], out


def weekly_ratios(history, splits, moves):
    """{code: [[day, ratio]]} the weekly closes are really divided by: a bridged week counts with its own factor, a split
    the series still jumps at does not, nor one after the file was fetched (weekly closes are read on Saturdays, splits
    every night: on 2026-12-11 a 13:1 issue of the day before made ONCSM's market value 13 times too large)."""
    fetched = (datetime.fromisoformat(history['fetchedAt']).astimezone(ISTANBUL).date() - EPOCH).days
    return {c: [r for r in price_checks.adjusted_splits(s, splits.get(c), price_checks.weekly_breaks(s, moves.get(c, []))) if r[0] <= fetched]
            for c, s in history['companies'].items()}


def returns(px):
    return [(b / a - 1) if a and b else None for a, b in zip(px, px[1:])]


def stdev(xs):
    xs = [x for x in xs if x is not None]
    return statistics.pstdev(xs) if len(xs) > 10 else None


def beta(rs, rm):
    pairs = [(a, b) for a, b in zip(rs, rm) if a is not None and b is not None]
    if len(pairs) < 26:
        return None, None
    xs, ys = [b for _, b in pairs], [a for a, _ in pairs]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / len(xs)
    vx = sum((x - mx) ** 2 for x in xs) / len(xs)
    vy = sum((y - my) ** 2 for y in ys) / len(ys)
    return (cov / vx if vx else None), (cov / math.sqrt(vx * vy) if vx and vy else None)


def downside_beta(rs, rm):
    pairs = [(a, b) for a, b in zip(rs, rm) if a is not None and b is not None and b < 0]
    if len(pairs) < 15:
        return None
    xs, ys = [b for _, b in pairs], [a for a, _ in pairs]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    vx = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx if vx else None


def max_drawdown(px):
    peak, worst = None, 0.0
    for p in px:
        if p is None:
            continue
        peak = p if peak is None or p > peak else peak
        worst = min(worst, p / peak - 1)
    return worst


# Banks and insurers (the UFRS statement layout) are kept out of inflation accounting by their regulators, the others report
# real profits since the 2023 year-end: a bank's median return on equity read 18% beside 0.2% in industry (2026-12-28). Their
# profit is ranked among themselves from that year on.
NOMINAL = set()
REAL_SINCE = '2023/12'


def apart(values, key):
    """Percentiles of a profit ratio: companies marked `nominal` among themselves (five or more), the others among the others."""
    own = {c: v.get(key) for c, v in values.items() if v.get('nominal')}
    out = percentile({c: v.get(key) for c, v in values.items() if not v.get('nominal')})
    if sum(x is not None for x in own.values()) >= 5:
        out.update(small(own))
    return out


def statements(hist):
    """code -> list of (available_from, period, values dict) sorted by availability."""
    out = {}
    for code, h in hist.items():
        rows = []
        for i, period in enumerate(h['periods']):
            avail = AVAILABILITY(code, period)   # first KAP publication + 1 day; estimate before Sep 2021
            values = {k: v[i] for k, v in h['values'].items() if i < len(v)}
            if period == h.get('yearMoved'):
                values['lastOldYear'] = True     # the next year-end is 18 months later (BALSU): no pair of years
            rows.append((avail, period, values))
        out[code] = sorted(rows + statement_basis.corrections(h), key=lambda r: r[:2])
    return out


def fundamentals_at(rows, when):
    """Latest equity of the parent's shareholders and latest annual net income / operating cash flow known at `when`."""
    known = statement_basis.latest_rows(rows, when)
    if not known:
        return None
    latest = known[-1][2]
    annual = [r for r in known if r[1].endswith('/12')]
    out = {'equity': statement_basis.owners_equity(latest)}
    if annual:
        a = annual[-1][2]
        out.update(year=annual[-1][1], ni=a.get('netIncome'), group=statement_basis.group_income(a), ocf=a.get('ocf'), assets=a.get('assets'), equityA=statement_basis.owners_equity(a))
    return out


def market_value(code, number, weekly, current):
    """Market value (millions) on a day: the daily close of that day (at most 6 days old) x the share count on the same
    scale; without one the weekly close x the count on the weekly scale; without a dated count today's count."""
    days, closes = DAILY_CLOSE.get(code, ((), ()))
    k = bisect_right(days, number) - 1
    if k >= 0 and number - days[k] <= 6 and closes[k]:
        return closes[k] * ((SHARES.value(code, days[k]) if SHARES else None) or current or 0) or None
    return weekly * ((WEEKLY_SHARES.value(code, number) if WEEKLY_SHARES else None) or current or 0) or None


def factor_values(i, codes, px, grid, rows_of, shares, adv=None):
    """Raw factor values for each code at grid index i."""
    when = day(grid[i])
    vals = {}
    for code in codes:
        p = px[code]
        window = p[max(0, i - 52):i + 1]
        if p[i] is None or sum(x is not None for x in window) < 45 or p[i - 52] is None or p[i - 4] is None:
            continue
        mcap = market_value(code, grid[i], p[i], shares.get(code))
        if not mcap:
            continue
        r = returns(window)
        v = {'mcap': mcap, 'momentum': p[i - 4] / p[i - 52] - 1, 'vol': stdev(r), 'month': p[i] / p[i - 4] - 1}
        if adv is not None:
            v['adv'] = adv(code, grid[i])
        f = fundamentals_at(rows_of.get(code, []), when)
        if f:
            if code in NOMINAL and f.get('year', '') >= REAL_SINCE:
                v['nominal'] = True
            if f.get('equity') and f['equity'] > 0:
                v['bp'] = f['equity'] / mcap
            if f.get('ni') is not None:
                v['ep'] = f['ni'] / mcap
            if f.get('ni') is not None and f.get('equityA') and f['equityA'] > 0:
                v['roe'] = f['ni'] / f['equityA']
            if f.get('group') is not None and f.get('ocf') is not None and f.get('assets'):
                v['accrual'] = (f['ocf'] - f['group']) / f['assets']     # cash earnings above book earnings = higher quality
        vals[code] = v
    return vals


def percentile(values, higher_better=True):
    """code -> percentile 0..100 among codes with a value."""
    items = sorted((v, c) for c, v in values.items() if v is not None and math.isfinite(v))
    n = len(items)
    if n < 10:
        return {}
    out = {}
    for rank, (v, c) in enumerate(items):
        q = rank / (n - 1) * 100
        out[c] = q if higher_better else 100 - q
    return out


def by_sector(values, sector, higher_better=True):
    """Percentiles within each sector of at least 5 members; others ranked market-wide."""
    groups = {}
    for c, v in values.items():
        groups.setdefault(sector.get(c) or '?', {})[c] = v
    out = {}
    rest = {}
    for name, g in groups.items():
        if name != '?' and sum(v is not None for v in g.values()) >= 5:
            out.update(percentile(g, higher_better) if len([x for x in g.values() if x is not None]) >= 10 else small(g, higher_better))
        else:
            rest.update(g)
    out.update(percentile(rest, higher_better))
    return out


def small(values, higher_better=True):
    items = sorted((v, c) for c, v in values.items() if v is not None and math.isfinite(v))
    n = len(items)
    return {c: (r / (n - 1) * 100 if higher_better else 100 - r / (n - 1) * 100) for r, (v, c) in enumerate(items)} if n > 1 else {}


def scores(vals, sector=None):
    """Factor percentiles from raw values (code -> {factor: 0..100})."""
    sector = sector or {}
    mom = percentile({c: v['momentum'] for c, v in vals.items()})
    bp = percentile({c: v.get('bp') for c, v in vals.items()})
    ep, roe = apart(vals, 'ep'), apart(vals, 'roe')
    acc = percentile({c: v.get('accrual') for c, v in vals.items()})
    low = percentile({c: v['vol'] for c, v in vals.items()}, higher_better=False)
    size = percentile({c: v['mcap'] for c, v in vals.items()}, higher_better=False)
    rev = percentile({c: v['month'] for c, v in vals.items()}, higher_better=False)
    bp_s = by_sector({c: v.get('bp') for c, v in vals.items()}, sector)
    ep_s = by_sector({c: v.get('ep') for c, v in vals.items()}, sector)
    roe_s = by_sector({c: v.get('roe') for c, v in vals.items()}, sector)
    acc_s = by_sector({c: v.get('accrual') for c, v in vals.items()}, sector)
    out = {}
    for c in vals:
        s = {}
        s['momentum'] = mom.get(c)
        parts = [x for x in (bp.get(c), ep.get(c)) if x is not None]
        s['value'] = sum(parts) / len(parts) if parts else None
        parts = [x for x in (roe.get(c), acc.get(c)) if x is not None]
        s['quality'] = sum(parts) / len(parts) if parts else None
        s['lowvol'] = low.get(c)
        s['size'] = size.get(c)
        s['reversal'] = rev.get(c)
        core = [s[k] for k in ('momentum', 'value', 'quality', 'lowvol')]
        s['composite'] = sum(core) / 4 if None not in core else None
        parts = [x for x in (bp_s.get(c), ep_s.get(c)) if x is not None]
        vs = sum(parts) / len(parts) if parts else None
        parts = [x for x in (roe_s.get(c), acc_s.get(c)) if x is not None]
        qs = sum(parts) / len(parts) if parts else None
        core = [s['momentum'], vs, qs, s['lowvol']]
        s['compositeSN'] = sum(core) / 4 if None not in core else None
        out[c] = s
    return out


def backtest(grid, px, codes, rows_of, shares, xu, usd, sector, adv, fill=None, buyable=None, sell=None, mark=None, offset=0):
    """Quintile portfolios per factor, rebalanced every STEP weeks, the first time `offset` weeks after the start.

    `fill(code, day)` gives the close of the first session after `day` (scores
    use the week's close, trades happen at the next session); without the
    daily cache the weekly closes are used and the output says so. `buyable(code, day)` is False when a share
    that is not held yet cannot be bought at that fill (no bar that session, or a close at the upper limit:
    execution.py); it is then left out of the quintile until a later rebalance can buy it. Shares already
    held are not traded, so they stay. `sell(code, day)` gives (exit close / fill close, delayed, unsold) for a
    holding that leaves its quintile: a sell at a lower-limit close or on a session without a trade waits for
    the first close off the limit (marked at the last close if the data end first). The difference to the
    fill is booked in the period that starts at that rebalance (the proceeds are reinvested at the fill).
    `mark(code, day)` values a share with no fill at a rebalance (halted, delisted) at the close a sell placed
    there would get; the share is ranked on information up to `day` only, so a later halt never drops it early.
    """
    curves = {f: {q: [1.0] for q in range(1, 6)} for f in FACTORS}
    net = {f: {q: [1.0] for q in range(1, 6)} for f in FACTORS}
    held = {f: {q: {} for q in range(1, 6)} for f in FACTORS}     # weights after last period's drift
    turnover = {f: [] for f in FACTORS}
    buys = [0, 0]   # rejected, attempted (new holdings of every factor quintile)
    sells = [0, 0, 0]   # delayed, attempted, unsold (holdings leaving a factor quintile)
    universe_curve, bench_curve, dates, counts = [1.0], [1.0], [], []
    start = MIN_HISTORY + offset
    for i in range(start, len(grid) - STEP, STEP):
        vals = factor_values(i, codes, px, grid, rows_of, shares, adv)
        if len(vals) < 50:
            continue
        key = 'adv' if adv is not None and sum(1 for v in vals.values() if v.get('adv')) > len(vals) * 0.8 else 'mcap'
        vals = {c: v for c, v in vals.items() if v.get(key)}
        cut = sorted(v[key] for v in vals.values())[int(len(vals) * LIQUIDITY_CUT)]
        vals = {c: v for c, v in vals.items() if v[key] >= cut}
        sc = scores(vals, sector)
        fwd, traded = {}, 0
        for c in vals:
            a, b = (fill(c, grid[i]), fill(c, grid[i + STEP])) if fill else (px[c][i], px[c][i + STEP])
            traded += bool(a and b)
            if mark is not None:
                # no fill at a rebalance (halt, delisting): the holding keeps the value a sell would get, so a
                # held share is neither dropped with knowledge of a later halt nor sold at a price it never had
                a = a or mark(c, grid[i])
                b = b or (mark(c, grid[i + STEP]) if a else None)
            if a and b:
                fwd[c] = b / a - 1
        if traded < 50:
            continue   # no fills (outside the daily data): skip the period, never count it as 0%
        if not dates:
            dates.append(grid[i])
        dates.append(grid[i + STEP])
        counts.append(len(fwd))
        universe_curve.append(universe_curve[-1] * (1 + statistics.fmean(fwd.values())))
        bench_curve.append(bench_curve[-1] * (xu[i + STEP] / xu[i]) if xu[i] and xu[i + STEP] else bench_curve[-1])
        for f in FACTORS:
            ranked = sorted((s[f], c) for c, s in sc.items() if s.get(f) is not None and c in fwd)
            n = len(ranked)
            for q in range(1, 6):
                members = [c for _, c in ranked[(q - 1) * n // 5: q * n // 5]]
                if buyable is not None:
                    new = [c for c in members if c not in held[f][q]]
                    out = {c for c in new if not buyable(c, grid[i])}
                    buys[0] += len(out); buys[1] += len(new)
                    members = [c for c in members if c not in out]
                exit_gain = exit_return(held[f][q], members, sell, grid[i], sells) if sell is not None else 0.0
                r = statistics.fmean(fwd[c] for c in members) if members else 0.0
                r = (1 + exit_gain) * (1 + r) - 1
                curves[f][q].append(curves[f][q][-1] * (1 + r))
                target = {c: 1 / len(members) for c in members} if members else {}
                before = held[f][q]
                traded = sum(abs(target.get(c, 0) - before.get(c, 0)) for c in set(target) | set(before))
                if q == 5:
                    turnover[f].append(traded / 2)
                net[f][q].append(net[f][q][-1] * (1 - traded * COST) * (1 + r))
                grown = {c: w * (1 + fwd[c]) for c, w in target.items()}   # fwd without the exit gain: the new holdings
                total = sum(grown.values()) or 1
                held[f][q] = {c: w / total for c, w in grown.items()}
    years = (dates[-1] - dates[0]) / 365.25 if dates else 0
    fx = series_on(dates, {'d': [d for d, v in zip(grid, usd) if v], 'c': [v for v in usd if v]})
    usd_change = fx[-1] / fx[0] if fx and fx[0] and fx[-1] else None

    def stats(curve):
        rets = [b / a - 1 for a, b in zip(curve, curve[1:])]
        cagr = curve[-1] ** (1 / years) - 1 if years and curve[-1] > 0 else None
        vol = statistics.pstdev(rets) * math.sqrt(52 / STEP) if len(rets) > 2 else None
        usd_cagr = ((curve[-1] / usd_change) ** (1 / years) - 1) if usd_change and years and curve[-1] > 0 else None
        return {'total': round(curve[-1] - 1, 4), 'cagr': round(cagr, 4) if cagr is not None else None,
                'cagrUsd': round(usd_cagr, 4) if usd_cagr is not None else None, 'vol': round(vol, 4) if vol else None,
                'maxDD': round(max_drawdown(curve), 4)}

    bench_rets = [b / a - 1 for a, b in zip(bench_curve, bench_curve[1:])]
    result = {'cost': COST, 'liquidity': 'adv60' if adv is not None else 'mcap', 'dates': [day(d).isoformat() for d in dates], 'years': round(years, 2), 'avgStocks': round(statistics.fmean(counts)) if counts else 0,
              'universe': {'curve': [round(x, 4) for x in universe_curve], **stats(universe_curve)},
              'xu100': {'curve': [round(x, 4) for x in bench_curve], **stats(bench_curve)}, 'factors': {}}
    for f in FACTORS:
        q5, q1 = curves[f][5], curves[f][1]
        spread = [b5 / a5 - b1 / a1 for a5, b5, a1, b1 in zip(q5, q5[1:], q1, q1[1:])]
        mean = statistics.fmean(spread) if spread else 0
        sd = statistics.pstdev(spread) if len(spread) > 2 else None
        tstat = mean / (sd / math.sqrt(len(spread))) if sd else None
        nw = inference.newey_west_t(spread, lags=1)
        beat = sum(1 for a5, b5, a, b in zip(q5, q5[1:], bench_curve, bench_curve[1:]) if b5 / a5 > b / a)
        result['factors'][f] = {
            'quintiles': {q: {'curve': [round(x, 4) for x in curves[f][q]], **stats(curves[f][q]),
                              'net': {k: v for k, v in stats(net[f][q]).items() if k in ('cagr', 'cagrUsd', 'total')}} for q in range(1, 6)},
            'turnover': round(statistics.fmean(turnover[f][1:]), 3) if len(turnover[f]) > 1 else None,
            'spread': {'meanPerPeriod': round(mean, 4), 'annual': round((1 + mean) ** (52 / STEP) - 1, 4), 'tstat': round(tstat, 2) if tstat else None,
                       'tNW': round(nw, 2) if nw is not None else None, 'p': inference.p_two_sided(nw),
                       'hitVsXu100': round(beat / len(spread), 3) if spread else None,
                       'halves': halves(spread, dates[1:]), '_net': net_spread(net[f][5], net[f][1]), '_gross': statistics.fmean(spread) if spread else None, '_series': list(zip(dates[1:], spread))}}
    judge(result)
    result['rejectedBuys'] = round(buys[0] / buys[1], 4) if buys[1] else None
    result['delayedSells'] = round(sells[0] / sells[1], 4) if sells[1] else None
    result['unsoldSells'] = sells[2]
    return result


def judge(result):
    """BH q over the factors and the research class of each spread."""
    tested = [v['spread'] for v in result['factors'].values() if v['spread'].get('p') is not None]
    for sp, q in zip(tested, inference.benjamini_hochberg([sp['p'] for sp in tested])):
        sp['q'], sp['p'] = round(q, 4), round(sp['p'], 4)
    classify([v['spread'] for v in result['factors'].values()])
    result['hypotheses'] = len(tested)


def average(values, digits=4):
    values = [v for v in values if v is not None]
    return round(statistics.fmean(values), digits) if values else None


def combine(runs, shown):
    """One result from the STEP possible 4-week schedules (a rebalance in week 1, 2, 3 or 4).

    The price window moves a week every Saturday, so a single schedule was another one each week, and the choice decided
    the result (2026-12-26: reversal -13.9% a year, exploratory, to -25.6%, "in-sample tested"). Table figures are the
    mean over the schedules; the spread is tested on the periods of all of them in order of time, with standard
    errors for their overlap (stats.overlap_t). `phases` lists the yearly spread of each schedule. Curves are those of `runs[shown]`."""
    out = runs[shown]
    mean_of = lambda pick, digits=4: average([pick(r) for r in runs], digits)
    for name in ('universe', 'xu100'):
        for k in ('total', 'cagr', 'cagrUsd', 'vol', 'maxDD'):
            out[name][k] = mean_of(lambda r: r[name][k])
    for f, v in out['factors'].items():
        spreads = [r['factors'][f]['spread'] for r in runs]
        pooled = sorted(x for sp in spreads for x in sp['_series'])
        ends, spread = [d for d, _ in pooled], [x for _, x in pooled]
        for q, row in v['quintiles'].items():
            for k in ('total', 'cagr', 'cagrUsd', 'vol', 'maxDD'):
                row[k] = mean_of(lambda r: r['factors'][f]['quintiles'][q][k])
            row['net'] = {k: mean_of(lambda r: r['factors'][f]['quintiles'][q]['net'][k]) for k in ('cagr', 'cagrUsd', 'total')}
        v['turnover'] = mean_of(lambda r: r['factors'][f]['turnover'], 3)
        mean = statistics.fmean(spread) if spread else 0
        nw = inference.overlap_t(spread, STEP)
        v['spread'] = {'meanPerPeriod': round(mean, 4), 'annual': round((1 + mean) ** (52 / STEP) - 1, 4),
                       'tNW': round(nw, 2) if nw is not None else None, 'p': inference.p_two_sided(nw),
                       'phases': [sp['annual'] for sp in spreads], 'hitVsXu100': average([sp['hitVsXu100'] for sp in spreads], 3),
                       'halves': halves(spread, ends, overlap=len(runs)),
                       '_net': average([sp['_net'] for sp in spreads], 6), '_gross': average([sp.get('_gross') for sp in spreads], 6)}
    judge(out)
    for k in ('rejectedBuys', 'delayedSells'):
        out[k] = mean_of(lambda r: r[k])
    out['unsoldSells'] = max(r['unsoldSells'] for r in runs)
    out['schedules'] = len(runs)
    return out


def shown_schedule(grid):
    """Offset whose rebalance weeks stay the same calendar weeks while the price window moves."""
    return next(o for o in range(STEP) if grid[MIN_HISTORY + o] // 7 % STEP == 0)


def executor(daily):
    """Trade rules on the daily cache (execution.py): fill(code, day), buyable(code, day), sell(code, day) and
    mark(code, day), each for an order placed for the market's next session after `day`.
    - fill: that session's close, None when the share has no bar within a week;
    - buyable: the share trades that session, off its upper limit;
    - mark: the close a sell placed for that session gets (first close off the lower limit, or the last close
      when the data end): the value of a holding that has no fill there (halted, delisted);
    - sell: (mark / base, delayed, unsold), base = the fill, or the mark itself when there is no fill (a holding
      halted at the rebalance was valued at that mark already: ratio 1, delayed)."""
    import bisect
    closes = {c: (s['d'], s['c']) for c, s in daily.items()}
    locks = {c: execution.limit_locks(s['c'], s['h'], s['l'])[0] for c, s in daily.items() if 'h' in s and 'l' in s}
    sessions = sorted({d for s in daily.values() for d in s['d']})
    arrays = {c: (np.asarray(s['d']), np.asarray(s['c'], float),
                  execution.limit_locks(s['c'], s['h'], s['l'])[1] if 'h' in s and 'l' in s else np.zeros(len(s['d']), bool))
              for c, s in daily.items()}

    def nxt(when):
        k = bisect.bisect_right(sessions, when) + execution.ENTRY_LAG - 1
        return sessions[k] if k < len(sessions) else None

    def fill(code, when):
        if code not in closes:
            return None
        days, cs = closes[code]
        j = bisect.bisect_right(days, when) + execution.ENTRY_LAG - 1   # first session after `when`
        return cs[j] if j < len(cs) and days[j] - when <= 7 else None

    def buyable(code, when):
        t = nxt(when)
        if t is None or code not in arrays:
            return False
        days, cs, _ = arrays[code]
        up = locks.get(code, np.zeros(len(days), bool))   # no high / low data: only the halt test applies
        return execution.buy_at(days, cs, up, t) is not None

    def exit_at(code, when):
        t = nxt(when)
        if t is None or code not in arrays:
            return None
        days, cs, down = arrays[code]
        got = execution.sell_at(days, cs, down, t)
        if got is None:
            return None
        j, unsold = got
        return float(cs[j]), bool(days[j] > t or unsold), bool(unsold)

    def mark(code, when):
        got = exit_at(code, when)
        return got[0] if got else None

    def sell(code, when):
        got = exit_at(code, when)
        if got is None:
            return None
        base = fill(code, when) or got[0]
        return got[0] / base, got[1], got[2]

    return fill, buyable, sell, mark


def exit_return(held, members, sell, when, counts):
    """Return on the portfolio from selling the holdings that leave it at `when`: sum of weight x (exit / fill - 1).
    `counts` (delayed, attempted, unsold) is updated; a sell without a price adds nothing (marked at the fill)."""
    gain = 0.0
    for c, w in held.items():
        if c in members:
            continue
        got = sell(c, when)
        counts[1] += 1
        if got is None:
            continue
        ratio, delayed, unsold = got
        gain += w * (ratio - 1)
        counts[0] += delayed
        counts[2] += unsold
    return gain


SPLIT_DAY = date(2025, 1, 1)


def halves(spread, ends, overlap=1):
    """Q5-Q1 spread per period split at 2025 (period dated by its end): mean and HAC t of each half. `periods` counts
    separate holding periods: `overlap` schedules cover the same time."""
    out = {}
    for name, part in (('before2025', [x for x, d in zip(spread, ends) if day(d) < SPLIT_DAY]),
                       ('from2025', [x for x, d in zip(spread, ends) if day(d) >= SPLIT_DAY])):
        t = (inference.overlap_t(part, overlap) if overlap > 1 else inference.newey_west_t(part, lags=1)) if len(part) >= 8 * overlap else None
        out[name] = {'periods': len(part) // overlap, 'mean': round(statistics.fmean(part), 4) if part else None,
                     't': round(t, 2) if t is not None else None}
    return out


def net_spread(q5, q1):
    """Mean net-of-cost Q5-Q1 spread per period."""
    s = [b5 / a5 - b1 / a1 for a5, b5, a1, b1 in zip(q5, q5[1:], q1, q1[1:])]
    return statistics.fmean(s) if s else None


def classify(spreads, q_max=0.05):
    """Research class (master prompt §14) of each factor's Q5-Q1 spread, with a real holdout: chosen before 2025
    (BH q over all factors), confirmed from 2025 (same sign, BH q among the chosen); robust when the net-of-cost
    spread keeps the sign. Not chosen: in-sample tested if the full-sample q passes, else exploratory."""
    early = [sp for sp in spreads if sp['halves']['before2025']['t'] is not None]
    for sp, q in zip(early, inference.benjamini_hochberg([inference.p_two_sided(sp['halves']['before2025']['t']) for sp in early])):
        sp['halves']['before2025']['q'] = round(q, 4)
    chosen = [sp for sp in early if sp['halves']['before2025']['q'] <= q_max and sp['halves']['from2025']['t'] is not None]
    for sp, q in zip(chosen, inference.benjamini_hochberg([inference.p_two_sided(sp['halves']['from2025']['t']) for sp in chosen])):
        sp['halves']['from2025']['q'] = round(q, 4)
    ids = {id(sp) for sp in chosen}
    for sp in spreads:
        e, l = sp['halves']['before2025'], sp['halves']['from2025']
        if (e.get('periods') or 0) < 8 or (l.get('periods') or 0) < 8:
            sp['class'] = 'Insufficient data'
        elif id(sp) not in ids:
            sp['class'] = 'In-sample tested' if sp.get('q') is not None and sp['q'] <= q_max else 'Exploratory'
        else:
            sign = 1 if e['t'] > 0 else -1
            if sign * l['t'] <= 0 or l.get('q') is None or l['q'] > q_max:
                sp['class'] = 'In-sample tested'
            else:
                sp['class'] = 'Robustness tested' if inference.survives_cost(sign, sp.get('_gross'), sp.get('_net')) else 'Out-of-sample tested'


def main():
    flags = price_checks.load_flags()   # weekly and daily series start after a flagged jump (price_checks.py)
    history = load('price-history.json')
    ratios = weekly_ratios(history, load('splits.json')['companies'], price_checks.load_moves())
    prices = price_checks.trim(history['companies'], flags)
    bench = load('benchmarks.json')['series']
    hist = statement_basis.as_known(statement_basis.load())   # each period as first filed
    market = {c['code']: c for c in load('market-latest.json')['companies']}
    grid = bench['XU100']['d']
    xu = series_on(grid, bench['XU100'])
    usd = series_on(grid, bench['USDTRY'])
    px = {c: series_on(grid, s) for c, s in prices.items()}
    shares = {c: market[c]['marketCap'] / market[c]['price'] for c in px if c in market and market[c].get('price') and market[c].get('marketCap')}
    global SHARES, WEEKLY_SHARES
    SHARES = point_in_time.Shares(AVAILABILITY_SHARES, current=shares, unit=1e6)   # shares in millions, as above
    WEEKLY_SHARES = point_in_time.Shares(AVAILABILITY_SHARES, current=shares, unit=1e6, ratios=ratios, scale=None)
    rows_of = statements(hist)
    NOMINAL.update(c for c, h in hist.items() if (h.get('group') or '').startswith('UFRS'))
    codes = sorted(px)
    sector = {c: m.get('sector') for c, m in market.items()}
    adv, div_info = None, None
    if DAILY.exists():
        with gzip.open(DAILY, 'rt') as f:
            daily, div_info = dividends.adjust_all(price_checks.repaired(price_checks.on_market_days(json.load(f))))   # holding returns include dividends (dividends.py)
        DAILY_CLOSE.update({c: (s['d'], s.get('craw', s['c'])) for c, s in daily.items()})
        daily = price_checks.cut(daily)
        traded = {c: (s['d'], [x * v / 1e6 for x, v in zip(s.get('craw', s['c']), s['v'])]) for c, s in daily.items()}

        def adv(code, when):
            if code not in traded:
                return None
            days, tv = traded[code]
            import bisect
            j = bisect.bisect_right(days, when)
            window = tv[max(0, j - 60):j]
            return statistics.fmean(window) if len(window) >= 40 else None

    # 1. Risk metrics
    rm = returns(xu)
    risk = {}
    for c in codes:
        p = px[c]
        r = returns(p)
        if sum(x is not None for x in r[-52:]) < 40:
            continue
        b1, c1 = beta(r[-52:], rm[-52:])
        b3, c3 = beta(r[-156:], rm[-156:])
        v1, v3 = stdev(r[-52:]), stdev(r[-156:])
        risk[c] = {k: round(v, 3) for k, v in {
            'vol1': v1 * math.sqrt(52) if v1 else None, 'vol3': v3 * math.sqrt(52) if v3 else None,
            'beta1': b1, 'beta3': b3, 'corr1': c1, 'downBeta': downside_beta(r[-156:], rm[-156:]),
            'maxDD3': max_drawdown(p[-156:])}.items() if v is not None}

    # 2. Factor scores today (on the newest daily close; momentum skips the latest 4 weeks)
    now_grid, now_px = to_latest_close(grid, px, prices, daily) if DAILY.exists() else (grid, px)
    vals = factor_values(len(now_grid) - 1, codes, now_px, now_grid, rows_of, shares)
    sc = scores(vals, sector)
    today = {c: {k: round(v) for k, v in s.items() if v is not None} for c, s in sc.items()}

    # 3. Backtests
    fill = buyable = sell = mark = None
    if DAILY.exists():
        fill, buyable, sell, mark = executor(daily)
    # XU100 is a price index; the holding returns include dividends: add the index's estimated dividends up to each
    # weekly close (price-history.py dates a weekly bar on its last session, so up to day g itself; a later ex-date's
    # price drop is in the next bar). Betas above stay on the price index, like the weekly share prices.
    xu_bt, index_div = xu, None
    if DAILY.exists():
        listed = {c: m['marketCap'] / m['price'] for c, m in market.items() if m.get('price') and m.get('marketCap')}   # every share, as screens.py
        pit = point_in_time.Shares(point_in_time.Availability(), current=listed, unit=1e6)   # own counters
        index_div = dividends.index_yield(daily, lambda c, d: pit.value(c, d) or listed.get(c))
        xu_bt = [x * f if x else x for x, f in zip(xu, dividends.total_return_factor(grid, index_div))]
    runs = [backtest(grid, px, codes, rows_of, shares, xu_bt, usd, sector, adv, fill, buyable, sell, mark, offset) for offset in range(STEP)]
    bt = combine(runs, shown_schedule(grid))
    for v in bt['factors'].values():
        v['spread'].pop('_net', None)
        v['spread'].pop('_gross', None)
    if index_div is not None:
        bt['benchmark'] = {'name': 'XU100 + tahmini temettü', **dividends.index_summary(index_div)}
    bt['entry'] = 'ertesi seans kapanışı (günlük veri)' if fill else 'haftalık kapanış (günlük veri yok)'

    meta = contract.envelope('BIST', as_of=day(now_grid[-1]), sources=['KAP', 'İş Yatırım mali tablolar', 'Yahoo Finance günlük kapanış'],
                             coverage={'risk': len(risk), 'scores': len(today), 'backtestYears': bt.get('years')},
                             validation='passed' if len(risk) >= 400 and (bt.get('years') or 0) >= 3 else 'partial',
                             methodology='quant@14',
                             limitations=['Yalnızca bugün işlem gören şirketler (hayatta kalanlar yanlılığı).',
                                          'Faktör portföyleri ertesi seans kapanışında kurulur; maliyetler varsayımdır.',
                                          'Elde tutma getirileri brüt nakit temettü dahildir; XU100\'e tahmini temettü eklenir (en büyük 100 hisse), Borsa İstanbul getiri endeksi değildir.'])
    OUT.write_text(json.dumps({**meta, 'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'), 'asOf': day(now_grid[-1]).isoformat(), 'weeklyAsOf': day(grid[-1]).isoformat(),
                               'method': {'step': STEP, 'liquidityCut': LIQUIDITY_CUT, 'availability': AVAILABILITY.summary(), 'shares': SHARES.summary() if SHARES else None, 'dividends': div_info},
                               'risk': risk, 'scores': today, 'backtest': bt}, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f"risk {len(risk)} · skor {len(today)} · test {bt['years']} yıl, ortalama {bt['avgStocks']} hisse")
    for f, v in bt['factors'].items():
        q = v['quintiles']
        print(f"{f:11s} Q5 yıllık {q[5]['cagr']:+.1%} net {q[5]['net']['cagr']:+.1%} ({q[5]['cagrUsd']:+.1%} $) devir {v['turnover']} · Q1 {q[1]['cagr']:+.1%} · fark yıllık {v['spread']['annual']:+.1%} ({min(v['spread']['phases']):+.1%}..{max(v['spread']['phases']):+.1%}) t={v['spread']['tNW']} {v['spread']['class']} · XU100'ü geçme {v['spread']['hitVsXu100']:.0%}")
    print(f"XU100 {bt['xu100']['cagr']:+.1%} ({bt['xu100']['cagrUsd']:+.1%} $) · eşit ağırlıklı evren {bt['universe']['cagr']:+.1%}")


if __name__ == '__main__':
    main()
