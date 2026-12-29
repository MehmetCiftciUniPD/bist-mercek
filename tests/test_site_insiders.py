"""Insider de-duplication (confirmed defects, fixed 2026-11-29)."""
import pytest


@pytest.fixture(scope='module')
def site(research):
    return research('site')


def trade(who, buy, start, end, date='2026-09-16'):
    return {'date': date, 'buy': buy, 'sell': 0.0, 'startPct': start, 'endPct': end, 'who': who}


def test_group_members_filing_the_same_trade_count_once(site):
    # KLRHO: three family members each filed the group's 5.8m purchase.
    rows = [trade(n, 5_800_000.0, 26.33, 26.69) for n in ('ÜMİT', 'VAHİT', 'NAHİT')]
    assert len(site.dedupe_insider_trades(rows)) == 1


def test_different_people_with_different_holdings_stay_separate(site):
    rows = [trade('A', 1000.0, 10.0, 10.1), trade('B', 1000.0, 5.0, 5.1)]
    assert len(site.dedupe_insider_trades(rows)) == 2


def test_company_refiling_is_dropped_even_with_other_share_after(site):
    # KRSTL: company wrote 7.27%, the insider 7.24% for the same trade.
    rows = [dict(trade('', 1_913_634.0, None, 7.27, '2026-11-25')), trade('KRİSTAL', 1_913_634.0, 7.0, 7.24, '2026-11-25')]
    out = site.dedupe_insider_trades(rows)
    assert len(out) == 1 and out[0]['who'] == 'KRİSTAL'


def test_company_only_filing_is_kept(site):
    assert len(site.dedupe_insider_trades([trade('', 500.0, None, 3.0)])) == 1


def test_a_filers_later_notice_replaces_the_earlier_one(site):
    # AZTEK 2026-11-30: the second notice says the first left out 168,053 shares. Both counted until 2026-12-29.
    first = {**trade('MAZLUM', 1_025_497.0, 37.73, 37.84, '2026-11-30'), 'by': 'MAZLUM', 'pub': '2026-12-01T09:05', 'start': 377329107.0, 'url': 'a'}
    second = {**first, 'buy': 1_193_550.0, 'endPct': 37.85, 'pub': '2026-12-03T14:16', 'url': 'b'}
    assert [x['buy'] for x in site.dedupe_insider_trades([first, second])] == [1_193_550.0]
    # METRO 2026-12-09: Atlas and Metro YO each sold 600,000 of it.
    a = {**trade('', 0.0, 0.98, 0.86, '2026-12-09'), 'sell': 600_000.0, 'by': 'ATLAS', 'pub': '2026-12-09T20:11', 'start': 5265000.73, 'url': 'c'}
    assert len(site.dedupe_insider_trades([a, {**a, 'by': 'MTRYO', 'endPct': 0.87, 'start': 5318592.2, 'url': 'd'}])) == 2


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
