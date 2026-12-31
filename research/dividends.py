"""Total-return (dividend-adjusted) daily series for the backtests.

The daily cache (daily-prices.py) holds split-adjusted closes, not adjusted for cash dividends, and Yahoo's
dividend events (`divs`: [day, gross amount per share] on the ex-date, on the same split-adjusted scale). A
return across an ex-date then misses the dividend, so dividend payers (value, low volatility) look worse.

adjust() scales every price before an ex-date by f = 1 - amount / (close on the session before it), the
usual backward adjustment: the return between any two days then includes the dividends paid between them,
and nothing later changes it (a ratio of two earlier prices is unaffected by a later dividend), so signals
on adjusted levels see no future information. Open, high and low are scaled with the close, so a limit
close on an ex-date is judged against the dividend-adjusted base price, as Borsa İstanbul does.
The raw close is kept as `craw` for traded value and liquidity.

An event after the last bar is ignored (not in the data yet). One is skipped, and counted, when its ex-date is
at or before the series start, when the amount is half the
previous close or more, or when a dividend of at least 5% would turn the ex-date into a gain of more than 11%
(the price did not fall by anything like the amount: a mis-scaled Yahoo amount, or a stale close). Checked
against KAP's dividend notices since 2026-07-27 (48): 30 agree within 2% after split scaling, 4 are instalments
(Yahoo lists each payment), 14 have no Yahoo event (ex-date still ahead or missing at Yahoo; a missing event
understates the return, it adds no look-ahead). Gross
dividends: withholding tax is not deducted.
"""
import numpy as np

MAX_YIELD = 0.5
BIG, MAX_GAIN = 0.05, 0.11   # 0.11: a limit-up ex-date can reach +10.01% after tick rounding


def adjust(series):
    """(adjusted series, applied, skipped): a copy with c, o, h, l scaled for the dividends, `craw` (the traded
    close) and `divYield` added."""
    d = series['d']
    c = np.asarray(series['c'], float)
    factor = np.ones(len(d))
    applied, skipped, yields = 0, 0, {}
    for day, amount in series.get('divs') or []:
        i = int(np.searchsorted(d, day))          # the ex-date bar, or the first bar after it
        if i >= len(d):
            continue                              # ex-date after the last bar: not in the data yet
        if i == 0 or not c[i - 1] > 0 or amount / c[i - 1] >= MAX_YIELD:
            skipped += 1
            continue
        y = amount / c[i - 1]
        if y >= BIG and c[i] / (c[i - 1] * (1 - y)) - 1 > MAX_GAIN:
            skipped += 1
            continue
        factor[:i] *= 1 - amount / c[i - 1]
        yields[int(d[i])] = yields.get(int(d[i]), 0.0) + y
        applied += 1
    out = dict(series)
    out['craw'] = list(series.get('craw', series['c']))   # a mended series (price_checks.mended) brings its own
    out['divYield'] = yields                      # {ex-date bar: amount / previous close}, applied events only (a dict: never sliced)
    if 'craw' in series and series.get('divs'):   # a yield is the amount over the traded close: put it on that scale
        at = lambda day: max(0, min(int(np.searchsorted(d, day)), len(d)) - 1)
        out['divs'] = [[day, amount * series['craw'][at(day)] / c[at(day)]] if c[at(day)] else [day, amount] for day, amount in series['divs']]
    for key in ('c', 'o', 'h', 'l'):
        if key in series:
            out[key] = list(np.asarray(series[key], float) * factor)
    return out, applied, skipped


def adjust_all(daily):
    """(daily with every series adjusted, {'shares', 'applied', 'skipped'}). Series without `divs` (an older cache)
    are returned unchanged apart from `craw`."""
    out, applied, skipped, shares = {}, 0, 0, 0
    for code, s in daily.items():
        out[code], a, k = adjust(s)
        applied += a
        skipped += k
        shares += a > 0
    return out, {'shares': shares, 'applied': applied, 'skipped': skipped,
                 'source': 'Yahoo Finance (events=div)' if any('divs' in s for s in daily.values()) else None}


