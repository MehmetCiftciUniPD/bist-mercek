"""site.year_return: from the close a year before to the newest official close, with the index and the dollar of both days."""
from datetime import date

DAY = (date(2026, 12, 30) - date(1970, 1, 1)).days
MARKS = [['2025-12-30', 10000.0, 40.0, 4000.0], ['2026-12-30', 12000.0, 50.0, 4800.0]]


def test_year_return_ends_on_the_newest_close(research):
    site = research('site')
    bars = {'d': [DAY - 366, DAY - 365, DAY - 364, DAY], 'c': [9.0, 10.0, 11.0, 6.0]}
    assert site.year_return(bars, MARKS) == {'tl': -0.4, 'usd': -0.52, 'rel': -0.5, 'gold': -0.6, 'from': '2025-12-30', 'to': '2026-12-30'}
    assert 'gold' not in site.year_return(bars, [MARKS[0][:3] + [None], MARKS[1]])
    assert site.year_return(bars, MARKS, {'d': DAY - 400})['tl'] == -0.4 and site.year_return(bars, MARKS, {'d': DAY - 100}) is None
    holiday = {'d': [DAY - 370, DAY - 364, DAY], 'c': [8.0, 11.0, 6.0]}
    assert site.year_return(holiday, MARKS)['tl'] == -0.25              # the last close on or before the day


def test_year_return_needs_both_ends(research):
    site = research('site')
    old = {'d': [DAY - 365, DAY - 1], 'c': [10.0, 6.0]}                         # bars of an earlier session
    young = {'d': [DAY - 200, DAY], 'c': [10.0, 6.0]}
    gap = {'d': [DAY - 380, DAY], 'c': [10.0, 6.0]}
    assert all(site.year_return(b, MARKS) is None for b in (old, young, gap, {}))
    whole = {'d': [DAY - 365, DAY], 'c': [10.0, 6.0]}
    assert site.year_return(whole, []) is None and site.year_return(whole, None) is None
    ahead = {'d': whole['d'] + [DAY + 1], 'c': [10.0, 6.0, 7.0]}                # the short evening run's bars, the table a session behind
    assert site.year_return(ahead, MARKS) == site.year_return(whole, MARKS)


def test_session_marks_need_the_day_itself(research):
    p = research('prices')
    full = {'d': [DAY - 366, DAY - 365, DAY - 1, DAY], 'xu': [9.0, 10.0, 11.0, 12.0], 'usd': [39.0, 40.0, 49.0, 50.0]}
    late = {k: v[:3] for k, v in full.items()}
    ask = {'THYAO': late, 'GARAN': full}
    assert p.session_marks('2026-12-30', lambda c, a, b: ask[c], lambda: {'2025-12-29': 4000.0, '2026-12-23': 4700.0}) == [
        ['2025-12-30', 10.0, 40.0, 4000.0], ['2026-12-30', 12.0, 50.0, None]]       # gold a week old is not that day's
    assert p.session_marks('2026-12-30', lambda c, a, b: late) == []
    assert p.session_marks('2026-12-30', lambda c, a, b: 1 / 0) == []
