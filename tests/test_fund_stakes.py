"""fund_stakes.py: what fund founders' KAP notices say about their funds' stake (sentences of real notices, shortened)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
import fund_stakes  # noqa: E402

LAW = ("bir kurucuya ait yatırım fonlarının doğrudan veya dolaylı olarak ihraççının sermayesindeki payının veya toplam oy haklarının %3, %5, %10, %15, %20, "
       "%25, %33, %50, %67 veya %95'ine ulaşması ve söz konusu oranların altına düşmesi halinde kurucu tarafından yerine getirilir. ")


@pytest.mark.parametrize('text, pct, above, way, base', [
    # HEDEF, KGYO: the thresholds of the law stand before the result
    (LAW + "hisse satımı sonucunda fonların sermaye oranı %5,914'den %2,614'e düşmüştür.", 2.614, False, -1, 'capital'),
    # MARMARA, GSDHO: two measures of one stake, each with its own direction
    ("fonların sermayesi içindeki oranı %9.54'den %9,24'e düşmüş, şirketin fiili dolaşımdaki payları içindeki oranı ise %17.93'den %23.36'ya yükselmiştir.", 23.36, True, 1, 'float'),
    # PARDUS, GLRYH: 'ulaşmıştır' after a fall
    ("fonlarının portföylerindeki A.Ş. hisseleri %5 sınırı altına inerek %3,090 'a ulaşmıştır.", 3.09, True, -1, None),
    # PARDUS, A1YEN: the share of the votes is not that of the capital
    ("fonlarının sermayesindeki toplam pay oranı %7,74'den %6,20'e , toplam oy haklarındaki oranı ise %4,30'dan %3,44'ye gerilemiştir.", 6.2, True, -1, 'capital'),
    # TACİRLER, ALBTN: the level of an earlier day, then the result
    ("fonun paylarının fiili dolaşımdaki paylarına oranının 11.09.2026 tarihi itibarıyla %3,03 (1.791.000 adet) olduğu; satış sonucunda ise söz konusu oranın "
     "%2,88'e (1.700.000 adet) gerileyerek %3 eşiğinin altına düştüğü", 2.88, False, -1, 'float'),
    # İŞ, PKART: the figures are in a table
    ("fon İşlem Sonrası Sahip Olunan Payların Fiili Dolaşımdaki Paylarındaki Payı % 23/09/2026 Satış 2.857 91,107311 260293,59 230.348 % 3,01 227.491 % 2,97", 2.97, False, -1, 'float'),
    # AK, FONET: the same table without percent signs
    ("fonlarının payları toplamı %5 sınırının üstüne çıkmıştır. Fiili Dolaşımdaki Payı %2.10.2026 Alış 3.023.532 4,5 13.605.600 26.921.759 4,76 29.945.291 5,29", 5.29, True, 1, 'float'),
    # TÜRKİYE HAYAT, ARDYZ: blanks inside the numbers
    ("fonlarının toplu olarak sermayesindeki payları / oy hakları 19.11.2026 tarihi itibariyle % 2 , 96 seviyesine düşmüştür.", 2.96, False, -1, 'capital'),
    # ANADOLU HAYAT, TSKB
    ("shares held by the pension investment funds (fon) has exceeded the 3% threshold, reaching 3.46%.", 3.46, True, 1, None),
    # HSBC, BALSU: the side only
    ("fonlarının fiili dolaşımdaki payları toplamı 23/11/2026 tarihi itibariyle %3 sınırının altına inmiştir.", None, False, -1, None),
])
def test_one_company(text, pct, above, way, base):
    got = fund_stakes.read('form oda_ExplanationTextBlock| ' + text + ' Pay Alım Satım Bilgileri %99', ['AAA'])['AAA']
    assert (got['pct'], got['above'], got['dir'], got['base']) == (pct, above, way, base)


def test_a_notice_without_a_level_is_unread():
    assert fund_stakes.read('fon açıklama ekte yer almaktadır.', ['AAA'])['AAA']['above'] is None
    # An insurer's own holding is not a fund's.
    assert fund_stakes.read("Bu işlemle sermayesindeki paylarımız %13,5 sınırına ulaşmıştır.", ['AAA'])['AAA']['above'] is None


def test_lists():
    text = LAW + "fonların fiili dolaşımdaki payları dikkate alınarak hesaplanan oranların 11.09.2026 tarihi itibariyle %3'ün üzerinde olduğu tespit edilmiştir."
    got = fund_stakes.read(text, ['AAA', 'BBB'])
    assert [got[c]['above'] for c in ('AAA', 'BBB')] == [True, True] and got['AAA']['pct'] is None
    table = fund_stakes.read('fon Şirket Sermayesi İçindeki Oranı (%) Bir A.Ş. AAA 102.618.005 %6,31 İki A.Ş. BBB 1.000 %2,37', ['AAA', 'BBB'])
    assert [(table[c]['pct'], table[c]['above']) for c in ('AAA', 'BBB')] == [(6.31, True), (2.37, False)]


def event(day, code, above, pct=None, way=None, holder='X', start=None, **more):
    return {'kind': 'funds3', 'codes': [code], 'date': day, 'holder': holder, 'pct': pct, 'above': above, 'dir': way, 'from': start, 'url': day + code, **more}


def test_the_newest_notice_decides():
    events = [event('2026-09-11', 'AAA', True), event('2026-09-11', 'BBB', True), event('2026-09-11', 'CCC', True, holder='Y'),
              event('2026-10-02', 'AAA', False, 2.9, -1, start=3.1), event('2026-10-05', 'BBB', None), event('2026-10-06', 'CCC', True, 5.2, 1, holder='Y', start=4.8)]
    held = fund_stakes.mark(events)
    assert set(held) == {'CCC'} and held['CCC'][0]['pct'] == 5.2        # below 3%; not readable; still above
    assert not any(e['cross'] for e in events)                          # 4.8 -> 5.2 crosses 5%, not 3%
    back = event('2026-10-09', 'AAA', True, 3.2, 1)
    assert set(fund_stakes.mark(events + [back])) == {'AAA', 'CCC'} and back['cross']


def test_a_level_from_before_the_line():
    events = [event('2026-09-08', 'AAA', True, 4.86, -1), event('2026-09-08', 'BBB', True, 8.3, -1)]
    assert set(fund_stakes.mark(events)) == {'BBB'}


def test_a_renewed_list_replaces_the_founders_older_ones():
    events = [event('2026-10-01', 'AAA', True, 8.5), event('2026-10-01', 'BBB', True, 4.1), event('2026-10-01', 'BBB', True, 3.3, holder='Y'),
              {**event('2026-11-30', 'AAA', True), 'url': 'u', 'renews': True}, {**event('2026-11-30', 'CCC', True), 'url': 'u', 'renews': True}]
    held = fund_stakes.mark(events)
    assert {(c, h['h']) for c, rows in held.items() for h in rows} == {('AAA', 'X'), ('CCC', 'X'), ('BBB', 'Y')}
