"""quant.weekly_ratios: which bonus issues the stored weekly closes are divided by (offline)."""


def test_only_the_splits_the_weekly_file_knows(research):
    qt = research('quant')
    h = {'fetchedAt': '2026-12-05T07:06:00+00:00',                      # day 20792, a Saturday
         'companies': {'AAA': {'d': [20777, 20784, 20791], 'c': [90.0, 91.0, 92.0]}}}
    # A 2:1 issue on day 20780 is in the closes; the 13:1 one of 10 December (20797) came after they were read.
    assert qt.weekly_ratios(h, {'AAA': [[20780, 2.0], [20797, 13.0]]}, {}) == {'AAA': [[20780, 2.0]]}
    h['fetchedAt'] = '2026-12-12T07:06:00+00:00'
    assert qt.weekly_ratios(h, {'AAA': [[20780, 2.0], [20797, 13.0]]}, {}) == {'AAA': [[20780, 2.0], [20797, 13.0]]}
