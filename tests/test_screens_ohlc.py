"""screens.py rules on daily high/low: Wilder's ADX and NR7 (offline, synthetic series)."""
import numpy as np


def test_adx_rises_in_a_steady_trend(research):
    sc = research('screens')
    c = np.linspace(10, 30, 200)
    a, pdi, mdi = sc.adx(c * 1.01, c * 0.99, c)
    assert np.isnan(a[:27]).all() and np.isfinite(a[27])   # 14 bars for DI, 14 more for the ADX
    assert a[-1] > 25 and pdi[-1] > mdi[-1]
    a, pdi, mdi = sc.adx(c[::-1] * 1.01, c[::-1] * 0.99, c[::-1])
    assert a[-1] > 25 and mdi[-1] > pdi[-1]


def test_nr7_range_skips_locked_days(research):
    sc = research('screens')
    n = 300
    c = 10 + np.cumsum(np.full(n, 0.01))
    s = {'d': list(range(n)), 'c': list(c), 'v': [1e6] * n, 'h': list(c * 1.02), 'l': list(c * 0.98)}
    x = sc.indicators(s)
    assert np.isfinite(x['rng'][-1]) and x['rng'][-1] > 0
    s['h'][-1] = s['l'][-1] = s['c'][-1] = c[-2] * 1.1   # a day locked at the upper limit: no real range
    x = sc.indicators(s)
    assert np.isnan(x['rng'][-1])


def test_dividends_for_the_yield_screen_are_the_applied_ones(research):
    sc, dv = research('screens'), research('dividends')
    n = 300
    c = [10.0] * n
    s = {'d': list(range(n)), 'c': c, 'v': [1e6] * n, 'h': [10.5] * n, 'l': [9.5] * n,
         'divs': [[100, 0.5], [200, 9.0]]}            # a 90% "dividend" is implausible and not applied
    adj, applied, skipped = dv.adjust(s)
    assert (applied, skipped) == (1, 1)
    x = sc.indicators(adj)
    assert x['divs'] == [(100, 0.5)]
    # high/low arrive scaled with the close: no second scaling
    assert abs(x['c'][50] / adj['c'][50] - 1) < 1e-12 and np.isfinite(x['rng'][50])
    assert abs(x['rng'][50] - (adj['h'][50] - adj['l'][50])) < 1e-12
