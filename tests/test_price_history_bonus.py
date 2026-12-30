"""price-history.py: a bonus issue has several KAP notices; the cliff in the closes is divided once."""


def test_one_cliff_is_divided_once(research):
    ph = research('price-history')
    points = [(100, 30.0), (107, 30.0), (114, 10.0)]
    notices = [(95, 200.0, 'karar'), (101, 200.0, 'onay'), (110, 200.0, 'tescil')]
    out, adjusted = ph.divide_cliffs(points, notices, lambda day, factor: 110)
    assert out == [(100, 10.0), (107, 10.0), (114, 10.0)] and [x['url'] for x in adjusted] == ['karar']
    out, adjusted = ph.divide_cliffs(points, [(95, 5.0, 'küçük'), (95, 200.0, 'yok')], lambda day, factor: None if factor < 0.5 else 110)
    assert out == points and adjusted == []
