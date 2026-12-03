"""Execution assumptions shared by the backtests (screens, indicator lab, factors).

Timing: a signal computed from a session's closing prices is executed at the
close of the next session (ENTRY_LAG = 1). Trading at the very close that
produced the signal would use a price nobody could still get.

Costs are assumptions, not observed fills. Per side (one buy or one sell):
  low   0.10%  liquid share, low-commission account, tight spread
  base  0.20%  typical retail commission plus half a spread in BIST's liquid half
  high  0.40%  wider spreads (smaller caps), higher commission
A round trip costs twice that; a monthly rebalance costs 2 x side x turnover.

Price limits and halts: a share whose close sits at the upper daily limit (at least LOCK above the
previous close and at the day's high) usually closed with an unfilled buy queue, so a buy at that close
is rejected; a sell at a close at the lower limit is likewise not filled and waits, however long, for the
first close off the limit (a halted share for its next trade). When the data end first, the position is
marked at its last close and counted as unsold: it is never dropped, which would remove the worst losses.
A share with no bar on the entry session (a halt or suspension) cannot be bought that day: the buy is
rejected, never filled at an earlier, stale close. Rejected buys, delayed sells and unsold positions are
counted and reported.

Capacity: the portfolio size (million TL) at which, with equal weights, the
least liquid holding would be `PARTICIPATION` of its 60-day average daily
traded value. Above it, fills would move the price and the results overstate
what is achievable. Historical liquidity at the decision date is used.
"""
import numpy as np

ENTRY_LAG = 1
LOCK = 0.095          # BIST limit is ±10% of the base price, rounded to the tick: 9.5% leaves room for rounding
SCENARIOS = {'low': 0.001, 'base': 0.002, 'high': 0.004}
PARTICIPATION = 0.10


def round_trip(scenario='base'):
    return 2 * SCENARIOS[scenario]


def rebalance_cost(turnover, scenario='base'):
    """Cost of replacing `turnover` (0-1, one-way share of the portfolio) at a rebalance."""
    return 2 * SCENARIOS[scenario] * turnover


def capacity(advs, participation=PARTICIPATION):
    """Equal-weight portfolio size (same unit as advs) before the least liquid holding exceeds `participation` of ADV."""
    advs = [a for a in advs if a is not None and a > 0]
    if not advs:
        return None
    return len(advs) * min(advs) * participation


def limit_locks(c, h, l):
    """(up, down) boolean arrays: closes at the upper / lower daily limit (see above). The first bar, a missing
    previous close or a missing high / low is never a limit close."""
    c, h, l = (np.asarray(x, float) for x in (c, h, l))
    prev = np.concatenate([[np.nan], c[:-1]])
    with np.errstate(invalid='ignore', divide='ignore'):
        r = c / prev - 1
        up = (r >= LOCK) & (c >= h * 0.999)
        down = (r <= -LOCK) & (c <= l * 1.001)
    return up & np.isfinite(r), down & np.isfinite(r)


def buy_at(days, c, up, day):
    """Index of the bar on `day` when a buy at its close fills: the share traded that day and did not close at the
    upper limit. None otherwise (rejected)."""
    k = int(np.searchsorted(days, day))
    if k < len(days) and days[k] == day and not up[k] and c[k] > 0:
        return k
    return None


def sell_at(days, c, down, day):
    """(index, unsold) of a sell placed for the close of `day`: the first bar on or after `day` whose close is
    not at the lower limit. When there is none (the data end while the share is still locked or halted), the
    position is marked at the share's last close on or before the end of the data (unsold=True); None only when
    the share has no bar at all."""
    k = int(np.searchsorted(days, day))
    for j in range(k, len(days)):
        if not down[j] and c[j] > 0:
            return j, False
    return (len(days) - 1, True) if len(days) else None


def sell_prices(close, down):
    """Matrix version on a common session grid (rows: shares, columns: sessions; NaN where a share has no bar):
    for a sell placed at each column, the close it fills at (the first column from it with a bar off the lower
    limit), the number of columns waited, and whether it is unsold (no such column: marked at the share's last
    close in the row, waited = -1)."""
    n, T = close.shape
    ok = np.isfinite(close) & ~down
    cols = np.where(ok, np.arange(T)[None, :], T)
    nxt = np.minimum.accumulate(cols[:, ::-1], axis=1)[:, ::-1]
    good = nxt < T
    price = np.full_like(close, np.nan)
    rows = np.nonzero(good)
    price[rows] = close[rows[0], nxt[rows]]
    has = np.isfinite(close)
    last_col = np.where(has.any(axis=1), T - 1 - np.argmax(has[:, ::-1], axis=1), -1)
    unsold = ~good & (last_col >= 0)[:, None]
    r, t = np.nonzero(unsold)
    price[r, t] = close[r, last_col[r]]
    waited = np.where(good, nxt - np.arange(T)[None, :], -1)
    return price, waited, unsold
