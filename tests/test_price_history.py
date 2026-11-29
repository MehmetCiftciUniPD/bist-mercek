"""Weekly bars and bonus adjustments (confirmed defects, fixed 2026-11-29).

Yahoo stamps a weekly bar with the first day of its week (Istanbul midnight)
while the close is the week's last close; points must carry the last weekday
of their week so that "close on or before day X" never reads a later close.
A KAP bonus issue may only be applied where Yahoo's daily series still shows
the unadjusted cliff (KLRHO was divided twice).
"""
from datetime import date, datetime, timedelta, timezone

import pytest

IST = timezone(timedelta(hours=3))
EPOCH = date(1970, 1, 1)


def day(y, m, d):
    return (date(y, m, d) - EPOCH).days


def stamp(y, m, d, hour=0):
    return int(datetime(y, m, d, hour, tzinfo=IST).timestamp())


@pytest.fixture(scope='module')
def ph(research):
    return research('price-history')


def test_monday_week_is_dated_friday(ph):
    assert ph.week_end(stamp(2026, 11, 16), day(2026, 12, 31)) == day(2026, 11, 20)


def test_wednesday_week_is_dated_tuesday(ph):
    # ARMGD: Yahoo anchored its weeks on Wednesdays.
    assert ph.week_end(stamp(2025, 11, 26), day(2026, 12, 31)) == day(2025, 12, 2)


def test_current_week_is_capped_at_reference_day(ph):
    assert ph.week_end(stamp(2026, 11, 23), day(2026, 11, 25)) == day(2026, 11, 25)


def payload(bars):
    return {'chart': {'result': [{'meta': {'currency': 'TRY'}, 'timestamp': [t for t, _ in bars],
                                  'indicators': {'quote': [{'close': [c for _, c in bars]}]}}]}}


def weekly(start, closes):
    """Weekly bars starting on Mondays from `start` (a date)."""
    return [(int(datetime(start.year, start.month, start.day, tzinfo=IST).timestamp()) + 7 * 86400 * i, c)
            for i, c in enumerate(closes)]


def test_series_never_dates_a_close_before_its_week_ends(ph, monkeypatch):
    bars = weekly(date(2026, 9, 7), [10 + i * 0.1 for i in range(12)])
    bars.append((stamp(2026, 11, 27, 18), 11.5))      # extra point for the latest session
    monkeypatch.setattr(ph, 'fetch', lambda code, url=ph.API: payload(bars))
    out, why = ph.series('TEST', 11.5, day(2026, 11, 27))
    assert why is None
    assert out['d'][-1] == day(2026, 11, 27) and out['c'][-1] == 11.5
    for d in out['d'][:-1]:
        assert (d + 3) % 7 == 4                         # every full week ends on a Friday
    assert len(out['d']) == len(set(out['d']))


def daily_payload(closes, first):
    return payload([(stamp(first.year, first.month, first.day, 18) + 86400 * i, c) for i, c in enumerate(closes)])


@pytest.mark.parametrize('cliff,expect_adjusted', [(False, False), (True, True)])
def test_bonus_applied_only_where_daily_series_shows_cliff(ph, monkeypatch, cliff, expect_adjusted):
    weeks = weekly(date(2026, 7, 6), [100.0] * 10 + [52.0] * 10)
    first_daily = date(2026, 8, 30)
    closes = [100.0] * 10 + ([52.0] if cliff else [100.0]) + [52.0 if cliff else 100.0] * 20
    event = day(2026, 9, 14)

    def fake(code, url=ph.API):
        return daily_payload(closes, first_daily) if 'interval=1d' in url else payload(weeks)
    monkeypatch.setattr(ph, 'fetch', fake)
    out, why = ph.series('TEST', 52.0, day(2026, 12, 31), bonuses=[(event, 100, 'https://example.invalid')])
    assert why is None
    assert ('adj' in out) is expect_adjusted
    assert (out['c'][0] == 50.0) is expect_adjusted


def test_small_bonus_within_price_limit_is_never_applied(ph, monkeypatch):
    weeks = weekly(date(2026, 7, 6), [100.0] * 10 + [92.0] * 10)
    monkeypatch.setattr(ph, 'fetch', lambda code, url=ph.API: payload(weeks))
    out, _ = ph.series('TEST', 92.0, day(2026, 12, 31), bonuses=[(day(2026, 9, 14), 8, 'u')])
    assert 'adj' not in out
