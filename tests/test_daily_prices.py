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


def chart(last_close, meta_price, meta_time):
    """Yahoo response: 40 sessions at 10.0, then 2026-12-07 (day 20794) with open, high, low and volume."""
    day = 20794
    stamps = [(day - 40 + i) * 86400 + 6 * 3600 + 1800 for i in range(41)]
    return {'chart': {'result': [{
        'meta': {'regularMarketPrice': meta_price, 'regularMarketTime': meta_time},
        'timestamp': stamps,
        'indicators': {'quote': [{'open': [10.0] * 40 + [10.2], 'high': [10.1] * 40 + [10.4],
                                  'low': [9.9] * 40 + [9.7], 'close': [10.0] * 40 + [last_close],
                                  'volume': [1000] * 41}]}}]}}


def serve(monkeypatch, body):
    import io
    import json

    class Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(dp, 'urlopen', lambda request, timeout=None: Response(json.dumps(body).encode()))


def test_session_bar_without_a_close_takes_yahoos_settled_price(monkeypatch):
    # 2026-12-07: every share's bar for the session had no close at 01:06 the next day
    serve(monkeypatch, chart(None, 9.8, 20794 * 86400 + 15 * 3600 + 540))
    _, s = dp.fetch('X', reference=9.8, ref_day=20794)
    assert s['d'][-1] == 20794 and s['c'][-1] == 9.8 and s['v'][-1] == 1000


def test_unsettled_bar_is_still_left_out(monkeypatch):
    serve(monkeypatch, chart(None, 9.8, 20794 * 86400 + 15 * 3600 + 540))
    _, s = dp.fetch('X', reference=9.0, ref_day=20794)          # 9% from the official close
    assert s['d'][-1] == 20793
    serve(monkeypatch, chart(None, 9.8, 20793 * 86400 + 15 * 3600))   # stamped the day before
    _, s = dp.fetch('X', reference=9.8, ref_day=20794)
    assert s['d'][-1] == 20793
    _, s = dp.fetch('X')                                        # no official close given
    assert s['d'][-1] == 20793


def test_wrong_split_records_are_replaced(research):
    dp = research('daily-prices')
    # TNZTP 2025-03-06 (measured) and an unknown share whose record contradicts the share count.
    assert dp.checked_splits('TNZTP', [[20153, 763587.12]], []) == [[20153, 1.707024]]
    assert dp.checked_splits('XXX', [[20153, 50.0]], [[19000, 100.0], [20152, 200.0]]) == [[20153, 2.0]]
    # A bonus with a rights issue on the same day (KCAER 2.52 against 2.91) and a split without a count stay as recorded.
    assert dp.checked_splits('KCAER', [[20055, 2.517841]], [[19000, 100.0], [20054, 291.2]]) == [[20055, 2.517841]]
    assert dp.checked_splits('YYY', [[20055, 3.0]], []) == [[20055, 3.0]]


def test_a_missing_last_session_gets_the_official_close():
    """2026-12-29: Yahoo gave no close for seven shares by the night run; their scores stood on the day before."""
    def s(*days, c=10.0, **more):
        return {'d': list(days), **{k: [c] * len(days) for k in 'cohl'}, 'v': [100] * len(days), 'splits': [], 'divs': [], **more}
    series = {**{c: s(1, 2, 3) for c in 'ABCDEF'}, 'LATE': s(1, 2), 'SAME': s(1, 2), 'OLD': s(0, 1), 'SPLIT': s(1, 2, splits=[[3, 2.0]]), 'NOPRICE': s(1, 2)}
    quotes = {c: {'price': 11.0} for c in series} | {'SAME': {'price': 10.0}, 'NOPRICE': {'price': None}}
    assert dp.add_official(series, quotes, 3) == ['LATE', 'SAME']
    late = series['LATE']
    assert late['d'] == [1, 2, 3] and late['c'][-1] == late['h'][-1] == 11.0 and len({len(late[k]) for k in 'dcohlv'}) == 1
    assert dp.summary(late)['zero60'] == 0 and dp.summary(late)['adv20'] == dp.summary(s(1, 2))['adv20']      # the volume is not known, not nought
    assert dp.summary(series['SAME'])['zero60'] == 1                                                          # no move: a session without a trade
    assert series['OLD']['d'] == [0, 1] and series['SPLIT']['d'] == [1, 2]
    # The day is missing for the market: nothing is made up from one source.
    assert dp.add_official({'A': s(1, 2), 'B': s(1, 2), 'C': s(1, 2, 3)}, quotes, 3) == []
