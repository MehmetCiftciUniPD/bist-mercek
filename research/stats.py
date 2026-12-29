"""Statistics shared by the backtests: HAC t-statistics and false-discovery-rate control.

- newey_west_t(x, lags): t-statistic of the mean of a time series with a
  Newey-West (Bartlett kernel) long-run variance, for overlapping or
  autocorrelated observations (a 21-day holding period overlaps the next
  monthly observation).
- p_two_sided(t): normal approximation; with fewer than about 30
  observations it is slightly optimistic, which is stated where shown.
- benjamini_hochberg(p): adjusted p-values (q) controlling the false
  discovery rate across a family of tests; None stays None and is not
  counted as a test.
"""
import math


def newey_west_t(x, lags=1):
    """t-statistic of mean(x) with Newey-West standard error; None when undefined."""
    x = [float(v) for v in x if v is not None and math.isfinite(v)]
    n = len(x)
    if n < 3:
        return None
    m = sum(x) / n
    e = [v - m for v in x]
    s = sum(v * v for v in e) / n
    for k in range(1, min(lags, n - 1) + 1):
        w = 1 - k / (lags + 1)
        s += 2 * w * sum(e[i] * e[i - k] for i in range(k, n)) / n
    if s <= 0:
        return None
    return m / math.sqrt(s / n)


def overlap_t(x, overlap):
    """t-statistic of the mean of returns over `overlap` steps that start at every step.

    The `overlap` - 1 neighbours share part of the holding period, so their covariance counts in full; the next `overlap`
    lags fade to zero (trapezoid kernel). On 203 weeks of pure chance it calls 7.1% significant at 5%, Bartlett weights
    over the same 7 lags 9.5% and one schedule of separate periods 6.7% (2026-12-26, 4,000 runs)."""
    x = [float(v) for v in x if v is not None and math.isfinite(v)]
    n = len(x)
    if n < 3 * overlap:
        return None
    m = sum(x) / n
    e = [v - m for v in x]
    s = sum(v * v for v in e) / n
    for k in range(1, min(2 * overlap - 1, n - 1) + 1):
        w = 1.0 if k < overlap else 1 - (k - overlap + 1) / (overlap + 1)
        s += 2 * w * sum(e[i] * e[i - k] for i in range(k, n)) / n
    return m / math.sqrt(s / n) if s > 0 else None


def p_two_sided(t):
    return None if t is None else math.erfc(abs(t) / math.sqrt(2))


def benjamini_hochberg(pvalues):
    """BH-adjusted p-values in the input order; None entries are skipped (not counted)."""
    idx = [i for i, p in enumerate(pvalues) if p is not None]
    m = len(idx)
    out = [None] * len(pvalues)
    if not m:
        return out
    order = sorted(idx, key=lambda i: pvalues[i])
    running = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        running = min(running, pvalues[i] * m / rank)
        out[i] = min(running, 1.0)
    return out


def survives_cost(sign, gross, net):
    """Whether an effect of direction `sign` is still there after its trading cost (gross - net). For a negative effect the
    cost works against the opposite trade: until 2026-12-29 the net figure's sign was compared, which every losing rule
    passed, since cost only makes it more negative (Apex Algo Engine: -0.67% a month, cost 0.80%)."""
    if net is None:
        return False
    gross = net if gross is None else gross
    return sign * gross - (gross - net) > 0
