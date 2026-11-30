"""Shared statistics against hand-computed values."""
import math

import pytest
import stats


def test_newey_west_zero_lags_equals_plain_t_with_population_variance():
    x = [1.0, 2.0, 3.0, 4.0, 5.0]
    m, var = 3.0, 2.0                       # population variance
    assert stats.newey_west_t(x, lags=0) == pytest.approx(m / math.sqrt(var / 5))


def test_positive_autocorrelation_shrinks_t():
    x = [1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 0.5, 0.5, 0.5, 0.5]
    assert stats.newey_west_t(x, lags=3) < stats.newey_west_t(x, lags=0)


def test_undefined_cases():
    assert stats.newey_west_t([1.0, 1.0]) is None
    assert stats.newey_west_t([2.0, 2.0, 2.0]) is None     # zero variance


def test_two_sided_p():
    assert stats.p_two_sided(1.959964) == pytest.approx(0.05, abs=1e-4)
    assert stats.p_two_sided(None) is None


def test_benjamini_hochberg_known_example():
    p = [0.01, 0.04, 0.03, 0.005, None]
    q = stats.benjamini_hochberg(p)
    # m = 4: sorted 0.005, 0.01, 0.03, 0.04 -> 0.02, 0.02, 0.04, 0.04
    assert q == [pytest.approx(0.02), pytest.approx(0.04), pytest.approx(0.04), pytest.approx(0.02), None]
