"""Scorecard basis follows the data (2026/12 vs 2025/12 next year) but never a stale period."""
import pytest


@pytest.fixture(scope='module')
def sc(research):
    return research('scorecard')


def test_latest_comparable_pair(sc):
    assert sc.basis_for(['2024/12', '2025/9', '2025/12', '2026/6', '2026/9'], '2026/9') == ('2026/9', '2025/9', 9)


def test_next_annual_period_is_used_when_it_arrives(sc):
    periods = ['2025/9', '2025/12', '2026/6', '2026/9', '2026/12']
    assert sc.basis_for(periods, '2026/12') == ('2026/12', '2025/12', 12)


def test_year_end_alone_when_no_pair(sc):
    assert sc.basis_for(['2025/12', '2026/6'], '2026/9') == ('2025/12', None, 12)


def test_stale_statement_is_not_scored(sc):
    assert sc.basis_for(['2024/12'], '2026/9') is None


def test_twelve_months_beside_an_interim_balance_sheet():
    import scorecard as sc
    record = {'periods': ['2025/9', '2025/12', '2026/9'], 'k': [1.3, 1.25, 1.0],
              'values': {'netIncome': [30.0, -80.0, 30.0], 'revenue': [300.0, 500.0, 390.0], 'operating': [10.0, 20.0, 15.0],
                         'grossProfit': [None, 50.0, 40.0], 'assets': [900.0, 1000.0, 1200.0], 'capitalIncrease': [0.0, 5.0, 7.0]}}
    now, stretched = sc.twelve_months(record, '2026/9', 9)
    assert not stretched and now.netIncome == 30 - 100 - 39 and now.revenue == 390 + 625 - 390
    assert now.assets == 1200 and now.capitalIncrease == 7 and now.grossProfit is None      # nothing mixed in
    record['k'][0] = None                                                                    # last year's interim is not comparable
    now, stretched = sc.twelve_months(record, '2026/9', 9)
    assert stretched and now.netIncome == 40 and now.revenue == 520 and now.assets == 1200
    assert sc.twelve_months(record, '2025/12', 12)[0].netIncome == -80


def test_equal_figures_share_a_place():
    import scorecard as sc
    assert sc.places([5, 2, 2, 9, 1]) == [4, 2, 2, 5, 1]
    assert sc.places([]) == []
