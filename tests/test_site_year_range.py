"""52-week range (site.year_range): weekly closes plus the latest official close."""
import pytest


@pytest.fixture(scope='module')
def site(research):
    return research('site')


def series(closes, last=20813):   # 20813 = 2026-12-26
    n = len(closes)
    return {'d': [last - 7 * (n - 1 - i) for i in range(n)], 'c': closes}


W = [20.0] * 25 + [15.0] * 25


def test_a_new_low_this_week_is_in_the_range(site):
    assert site.year_range(series(W), 13.92, '2026-12-28', None, None) == (20.0, 13.92)


def test_close_inside_or_missing_changes_nothing(site):
    assert site.year_range(series(W), 17.0, '2026-12-28', None, None) == (20.0, 15.0)
    assert site.year_range(series(W), None, '2026-12-28', None, None) == (20.0, 15.0)


def test_older_close_and_split_after_the_last_bar_are_left_out(site):
    assert site.year_range(series(W), 1.0, '2026-12-01', None, None) == (20.0, 15.0)
    assert site.year_range(series(W), 1.0, '2026-12-28', '2026-12-28', None) == (20.0, 15.0)


def test_short_or_broken_series_has_no_range(site):
    assert site.year_range(series(W[:39]), 17.0, '2026-12-28', None, None) is None
    assert site.year_range(series(W), 17.0, '2026-12-28', None, {'d': 20800}) is None


SESSIONS = [['2025-12-31', 1, 1, 1], ['2026-12-31', 1, 1, 1]]


def daily(closes, last=20818):   # 20818 = 2026-12-31
    return {'d': [last - len(closes) + 1 + i for i in range(len(closes))], 'c': closes}


def test_daily_closes_hold_the_turns_inside_a_week(site):
    bars = daily([99.0] * 5 + [10.0] * 200 + [12.5] + [10.0] * 100 + [7.9] + [10.0] * 62 + [9.0])
    assert site.daily_range(bars, SESSIONS, 9.0) == (12.5, 7.9)            # 99 is a year and more ago


def test_daily_range_is_withheld_when_the_bars_do_not_fit(site):
    full = [10.0] * 370
    assert site.daily_range(daily(full), SESSIONS, 10.0) == (10.0, 10.0)
    assert site.daily_range(daily(full, 20817), SESSIONS, 10.0) is None     # the newest session is missing
    assert site.daily_range(daily(full), SESSIONS, 5.0) is None             # a split the bars do not know
    assert site.daily_range(daily(full[:200]), SESSIONS, 10.0) is None      # listed during the year
    assert site.daily_range(daily(full), SESSIONS, 10.0, {'d': 20700}) is None
    assert site.daily_range({}, SESSIONS, 10.0) is None and site.daily_range(daily(full), None, 10.0) is None


def test_the_daily_bars_come_before_the_build():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / 'research' / 'publish-site.sh').read_text()
    assert text.index('fetch -q --depth 1 origin gh-pages') < text.index('smc_merge.py') < text.index('research/site.py"')
