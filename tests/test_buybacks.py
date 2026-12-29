"""Buyback notices: the form's own table is added up; a day's purchase is not taken for the total (2026-12-29)."""


FORM = ('Gönderim Tarihi 08.12.2026 Geri Alıma Konu Pay Miktarı (Nominal TL) 26.000.000 İşleme Konu Pay Başlangıç Tarihi Bitiş Tarihi B Grubu, CITAS, TRECTLK00027 18.09.2026 18.09.2027 26.000.000 14,4 '
        'Geri Alım İşlemlerinin Detayları İşleme Konu Pay B Grubu, CITAS, TRECTLK00027 21.09.2026 210.000 0,11667 104,4 '
        'B Grubu, CITAS, TRECTLK00027 12.11.2026 13.857.770 7,69876 81,85 B Grubu, CITAS, TRECTLK00027 08.12.2026 221.865 0,12326 109,2 100.000 '
        'Ek Açıklamalar toplam 221.865 Adet pay geri alınmıştır. (Ortaklık Sermayesine Oranı %0,12326) ')


def test_the_table_is_added_up_and_the_days_share_is_not_the_total(research):
    b = research('buybacks')
    # CITAS 1708876: 0.12% was stored for a company that holds 11.66%; shares above 10% were thrown away.
    got = b.reading(FORM + "sahip olduğu CITAS payları 20.984.063 Adet olmuştur. Şirket sermayesine oranı %11,6578'dir.", ['CITAS'])
    assert got == {'ratio': 11.6578, 'bought': 14289635.0, 'cap': 26000000.0}
    assert b.reading(FORM, ['CITAS'])['ratio'] is None                    # AKHAN: only the day's share in the text
    assert b.reading(FORM + "Azami pay sayısının sermayeye oranı %14,4'tür.", ['CITAS'])['ratio'] is None
    assert b.trades(FORM, ['AKHAN']) == []
    assert b.reading(FORM + "Diğer taraftan hakim ortağımız E Holding A.Ş.'nin Şirketimiz sermayesindeki payı %19,44'e ulaşmıştır.", ['CITAS'])['ratio'] is None


def test_programmes_that_are_over_or_mixed(research):
    b = research('buybacks')
    assert b.reading(FORM + 'Geri Alım Programı Sonlandı mı ? Evet')['done'] is True
    assert b.reading(FORM.replace('21.09.2026 210.000', '21.09.2017 210.000'))['bought'] is None        # EUYO: a table since 2017
    assert b.reading(FORM.replace('(Nominal TL) 26.000.000', '(Nominal TL) 10.000.000'))['bought'] is None      # more than the ceiling
    assert b.reading(FORM + "geri alınan payların sermayeye oranı %0,79387 seviyesine ulaşmıştır.")['ratio'] is None       # EUREN: 7.9387% with the comma misplaced


def test_the_site_uses_the_newest_reading(research):
    site = research('site')
    old = {'d': '2026-11-01T10:00', 's': 'Pay Geri Alım', 'r': 0.02}
    said = {'d': '2026-12-08T10:00', 's': 'Pay Geri Alım', 'r': 11.6578, 'b': 20000.0, 't': 1}
    table = {**said, 'r': None}
    sold = {'d': '2026-12-09T10:00', 's': 'Payların Elden Çıkarılması', 'r': 0.3, 'b': None, 't': 1}
    assert site.buyback_total([sold, said, old], 1e6) == {'bbN': 20000.0, 'bbAsOf': '2026-12-08', 'bbr': 11.6578}
    assert site.buyback_total([table, old], 1e6) == {'bbN': 20000.0, 'bbAsOf': '2026-12-08', 'bbr': 2.0, 'bbTable': 1}
    assert site.buyback_total([old], 1e6) == {}                           # may be one day's purchase
