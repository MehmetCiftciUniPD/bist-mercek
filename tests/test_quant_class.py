"""Factor research classes with a pre-2025 choice and a 2025+ confirmation."""


def sp(t_early, t_late, q=0.01, net=0.01, n=26):
    return {'q': q, '_net': net, 'halves': {'before2025': {'periods': n, 't': t_early}, 'from2025': {'periods': n, 't': t_late}}}


def test_factor_classes(research):
    qt = research('quant')
    xs = [sp(4.0, 3.5), sp(3.0, 0.5), sp(0.4, 4.0, q=0.02), sp(0.2, 0.1, q=0.7), sp(4.0, 3.5, net=-0.01), sp(4.0, 3.5, n=4)]
    qt.classify(xs)
    assert [x['class'] for x in xs] == ['Robustness tested', 'In-sample tested', 'In-sample tested', 'Exploratory',
                                        'Out-of-sample tested', 'Insufficient data']


def test_halves_split_at_2025(research):
    qt = research('quant')
    from datetime import date
    ends = [(date(2024, 12, 1) - date(1970, 1, 1)).days + 7 * i for i in range(20)]   # straddles 1 Jan 2025
    h = qt.halves([0.01] * 20, ends)
    assert h['before2025']['periods'] + h['from2025']['periods'] == 20 and h['before2025']['periods'] == 5


def test_exit_return_books_a_delayed_sell_and_skips_kept_holdings(research):
    qt = research('quant')
    held = {'KEEP': 0.5, 'DOWN': 0.3, 'OK': 0.2}
    exits = {'DOWN': (0.85, True, False),    # locked at the lower limit, sold 15% below the fill
             'OK': (1.0, False, False)}
    counts = [0, 0, 0]
    gain = qt.exit_return(held, ['KEEP', 'NEW'], lambda c, when: exits[c], 100, counts)
    assert abs(gain - 0.3 * -0.15) < 1e-12
    assert counts == [1, 2, 0]
    counts = [0, 0, 0]
    assert qt.exit_return(held, ['KEEP'], lambda c, when: None, 100, counts) == 0.0 and counts == [0, 2, 0]


def _bars(days, c, h=None, l=None):
    return {'d': days, 'c': c, 'o': c, 'h': h or c, 'l': l or c, 'v': [1] * len(days)}


def test_executor_sell_waits_for_a_halt_and_a_lower_limit(research):
    qt = research('quant')
    days = list(range(1, 21))
    daily = {'MKT': _bars(days, [10.0] * 20),
             # trades day 2, halted for more than a week (no fill within 7 days), back on day 15 at 8
             'HALT': _bars([1, 2, 15, 16], [10.0, 10.0, 8.0, 8.0]),
             # closes at the lower limit (-10%) on day 3, off it on day 4
             'DOWN': _bars(days, [10.0, 10.0, 9.0] + [8.5] * 17, l=[10.0, 10.0, 9.0] + [8.0] * 17)}
    fill, buyable, sell, mark = qt.executor(daily)
    # an order placed on day 2 is for day 3: HALT has no bar there
    assert fill('HALT', 2) is None and not buyable('HALT', 2) and buyable('MKT', 2)
    assert mark('HALT', 2) == 8.0
    assert sell('HALT', 2) == (1.0, True, False)       # valued at that mark already: ratio 1, counted as delayed
    ratio, delayed, unsold = sell('DOWN', 2)
    assert abs(ratio - 8.5 / 9.0) < 1e-12 and delayed and not unsold
    assert sell('MKT', 2) == (1.0, False, False)
    # data end while halted: marked at the last close, unsold
    daily['GONE'] = _bars([1, 2], [10.0, 7.0])
    _, _, sell, mark = qt.executor(daily)
    assert mark('GONE', 3) == 7.0 and sell('GONE', 3) == (1.0, True, True)


