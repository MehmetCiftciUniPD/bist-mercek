"""market-events.py: a notice KAP does not give must cost that notice only, and be asked again by the next run."""
import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research'))


@pytest.fixture
def me(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('market_events', ROOT / 'research' / 'market-events.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, 'DATA', tmp_path)
    monkeypatch.setattr(m, 'OUT', tmp_path / 'market-events.json')
    monkeypatch.setattr(m.time, 'sleep', lambda s: None)
    (tmp_path / 'kap-universe.json').write_text(json.dumps({'companies': [{'codes': ['AAA']}, {'codes': ['BBB']}]}))
    day = (datetime.now() - timedelta(days=1)).strftime('%d.%m.%Y') + ' 10:00:00'
    rows = [{'disclosureIndex': i, 'stockCodes': c, 'publishDate': day, 'summary': 'x'} for i, c in ((11, 'AAA'), (12, 'BBB'))]
    monkeypatch.setattr(m, 'search_all', lambda oid, days: rows if oid == m.SUBJECTS['dividends'] else [])
    monkeypatch.setattr(m.ins, 'search', lambda *a: [])
    monkeypatch.setattr(sys, 'argv', ['market-events.py', '--days', '7'])
    return m


def stored(m):
    return json.loads(m.OUT.read_text())['events']


def test_an_unreadable_notice_is_left_for_the_next_run(me, monkeypatch, capsys):
    def body(index):
        if index == '11':
            raise HTTPError('u', 503, 'dolu', {}, None)
        return 'metin'
    monkeypatch.setattr(me, 'body', body)
    me.main()
    assert set(stored(me)) == {'12'} and '1 bildirimi vermedi' in capsys.readouterr().out
    monkeypatch.setattr(me, 'body', lambda index: 'metin')
    me.main()
    assert set(stored(me)) == {'11', '12'}


def test_a_failed_search_keeps_the_other_kinds(me, monkeypatch):
    before = me.search_all

    def search(oid, days):
        if oid == me.SUBJECTS['capital']:
            raise TimeoutError('yanıt yok')
        return before(oid, days)
    monkeypatch.setattr(me, 'search_all', search)
    monkeypatch.setattr(me, 'body', lambda index: 'metin')
    me.main()
    assert set(stored(me)) == {'11', '12'}


def test_nothing_more_is_asked_after_the_request_limit(me):
    asked = []

    def read(index):
        asked.append(index)
        raise HTTPError('u', 429, 'sınır', {}, None)
    opened = me.Opener(read)
    assert [opened(i) for i in 'abc'] == [None] * 3 and asked == ['a'] and opened.failed == ['a', 'b', 'c']
    asked.clear()

    def slow(index):
        asked.append(index)
        raise TimeoutError('yok')
    opened = me.Opener(slow)
    for i in range(60):
        opened(str(i))
    assert len(asked) == me.Opener.MOST


def test_page_text_keeps_kaps_answer(me, monkeypatch):
    def refuse(*a, **k):
        raise HTTPError('u', 429, 'sınır', {}, None)
    monkeypatch.setattr(me.ins, 'urlopen', refuse)
    monkeypatch.setattr(me.trades.ins, 'urlopen', refuse)      # insider-trades.py loads its own copy
    monkeypatch.setattr(me.ins.time, 'sleep', lambda s: None)
    assert me.ins.page('1') is None
    with pytest.raises(HTTPError) as error:
        me.trades.page_text('1')
    assert error.value.code == 429


@pytest.mark.parametrize('summary, text, end', [
    # REEDR 2026-11-27, RYSAS 2026-08-14
    ('İç kaynaklardan yapılması planlanan sermaye artışı başvurumuzun geri çekilmesi hk.', '', 'withdrawn'),
    ('Tahsisli sermaye artırımı kararının yürürlükten kaldırılması Hk.', '', 'withdrawn'),
    # EPLAS, EUHOL, AKSUE: the subject does not say it
    ('Başvurusunun Sonucu Hakkında', 'satış duyurusunun onaylanması talebinin olumsuz karşılanmasına karar verilmiştir.', 'refused'),
    ('Tahsisli Sermaye Artırımı Başvurusu Hakkında', 'karara bağlanmış olup,tahsisli sermaye artırımı talebimiz olumsuz karşılanmıştır.', 'refused'),
    ('SPK Başvuru Sonucu', "söz konusu başvurumuzun 10.12.2026 tarih ve E-298-105.01 ilgili yazıyla işlemden kaldırıldığı tebliğ edilmiştir.", 'struck'),
    # ALKA, YKSLN: a new decision that replaces an older one; KRTEK: the unsold shares of a finished issue
    ('Bedelli Sermaye Artırımına İlişkin Yönetim Kurulu Kararı', 'tahsisli sermaye artırımından görülen lüzum üzerine vazgeçilmesine ve kararın iptal edilmesine', None),
    ('Rüçhan Haklarının Kullanılmasının Sonra Kalan Payların İptali Hk.', 'kalan paylar iptal edilmiştir.', None),
    ('Bedelsiz Sermaye Artırımına İlişkin SPK Onayı', 'SPK tarafından onaylanmıştır. Fiyat olumsuz etkilenebilir.', None),
])
def test_a_notice_that_ends_the_process(me, summary, text, end):
    assert me.ended(summary, text) == end


def test_the_end_is_stored(me, monkeypatch):
    day = (datetime.now() - timedelta(days=1)).strftime('%d.%m.%Y') + ' 10:00:00'
    rows = [{'disclosureIndex': 21, 'stockCodes': 'AAA', 'publishDate': day, 'summary': 'Bedelsiz başvurumuzun geri çekilmesi'}]
    monkeypatch.setattr(me, 'search_all', lambda oid, days: rows if oid == me.SUBJECTS['capital'] else [])
    monkeypatch.setattr(me, 'body', lambda index: '%300 oranında bedelsiz')
    me.main()
    assert stored(me)['21']['ended'] == 'withdrawn' and stored(me)['21']['type'] == 'bedelsiz'
