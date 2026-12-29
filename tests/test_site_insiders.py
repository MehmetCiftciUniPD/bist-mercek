"""Insider de-duplication (confirmed defects, fixed 2026-11-29)."""
import pytest


@pytest.fixture(scope='module')
def site(research):
    return research('insider_rows')


def trade(who, buy, start, end, date='2026-09-16'):
    return {'date': date, 'buy': buy, 'sell': 0.0, 'startPct': start, 'endPct': end, 'who': who}


def notice(who, rows, text='', codes=('KLRHO',), targets=None, url='x'):
    return {'codes': list(codes), 'who': who, 'text': text, 'url': url, 'published': '2026-09-17T09:00', 'rows': rows, **({'targets': targets} if targets else {})}


def row(buy, start, end, before, after, date='2026-09-16'):
    return {'date': date, 'buy': buy, 'sell': 0.0, 'start': start, 'end': end, 'startPct': before, 'endPct': after}


def test_three_holders_buying_the_same_amount_are_three_trades(site):
    # KLRHO: KAP lists 29% each for the three brothers; one purchase of 5.8m each was shown as one until 2026-12-29.
    rows = [row(5_800_000.0, None, None, 26.33, 26.69)]
    out = site.by_code([notice(n, rows, url=n) for n in ('ÜMİT KİLER', 'VAHİT KİLER', 'NAHİT KİLER')])['KLRHO']
    assert len(out) == 3 and not set(out[0]) & set(site.INNER)
    # EUHOL 2026-12-18: three investment trusts bought 200,000 each; company notices, keyed by the company that filed.
    rows = [row(200_000.0, 0.0, 200_000.0, 0.0, 0.13)]
    out = site.by_code([notice('', rows, codes=[c], targets=['EUHOL'], url=c) for c in ('EUYO', 'ETYAT', 'EUKYO')])['EUHOL']
    assert sorted(x['who'] for x in out) == ['ETYAT', 'EUKYO', 'EUYO']


def test_a_group_acting_together_reports_one_trade(site):
    # TKFEN 2026-09-30: CDC bought 5,000 and Cevahir 375,000; both tables show the group's 380,000.
    rows = [row(380_000.0, 137991329.0, 138371329.0, 37.295, 37.397)]
    pair = [notice(n, rows, 'Ayrıca, ortaklığımızla birlikte hareket eden ...', codes=['TKFEN'], url=n) for n in ('CEVAHİR', 'CDC')]
    assert len(site.by_code(pair)['TKFEN']) == 1


def test_a_row_left_from_the_day_before_is_dropped(site):
    new, left = row(127_303.0, 88537091.0, 88664394.0, 5.9, 5.91), row(700_000.0, 88537091.0, 88664394.0, 5.9, 5.91)      # IZMDC 2026-12-08
    assert site.clean([new, left]) == [new] and site.clean([left, new]) == [new]
    assert site.clean([new, dict(new)]) == [new]
    alone = row(2_035_550.0, 9491089.0, 11526642.0, 4.94, 6.0)          # KRSTL: three shares off, but the only row
    assert site.clean([alone]) == [alone]
    several = [row(87_642.0, 183442133.0, 183529775.0, 30.12, 30.13), row(87_642.0, 183542133.0, 183629775.0, 30.13, 30.15)]    # GENKM: two trades
    assert site.clean(several) == several


def test_different_people_with_different_holdings_stay_separate(site):
    rows = [trade('A', 1000.0, 10.0, 10.1), trade('B', 1000.0, 5.0, 5.1)]
    assert len(site.dedupe(rows)) == 2


def test_company_refiling_is_dropped_even_with_other_share_after(site):
    # KRSTL: company wrote 7.27%, the insider 7.24% for the same trade.
    rows = [dict(trade('', 1_913_634.0, None, 7.27, '2026-11-25')), trade('KRİSTAL', 1_913_634.0, 7.0, 7.24, '2026-11-25')]
    out = site.dedupe(rows)
    assert len(out) == 1 and out[0]['who'] == 'KRİSTAL'


def test_company_only_filing_is_kept(site):
    assert len(site.dedupe([trade('', 500.0, None, 3.0)])) == 1


def test_a_filers_later_notice_replaces_the_earlier_one(site):
    # AZTEK 2026-11-30: the second notice says the first left out 168,053 shares. Both counted until 2026-12-29.
    first = {**trade('MAZLUM', 1_025_497.0, 37.73, 37.84, '2026-11-30'), 'by': 'MAZLUM', 'pub': '2026-12-01T09:05', 'start': 377329107.0, 'url': 'a'}
    second = {**first, 'buy': 1_193_550.0, 'endPct': 37.85, 'pub': '2026-12-03T14:16', 'url': 'b'}
    assert [x['buy'] for x in site.dedupe([first, second])] == [1_193_550.0]
    # METRO 2026-12-09: Atlas and Metro YO each sold 600,000 of it.
    a = {**trade('', 0.0, 0.98, 0.86, '2026-12-09'), 'sell': 600_000.0, 'by': 'ATLAS', 'pub': '2026-12-09T20:11', 'start': 5265000.73, 'url': 'c'}
    assert len(site.dedupe([a, {**a, 'by': 'MTRYO', 'endPct': 0.87, 'start': 5318592.2, 'url': 'd'}])) == 2


