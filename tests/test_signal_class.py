"""Research classification of indicator-lab results (master prompt §14)."""


def ind(**kw):
    base = {'status': 'evaluated', 'months21': 54, 'train21': {'q': 0.01, 'ex': -0.9}, 'test21': {'t': -2.4, 'q': 0.02}, 'ex21NetHigh': -0.5}
    base.update(kw)
    return base


def test_indicator_classes(research):
    sl = research('signal-lab')
    assert sl.research_class(ind(status='look_ahead')) == 'Methodologically invalid'
    assert sl.research_class(ind(status='insufficient_history')) == 'Insufficient data'
    assert sl.research_class(ind(months21=12)) == 'Insufficient data'
    assert sl.research_class(ind(train21={'q': 0.3, 'ex': -0.9})) == 'Exploratory'
    assert sl.research_class(ind(test21={'t': -0.5, 'q': 0.6})) == 'In-sample tested'
    assert sl.research_class(ind(test21={'t': 2.0, 'q': 0.04})) == 'In-sample tested'   # the sign flipped
    assert sl.research_class(ind(test21={'t': -2.0, 'q': 0.2})) == 'In-sample tested'   # not significant after BH
    assert sl.research_class(ind()) == 'Robustness tested'
    assert sl.research_class(ind(ex21=-0.67, ex21NetHigh=-1.47)) == 'Out-of-sample tested'   # the loss is smaller than the cost
    assert sl.research_class(ind(ex21=-1.2, ex21NetHigh=-1.6)) == 'Robustness tested'
    assert sl.research_class(ind(ex21NetHigh=0.1)) == 'Out-of-sample tested'


def test_holdout_q_only_for_indicators_chosen_on_the_earlier_months(research):
    sl = research('signal-lab')
    items = [{'train21': {'q': 0.01}, 'test21': {'t': -3.0}}, {'train21': {'q': 0.01}, 'test21': {'t': -0.2}},
             {'train21': {'q': 0.5}, 'test21': {'t': -5.0}}]
    sl.holdout_q(items)
    assert items[0]['test21']['q'] < 0.05 and items[1]['test21']['q'] > 0.5 and 'q' not in items[2]['test21']


def test_monthly_series_keeps_gaps_and_calendar(research):
    sl = research('signal-lab')
    # December 2024 and February 2025 have marks, January 2025 has none
    out = sl.monthly_series({2024 * 12 + 12: [0.01, 0.03], 2025 * 12 + 2: [-0.005]})
    assert out == {'from': '2024-12', 'v': [2.0, None, -0.5]}
