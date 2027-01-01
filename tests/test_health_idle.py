"""health.py: a source whose publisher issued nothing new is stated, not counted as a failure."""
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=3))


def test_source_idle(research):
    h = research('health')
    now = datetime(2026, 12, 3, 21, 0, tzinfo=IST)
    seen = {'at': '2026-12-03T18:30+03:00', 'sourceLatest': '2026-11-10'}
    assert 'yeni liste yayımlamadı' in h.source_idle(seen, '2026-11-10', now)
    assert h.source_idle({**seen, 'sourceLatest': '2026-12-01'}, '2026-11-10', now) is None   # newer on the source: our failure
    assert h.source_idle({**seen, 'at': '2026-11-20T10:00+03:00'}, '2026-11-10', now) is None  # not checked lately
    assert h.source_idle(None, '2026-11-10', now) is None
    assert h.source_idle({'at': seen['at']}, '2026-11-10', now) is None                       # source date unknown


def test_close_missed(research):
    # 2026-12-10: the close run's prices.py failed (a cut-off read); the table was last read at 14:38.
    h = research('health')
    evening = datetime(2026, 12, 10, 20, 20, tzinfo=IST)
    assert 'son kapanıştan sonra okunmadı' in h.close_missed('2026-12-10T14:38+03:00', evening)
    assert h.close_missed('2026-12-10T19:59+03:00', evening) is None            # read after the 19:40 slot
    assert h.close_missed('2026-12-10T14:38+03:00', datetime(2026, 12, 10, 19, 0, tzinfo=IST)) is None   # before the slot
    assert h.close_missed('2026-12-11T20:01+03:00', datetime(2026, 12, 13, 12, 0, tzinfo=IST)) is None   # weekend: Friday's
    assert h.close_missed('2026-12-11T14:00+03:00', datetime(2026, 12, 13, 12, 0, tzinfo=IST)) is not None
    assert h.close_missed(None, evening) is None


def test_foreign_source_checked(research):
    # İş Yatırım's daily foreign-ratio table stopped appearing on Foreks after 2026-12-08.
    f, h = research('foreign-ratios'), research('health')
    feed = {'fetchedAt': '2026-12-14T21:49+03:00', 'items': {
        'a': {'title': 'ANALİZ- Günlük Yabancı Oranları Tablosu (İş Yatırım)', 'date': '2026-12-08T09:17', 'file': 'x'},
        'b': {'title': 'ANALİZ- Kredi ve Mevduat Faiz Oranları (Bizim Menkul)', 'date': '2026-12-11T10:29', 'file': 'y'}}}
    seen = f.source_checked(feed)
    assert seen == {'at': '2026-12-14T21:49+03:00', 'sourceLatest': '2026-12-08'}
    now = datetime(2026, 12, 14, 22, 0, tzinfo=IST)
    assert 'yayımlamadı' in h.source_idle(seen, '2026-12-08', now)
    # a newer table on the source, even one without a link, keeps it a failure
    feed['items']['c'] = {'title': 'ANALİZ- Günlük Yabancı Oranları Tablosu (İş Yatırım)', 'date': '2026-12-14T09:10'}
    assert h.source_idle(f.source_checked(feed), '2026-12-08', now) is None
    assert f.source_checked({'items': {}})['sourceLatest'] is None


def test_signal_study_age(research):
    # The full study's day (studyAsOf) is checked apart from today's marks (todayAt).
    h = research('health')
    check = {c[0]: c for c in h.CHECKS}
    get = check['signalstudy'][3]
    doc = {'todayAt': '2026-12-12T21:43+03:00', 'indicators': [{'ok': True}] * 60}
    assert get(doc) == (None, 60)                                   # no study date: "tarih yok", a failure
    assert get({**doc, 'studyAsOf': '2026-12-11'}) == ('2026-12-11', 60)
    assert check['signalstudy'][4] == 9 and check['signals'][3](doc)[0] == doc['todayAt']


