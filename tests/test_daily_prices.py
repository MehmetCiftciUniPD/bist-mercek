"""Daily prices: an unfinished session's bar is never stored as a close."""
from datetime import datetime, timedelta, timezone

from conftest import load

dp = load('daily-prices')
IST = timezone(timedelta(hours=3))
DAY = (datetime(2026, 12, 1).date() - datetime(1970, 1, 1).date()).days
S = {'d': [DAY - 1, DAY], 'c': [10.0, 11.0], 'v': [5, 1], 'o': [9, 10], 'h': [10, 11], 'l': [9, 10], 'splits': [[DAY - 1, 2.0]]}


def test_drops_todays_bar_during_the_session():
    out = dp.drop_unfinished(S, datetime(2026, 12, 1, 10, 18, tzinfo=IST))
    assert out['d'] == [DAY - 1] and out['c'] == [10.0] and out['v'] == [5]
    assert out['splits'] == [[DAY - 1, 2.0]]                     # events are not bars


def test_keeps_it_after_the_close_and_on_other_days():
    assert dp.drop_unfinished(S, datetime(2026, 12, 1, 18, 45, tzinfo=IST)) is S
    assert dp.drop_unfinished(S, datetime(2026, 12, 2, 9, 0, tzinfo=IST)) is S   # yesterday's bar is final
