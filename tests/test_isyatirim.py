"""İş Yatırım HisseTekil: rows are parsed, sorted and cached; a move is read against the day before."""
import json
from datetime import date

import isyatirim as isy


def row(d, close, adj=None, cap=100.0):
    return {'HGDG_TARIH': d, 'HG_KAPANIS': close, 'HGDG_KAPANIS': adj if adj is not None else close,
            'SERMAYE': cap, 'HG_HACIM': 1.0, 'END_DEGER': 9000.0, 'DD_DEGER': 40.0}


class Response:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_rows_are_sorted_and_dates_parsed():
    raw = [row('10-12-2026', 314.0), row('09-12-2026', 310.0), row('bad', 1.0), {'HGDG_TARIH': '08-12-2026'}]
    s = isy.parse(raw)
    assert s['d'] == [(date(2026, 12, 9) - isy.EPOCH).days, (date(2026, 12, 10) - isy.EPOCH).days]
    assert s['c'] == [310.0, 314.0] and s['cap'] == [100.0, 100.0] and s['a'] == [310.0, 314.0]


def test_move_reads_the_raw_close_and_the_share_count():
    s = isy.parse([row('09-12-2026', 4.45, cap=3774776170.0), row('10-12-2026', 18.66, cap=758500000.0)])
    m = isy.move(s, (date(2026, 12, 10) - isy.EPOCH).days)
    assert m['r'] == 3.1933 and m['cap'] == 0.2009 and m['a'] == 3.1933
    assert isy.move(s, (date(2026, 12, 9) - isy.EPOCH).days) is None      # no day before it
    assert isy.move(s, 1) is None and isy.move(None, 1) is None


def test_history_uses_the_cache_and_refetches_outside_the_window(tmp_path):
    calls = []
    body = json.dumps({'ok': True, 'value': [row('09-12-2026', 10.0), row('10-12-2026', 11.0)]}).encode('utf-8-sig')

    def opener(request, timeout=60):
        calls.append(request.full_url)
        return Response(body)

    path = tmp_path / 'isy.json.gz'
    cache = {}
    s = isy.history('AAA', date(2026, 12, 1), date(2026, 12, 16), cache=cache, path=path, now=1000, opener=opener, sleep=lambda s: None)
    assert len(calls) == 1 and 'hisse=AAA' in calls[0] and 'startdate=01-12-2026' in calls[0] and 'enddate=16-12-2026' in calls[0]
    assert s['c'] == [10.0, 11.0]
    isy.save(cache, path)
    # inside the window and fresh: served from the cache, no request
    again = isy.history('AAA', date(2026, 12, 5), date(2026, 12, 10), path=path, now=2000, opener=opener, sleep=lambda s: None)
    assert len(calls) == 1 and again['c'] == [10.0, 11.0]
    # outside the window: fetched again, over the union of both windows
    isy.history('AAA', date(2026, 11, 1), date(2026, 12, 16), path=path, now=2000, opener=opener, sleep=lambda s: None)
    assert len(calls) == 2 and 'startdate=01-11-2026' in calls[1]
    # stale cache: fetched again
    isy.history('AAA', date(2026, 12, 5), date(2026, 12, 10), path=path, now=2000 + isy.FRESH + 1, opener=opener, sleep=lambda s: None)
    assert len(calls) == 3
    # no rows: None
    empty = lambda r, timeout=60: Response(b'{"ok":true,"value":[]}')
    assert isy.history('ZZZ', date(2026, 12, 1), date(2026, 12, 16), cache={}, path=path, now=1000, opener=empty, sleep=lambda s: None) is None
