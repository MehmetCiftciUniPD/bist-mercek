"""screens.py: low beta (Frazzini and Pedersen 2014) and cash capital increases (Loughran and Ritter 1995), offline."""
import numpy as np


def test_beta_recovers_known_exposure(research):
    sc = research('screens')
    rng = np.random.default_rng(7)
    n = 700
    m = rng.normal(0, .015, n)
    days = np.arange(n)
    market = (days, np.cumsum(m))
    for true in (0.4, 1.0, 1.6):
        c = 10 * np.exp(np.cumsum(true * m + rng.normal(0, .004, n)))
        b = sc.beta_series(days, c, market)
        assert np.isnan(b[:sc.BETA_WIN]).all() and np.isfinite(b[sc.BETA_WIN + sc.BETA_LAG:]).all()
        assert abs(b[-1] - true) < .12


def test_beta_matches_the_plain_formula_and_uses_no_later_bar(research):
    sc = research('screens')
    rng = np.random.default_rng(3)
    n, w, k = 500, 252, 3
    m, days = np.cumsum(rng.normal(0, .02, n)), np.arange(n) * 2
    c = np.exp(.7 * m + np.cumsum(rng.normal(0, .02, n)))
    own = np.log(c)
    j = 400
    a, b = np.diff(own)[j - w:j], np.diff(m)[j - w:j]
    a3, b3 = (own[k:] - own[:-k])[j - w:j - k + 1], (m[k:] - m[:-k])[j - w:j - k + 1]
    want = np.corrcoef(a3, b3)[0, 1] * a.std() / b.std()
    full = sc.beta_series(days, c, (days, m))
    assert abs(full[j] - want) < 1e-9
    assert abs(sc.beta_series(days[:j + 1], c[:j + 1], (days[:j + 1], m[:j + 1]))[-1] - full[j]) < 1e-9


def test_a_halted_share_is_compared_over_the_same_days(research):
    """A share without bars for a while returns over the whole gap; the market's return must span the same gap."""
    sc = research('screens')
    rng = np.random.default_rng(5)
    n = 600
    m, days = np.cumsum(rng.normal(0, .02, n)), np.arange(n)
    keep = np.r_[0:450, 480:600]
    b = sc.beta_series(days[keep], np.exp(m)[keep], (days, m))
    assert abs(b[-1] - 1) < 1e-6


def test_market_index_is_the_mean_return(research):
    sc = research('screens')
    ind = {'A': {'d': np.array([1, 2, 3]), 'r': np.array([0, .10, np.nan])}, 'B': {'d': np.array([1, 2, 3]), 'r': np.array([0, .02, -.04])}}
    days, level = sc.market_index(ind)
    assert list(days) == [2, 3]
    assert np.allclose(np.diff(np.insert(level, 0, 0)), np.log([1.06, .96]))


def test_cash_raised_is_read_from_the_annual_statement_known_that_day(research):
    from datetime import date
    sc = research('screens')
    row = lambda d, p, raised: (d, p, {'assets': 100.0, 'capitalIncrease': raised})
    rows = [row(date(2024, 3, 1), '2023/12', 0.0), row(date(2024, 5, 1), '2024/3', 50.0), row(date(2025, 3, 1), '2024/12', 8.0)]
    assert sc.fundamentals(rows, date(2024, 6, 1), None)['issue'] == 0          # the quarter is not an annual statement
    assert sc.fundamentals(rows, date(2025, 2, 28), None)['issue'] == 0         # not published yet
    assert sc.fundamentals(rows, date(2025, 3, 1), None)['issue'] == .08
    assert 'issue' not in sc.fundamentals([row(date(2024, 3, 1), '2023/12', None)], date(2024, 6, 1), None)   # unknown is not zero
