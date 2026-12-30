"""ai_facts.py: the findings an AI text is written from, and the check of its figures."""


def history(mode='tms29', k=(2.0, 1.5, 1.0), **values):
    v = {'revenue': [50.0, 80.0, 120.0], 'coreOperating': [10.0, 12.0, -6.0], 'netIncome': [-5.0, 8.0, 4.0], 'shortDebt': [1.0, 10.0, 20.0],
         'longDebt': [1.0, 20.0, 30.0], 'cash': [1.0, 5.0, 60.0], 'shortInvestments': [0.0, 0.0, 15.0], 'fcf': [3.0, 4.0, -7.0],
         'currentAssets': [1.0, 1.0, 90.0], 'currentLiabilities': [1.0, 1.0, 60.0], 'equity': [1.0, 1.0, 50.0], 'assets': [1.0, 1.0, 200.0], **values}
    return {'g': 'XI_29', 'm': mode, 'p': ['2025/9', '2025/12', '2026/9'], 'k': list(k), 'v': v}


def test_changes_are_in_one_purchasing_power(research):
    f = research('ai_facts').facts(history())
    assert 'Hasılat 120,0 milyon TL; geçen yılın aynı dönemine göre %20,0 arttı.' in f               # 50 x 2 -> 120
    assert 'Net kâr 4,0 milyon TL; geçen yılın aynı döneminde net zarar 10,0 milyon TL.' in f        # through zero: no percentage
    assert 'Ana işin faaliyet zararı 6,0 milyon TL; geçen yılın aynı döneminde ana işin faaliyet kârı 20,0 milyon TL.' in f
    assert 'Faaliyet kâr marjı eksi %5,0; geçen yılın aynı döneminde %20,0.' in f
    assert any(x.startswith('Net nakit 25,0 milyon TL (') and x.endswith('sonunda net borç 37,5 milyon TL.') for x in f)   # less short-term investments
    assert 'Serbest nakit akışı eksi 7,0 milyon TL; geçen yılın aynı döneminde artı 6,0 milyon TL.' in f
    assert 'Dönen varlıklar, bir yıl içinde ödenecek yükümlülüklerin 1,50 katı.' in f and f[-1] == 'Sıradaki mali tablo: 2026 yıl sonu.'


def test_periods_of_unknown_money_are_not_compared(research):
    text = '\n'.join(research('ai_facts').facts(history('unknown', (None, None, None))))
    assert 'Hasılat 120,0 milyon TL.' in text and 'göre' not in text and 'büyüme oranı yok' in text


def test_missing_figures_give_no_sentence(research):
    f = research('ai_facts').facts(history(cash=[None] * 3, netIncome=[None] * 3, assets=[1.0, 1.0, None]))
    assert not any(x.startswith(('Net borç', 'Net nakit', 'Net kâr', 'Net zarar', 'Varlıkların')) for x in f)


def test_amounts_and_moves_in_words(research):
    a = research('ai_facts')
    assert [a.amount(v) for v in (2583379.0, 975710.7, -45.24, 999.97, 0.01)] == ['2,58 trilyon TL', '975,7 milyar TL', '45,2 milyon TL', '1,0 milyar TL', 'yok denecek kadar az']
    assert [a.change(*x) for x in ((151, 100), (79, 100), (330, 100), (100.4, 100), (9000, 1), (0.1, 100), (-1, 5), (5, None))] == [
        '%51,0 arttı', '%21,0 azaldı', '3,3 katına çıktı', 'yaklaşık aynı kaldı', 'çok düşük bir düzeyden yükseldi', 'neredeyse sıfıra indi', None, None]


def test_figures_are_compared_with_their_unit(research):
    a = research('ai_facts')
    given = 'Hasılat 1,17 trilyon TL, %51,3 arttı; 3,3 katına çıktı. Net kâr 121,3 milyar TL.'
    ok = "2026/9'da, 30.09.2026 itibarıyla ilk 9 ayında 1.170 milyar TL, yüzde 51, 3,3 kat, 121 milyar TL; 2025 yılında 12 aylık dönem, büyük katkı"
    assert a.strange(ok, given) == []
    assert a.strange('121,3 milyon TL, %3,3 ve 51,3 milyar TL', given) == ['121,3 milyon', '%3,3', '51,3 milyar']
    assert a.reversed_moves('hasılat %51,3 azaldı', given) == ['%51,3 azal']


def test_moves_of_debt_and_cash_flow_are_given_ready(research):
    """2026-12-30: 6 of 7 refused texts held a change of the net debt or the cash flow that the model had worked out itself."""
    f = '\n'.join(research('ai_facts').facts(history(cash=[1.0, 5.0, 5.0], fcf=[3.0, 4.0, 9.0], pretax=[10.0, 9.0, 14.0], currentAssets=[1.0, 1.0, 54.0])))
    assert 'Net borç 30,0 milyon TL; 2025 yılı sonunda net borç 37,5 milyon TL (%20,0 azaldı).' in f
    assert 'Serbest nakit akışı artı 9,0 milyon TL; geçen yılın aynı döneminde artı 6,0 milyon TL (%50,0 arttı).' in f
    assert 'Vergi öncesi kâr 14,0 milyon TL; geçen yılın aynı dönemine göre %30,0 azaldı.' in f
    assert 'yükümlülüklerin 0,90 katı; tamamını karşılamıyor.' in f


def test_statements_without_a_finding_are_named(research):
    u, real, nominal = research('ai_facts').unfounded, 'Artışlar enflasyondan arındırılmıştır (reel). Varlıkların %48 kadarı özkaynakla karşılanıyor.', 'Tutarlar nominaldir; artışların bir bölümü yalnızca enflasyondur.'
    for text, given in (('Tutarlar nominal olduğundan büyümenin bir kısmı enflasyonla ilgili olabilir.', real), ('Finansman giderlerinin artması net kârı düşürdü.', real),
                        ('Net borç/EBITDA oranı geriledi.', real), ('Kâr 12,9 kat artmıştı.', real), ("Özkaynak oranı %48'e çıkarken borç azaldı.", real),
                        ('Yıl sonu tabłosunda görülecek.', real), ('Hasılat reel olarak büyüdü.', nominal)):
        assert len(u(text, given)) == 1, text
    for text, given in (('Hasılat reel olarak %2,8 büyüdü; enflasyondan arındırılmış rakamlar bunu gösteriyor.', real), ('Borcun artması finansman maliyetini yükseltebilir.', real),
                        ("Kâr 3,0 katına çıktı. Varlıkların %48'i özkaynakla karşılanıyor.", real), ('Tutarlar nominaldir ve artışın bir bölümü enflasyondur.', nominal),
                        ('Rakamlar enflasyondan arındırılmamış, reel değil.', nominal)):
        assert u(text, given) == [], text
