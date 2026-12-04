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
    """(adjusted series, applied, skipped): a copy with c, o, h, l scaled for the dividends and `craw` added."""
    d = series['d']
    c = np.asarray(series['c'], float)
    factor = np.ones(len(d))
    applied, skipped = 0, 0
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
        applied += 1
    out = dict(series)
    out['craw'] = list(series['c'])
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
