"""price-history.py: a bonus issue has several KAP notices; the cliff in the closes is divided once."""


def test_one_cliff_is_divided_once(research):
    ph = research('price-history')
    points = [(100, 30.0), (107, 30.0), (114, 10.0)]
    notices = [(95, 200.0, 'karar'), (101, 200.0, 'onay'), (110, 200.0, 'tescil')]
    out, adjusted = ph.divide_cliffs(points, notices, lambda day, factor: 110)
    assert out == [(100, 10.0), (107, 10.0), (114, 10.0)] and [x['url'] for x in adjusted] == ['karar']
    out, adjusted = ph.divide_cliffs(points, [(95, 5.0, 'küçük'), (95, 200.0, 'yok')], lambda day, factor: None if factor < 0.5 else 110)
    assert out == points and adjusted == []


def test_a_week_is_bridged_without_the_smaller_scale_error_when_only_that_agrees(research, monkeypatch):
    """AKYHO 2024-08: the week held Yahoo's early bonus division and a second, smaller scale error undone days later."""
    ph = research('price-history')
    weekly = {'d': [7, 14, 21, 28], 'c': [10.0, 10.0, 6.0, 5.0]}
    official = {'d': [7, 14, 21, 28], 'a': [5.0, 5.0, 5.0, 5.0]}
    monkeypatch.setattr(ph.isyatirim, 'history', lambda *a, **k: official)
    early = {'d': 18, 'r': -0.5, 'kind': 'source_error', 'isy': 0.0}
    small = {'d': 20, 'r': 0.2, 'kind': 'source_error', 'isy': 0.0, 'scale': 1.2}
    assert ph.checked_bridge('AAA', weekly, [early, small])['c'] == [5.0, 5.0, 6.0, 5.0]
    assert ph.checked_bridge('AAA', weekly, [{**early, 'r': -0.3}, small]) == weekly      # nothing agrees: the break stays
    # CANTE: a -15% week is tried too, because the official closes confirm it.
    late = {'d': [7, 14, 21, 28], 'c': [6.0, 6.0, 5.0, 5.0]}
    assert ph.checked_bridge('AAA', late, [{'d': 18, 'r': -1 / 6, 'kind': 'source_error', 'isy': 0.0}])['c'] == [5.0, 5.0, 5.0, 5.0]
