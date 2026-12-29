"""Purchases from the funds SPK closed: only finished trades, all of the shares, and on the right company (2026-12-29)."""
import pytest


@pytest.fixture
def ins(research):
    return research('insiders')


def test_a_boards_decision_is_not_a_purchase(ins):
    # GIPTA 1697781, SVGYO 1697399, CITAS 1713851: shown as "10,000,000 shares bought" until fund-transfers@2.
    for text in ('Yönetim Kurulu toplanarak; tasfiye kapsamındaki yatırım fonlarının portföylerinde bulunan paylarımızın borsa dışında virman yoluyla geri alınmasına, azami pay sayısının 10.000.000 adet olarak aynı kalmasına karar verilmiştir.',
                 'Bugüne kadar alınmış olan 15.348.564 adet paya ilave olarak, tasfiye süreci yürütülen yatırım fonlarının portföyünde yer alan 132.499.703 adet payın pay başına 2,37 TL fiyattan satın alınmasına, Karar verilmiştir.',
                 'Geri alımına yönelik Yönetim Kurulu Kararlarımız alınmış olup, geri alımlar yapılmıştır. Fonlardan geri alınan payların yakın vadede satışa konu edilmemesine karar verilmiştir.'):
        assert ins.details(text)['kind'] == 'statement', text


def test_a_finished_trade_is_one(ins):
    for text in ('Yönetim Kurulu kararı doğrultusunda fonların portföylerinde bulunan 1.880.865 adet pay, pay başına 107,20 TL fiyat üzerinden virman yoluyla Şirketimiz tarafından geri alınmıştır.',
                 'tasfiye sürecindeki yatırım fonlarının portföyünde yer alan 132.499.703 adet paylar toplam 314.024.296 TL bedelle satın alınmış olup',
                 'fonun tasfiye süreci kapsamında tasfiye alacağımıza karşılık 26.700.138,37 adet Şirket payı borsa dışı virman ile yatırım hesabına aktarılmıştır.',
                 'tasfiye kapsamındaki fonların portföylerinde bulunan paylarda borsa dışında virman yoluyla 172.086 TL nominal tutarlı alış işlemi gerçekleştirilmiştir.'):
        assert ins.details(text)['kind'] == 'purchase', text


def test_two_buyers_in_one_notice(ins):
    # GLRMK 1698269: the fund handed over 17.6 million shares to two holders; only the first was counted, with its share before the trade.
    got = ins.details("Fonun ayni tasfiyesi kapsamında borsa dışında devirleri gerçekleşmiştir. A A.Ş. 8.787.434,34 TL nominal değerli pay devralmış olup, Şirket sermayesindeki payı 153.694.021,00 TL'den (%47,64) 162.481.455,34 TL'ye (%50,37), "
                      "B A.Ş. ise 8.824.123,80 TL nominal değerli pay devralmış olup, Şirket sermayesindeki payı 70.395.453,00 TL'den (%21,82) 79.219.576,80 TL'ye (%24,56) yükselmiştir.")
    assert got['kind'] == 'purchase' and got['shares'] == 17611558.14 and 'ratio' not in got
    one = ins.details("Fondan 1.000.000 TL nominal değerli pay devralmış olup, sermayesindeki payı 5.000.000,00 TL'den (%5,00) 6.000.000,00 TL'ye (%6,00) yükselmiştir.")
    assert one['ratio'] == 6.0


def test_a_subsidiarys_winding_up_is_not_about_the_funds(ins):
    assert not ins.FUNDISH.search('İtalya\'daki bağlı ortaklığımız Gruppo Industriale Vesit S.p.A.\'nın gönüllü tasfiye süreci başlatılmıştır.')
    assert not ins.FUNDISH.search('Tasfiye İşleri Genel Müdürlüğü görevinde fonksiyon yöneticisi olarak bulunmuştur.')
    assert ins.FUNDISH.search('tasfiye sürecindeki yatırım fonlarının portföyünde') and ins.FUNDISH.search("TMSF'ye devri")
