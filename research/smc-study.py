"""How shares did after the smart money events the list's filters show (run by hand; prints a table, writes nothing).

The events come from smc.structure(), the code the site itself reads: a break of the last swing high or low (BOS), one against the trend
before it (CHoCH), and a sweep (a bar beyond the level that closes back inside; the first of a level). Bought at the close of the next
session, not at a limit-up close; excess over the mean of all liquid shares for the same sessions (median turnover of 60 sessions above
10 million TL). Total return, before costs, today's listed companies only: shares that left the exchange are missing. Prices are put
right as in every study (price_checks.clean). `rastgele` is a placebo of random share-days. q: Benjamini-Hochberg over the events and
holding periods, the placebo left out. The site reads the last year only, so a share's first break there can be named otherwise.
Needs the daily cache of daily-prices.py.
"""
import gzip
import json

import numpy as np
import pandas as pd

import dividends
import price_checks
import smc
from stats import benjamini_hochberg, newey_west_t, p_two_sided

CACHE = '/tmp/mercek-daily.json.gz'
HOLD, SPLIT = (1, 5, 20), 20089     # 2025-01-01


def frame(series, key):
    return pd.DataFrame({c: pd.Series(s[key], index=s['d']) for c, s in series.items() if len(s['d']) > 300 and len(s[key]) == len(s['d'])}).sort_index()


NAMES = {('BOS', 1): 'yukarı BOS', ('CHoCH', 1): 'yukarı CHoCH', ('S', 1): 'dip süpürmesi',
         ('BOS', -1): 'aşağı BOS', ('CHoCH', -1): 'aşağı CHoCH', ('S', -1): 'tepe süpürmesi'}


def found(series):
    """{event name: {code: [days]}} by the site's own rules."""
    out = {name: {} for name in NAMES.values()}
    for code, s in series.items():
        events, _, _, _, sweeps, _ = smc.structure(s['d'], s['h'], s['l'], s['c'])
        for e in events:
            out[NAMES[e['k'], e['dir']]].setdefault(code, []).append(e['d'])
        seen = set()
        for way, t, pivot in sweeps:
            if (way, pivot[1]) not in seen:
                seen.add((way, pivot[1]))
                out[NAMES['S', way]].setdefault(code, []).append(s['d'][t])
    return out


def marked(days, like):
    """The days of found() as a table of True beside the prices."""
    table = pd.DataFrame(False, like.index, like.columns)
    for code in like.columns.intersection(list(days)):
        table.loc[table.index.isin(days[code]), code] = True
    return table


def prepared(raw):
    """(prices as the chart shows them, the same with dividends), both put right and cut at a jump nobody explains. `paid`: the price
    a share really traded at, for the traded value."""
    fixed = price_checks.repaired(price_checks.on_market_days(raw))
    price = {c: {**s, 'paid': s.get('craw', s['c'])} for c, s in fixed.items()}
    total, _ = dividends.adjust_all(json.loads(json.dumps(fixed)))
    return price_checks.cut(price), price_checks.cut(total)


def main():
    with gzip.open(CACHE, 'rt') as f:
        price, adjusted = prepared(json.load(f))
    close, high, low, volume, paid, total = (frame(s, k) for s, k in ((price, 'c'), (price, 'h'), (price, 'l'), (price, 'v'), (price, 'paid'), (adjusted, 'c')))
    days = close.index[close.notna().sum(axis=1) > 100]
    close, high, low, volume, paid, total = (x.reindex(index=days, columns=close.columns) for x in (close, high, low, volume, paid, total))
    returns = total.pct_change(fill_method=None)
    returns = returns.where(returns.abs() < .25)
    liquid = (paid * volume).rolling(60, min_periods=50).median() > 10e6
    excess = returns.sub(returns.where(liquid.shift(2, fill_value=False)).mean(axis=1), axis=0)
    locked = ((close / close.shift(1) > 1.095) & (close == high)).shift(-1, fill_value=False)
    chance = pd.DataFrame(np.random.default_rng(1).random(close.shape) < .02, close.index, close.columns)
    after = {hold: sum(excess.shift(-1 - k) for k in range(1, hold + 1)) for hold in HOLD}
    rows = []
    for name, event in [*((n, marked(d, close)) for n, d in found(price).items()), ('rastgele', chance)]:
        event = event & liquid & ~locked
        event.iloc[:252] = False
        for hold in HOLD:
            values = after[hold].where(event)
            flat, daily = values.stack().dropna(), values.mean(axis=1).dropna()
            day = flat.index.get_level_values(0)
            rows.append((name, hold, len(flat), flat.mean(), flat.median(), flat[day < SPLIT].mean(), flat[day >= SPLIT].mean(),
                         newey_west_t(daily.to_numpy(), max(1, hold))))
    q = iter(benjamini_hochberg([p_two_sided(r[-1]) for r in rows if r[0] != 'rastgele']))
    print(f'{"olay":15s} seans   sayı  ortalama  ortanca  2025 öncesi  sonrası   NW t      q')
    for name, hold, n, mean, median, early, late, t in rows:
        print(f'{name:15s} {hold:5d} {n:6d}  {mean:+8.2%} {median:+8.2%}  {early:+11.2%} {late:+8.2%} {t:+6.2f}' + ('' if name == 'rastgele' else f' {next(q):6.3f}'))


if __name__ == '__main__':
    main()