INDEX_TOP = 100


def index_yield(daily, shares_at, top=INDEX_TOP):
    """{ex-date: dividend return of a BIST 100 proxy}. Estimate for a total-return benchmark: Yahoo has XU100
    only as a price index, and Borsa İstanbul's return index (XU100_CFNNTLTL) has no free history.

    The proxy holds the `top` shares by market cap (traded close x point-in-time shares, `shares_at(code, day)`)
    on the first session of each month, weighted by market cap and drifting with the traded close until the
    session before the ex-date. Its dividend return on a day is the weighted sum of the members' dividend yields
    (`divYield` from adjust()). XU100 itself weights by free-float market cap and changes members quarterly, so
    this is an approximation of the level of the index's dividend yield, not of its exact timing. Prices,
    ranking dates and dividends are point in time; the weights are not strictly: the candidates are today's
    listed shares, and a share without a usable point-in-time count uses today's (`shares_at`)."""
    cal = sorted({int(d) for s in daily.values() for d in s['d']})
    start, month = {}, None
    for d in cal:                                   # first session of each month
        m = (np.datetime64('1970-01-01') + np.timedelta64(d, 'D')).astype('datetime64[M]')
        if m != month:
            start[m], month = d, m
    starts = sorted(start.values())
    pos = {c: {int(d): i for i, d in enumerate(s['d'])} for c, s in daily.items()}
    events = {}
    for c, s in daily.items():
        for d, y in (s.get('divYield') or {}).items():
            events.setdefault(int(d), []).append((c, y))
    ranked = {}

    def members(m):
        if m not in ranked:
            caps = {}
            for c, s in daily.items():
                i = pos[c].get(m)
                n = shares_at(c, m) if i is not None else None
                if n and s['craw'][i] > 0:
                    caps[c] = s['craw'][i] * n
            ranked[m] = dict(sorted(caps.items(), key=lambda kv: -kv[1])[:top])
        return ranked[m]

    out = {}
    for t in sorted(events):
        k = int(np.searchsorted(starts, t, side='left')) - 1   # the last month start strictly before t
        if k < 0:
            continue
        m = starts[k]
        caps = members(m)
        if len(caps) < top // 2:
            continue
        weight, total = {}, 0.0
        for c, cap in caps.items():
            s, p = daily[c], pos[c]
            j = int(np.searchsorted(s['d'], t, side='left')) - 1   # the share's last session before t
            if j < p[m]:
                continue
            w = cap * s['craw'][j] / s['craw'][p[m]]
            weight[c] = w
            total += w
        if total > 0:
            out[t] = sum(weight[c] * y for c, y in events[t] if c in weight) / total
    return out


def total_return_factor(days, dividend):
    """Cumulative (1 + dividend return) up to and including each day in `days` (sorted day numbers)."""
    ex = sorted(dividend)
    out, f, k = [], 1.0, 0
    for d in days:
        while k < len(ex) and ex[k] <= d:
            f *= 1 + dividend[ex[k]]
            k += 1
        out.append(f)
    return out


def index_summary(dividend):
    """Calendar-year dividend return (%) of the index proxy, for the outputs."""
    years = {}
    for d, v in dividend.items():
        y = str((np.datetime64('1970-01-01') + np.timedelta64(int(d), 'D')).astype('datetime64[Y]'))
        years[y] = years.get(y, 1.0) * (1 + v)
    return {'top': INDEX_TOP, 'exDates': len(dividend), 'byYear': {y: round((f - 1) * 100, 2) for y, f in sorted(years.items())},
            'rule': 'XU100 fiyat endeksi x (1 + en büyük 100 hissenin piyasa değeri ağırlıklı temettü verimi), her temettü gününde; tahmin'}