def test_foreign_ratios_short_table_is_retried(research, tmp_path, monkeypatch):
    # A table read too short is skipped but not marked read, so the next run tries it again.
    import json
    f = research('foreign-ratios')
    (tmp_path / 'kap-universe.json').write_text(json.dumps({'companies': [{'codes': ['THYAO']}]}))
    (tmp_path / 'foreks-reports.json').write_text(json.dumps({'fetchedAt': '2026-12-14T09:30+03:00', 'items': {
        'a': {'title': 'ANALİZ- Günlük Yabancı Oranları Tablosu (İş Yatırım)', 'date': '2026-12-14T09:17', 'file': 'https://x/a.pdf'}}}))
    day = (datetime.now(IST) - timedelta(days=3)).strftime('%Y-%m-%d')        # inside the 120 days kept
    (tmp_path / 'foreign-ratios.json').write_text(json.dumps({'date': day, 'movers': {}, 'days': {day: {'THYAO': 50.1}}, 'read': ['old']}))
    monkeypatch.setattr(f, 'DATA', tmp_path)
    monkeypatch.setattr(f, 'OUT', tmp_path / 'foreign-ratios.json')
    monkeypatch.setattr(f, 'shutil', type('S', (), {'which': staticmethod(lambda n: '/usr/bin/' + n)}))

    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'%PDF'
    monkeypatch.setattr(f, 'urlopen', lambda *a, **k: Resp())
    monkeypatch.setattr(f.subprocess, 'run', lambda *a, **k: type('R', (), {'stdout': '14/12/2026\nkısa tablo'.encode()})())
    f.main()
    out = json.loads((tmp_path / 'foreign-ratios.json').read_text())
    assert out['read'] == ['old'] and list(out['days']) == [day] and out['date'] == day


def test_new_freshness_checks(research):
    # benchmarks, panel, data confidence and splits had no freshness check before 2026-12-13.
    check = {c[0]: c for c in research('health').CHECKS}
    get = lambda name, doc: check[name][3](doc)
    assert get('benchmarks', {'asOf': '2026-12-11', 'series': {'XU100': [], 'USDTRY': [], 'GOLD': [], 'EURTRY': []}}) == ('2026-12-11', 4)
    assert get('panel', {'generatedAt': '2026-12-13T09:00+03:00', 'coverage': {'observations': 15612}}) == ('2026-12-13T09:00+03:00', 15612)
    assert get('confidence', {'generatedAt': 'x', 'companies': {'A': {}, 'B': {}}}) == ('x', 2)
    assert get('splits', {'generatedAt': 'x', 'coverage': {'shares': 627}}) == ('x', 627)
    assert get('panel', {}) == (None, 0) and get('benchmarks', {}) == (None, 0)          # missing: "tarih yok"
    assert check['benchmarks'][4] == 9                                                 # weekly (Saturday duty)


def test_a_report_read_from_kap_counts_as_current(research, tmp_path, monkeypatch):
    health = research('health')
    monkeypatch.setattr(health, 'DATA', tmp_path)
    import statement_basis      # the one health.py imports
    monkeypatch.setattr(statement_basis, 'load', lambda data: {'B': {'early': ['2026/12']}, 'C': {'periods': ['2026/9']}})
    registry = {'companies': {'A': {'status': 'current', 'kapLatest': '2026/12'}, 'B': {'status': 'pending', 'kapLatest': '2026/12'},
                              'C': {'status': 'pending', 'kapLatest': '2026/12'}}}
    assert health.statements_current(registry) == 2


def test_ai_texts_have_two_weeks_after_a_new_report(research, tmp_path, monkeypatch):
    """Hundreds of annual reports come within days and some 48 texts are written a night: a queue, not a fault."""
    import json
    from datetime import date
    h = research('health')
    monkeypatch.setattr(h, 'DATA', tmp_path)
    (tmp_path / 'history.json').write_text(json.dumps({'companies': {c: {'periods': ['2026/9', '2026/12']} for c in 'ABC'}}))
    (tmp_path / 'statement-registry.json').write_text(json.dumps({'companies': {c: {'periods': {'2026/12': ['2027-03-10T18:00', '1', 1]}} for c in 'AB'}}))
    texts = {'A': {'periods': ['2026/9', '2026/12']}, 'B': {'periods': ['2026/9']}, 'C': {'periods': ['2026/9']}}
    assert h.ai_current(texts, date(2027, 3, 24)) == 2       # C: no filing date, not excused
    assert h.ai_current(texts, date(2027, 3, 25)) == 1
