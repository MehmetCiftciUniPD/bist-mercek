"""Piotroski F-score: a missing line is unknown, never zero (confirmed defect, fixed 2026-11-29)."""
import pytest

BASE = {'assets': 1000.0, 'netIncome': 80.0, 'ocf': 120.0, 'longDebt': 100.0, 'currentAssets': 400.0,
        'currentLiabilities': 200.0, 'grossProfit': 300.0, 'revenue': 1000.0, 'capitalIncrease': 0.0}
PREV = {'assets': 1000.0, 'netIncome': 50.0, 'longDebt': 150.0, 'currentAssets': 350.0,
        'currentLiabilities': 200.0, 'grossProfit': 250.0, 'revenue': 900.0}


@pytest.fixture(scope='module')
def sc(research):
    return research('screens')


def test_all_nine_tests_pass(sc):
    assert sc.piotroski(BASE, PREV) == 9


def test_reported_zero_long_debt_is_a_value(sc):
    a, b = dict(BASE, longDebt=0.0), dict(PREV, longDebt=0.0)
    assert sc.piotroski(a, b) == 8          # leverage did not fall: one test fails, score still known


@pytest.mark.parametrize('field', ['ocf', 'capitalIncrease', 'netIncome', 'longDebt', 'grossProfit'])
def test_missing_input_makes_score_unknown(sc, field):
    a = {k: v for k, v in BASE.items() if k != field}
    assert sc.piotroski(a, PREV) is None


def test_missing_prior_year_input_makes_score_unknown(sc):
    b = {k: v for k, v in PREV.items() if k != 'netIncome'}
    assert sc.piotroski(BASE, b) is None


def test_issued_shares_fail_one_test(sc):
    assert sc.piotroski(dict(BASE, capitalIncrease=50.0), PREV) == 8


def test_sga_unknown_when_neither_line_reported(sc):
    assert sc.sga({}) is None
    assert sc.sga({'adminExpense': -10.0}) == 10.0
    assert sc.sga({'adminExpense': -10.0, 'marketingExpense': -5.0}) == 15.0
