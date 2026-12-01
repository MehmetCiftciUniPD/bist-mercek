"""Panel regression: fixed effects removed exactly, coefficients recovered, clustered errors sane."""
import numpy as np

from conftest import load

pn = load('panel')


def synthetic(seed=1, firms=60, months=40, b=(0.02, -0.01, 0.0, 0.005, 0.0)):
    rng = np.random.default_rng(seed)
    a = rng.normal(0, 0.03, firms)
    d = rng.normal(0, 0.05, months)
    panel = []
    for i in range(firms):
        for t in range(months):
            if rng.random() < 0.15:                 # unbalanced
                continue
            z = rng.normal(size=5)
            y = float(np.dot(b, z) + a[i] + d[t] + rng.normal(0, 0.02))
            panel.append({'code': f'F{i}', 'month': f'2020-{t:03d}', 'y': y, **{'z_' + k: z[j] for j, k in enumerate(pn.VARS)}})
    return panel, b


def test_demean_removes_both_group_means():
    g1 = np.array([0, 0, 1, 1, 1, 2]); g2 = np.array([0, 1, 0, 1, 1, 0])
    M = np.random.default_rng(0).normal(size=(6, 2))
    D = pn.demean(M, g1, g2)
    for g in (g1, g2):
        for k in set(g):
            assert np.allclose(D[g == k].mean(axis=0), 0, atol=1e-8)


def test_two_way_recovers_known_coefficients():
    panel, b = synthetic()
    m = pn.fit(panel, firm_fe=True)
    for j, k in enumerate(pn.VARS):
        c = m['coef'][k]
        assert abs(c['b'] - b[j]) < 4 * c['se'] and c['se'] > 0
    assert abs(m['coef']['mom']['t']) > 10 and abs(m['coef']['max']['t']) < 4


def test_month_effects_only_also_unbiased_here():
    panel, b = synthetic(seed=2)
    m = pn.fit(panel, firm_fe=False)
    assert abs(m['coef']['mom']['b'] - b[0]) < 4 * m['coef']['mom']['se']


def test_month_ends():
    import datetime
    d0 = (datetime.date(2026, 1, 29) - datetime.date(1970, 1, 1)).days
    days = [d0, d0 + 1, d0 + 4, d0 + 5]          # Jan 29, Jan 30, Feb 2, Feb 3
    assert pn.month_ends(days) == [1, 3]
