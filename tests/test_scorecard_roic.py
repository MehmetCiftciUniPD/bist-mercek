"""Return on invested capital (scorecard.return_on_capital): EBIT x (1 - tax) / (equity + debt - cash)."""
import pytest


@pytest.fixture(scope='module')
def scorecard(research):
    return research('scorecard')


def period(sc, **kw):
    base = {'coreOperating': 100.0, 'equity': 400.0, 'shortDebt': 100.0, 'longDebt': 100.0, 'cash': 100.0, 'pretax': 80.0, 'netIncome': 60.0}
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
    assert scorecard.return_on_capital(period(scorecard, coreOperating=None)) == (None, None)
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


def test_banks_parent_equity_comes_from_the_minority_line(research):
    h, store = research('history'), research('statement_store')
    line = lambda code, label, v: {'itemCode': code, 'itemDescTr': label, 'value1': str(v)}
    items = [line('1Z', 'AKTİF TOPLAMI', 1000e6), line('2O', 'XVI. ÖZKAYNAKLAR', 100e6), line('2OVA', '16.5 Azınlık Payları', 17e6),
             line('2Z', 'PASİF TOPLAMI', 1000e6), line('3ZZ', 'Azınlık Payları', 5e6)]
    values, labels, _ = h.extract('UFRS_K', items, 1)
    assert values['parentEquity'] == 83.0 and values['equity'] == 100.0
    assert 'parentEquity' not in h.extract('UFRS_K', items[:2] + items[3:], 1)[0]            # line absent: unknown
    record = {'periods': ['2025/12', '2026/9'], 'values': {'assets': [900.0, 1000.0], 'equity': [90.0, 100.0]}}
    assert store.fill(record, '2026/9', values, ('parentEquity',)) == ['parentEquity']
    assert record['values']['parentEquity'] == [None, 83.0]
    assert store.fill(record, '2026/9', {**values, 'parentEquity': 1.0}, ('parentEquity',)) == []   # stored values stay
    assert store.fill(record, '2025/12', values, ('parentEquity',)) == [] and store.fill(record, '2024/12', values, ('parentEquity',)) == []


def test_return_on_assets_and_accruals_use_the_groups_profit(scorecard, research):
    sb = research('statement_basis')
    assert sb.group_income({'netIncome': 20.0, 'groupNetIncome': 60.0}) == 60.0 and sb.group_income({'netIncome': 20.0}) == 20.0
    assert sb.group_income({}) is None
    now = period(scorecard, assets=1000.0, netIncome=20.0, groupNetIncome=60.0, ocf=40.0)
    items = {i['k']: i for i in scorecard.piotroski(now, period(scorecard, assets=1000.0, netIncome=50.0, groupNetIncome=50.0))['items']}
    assert items['roa']['a'] == 0.06 and items['droa']['pass'] is True and items['accrual']['pass'] is False   # 40 of cash, 60 of profit


def test_enterprise_value_near_zero_is_no_denominator(research):
    sb = research('statement_basis')
    assert sb.usable_ev(250.0, 1000.0) == 250.0 and sb.usable_ev(249.0, 1000.0) is None
    assert sb.usable_ev(-5.0, 1000.0) is None and sb.usable_ev(None, 1000.0) is None and sb.usable_ev(10.0, None) is None
    assert sb.usable_ev(5000.0, 1000.0) == 5000.0                                          # indebted companies keep theirs


def test_tangible_capital_needs_a_base():
    import statement_basis as sb
    firm = {'currentAssets': 900.0, 'cash': 100.0, 'currentLiabilities': 500.0, 'shortDebt': 200.0, 'ppe': 1000.0, 'assets': 5000.0}
    assert sb.tangible_capital(firm) == 1500.0
    assert sb.tangible_capital({**firm, 'currentLiabilities': 2000.0}) == 1000.0        # negative working capital counts as none
    assert sb.tangible_capital({**firm, 'shortDebt': None}) is None
    escom = {**firm, 'currentAssets': 0.0, 'cash': 0.0, 'ppe': 2.9, 'currentLiabilities': 10.0, 'shortDebt': 0.0, 'assets': 4673.8}
    assert sb.tangible_capital(escom) is None