def test_amounts_written_the_english_way(research):
    rows = research('insider-trades').pdf_rows('  15/12/2026  403,454  0  403,454  58,115,745  58,519,199  2.98  2.98  3.00  3.00')
    assert (rows[0]['buy'], rows[0]['start'], rows[0]['end']) == (403454.0, 58115745.0, 58519199.0)
    rows = research('insider-trades').pdf_rows('  08/09/2026  9.518.000  0  9.518.000  995.061.637,604  1.004.579.637,604  25,61  25,61  25,86  25,86')
    assert (rows[0]['buy'], rows[0]['start'], rows[0]['endPct']) == (9518000.0, 995061637.604, 25.86)


def test_buyback_programme_notices(research):
    b = research('buybacks')
    field = 'Gönderim Tarihi 22.10.2026 Azami Pay Miktarı (Nominal TL) 165.125.000 Geri Alım İçin Ayrılan Azami Pay Miktarı olan 85.125.000 adet payın tamamı'
    assert b.ceiling(field) == 165125000.0                                                             # TRALT
    assert b.ceiling('azami 24.000.000 TL nominal, sınırın toplam 26.000.000 TL nominale yükseltilmesine') == 26000000.0       # CITAS
    assert b.ceiling('azami fiyatın 1 TL nominal değerli pay için') is None                               # PRKME
    only = lambda s, r=None: b.programme_only({'kind': 'islem', 'summary': s, 'ratio': r})
    assert only('Pay Geri Alım Programının Sonlandırılması') and only('Pay Geri Alım Programı Başlatılması') and only('Payların Elden Çıkarılması', 0.1)
    assert only('Pay Geri Alım Programının Tamamlanması') and only('Payların Geri Alım Programı Hk.') and only('Geri Alım Programının Süresinin Dolması Hk.')
    assert only('Azami Pay Geri Alım Fiyatının 2026 İlk 9 Aylık Finansal Sonuçlarına Göre Güncellenmesi')
    assert not only('Payların Geri Alınmasına İlişkin Bildirim') and not only('19.10.2026 Tarihli Pay Geri Alım İşlemleri Hk.')
    assert not only('25.12.2026 Tarihli Pay Geri Alım İşlemleri') and not only('Program Başlatılması ve Pay Geri Alım İşlemi', 0.4)


def test_a_full_request_limit_keeps_what_was_read(research, tmp_path, monkeypatch):
    import json, sys, urllib.error
    t = research('insider-trades')
    (tmp_path / 'kap-universe.json').write_text(json.dumps({'companies': [{'codes': ['THYAO'], 'name': 'TÜRK HAVA YOLLARI A.O.'}]}))
    monkeypatch.setattr(t, 'DATA', tmp_path); monkeypatch.setattr(t, 'OUT', tmp_path / 'out.json')
    day = t.datetime.now(t.timezone.utc).strftime('%d.%m.%Y')
    monkeypatch.setattr(t.ins, 'windows', lambda days: [('a', 'b')])
    monkeypatch.setattr(t.ins, 'search', lambda *a: [{'disclosureIndex': i, 'kapTitle': t.PLATFORM, 'relatedStocks': 'THYAO', 'publishDate': f'{day} 09:0{9 - i % 5}:00'} for i in (5, 1, 2, 3, 4)])
    asked = []

    def read(index):
        asked.append(index)
        if index == '5':
            raise TypeError('a figure that cannot be read')
        if index == '3':
            raise urllib.error.HTTPError('u', 429, 'limit', {}, None)
        rows = [row(10.0, 0.0, 10.0, 0.0, 0.1)] if index in '14' else []
        return {'rows': rows, 'who': 'A', 'role': '', 'text': ''}
    monkeypatch.setattr(t, 'pdf_notice', read)
    monkeypatch.setattr(sys, 'argv', ['x', '--workers', '1', '--wait', '0'])
    t.main()
    out = json.loads((tmp_path / 'out.json').read_text())
    assert list(out['items']) == ['1'] and list(out['skipped']) == ['2'] and asked == ['5', '1', '2', '3']      # before 2026-12-29 the run failed and lost '1'
    asked.clear(); t.main()
    assert asked == ['5', '3']                  # neither the read notice nor the one without a table is asked for again
