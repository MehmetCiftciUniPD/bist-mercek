"""Wilson interval for broker hit rates."""


def test_wilson(research):
    site = research('site')
    assert site.wilson(0, 0) == {}
    w = site.wilson(3, 3)
    assert w['hitHi'] == 100.0 and 40 < w['hitLo'] < 45          # 3 of 3: the lower bound is only about 44%
    big = site.wilson(60, 100)
    assert 50 < big['hitLo'] < 51 and 69 < big['hitHi'] < 70 and big['resolved'] == 100
