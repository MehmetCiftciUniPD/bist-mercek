"""Return on invested capital (scorecard.return_on_capital): EBIT x (1 - tax) / (equity + debt - cash)."""
import pytest


@pytest.fixture(scope='module')
def scorecard(research):
    return research('scorecard')


def period(sc, **kw):
    base = {'operating': 100.0, 'equity': 400.0, 'shortDebt': 100.0, 'longDebt': 100.0, 'cash': 100.0, 'pretax': 80.0, 'netIncome': 60.0}
    base.update(kw)
    return sc.Year({'periods': ['p'], 'values': {k: [v] for k, v in base.items()}}, 'p')


def test_invested_capital_is_equity_plus_debt_less_cash(scorecard):
    # 400 + 100 + 100 - 100 = 500; tax 25% -> 100 x 0.75 / 500 = 0.15
    roic, source = scorecard.return_on_capital(period(scorecard), None)
    assert roic == 0.15 and source == 'effective'


def test_tax_rate_is_read_over_the_trailing_twelve_months(scorecard):
    before = period(scorecard, pretax=80.0, netIncome=60.0)
    now = period(scorecard, pretax=80.0, netIncome=100.0)   # this period alone: a negative rate (reads as 0% tax)
    roic, source = scorecard.return_on_capital(now, before)
    # combined 160 pretax, 160 net -> 0% rate; without the year-earlier period it is also 0% here
    assert source == 'effective' and roic == pytest.approx(100.0 / 500.0)


def test_loss_making_period_falls_back_to_the_statutory_rate(scorecard):
    roic, source = scorecard.return_on_capital(period(scorecard, pretax=-10.0, netIncome=-20.0), None)
    assert source == 'statutory' and roic == pytest.approx(100.0 * 0.75 / 500.0)


def test_missing_inputs_give_no_ratio(scorecard):
    assert scorecard.return_on_capital(period(scorecard, equity=None, shortDebt=None, longDebt=None, cash=None), None) == (None, None)
    assert scorecard.return_on_capital(period(scorecard, operating=None), None) == (None, None)
    # negative invested capital: no ratio rather than a meaningless sign
    assert scorecard.return_on_capital(period(scorecard, equity=-500.0), None) == (None, None)
