"""live.py: the 5-minute intraday bars are parsed per share and the session day is the one with a volume record."""
import io
import json
from datetime import datetime, timezone

from conftest import load

lv = load('live')


def stamp(day, hhmm):
    h, m = map(int, hhmm.split(':'))
    return int(datetime(2026, 12, day, h, m, tzinfo=lv.ISTANBUL).timestamp())


def test_bars_of_keeps_closes_and_dates():
    item = {'response': [{'timestamp': [stamp(16, '17:55'), stamp(16, '18:00'), stamp(17, '09:55'), stamp(17, '10:00')],
                          'indicators': {'quote': [{'close': [10.0, 10.5, 10.6, None]}]}}]}
    bars, dates = lv.bars_of(item)
    assert bars == [['17:55', 10.0, 0], ['18:00', 10.5, 0], ['09:55', 10.6, 0]]
    assert dates == ['2026-12-16', '2026-12-16', '2026-12-17']


def test_sessions_picks_the_day_with_volume_and_counts_its_bars():
    """Yahoo sends zero-volume placeholder bars for the day before; the session day is the one with volume."""
    ts = [stamp(16, '17:55'), stamp(16, '18:00'), stamp(17, '09:55'), stamp(17, '10:00'), stamp(17, '10:05')]
    item = {'response': [{'timestamp': ts, 'indicators': {'quote': [{'close': [10.0, 10.1, 10.2, 10.3, 10.4],
                                                                         'volume': [0, 0, 500, 600, 700]}]}}]}
    bars, info = lv.sessions(item)
    assert info == {'day': '2026-12-17', 'count': 3}          # the two days before have no volume: placeholders
    assert len(bars) == 5                                     # the flat list is kept whole
    assert lv.sessions({'response': [{'timestamp': [], 'indicators': {'quote': [{'close': []}]}}]}) == (None, None)