def test_a_holding_halted_at_the_next_rebalance_stays_and_is_valued_at_its_next_trade(research, monkeypatch):
    qt = research('quant')
    monkeypatch.setattr(qt, 'MIN_HISTORY', 0)
    monkeypatch.setattr(qt, 'STEP', 1)
    codes = [f'C{i:02d}' for i in range(80)]
    grid = [7, 14, 21]
    vals = {c: {'mcap': 100.0 + i, 'adv': None} for i, c in enumerate(codes)}
    monkeypatch.setattr(qt, 'factor_values', lambda i, *a, **k: vals)
    monkeypatch.setattr(qt, 'scores', lambda v, sector: {c: {f: float(i) for f in qt.FACTORS} for i, c in enumerate(codes)})
    price = {c: {7: 10.0, 14: 11.0, 21: 12.0} for c in codes}
    halted = codes[-1]                       # top quintile; no trade at the rebalance on day 14, back at 9 later
    del price[halted][14]
    fill = lambda c, d: price[c].get(d)
    mark = lambda c, d: price[c].get(d) or 9.0
    seen = []
    bt = qt.backtest(grid, {c: [1.0] * 3 for c in codes}, codes, {}, {}, [1.0] * 3, [1.0] * 3, {}, None,
                     fill, lambda c, d: fill(c, d) is not None, lambda c, d: seen.append(c) or None, mark)
    q5 = bt['factors'][qt.FACTORS[0]]['quintiles'][5]['curve']
    # first period (liquidity cut keeps 56, Q5 = 12): 11 holdings at +10% and the halted one valued at 9 (-10%)
    assert abs(q5[1] - (1 + (11 * 0.10 - 0.10) / 12)) < 1e-4   # curve rounded to 4 places
    assert halted not in seen               # still ranked in Q5 on day 14: kept, not sold


def test_schedules_are_pooled_and_the_shown_one_stays(research):
    qt = research('quant')
    week = lambda n: 7 * (2800 + n) + 1
    grid = [week(n) for n in range(80)]
    kept = lambda g: g[qt.MIN_HISTORY + qt.shown_schedule(g)] // 7 % qt.STEP
    assert kept(grid) == kept(grid[1:]) == kept(grid[2:]) == 0            # the window moves, the calendar weeks do not

    def run(k):
        stats = {x: 0.1 * k for x in ('total', 'cagr', 'cagrUsd', 'vol', 'maxDD')}
        series = [(19000 + 7 * (4 * i + k), 0.01 * (k + 1) + 0.02 * (-1) ** (i // 2)) for i in range(12)]
        spread = {'annual': 0.1 * k, 'hitVsXu100': 0.5, '_net': 0.01, '_series': series, 'p': 0.5,
                  'halves': {'before2025': {}, 'from2025': {}}}
        return {'universe': dict(stats), 'xu100': dict(stats), 'rejectedBuys': 0.1 * k, 'delayedSells': 0.0, 'unsoldSells': k,
                'factors': {'value': {'quintiles': {q: {**stats, 'curve': [k], 'net': dict(stats)} for q in range(1, 6)}, 'turnover': 0.2, 'spread': spread}}}

    out = qt.combine([run(k) for k in range(4)], 2)
    f = out['factors']['value']
    assert f['quintiles'][5]['curve'] == [2] and f['quintiles'][5]['cagr'] == 0.15 and out['schedules'] == 4
    assert f['spread']['meanPerPeriod'] == 0.025 and f['spread']['phases'] == [0.0, 0.1, 0.2, 0.30000000000000004]
    assert f['spread']['halves']['before2025']['periods'] == 12             # 48 overlapping values are 12 separate periods
    assert '_series' not in f['spread'] and 'q' in f['spread']


def test_overlapping_returns_are_not_extra_evidence(research):
    """Pure chance, 4-week returns starting every week: the plain statistic finds far too much, overlap_t does not."""
    import random
    st, rng = research('stats'), random.Random(1)
    alarms = {'overlap': 0, 'plain': 0}
    for _ in range(400):
        weeks = [rng.gauss(0, 1) for _ in range(203)]
        x = [sum(weeks[i:i + 4]) for i in range(200)]
        alarms['overlap'] += abs(st.overlap_t(x, 4)) > 1.96
        alarms['plain'] += abs(st.newey_west_t(x, lags=1)) > 1.96
    assert alarms['overlap'] < 0.11 * 400 < 0.18 * 400 < alarms['plain']
    assert st.overlap_t([0.01, -0.02, 0.03, 0.0, 0.01], 4) is None
