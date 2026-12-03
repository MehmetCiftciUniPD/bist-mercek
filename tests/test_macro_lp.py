"""Local projections recover a known distributed-lag response and skip missing weeks."""
import numpy as np


def test_recovers_cumulative_response(research):
    lp = research('macro-lp')
    rng = np.random.default_rng(3)
    T = 2000
    s, o = rng.normal(0, 1, T), rng.normal(0, 1, T)
    y = np.zeros(T)
    for t in range(2, T):                       # y responds 0.5 now and 0.3 a week later; o adds 0.2
        y[t] = 0.5 * s[t] + 0.3 * s[t - 1] + 0.2 * o[t] + rng.normal(0, 0.5)
    res = lp.project(list(y), {'s': list(s), 'o': list(o)}, 's', horizons=3)
    b = [r[0] for r in res]
    assert abs(b[0] - 0.5) < 0.05 and abs(b[1] - 0.8) < 0.08 and abs(b[3] - 0.8) < 0.15
    assert all(r[2] > 1900 for r in res)


def test_missing_weeks_are_dropped_and_short_samples_give_none(research):
    lp = research('macro-lp')
    rng = np.random.default_rng(4)
    T = 400
    s = list(rng.normal(0, 1, T)); y = list(rng.normal(0, 1, T)); o = list(rng.normal(0, 1, T))
    full = lp.project(y, {'s': s, 'o': o}, 's', horizons=0)[0][2]
    s[200] = None
    assert lp.project(y, {'s': s, 'o': o}, 's', horizons=0)[0][2] < full        # the gap is dropped, not filled
    assert lp.project(y[:100], {'s': s[:100], 'o': o[:100]}, 's', horizons=0) is None
    assert lp.changes({1: 10.0, 2: 11.0, 4: 12.0}, [1, 2, 3, 4], 'diff') == [1.0, None, None]


def test_hac_equals_ols_errors_without_lags_and_homoskedastic_size(research):
    lp = research('macro-lp')
    rng = np.random.default_rng(5)
    X = np.column_stack([np.ones(500), rng.normal(0, 1, 500)])
    y = X @ np.array([1.0, 2.0]) + rng.normal(0, 1, 500)
    b, se = lp.ols_hac(y, X, 0)
    assert abs(b[1] - 2.0) < 0.15 and 0.03 < se[1] < 0.06
