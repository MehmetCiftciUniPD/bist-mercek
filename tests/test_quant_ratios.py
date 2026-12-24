"""quant.weekly_ratios: which bonus issues the stored weekly closes are divided by (offline)."""


def test_only_the_splits_the_weekly_file_knows(research):
    qt = research('quant')
    h = {'fetchedAt': '2026-12-05T07:06:00+00:00',                      # day 20792, a Saturday
         'companies': {'AAA': {'d': [20777, 20784, 20791], 'c': [90.0, 91.0, 92.0]}}}
    # A 2:1 issue on day 20780 is in the closes; the 13:1 one of 10 December (20797) came after they were read.
    assert qt.weekly_ratios(h, {'AAA': [[20780, 2.0], [20797, 13.0]]}, {}) == {'AAA': [[20780, 2.0]]}
    h['fetchedAt'] = '2026-12-12T07:06:00+00:00'
    assert qt.weekly_ratios(h, {'AAA': [[20780, 2.0], [20797, 13.0]]}, {}) == {'AAA': [[20780, 2.0], [20797, 13.0]]}


def test_market_value_prefers_the_daily_close(research, monkeypatch):
    qt = research('quant')

    class Fixed:
        def __init__(self, n):
            self.n = n

        def value(self, code, day):
            return self.n
    monkeypatch.setattr(qt, 'SHARES', Fixed(10.0))
    monkeypatch.setattr(qt, 'WEEKLY_SHARES', Fixed(3.0))
    monkeypatch.setattr(qt, 'DAILY_CLOSE', {'AAA': ([100, 101], [5.0, 6.0])})
    assert qt.market_value('AAA', 102, 9.0, 1.0) == 60.0
    assert qt.market_value('AAA', 120, 9.0, 1.0) == 27.0        # no daily close near: weekly close x weekly scale
    monkeypatch.setattr(qt, 'WEEKLY_SHARES', None)
    assert qt.market_value('BBB', 102, 9.0, None) is None
