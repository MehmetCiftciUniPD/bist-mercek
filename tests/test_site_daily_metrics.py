"""Relative volume of the list, from the daily bars (site.daily_metrics)."""
import pytest


@pytest.fixture(scope='module')
def site(research):
    return research('site')


def bars(c, v=None, d=None):
    return {'d': d if d is not None else list(range(len(c))), 'c': list(c), **({'v': list(v)} if v is not None else {})}


def test_no_52_week_figure_from_bars_that_go_back_decades(site):
    # smc/<CODE>.json holds up to 6,800 bars (ASELS: 0.02 TL in 1999): a minimum over them is not a 52-week low.
    assert 'lo52' not in site.daily_metrics(bars([0.02] * 5000 + [226.0] * 250, [10] * 5250))


def test_relative_volume_is_last_over_the_20_before_it(site):
    m = site.daily_metrics(bars([1] * 21, [10] * 20 + [50]))
    assert m['rv20'] == 5.0
    m = site.daily_metrics(bars([1] * 21, [10] * 20 + [5]))
    assert m['rv20'] == 0.5


def test_missing_volume_is_left_out_not_zero(site):
    # the session's bar can be still being written: no volume, no ratio, and never a zero
    m = site.daily_metrics(bars([1] * 21, [10] * 20 + [None]))
    assert 'rv20' not in m
    m = site.daily_metrics(bars([1] * 21, [10] * 20 + [0]))
    assert 'rv20' not in m
    # one missing volume in the window: the mean needs all 20 clean sessions
    m = site.daily_metrics(bars([1] * 21, [10] * 19 + [None, 50]))
    assert 'rv20' not in m


def test_no_volume_series_leaves_relative_volume_out(site):
    assert site.daily_metrics(bars(list(range(25)))) == {}
