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
    roic, source = scorecard.return_on_capital(period(scorecard))
    assert roic == 0.15 and source == 'effective'


def test_tax_rate_is_the_period_s_own_and_ebit_is_scaled(scorecard):
    # nine months: EBIT x 12/9; the tax rate is a ratio of the same nine months, no other period enters
    roic, source = scorecard.return_on_capital(period(scorecard, pretax=80.0, netIncome=40.0), lambda v: v * 12 / 9)
    assert source == 'effective' and roic == pytest.approx(100.0 * 12 / 9 * 0.5 / 500.0, abs=1e-4)
    # a deferred-tax gain (net above pretax) reads as no tax, not as a negative one
    assert scorecard.return_on_capital(period(scorecard, netIncome=100.0)) == (0.2, 'effective')


def test_loss_making_period_falls_back_to_the_statutory_rate(scorecard):
    roic, source = scorecard.return_on_capital(period(scorecard, pretax=-10.0, netIncome=-20.0))
    assert source == 'statutory' and roic == pytest.approx(100.0 * 0.75 / 500.0)


def test_missing_inputs_give_no_ratio(scorecard):
    assert scorecard.return_on_capital(period(scorecard, equity=None, shortDebt=None, longDebt=None, cash=None)) == (None, None)
    assert scorecard.return_on_capital(period(scorecard, operating=None)) == (None, None)
    # negative invested capital: no ratio rather than a meaningless sign
    assert scorecard.return_on_capital(period(scorecard, equity=-500.0)) == (None, None)


def test_outside_owners_are_neither_tax_nor_the_parents_equity(scorecard):
    now = period(scorecard, groupNetIncome=60.0, netIncome=20.0)
    assert scorecard.return_on_capital(now) == (0.15, 'effective')                      # tax 20 of 80, not 60
    held = period(scorecard, revenue=200.0, assets=1000.0, parentEquity=100.0, netIncome=20.0)
    assert scorecard.dupont(held)['roe'] == 0.2 and scorecard.dupont(held)['multiplier'] == 10.0
    assert scorecard.dupont(period(scorecard, revenue=200.0, assets=1000.0, netIncome=20.0))['roe'] == 0.05


def test_owners_equity_and_the_outside_part(research):
    sb = research('statement_basis')
    assert sb.owners_equity({'equity': 100.0, 'parentEquity': 61.0}) == 61.0 and sb.outside_owners({'equity': 100.0, 'parentEquity': 61.0}) == 39.0
    assert sb.owners_equity({'equity': 100.0}) == 100.0 and sb.outside_owners({'equity': 100.0}) == 0
    assert sb.outside_owners({'equity': 100.0, 'parentEquity': 105.0}) == 0             # negative part (KERVN)
    bank = {'equity': 551.6, 'netIncome': 40.4, 'groupNetIncome': 59.1}                                # ISCTR
    assert sb.owners_equity(bank) is None and sb.outside_owners(bank) is None
    assert sb.owners_equity({**bank, 'groupNetIncome': 41.0}) == 551.6                    # GARAN: 1.6%
    assert sb.owners_equity({}) is None and sb.outside_owners({'parentEquity': 5.0}) is None
