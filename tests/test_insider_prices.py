"""Prices and target companies read from the words of an insider notice."""
import pytest


@pytest.fixture(scope='module')
def trades(research):
    t = research('insider-trades')
    t.ins.NAMES = {'REYSASGAYRIMENKULYATIRIMORTAKLIGI': ['RYGYO'], 'REYSASTASIMACILIKVELOJISTIKTICARET': ['RYSAS']}
    return t


@pytest.mark.parametrize('text, want', [
    ('payları ile ilgili olarak 44,72-45,10 TL fiyat aralığından 119.750 TL', {'priceRange': [44.72, 45.1]}),   # read as -45.10
    ('payları ile ilgili olarak 163,00 - 163,20 TL fiyat aralığından 15.000 TL', {'priceRange': [163.0, 163.2]}),
    ('payları ile ilgili olarak 39,96 TL – 42,32TL fiyat aralığından', {'priceRange': [39.96, 42.32]}),
    ('585 - 585 TL fiyat aralığından', {'price': 585.0}),
    ('4,4010 TL ortalama fiyattan 51,200,000 TL', {'price': 4.401}),
    ('21,90–23,66 TL fiyat aralığından (ağırlıklı ortalama 22,96 TL)', {'price': 22.96}),
    ('06/11/2026 - 06/11/2026 tarihinde A.Ş. payları ile ilgili olarak 64,10 TL fiyattan', {'price': 64.1}),
    ('payları borsa dışında satılmıştır', {}),
])
def test_price(trades, text, want):
    assert trades.price_of(text) == want


def test_a_subsidiarys_shares_are_not_the_filers_own(trades):
    text = 'Reysaş GYO A.Ş. payları ile ilgili olarak 39,96 TL – 42,32TL fiyat aralığından'
    assert trades.targets_of(text, ['RYSAS']) == ['RYGYO']
    assert trades.targets_of(text, ['RYGYO']) == []
    assert trades.targets_of('Başka İsim A.Ş. (RYGYO) payları ile ilgili', ['RYSAS']) == ['RYGYO']
    item = trades.derive({'codes': ['RYSAS'], 'text': text, 'price': -42.32})
    assert item['priceRange'] == [39.96, 42.32] and 'price' not in item and item['targets'] == ['RYGYO']


def test_an_empty_role_is_not_the_forms_next_field(research, tmp_path, monkeypatch):
    # BINHO 1707077: "Görevi :" is empty and the page showed "Varsa Birlikte Hareket Eden Diğer Gerçek-Tüzel Kişiler".
    t = research('insider-trades')
    form = ('Açıklama : 2,72 TL fiyattan alış\n\nAd Soyad / Ticaret Ünvanı      : HARİS POJATA\n\nGörevi      : %s\n\n'
            'Varsa Birlikte Hareket Eden Diğer Gerçek-Tüzel Kişiler       :\n\n 04/12/2026 10 0 10 0 10 0,00 0,00 0,10 0,10\n')
    monkeypatch.setattr(t.ins, 'CACHE', tmp_path)
    monkeypatch.setattr(t.shutil, 'which', lambda x: x)
    (tmp_path / '1.html').write_text('"objId":"' + 'a' * 32 + '"'); (tmp_path / ('a' * 32 + '.pdf')).write_bytes(b'%PDF')
    for role in ('', 'Genel Müdür'):
        monkeypatch.setattr(t.subprocess, 'run', lambda *a, **k: type('R', (), {'stdout': form % role}))
        x = t.pdf_notice('1')
        assert (x['who'], x['role'], len(x['rows'])) == ('HARİS POJATA', role, 1)
    old = {'codes': ['BINHO'], 'text': '', 'rows': [], 'role': 'Varsa Birlikte Hareket Eden Diğer Gerçek-Tüzel Kişiler       :'}
    assert t.derive(old)['role'] == '' and t.derive({**old, 'role': 'Yönetim Kurulu Başkanı'})['role'] == 'Yönetim Kurulu Başkanı'


def test_a_table_in_another_layout_is_skipped(research):
    # KRSTL 1698541 (a foreign holder's own form): "Buy", a price and a total stand where the MKK form has share counts.
    line = ' 12/11/2026 Buy       98,953   5.68     562,093  5,710,483            2.97%    5,809,436         3.03%'
    assert research('insider-trades').pdf_rows(line) == []


def test_a_dash_is_an_empty_amount(research):
    r, = research('insider-trades').pdf_rows('28/10/2026  858.943   -   858.943   24.163.773  25.022.716   2,42  1,44  2,51  1,49')     # ASTOR
    assert (r['buy'], r['sell'], r['start'], r['end'], r['startPct'], r['endPct']) == (858943.0, 0.0, 24163773.0, 25022716.0, 2.42, 2.51)


def test_a_name_of_two_lines(research):
    t = research('insider-trades')
    form = """   : TECİM YAPI ELEMANLARI İNŞAAT SERVİS VE YÖNETİM HİZMETLERİ SANAYİ VE
 Ad Soyad / Ticaret Ünvanı
                       TİCARET LİMİTED ŞİRKETİ

 Görevi       : MÜDÜR"""                                                                   # ISCTR 1705597
    assert t.form_field(form, t.FORM) == 'TECİM YAPI ELEMANLARI İNŞAAT SERVİS VE YÖNETİM HİZMETLERİ SANAYİ VE TİCARET LİMİTED ŞİRKETİ'
    assert t.form_field(form, 'Görevi') == 'MÜDÜR' and t.form_field(form, 'Yok') == ''
