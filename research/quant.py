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
   size (smaller = higher) and a composite of momentum, value, quality and
   low volatility.
3. Factor backtests: every 4 weeks the universe is sorted into quintiles on
   each factor, equal-weighted, held 4 weeks. Statements are used only after
   they would have been published (annual: from 1 April of the next year,
   9-month: from 15 November, 6-month: from 1 September). Market value in the
   past is the adjusted price times today's share count, which overstates it
   for companies that issued shares since; the universe is today's listed
   companies, so delisted names are missing (survivorship bias). The smallest
   30% by market value are left out at each date as a rough liquidity screen.
Output: data/quant.json.
"""
import json
import math
import statistics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'quant.json'
ISTANBUL = timezone(timedelta(hours=3))
EPOCH = date(1970, 1, 1)
STEP = 4            # weeks between rebalances
MIN_HISTORY = 56    # weeks of prices needed before a share can be ranked
LIQUIDITY_CUT = 0.30
FACTORS = ['momentum', 'value', 'quality', 'lowvol', 'size', 'composite']
AVAILABLE = {'12': (4, 1), '9': (11, 15), '6': (9, 1), '3': (5, 15)}   # period month -> (month, day) of next availability


def load(name):
    return json.loads((DATA / name).read_text())


def day(n):
    return EPOCH + timedelta(days=n)


def series_on(grid, s):
    """Align a weekly series to the benchmark grid (closest date within 3 days)."""
    out, j = [None] * len(grid), 0
    for i, g in enumerate(grid):
        while j + 1 < len(s['d']) and s['d'][j + 1] <= g + 3:
            j += 1
        if s['d'] and abs(s['d'][j] - g) <= 3:
            out[i] = s['c'][j]
    return out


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


def statements(hist):
    """code -> list of (available_from, period, values dict) sorted by availability."""
    out = {}
    for code, h in hist.items():
        rows = []
        for i, period in enumerate(h['periods']):
            year, month = period.split('/')
            m, d = AVAILABLE.get(month, (12, 31))
            avail = date(int(year) + (1 if month == '12' else 0), m, d)
            rows.append((avail, period, {k: v[i] for k, v in h['values'].items() if i < len(v)}))
        out[code] = sorted(rows)
    return out


def fundamentals_at(rows, when):
    """Latest equity and latest annual net income / operating cash flow known at `when`."""
    known = [r for r in rows if r[0] <= when]
    if not known:
        return None
    latest = known[-1][2]
    annual = [r for r in known if r[1].endswith('/12')]
    out = {'equity': latest.get('equity')}
    if annual:
        a = annual[-1][2]
        out.update(ni=a.get('netIncome'), ocf=a.get('ocf'), assets=a.get('assets'), equityA=a.get('equity'))
    return out


def factor_values(i, codes, px, grid, rows_of, shares):
    """Raw factor values for each code at grid index i."""
    when = day(grid[i])
    vals = {}
    for code in codes:
        p = px[code]
        window = p[max(0, i - 52):i + 1]
        if p[i] is None or sum(x is not None for x in window) < 45 or p[i - 52] is None or p[i - 4] is None:
            continue
        mcap = p[i] * shares[code] if shares.get(code) else None
        if not mcap:
            continue
        r = returns(window)
        v = {'mcap': mcap, 'momentum': p[i - 4] / p[i - 52] - 1, 'vol': stdev(r)}
        f = fundamentals_at(rows_of.get(code, []), when)
        if f:
            if f.get('equity') and f['equity'] > 0:
                v['bp'] = f['equity'] / mcap
            if f.get('ni') is not None:
                v['ep'] = f['ni'] / mcap
            if f.get('ni') is not None and f.get('equityA') and f['equityA'] > 0:
                v['roe'] = f['ni'] / f['equityA']
            if f.get('ni') is not None and f.get('ocf') is not None and f.get('assets'):
                v['accrual'] = (f['ocf'] - f['ni']) / f['assets']     # cash earnings above book earnings = higher quality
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


def scores(vals):
    """Factor percentiles from raw values (code -> {factor: 0..100})."""
    mom = percentile({c: v['momentum'] for c, v in vals.items()})
    bp = percentile({c: v.get('bp') for c, v in vals.items()})
    ep = percentile({c: v.get('ep') for c, v in vals.items()})
    roe = percentile({c: v.get('roe') for c, v in vals.items()})
    acc = percentile({c: v.get('accrual') for c, v in vals.items()})
    low = percentile({c: v['vol'] for c, v in vals.items()}, higher_better=False)
    size = percentile({c: v['mcap'] for c, v in vals.items()}, higher_better=False)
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
        core = [s[k] for k in ('momentum', 'value', 'quality', 'lowvol')]
        s['composite'] = sum(core) / 4 if None not in core else None
        out[c] = s
    return out


def backtest(grid, px, codes, rows_of, shares, xu, usd):
    """Quintile portfolios per factor, rebalanced every STEP weeks."""
    curves = {f: {q: [1.0] for q in range(1, 6)} for f in FACTORS}
    universe_curve, bench_curve, dates, counts = [1.0], [1.0], [], []
    start = MIN_HISTORY
    for i in range(start, len(grid) - STEP, STEP):
        vals = factor_values(i, codes, px, grid, rows_of, shares)
        if len(vals) < 50:
            continue
        cut = sorted(v['mcap'] for v in vals.values())[int(len(vals) * LIQUIDITY_CUT)]
        vals = {c: v for c, v in vals.items() if v['mcap'] >= cut}
        sc = scores(vals)
        fwd = {}
        for c in vals:
            a, b = px[c][i], px[c][i + STEP]
            if a and b:
                fwd[c] = b / a - 1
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
                r = statistics.fmean(fwd[c] for c in members) if members else 0.0
                curves[f][q].append(curves[f][q][-1] * (1 + r))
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
    result = {'dates': [day(d).isoformat() for d in dates], 'years': round(years, 2), 'avgStocks': round(statistics.fmean(counts)) if counts else 0,
              'universe': {'curve': [round(x, 4) for x in universe_curve], **stats(universe_curve)},
              'xu100': {'curve': [round(x, 4) for x in bench_curve], **stats(bench_curve)}, 'factors': {}}
    for f in FACTORS:
        q5, q1 = curves[f][5], curves[f][1]
        spread = [b5 / a5 - b1 / a1 for a5, b5, a1, b1 in zip(q5, q5[1:], q1, q1[1:])]
        mean = statistics.fmean(spread) if spread else 0
        sd = statistics.pstdev(spread) if len(spread) > 2 else None
        tstat = mean / (sd / math.sqrt(len(spread))) if sd else None
        beat = sum(1 for a5, b5, a, b in zip(q5, q5[1:], bench_curve, bench_curve[1:]) if b5 / a5 > b / a)
        result['factors'][f] = {
            'quintiles': {q: {'curve': [round(x, 4) for x in curves[f][q]], **stats(curves[f][q])} for q in range(1, 6)},
            'spread': {'meanPerPeriod': round(mean, 4), 'annual': round((1 + mean) ** (52 / STEP) - 1, 4), 'tstat': round(tstat, 2) if tstat else None,
                       'hitVsXu100': round(beat / len(spread), 3) if spread else None}}
    return result


def main():
    prices = load('price-history.json')['companies']
    bench = load('benchmarks.json')['series']
    hist = load('history.json')['companies']
    market = {c['code']: c for c in load('market-latest.json')['companies']}
    grid = bench['XU100']['d']
    xu = series_on(grid, bench['XU100'])
    usd = series_on(grid, bench['USDTRY'])
    px = {c: series_on(grid, s) for c, s in prices.items()}
    shares = {c: market[c]['marketCap'] / market[c]['price'] for c in px if c in market and market[c].get('price') and market[c].get('marketCap')}
    rows_of = statements(hist)
    codes = sorted(px)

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

    # 2. Factor scores today (on the last grid date; momentum skips the latest 4 weeks)
    last = len(grid) - 1
    vals = factor_values(last, codes, px, grid, rows_of, shares)
    sc = scores(vals)
    today = {c: {k: round(v) for k, v in s.items() if v is not None} for c, s in sc.items()}

    # 3. Backtests
    bt = backtest(grid, px, codes, rows_of, shares, xu, usd)

    OUT.write_text(json.dumps({'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'), 'asOf': day(grid[last]).isoformat(),
                               'method': {'step': STEP, 'liquidityCut': LIQUIDITY_CUT, 'lags': AVAILABLE},
                               'risk': risk, 'scores': today, 'backtest': bt}, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f"risk {len(risk)} · skor {len(today)} · test {bt['years']} yıl, ortalama {bt['avgStocks']} hisse")
    for f, v in bt['factors'].items():
        q = v['quintiles']
        print(f"{f:10s} Q5 yıllık {q[5]['cagr']:+.1%} ({q[5]['cagrUsd']:+.1%} $) · Q1 {q[1]['cagr']:+.1%} · fark yıllık {v['spread']['annual']:+.1%} t={v['spread']['tstat']} · XU100'ü geçme {v['spread']['hitVsXu100']:.0%}")
    print(f"XU100 {bt['xu100']['cagr']:+.1%} ({bt['xu100']['cagrUsd']:+.1%} $) · eşit ağırlıklı evren {bt['universe']['cagr']:+.1%}")


if __name__ == '__main__':
    main()
