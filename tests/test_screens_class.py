"""Research classification of literature screens (master prompt §14): chosen before 2025, confirmed after."""


def screen(t_early, t_late, q=0.01, months=47, cap=50, high=0.6, net=1.0):
    return {'bt': {'months': months, 'avgCount': 40, 'q': q, 'excessNet': net, 'excessNetHigh': high, 'capacityMTL': cap,
                   'halves': {'before2025': {'months': 24, 't': t_early}, 'from2025': {'months': 23, 't': t_late}}}}


def test_holdout_classes(research):
    sc = research('screens')
    xs = [screen(4.0, 3.5), screen(4.0, -1.0), screen(0.3, 0.5, q=0.3), screen(0.5, 4.0, q=0.01),
          screen(4.0, 3.5, high=-0.1), screen(4.0, 3.5, months=12), {'bt': None}, screen(-4.0, -3.5, net=-1.0, high=-0.6)]
    sc.classify(xs)
    got = [x['bt'] and x['bt']['class'] for x in xs]
    assert got == ['Robustness tested', 'In-sample tested', 'Exploratory', 'In-sample tested',
                   'Out-of-sample tested', 'Insufficient data', None, 'Robustness tested']
    # A losing rule is robust only when its loss exceeds the cost of trading the other way.
    neg = [screen(-4.0, -3.5, net=-1.0, high=-1.4), screen(-4.0, -3.5, net=-1.0, high=-1.4)]
    neg[0]['bt']['excess'], neg[1]['bt']['excess'] = -0.6, -1.2
    sc.classify(neg)
    assert [x['bt']['class'] for x in neg] == ['Out-of-sample tested', 'Robustness tested']
    # The confirmation q is computed only among the screens chosen on the earlier months.
    assert 'q' not in xs[2]['bt']['halves']['from2025'] and xs[0]['bt']['halves']['from2025']['q'] < 0.05


def test_cumulative_compounds_gross_and_net(research):
    sc = research('screens')
    rows = [(0.10, 10, None, 0, 1.0, None), (-0.05, 10, None, 31, 0.5, None)]
    c = sc.cumulative(rows, [0.01, 0.005])
    assert c['gross'] == [0.1, round(1.1 * 0.95 - 1, 4)]
    assert c['net'] == [0.09, round(1.09 * (1 - 0.05 - 0.005) - 1, 4)]
    # against a universe that itself moved, the chart is the ratio of the two wealths
    c2 = sc.cumulative([(0.10, 10, None, 0, 1.0, None, 0.20)], [0.01])
    assert c2['gross'] == [round(1.30 / 1.20 - 1, 4)] and c2['net'] == [round(1.29 / 1.20 - 1, 4)]
    assert c['d'] == ['1970-02-01', '1970-03-03']        # dated at the end of each holding period


def test_one_way_turnover_counts_the_reweighting(research):
    sc = research('screens')
    assert sc.one_way(None, {'A'}) == 1.0
    assert sc.one_way({'A', 'B'}, {'A', 'B'}) == 0
    assert abs(sc.one_way({'A', 'B'}, {'A', 'C'}) - 0.5) < 1e-12
    names = {str(i) for i in range(100)}
    assert abs(sc.one_way(names, {'1', '2', '3', '4', '5'}) - 0.95) < 1e-12
