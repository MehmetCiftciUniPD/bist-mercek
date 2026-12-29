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
