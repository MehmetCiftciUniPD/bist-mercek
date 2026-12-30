"""How shares did after the smart money breaks the list's filters show (run by hand; prints a table, writes nothing).

A break is the first close beyond the last swing high or low, confirmed ten sessions after its bar (the rule of smc.py).
Bought at the close of the next session, not at a limit-up close; excess over the mean of all liquid shares for the same
sessions (median turnover of 60 sessions above 10 million TL). Total return, before costs, today's listed companies only:
shares that left the exchange are missing. `rastgele` is a placebo of random share-days. Needs the daily cache of daily-prices.py.
"""
import gzip
import json

import numpy as np
import pandas as pd

import dividends
from stats import newey_west_t

CACHE = '/tmp/mercek-daily.json.gz'
SWING, HOLD, SPLIT = 10, (1, 5, 20), 20089     # 2025-01-01


def frame(series, key):
    return pd.DataFrame({c: pd.Series(s[key], index=s['d']) for c, s in series.items() if len(s['d']) > 300 and len(s[key]) == len(s['d'])}).sort_index()


def first_beyond(beyond, pivot):
    """The first close beyond each pivot."""
    new = (pivot != pivot.shift(1)).cumsum()
    return pd.DataFrame({c: beyond[c] & (beyond[c].groupby(new[c]).cumsum() == 1) for c in beyond})


def main():
    with gzip.open(CACHE, 'rt') as f:
        raw = json.load(f)
    adjusted, _ = dividends.adjust_all(json.loads(json.dumps(raw)))
    close, high, low, volume, total = (frame(s, k) for s, k in ((raw, 'c'), (raw, 'h'), (raw, 'l'), (raw, 'v'), (adjusted, 'c')))
    days = close.index[close.notna().sum(axis=1) > 100]
    close, high, low, volume, total = (x.reindex(index=days, columns=close.columns) for x in (close, high, low, volume, total))
    returns = total.pct_change(fill_method=None)
    returns = returns.where(returns.abs() < .25)
    liquid = (close * volume).rolling(60, min_periods=50).median() > 10e6
    excess = returns.sub(returns.where(liquid.shift(2, fill_value=False)).mean(axis=1), axis=0)
    window = 2 * SWING + 1
    top = high.where(high == high.rolling(window, center=True).max()).shift(SWING).ffill()
    bottom = low.where(low == low.rolling(window, center=True).min()).shift(SWING).ffill()
    locked = ((close / close.shift(1) > 1.095) & (close == high)).shift(-1, fill_value=False)
    chance = pd.DataFrame(np.random.default_rng(1).random(close.shape) < .02, close.index, close.columns)
    for name, event in (('yukarı kırılım', first_beyond(close > top, top)), ('aşağı kırılım', first_beyond(close < bottom, bottom)), ('rastgele', chance)):
        event = event & liquid & ~locked
        event.iloc[:252] = False
        print(f'{name}: {int(event.sum().sum())} olay')
        for hold in HOLD:
            after = sum(excess.shift(-1 - k) for k in range(1, hold + 1)).where(event)
            values, daily = after.stack(), after.mean(axis=1).dropna()
            print(f'   {hold:2d} seans: ortalama {values.mean():+.2%}, ortanca {values.median():+.2%}, NW t {newey_west_t(daily.to_numpy(), max(1, hold)):+.2f}'
                  f' · 2025 öncesi {values[values.index.get_level_values(0) < SPLIT].mean():+.2%}, sonrası {values[values.index.get_level_values(0) >= SPLIT].mean():+.2%}')


if __name__ == '__main__':
    main()
