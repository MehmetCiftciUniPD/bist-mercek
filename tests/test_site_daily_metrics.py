"""Daily-bar measures for the list: the lowest close on file and the last session's relative volume."""
import pytest


@pytest.fixture(scope='module')
def site(research):
    return research('site')


def bars(c, v=None, d=None):
    return {'d': d if d is not None else list(range(len(c))), 'c': list(c), **({'v': list(v)} if v is not None else {})}


def test_low_is_the_lowest_close_on_file(site):
    assert site.daily_metrics(bars(list(range(100, 130))))['lo52'] == 100
    # fewer than 20 bars: no 52-week figure rather than a claim from a handful
    assert site.daily_metrics(bars([5, 6, 7])) == {}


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
    assert site.daily_metrics(bars(list(range(25)))) == {'lo52': 0}
