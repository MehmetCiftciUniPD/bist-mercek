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


def test_benchmark_jump_limit_is_per_series(ph, monkeypatch):
    # VIX can more than double in a week (Feb 2018, Mar 2020); a doubling is a broken series for the others.
    closes = [15.0] * 110 + [36.0] + [30.0] * 5
    bars = weekly(date(2022, 1, 3), closes)
    ref = (datetime.fromtimestamp(bars[-1][0], IST).date() - EPOCH).days + 4
    monkeypatch.setattr(ph, 'fetch', lambda symbol, url=ph.RAW: {**payload(bars), 'chart': {'result': [{**payload(bars)['chart']['result'][0], 'meta': {'currency': 'USD'}}]}})
    assert ph.benchmark('^VIX', 'USD', ref) is None
    out = ph.benchmark('^VIX', 'USD', ref, ph.JUMP['VIX'])
    assert out and out['c'][-1] == 30.0 and len(out['c']) == len(closes)
    assert ph.benchmark('^VIX', 'TRY', ref, ph.JUMP['VIX']) is None       # wrong currency: no series


def test_new_benchmarks_are_optional(ph):
    assert set(ph.BENCHMARKS) - ph.OPTIONAL == {'XU100', 'USDTRY', 'GOLD'}
    assert ph.BENCHMARKS['US10Y'][0] == '^TNX' and ph.BENCHMARKS['BRENT'][1] == 'USD'


def test_failing_optional_benchmark_does_not_block_required(ph, monkeypatch):
    def bench(symbol, currency, reference_day, jump=2.0):
        if symbol == '^VIX':
            raise OSError('429')
        return {'d': [1], 'c': [1.0]}
    monkeypatch.setattr(ph, 'benchmark', bench)
    marks = ph.collect_benchmarks(0)
    assert set(ph.BENCHMARKS) - ph.OPTIONAL <= set(marks) and 'VIX' not in marks

    def broken(symbol, currency, reference_day, jump=2.0):
        if symbol == 'XU100.IS':
            raise OSError('429')
        return {'d': [1], 'c': [1.0]}
    monkeypatch.setattr(ph, 'benchmark', broken)
    with pytest.raises(OSError):
        ph.collect_benchmarks(0)


def test_two_points_on_the_same_monday_keep_the_later_one(ph, monkeypatch):
    # MEGAP, 2026-12-21: the week's bar and the latest session carried the same day; the series was refused as broken.
    weeks = [(int(datetime(2026, 10, 12, tzinfo=IST).timestamp()) + k * 7 * 86400, 10 + k * .1) for k in range(10)]
    bars = list(weeks)
    bars.append((weeks[-1][0] + 7 * 86400, 11.4)); bars.append((weeks[-1][0] + 7 * 86400 + 10 * 3600, 11.6))
    monkeypatch.setattr(ph, 'fetch', lambda code, url=ph.API: payload(bars))
    out, reason = ph.series('MEGAP', 11.6, day(2026, 12, 21))
    assert reason is None and out['c'][-1] == 11.6 and len(out['d']) == 11
