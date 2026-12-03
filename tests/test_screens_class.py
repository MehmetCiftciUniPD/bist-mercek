"""Research classification of literature screens (master prompt §14)."""


def bt(**kw):
    base = {'months': 47, 'avgCount': 40, 'q': 0.01, 'excessNet': 1.0, 'excessNetHigh': 0.6, 'capacityMTL': 50,
            'halves': {'before2025': {'excessNet': 0.8}, 'from2025': {'excessNet': 1.2}}}
    base.update(kw)
    return base


def test_classes(research):
    sc = research('screens')
    assert sc.research_class(None) == 'Insufficient data'
    assert sc.research_class(bt(months=12)) == 'Insufficient data'
    assert sc.research_class(bt(q=0.2)) == 'Exploratory'
    assert sc.research_class(bt(halves={'before2025': {'excessNet': 1.0}, 'from2025': {'excessNet': -0.3}})) == 'In-sample tested'
    assert sc.research_class(bt()) == 'Robustness tested'
    assert sc.research_class(bt(excessNetHigh=-0.1)) == 'Out-of-sample tested'
    assert sc.research_class(bt(capacityMTL=2)) == 'Out-of-sample tested'
    # A negative effect that holds in both halves is classified the same way (sign-aware).
    neg = bt(excessNet=-1.0, excessNetHigh=-1.4, halves={'before2025': {'excessNet': -0.9}, 'from2025': {'excessNet': -1.1}})
    assert sc.research_class(neg) == 'Robustness tested'


def test_cumulative_compounds_gross_and_net(research):
    sc = research('screens')
    rows = [(0.10, 10, None, 0, 1.0, None), (-0.05, 10, None, 31, 0.5, None)]
    c = sc.cumulative(rows, [0.01, 0.005])
    assert c['gross'] == [0.1, round(1.1 * 0.95 - 1, 4)]
    assert c['net'] == [0.09, round(1.09 * (1 - 0.05 - 0.005) - 1, 4)]
    assert c['d'] == ['1970-02-01', '1970-03-03']        # dated at the end of each holding period
