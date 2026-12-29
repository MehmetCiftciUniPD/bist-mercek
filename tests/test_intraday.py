"""Intraday chart bars (research/intraday.py) and their carry-over at publish (research/intraday_merge.py)."""
import json

import pytest

DAY = 20805                     # 2026-12-18, a Friday
OPEN = DAY * 86400 - 3 * 3600   # 00:00 Istanbul of that day, in UTC seconds


@pytest.fixture(scope='module')
def intraday(research):
    return research('intraday')


@pytest.fixture(scope='module')
def merge(research):
    return research('intraday_merge')


def payload(rows, currency='TRY'):
    """rows: (seconds, o, h, l, c, v)."""
    return {'chart': {'result': [{'meta': {'currency': currency}, 'timestamp': [r[0] for r in rows],
                                  'indicators': {'quote': [{k: [r[i + 1] for r in rows] for i, k in
                                                            enumerate(('open', 'high', 'low', 'close', 'volume'))}]}}]}}


def session(day_open, n=24, price=100.0, step=0.1):
    """n hourly bars from 09:30 Istanbul with rising closes; the first and last have a volume of 0 (auctions)."""
    out = []
    for i in range(n):
        c = price + step * i
        out.append((day_open + 9 * 3600 + 1800 + 3600 * (i % 10) + 86400 * (i // 10), c - 0.05, c + 0.1, c - 0.1, c, 0 if i % 10 in (0, 9) else 1000 + i))
    return out


def test_bars_end_on_the_reading_session_and_auction_volume_is_missing(intraday):
    rows = session(OPEN - 2 * 86400, n=30)          # Wednesday, Thursday, Friday (10 bars each)
    got, why = intraday.parse(payload(rows), rows[-1][4], DAY)
    assert why is None and len(got) == 30
    assert got[0][5] is None and got[1][5] == 1001  # Yahoo's 0 on an auction bar is not zero trading
    assert intraday.local_day(got[-1][0]) == DAY


def test_bars_after_the_reading_session_are_not_kept(intraday):
    rows = session(OPEN - 2 * 86400, n=30) + session(OPEN + 86400 * 3, n=3, price=110)   # Monday, still trading
    got, why = intraday.parse(payload(rows), 102.9, DAY)
    assert why is None and intraday.local_day(got[-1][0]) == DAY and len(got) == 30


def test_a_missing_last_session_or_a_wrong_close_is_transient(intraday):
    rows = session(OPEN - 3 * 86400, n=30)          # ends on Thursday
    assert intraday.parse(payload(rows), rows[-1][4], DAY)[1] == intraday.STALE
    rows = session(OPEN - 2 * 86400, n=30)
    assert intraday.parse(payload(rows), rows[-1][4] * 1.02, DAY)[1] == intraday.MISMATCH
    assert intraday.parse(payload(rows, 'USD'), rows[-1][4], DAY)[0] is None


def test_broken_bars_are_dropped_and_a_split_cuts_the_history(intraday):
    rows = session(OPEN - 2 * 86400, n=30)
    rows[5] = (rows[5][0], 100, 99, 101, 100, 5)    # high below low
    rows[6] = (rows[6][0], None, 101, 99, 100, 5)
    got, _ = intraday.parse(payload(rows), rows[-1][4], DAY)
    assert len(got) == 28
    rows = session(OPEN - 2 * 86400, n=30)
    split = [(t, o / 2, h / 2, l / 2, c / 2, v) if i < 10 else (t, o, h, l, c, v) for i, (t, o, h, l, c, v) in enumerate(rows)]
    got, _ = intraday.parse(payload(split), rows[-1][4], DAY)
    assert len(got) == 20 and got[0][0] == rows[10][0]


def test_each_session_is_held_against_its_daily_candle(intraday):
    at = lambda day, h: day * 86400 - 3 * 3600 + h * 3600
    rows = [(at(DAY - 1, 10), 100, 110, 99, 101, 500), (at(DAY - 1, 11), 101, 102, 100, 101, 600),      # 110 was the close before
            (at(DAY, 10), 100, 102, 98, 101, 400), (at(DAY, 11), 101, 103, 100, 102, 300)]
    daily = {DAY - 1: (102, 99, 101, 1000), DAY: (103, 98, 102, 750)}
    got = intraday.against_daily(rows, daily)
    assert got[0][2] == 101 and got[1][2] == 102                    # the false wick falls back to the bar's body
    assert [r[5] for r in got] == [None, None, 400, 300]            # 1,100 shares in the bars of a 1,000-share day
    assert intraday.against_daily(rows, {}) == rows
    assert intraday.against_daily(rows, {DAY - 1: (51, 49, 50, 1), DAY: (52, 49, 51, 1)}) == rows   # another price basis


def test_run_keeps_the_intervals_that_passed(intraday):
    good = payload(session(OPEN - 2 * 86400, n=30))
    close = session(OPEN - 2 * 86400, n=30)[-1][4]
    seen = []
    get = lambda code, interval, span: seen.append((interval, span)) or (good if interval == '60m' else None)
    code, doc, why = intraday.run('THYAO', close, DAY, '2026-12-18', get)
    assert why is None and set(doc) == {'date', 'h'} and len(doc['h']['dt']) == 29 and doc['h']['d'] == doc['date'] and doc['h']['v'][0] is None
    assert seen == [('60m', '1y'), ('15m', '60d')]
    assert intraday.run('THYAO', close, DAY, '2026-12-18', lambda *a: None)[1] is None


def test_merge_carries_missing_and_newer_published_files(merge, tmp_path):
    mine, pub = tmp_path / 'mine', tmp_path / 'pub'
    mine.mkdir(); pub.mkdir()
    (mine / 'A.json').write_text(json.dumps({'date': '2026-12-18', 'x': 'mine'}))
    (mine / 'B.json').write_text(json.dumps({'date': '2026-12-17', 'x': 'mine'}))
    (pub / 'A.json').write_text(json.dumps({'date': '2026-12-17', 'x': 'pub'}))
    (pub / 'B.json').write_text(json.dumps({'date': '2026-12-18', 'x': 'pub'}))
    (pub / 'C.json').write_text(json.dumps({'date': '2026-12-16', 'x': 'pub'}))
    assert merge.merge(mine, pub) == (1, 1, 0)
    read = lambda n: json.loads((mine / n).read_text())['x']
    assert (read('A.json'), read('B.json'), read('C.json')) == ('mine', 'pub', 'pub')


def test_merge_fills_a_failed_series_from_the_published_file(merge, tmp_path):
    mine, pub = tmp_path / 'mine', tmp_path / 'pub'
    mine.mkdir(); pub.mkdir()
    (mine / 'A.json').write_text(json.dumps({'date': '2026-12-18', 'm': {'t0': 2, 'd': '2026-12-18'}}))
    (pub / 'A.json').write_text(json.dumps({'date': '2026-12-17', 'h': {'t0': 1}, 'm': {'t0': 0}}))
    assert merge.merge(mine, pub) == (0, 0, 1)
    doc = json.loads((mine / 'A.json').read_text())
    assert doc['m'] == {'t0': 2, 'd': '2026-12-18'} and doc['h'] == {'t0': 1, 'd': '2026-12-17'}
    assert merge.merge(mine, pub) == (0, 0, 0)   # nothing left to fill
