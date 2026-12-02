"""Site numbers never span a confirmed break in a weekly price series (price_checks.weekly_break)."""


def series(days, closes):
    return {'d': days, 'c': closes}


def test_one_year_return_is_withheld_across_a_break(research):
    site = research('site')
    days = list(range(0, 420, 7))
    s = series(days, [10.0] * 30 + [4.0] * (len(days) - 30))       # jump at the 31st week
    marks = {'USDTRY': series(days, [1.0] * len(days)), 'XU100': series(days, [1.0] * len(days))}
    brk = {'d': days[30], 'r': -0.6, 'k': 'unexplained'}
    assert site.performance(s, marks)['tl'] == -0.6               # without the check: a false -60%
    assert site.performance(s, marks, brk) is None
    # A break older than the one-year window does not matter.
    old = {'d': days[2], 'r': -0.6, 'k': 'unexplained'}
    assert site.performance(series(days, [10.0] * 3 + [4.0] * (len(days) - 3)), marks, old)['tl'] == 0.0