def test_short_term_investments_count_with_the_cash(scorecard, research):
    sb = research('statement_basis')
    assert sb.liquid({'cash': 85.0, 'shortInvestments': 229.0}) == 314.0
    assert sb.liquid({'cash': 85.0}) == 85.0 and sb.liquid({'shortInvestments': 229.0}) is None
    # 400 + 200 - 100 - 100 = 400 instead of 500
    assert scorecard.return_on_capital(period(scorecard, shortInvestments=100.0))[0] == 0.1875
    firm = {'currentAssets': 1500.0, 'cash': 200.0, 'currentLiabilities': 900.0, 'shortDebt': 100.0, 'ppe': 1000.0, 'assets': 5000.0}
    assert sb.tangible_capital(firm) - sb.tangible_capital({**firm, 'shortInvestments': 300.0}) == 300.0


def test_ev_ebitda_is_computed_here_and_says_why_it_is_empty(research):
    b = research('statement_basis')
    assert b.ev_ebitda(900.0, 100.0, 500.0, 300.0) == {'evEbitda': 5.0}                         # outside owners count
    assert b.ev_ebitda(900.0, 0, 500.0, -20.0) == {'evEbitda': None, 'evWhy': 'zarar'}           # PRZMA: the table had 1.7
    assert b.ev_ebitda(900.0, 0, -800.0, 50.0) == {'evEbitda': None, 'evWhy': 'nakit'}           # a tenth of the value is left
    for missing in ((None, 0, 1.0, 1.0), (1.0, None, 1.0, 1.0), (1.0, 0, None, 1.0), (1.0, 0, 1.0, None)):
        assert b.ev_ebitda(*missing) == {'evEbitda': None, 'evWhy': 'eksik'}


def test_depreciation_left_out_of_a_report_is_unknown(research):
    b = research('statement_basis')
    periods = ['2025/9', '2025/12', '2026/6', '2026/9']
    record = lambda *v, k=(1, 1, 1, 1): {'periods': periods, 'values': {'depreciation': list(v)}, 'k': list(k)}
    known = lambda ebitda, *v: b.depreciation_known(record(*v), ebitda)
    assert known(50.0, 6.0, 8.0, 5.0, 7.5)
    assert not known(9.5, 6.0, 8.0, 8.6, 0.0)      # SAMAT: nine months 0.0 after a half year of 8.6
    assert not known(60.0, 15.7, 0.0, 15.5, 22.4)   # BRKO: the year-end
    assert known(-5.6, 0.0, 0.0, 0.0, 0.0)          # CASA: nothing to depreciate
    assert known(468.0, 38.0, 11.0, 24.0, 37.0)                      # SAFKR: 27 of 468, no matter to the ratio
    assert not known(1046.0, 1200.0, 1700.0, 1650.0, 1096.0)         # CANTE: half of its EBITDA
    assert not known(None, 6.0, 8.0, 5.0, 7.5)
    assert not b.depreciation_known({'periods': periods, 'values': {}, 'k': [1, 1, 1, 1]}, 10.0)


def test_cash_yield_counts_the_debt(research):
    b = research('statement_basis')
    assert b.cash_yield(900.0, 100.0, 1000.0, 200.0) == {'fcfYield': 0.1}      # before interest: lenders share it
    assert b.cash_yield(900.0, 100.0, -500.0, 50.0) == {'fcfYield': 0.1}       # net cash makes the business cheaper
    assert b.cash_yield(900.0, 100.0, 1000.0, -200.0) == {'fcfYield': -0.1}
    assert b.cash_yield(900.0, 100.0, -900.0, 50.0) == {'fcfYield': None, 'fcfWhy': 'nakit'}
    for missing in ((None, 0, 1.0, 1.0), (1.0, None, 1.0, 1.0), (1.0, 0, None, 1.0), (1.0, 0, 1.0, None)):
        assert b.cash_yield(*missing) == {'fcfYield': None}
