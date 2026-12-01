"""Event study: day 0, missing days, causal quintile breakpoints, cohort statistics."""
from datetime import date

import numpy as np
import pytest

from conftest import load

es = load('event-study')
EPOCH = date(1970, 1, 1)
day = lambda y, m, d: (date(y, m, d) - EPOCH).days
# Trading days: Thu 2026-11-26, Fri 27, Mon 30, Tue Dec 1.
DAYS = [day(2026, 11, 26), day(2026, 11, 27), day(2026, 11, 30), day(2026, 12, 1)]


def test_day_zero_uses_the_close():
    assert es.day_zero(DAYS, '2026-11-26T10:00') == 0          # published during the session
    assert es.day_zero(DAYS, '2026-11-26T18:30') == 1          # after the close: next session
    assert es.day_zero(DAYS, '2026-11-28T09:00') == 2          # Saturday: Monday
    assert es.day_zero(DAYS, '2026-12-01T19:00') is None       # no later session in the sample


def test_car_never_fills_missing_days():
    row = np.array([0.01, 0.02, np.nan, 0.03, 0.04])
    assert es.car(row, 1, 0, 1) is None                         # window [1,2] has a missing day
    assert es.car(row, 3, 0, 1) == pytest.approx(0.07)
    assert es.car(row, 3, 0, 2) is None                         # leaves the sample
    assert es.car(row, 0, -1, 0) is None


def test_abnormal_is_return_minus_equal_weighted_market():
    ret = np.array([[np.nan, 0.02, 0.01], [np.nan, 0.00, np.nan], [np.nan, 0.04, 0.03]])
    ar, market = es.abnormal(ret)
    assert market[1] == pytest.approx(0.02) and market[2] == pytest.approx(0.02)
    assert ar[0, 1] == pytest.approx(0.0) and ar[2, 2] == pytest.approx(0.01)
    assert np.isnan(ar[1, 2])


def test_returns_matrix_drops_impossible_moves():
    series = {'A': {'d': [1, 2, 3], 'c': [10, 10.5, 30]}, 'B': {'d': [1, 2, 3], 'c': [5, 5, 5]}}
    days, codes, ret = es.returns_matrix(series, min_names=1)
    assert days == [1, 2, 3] and codes == ['A', 'B']
    assert ret[0, 1] == pytest.approx(0.05)
    assert np.isnan(ret[0, 2])                                  # +186% in a day is a data error


def test_quintiles_use_only_the_previous_period():
    first = [{'period': '2024/3', 'ear': x / 100} for x in range(50)]         # reactions 0.00..0.49
    second = [{'period': '2024/6', 'ear': v} for v in (-1.0, 0.25, 5.0)]
    by = es.quintiles(first + second)
    assert all('q' not in e for e in by['2024/3'])                         # no earlier period
    assert [e['q'] for e in by['2024/6']] == [1, 3, 5]
    # A later announcement in the same period does not move an earlier one's group.
    by2 = es.quintiles(first + second + [{'period': '2024/6', 'ear': 100.0}])
    assert [e['q'] for e in by2['2024/6'][:3]] == [1, 3, 5]


def test_cohort_test_weekly_for_short_windows_and_needs_enough_cohorts():
    days = [day(2025, 1, 6) + 7 * k for k in range(12)]                    # twelve Mondays
    events = [{'i0': k, 'ear': 0.01 + 0.001 * (k % 3)} for k in range(12) for _ in range(2)]
    r = es.cohort_test(events, 'ear', days, (0, 1))
    assert r['cohort'] == 'hafta' and r['cohorts'] == 12 and r['t'] is not None
    r = es.cohort_test(events, 'ear', days, (2, 61))
    assert r['cohort'] == 'ay' and r['cohorts'] == 3 and r['t'] is None    # three months: too few
    assert es.cohort_test(events[:5], 'ear', days, (0, 1))['mean'] is None


def test_export_carries_the_stable_issuer_id():
    assert list(es.VARIABLES)[:2] == ['code', 'kap_id']
    assert all(v is None or v.isdigit() for v in list(es.KAP_IDS.values())[:50])
