"""EVDS client: parsing, chaining two CPI bases, and nothing written without a key."""
import io
import json
from datetime import date


class Resp(io.BytesIO):
    pass


def opener_for(payloads, seen):
    def opener(req, timeout=0):
        seen.append((req.full_url, req.headers.get('Key')))
        url = req.full_url
        for code, items in payloads.items():
            if f'series={code}&' in url:
                return Resp(json.dumps({'items': items}).encode())
        raise OSError('no route')
    return opener


def test_fetch_parses_items_skips_empty_cells_and_sends_the_key_in_a_header(research):
    ev = research('evds')
    seen = []
    op = opener_for({'TP.TUKFIY2025.GENEL': [{'Tarih': '2025-1', 'TP_TUKFIY2025_GENEL': '102.5'},
                                             {'Tarih': '2025-2', 'TP_TUKFIY2025_GENEL': None}]}, seen)
    got = ev.fetch('TP.TUKFIY2025.GENEL', date(2025, 1, 1), date(2025, 3, 1), 'k3y', opener=op)
    assert got == [('2025-1', 102.5)]
    assert seen[0][1] == 'k3y' and 'k3y' not in seen[0][0]           # key only in the header, never in the URL
    assert ev.fetch('TP.X', date(2025, 1, 1), date(2025, 3, 1), 'k', opener=op) == []


def test_chain_rescales_the_old_index_on_the_newest_common_month(research):
    ev = research('evds')
    new = [('2025-1', 100.0), ('2025-2', 102.0)]
    old = [('2024-12', 500.0), ('2025-1', 520.0), ('2025-2', 530.4)]
    cpi, chained = ev.chain(new, old)
    assert chained
    assert cpi['2025-02'] == 102.0 and cpi['2025-01'] == 100.0
    assert abs(cpi['2024-12'] - 500.0 * 100.0 / 520.0) < 1e-3       # ratio and switch on 2025-01, the first common month
    # The month across the switch keeps the old index's own inflation (520 / 500 = 4%), whatever the later ratio.
    assert abs(cpi['2025-01'] / cpi['2024-12'] - 520.0 / 500.0) < 1e-6
    only, ok = ev.chain(new, [('2024-11', 1.0)])
    assert not ok and list(only) == ['2025-01', '2025-02']


def test_without_a_key_nothing_is_written(research, monkeypatch, tmp_path):
    ev = research('evds')
    monkeypatch.delenv('EVDS_API_KEY', raising=False)
    monkeypatch.setattr(ev, 'OUT', tmp_path / 'tr-macro.json')
    ev.main()
    assert not (tmp_path / 'tr-macro.json').exists()


def test_daily_dates_and_weeks(research):
    ev = research('evds')
    d = ev.day_number('03-12-2026')
    assert ev.weekly_last([(d, 40.0), (d + 1, 41.0), (d + 7, 39.5)]) == {(d + 3) // 7: 41.0, (d + 10) // 7: 39.5}


def test_lab_reads_tr_macro_only_when_present(research, tmp_path, monkeypatch):
    lab = research('lab_data')
    import json as _json
    from pathlib import Path
    weeks = list(range(100, 170))
    doc = {'cpi': {'m': ['2025-01', '2025-02'], 'v': [100.0, 102.0], 'base': '2025=100'},
           'funding': {'w': weeks[:60], 'v': [40.0 + i * 0.1 for i in range(60)]}}
    root = tmp_path / 'repo'; (root / 'data').mkdir(parents=True); (root / 'research').mkdir()
    (root / 'data' / 'tr-macro.json').write_text(_json.dumps(doc))
    monkeypatch.setattr(lab, '__file__', str(root / 'research' / 'lab_data.py'))
    out = lab.tr_macro(weeks)
    assert out['cpi']['v'] == [100.0, 102.0]
    pol = out['_policy']
    assert abs(pol[0] - 0.1) < 1e-9 and pol[59] is None and len(pol) == len(weeks) - 1   # missing weeks stay None
    (root / 'data' / 'tr-macro.json').unlink()
    assert lab.tr_macro(weeks) == {}


def test_a_new_year_does_not_shorten_the_series(research, monkeypatch, tmp_path):
    """2027-01-01: 'this year - 6' would have started the series in 2021 and dropped the year of the oldest statements."""
    evds = research('evds')
    asked = []

    class Clock(evds.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2027, 1, 2, 5, 0, tzinfo=tz)
    monkeypatch.setattr(evds, 'datetime', Clock)
    monkeypatch.setattr(evds, 'fetch', lambda code, start, end, key: asked.append((code, start.isoformat())) or [])
    monkeypatch.setenv('EVDS_API_KEY', 'x')
    evds.main()
    assert dict(asked)[evds.CPI_OLD] == '2020-01-01'
