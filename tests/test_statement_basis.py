import json
"""Figures as filed, one purchasing power, KAP first. The numbers are real (KAP notices, December 2026)."""
import pytest

import statement_basis as sb

CPI = {'m': ['2021-12', '2022-12', '2023-12', '2024-12', '2025-09', '2025-12', '2026-06', '2026-09'],
       'v': [15.0, 24.6, 40.65, 58.69, 73.6, 76.82, 90.46, 95.5]}
FIELDS = ['assets', 'equity', 'currentAssets', 'revenue', 'netIncome']


@pytest.fixture
def cpi():
    return sb.Cpi(CPI)


def table(periods, **rows):
    return {'name': 'X', 'group': 'XI_29', 'basis': 'Seri XI No:29', 'source': 's', 'periods': periods, 'values': rows}


def notice(v, c, basis='Konsolide'):
    return {'v': [v.get(f) for f in FIELDS], 'c': [c.get(f) for f in FIELDS], 'basis': basis}


def company(cpi, restates, factor_2025=None):
    """İş Yatırım's table of a company with 2024 revenue 100 and 2025 revenue 150 (assets 200 -> 300)."""
    f24, f25 = cpi.factor('2024/12', '2025/12'), factor_2025 or cpi.factor('2025/12', '2026/9')
    f9 = cpi.factor('2025/9', '2026/9') if restates else 1
    record = table(['2024/12', '2025/9', '2025/12', '2026/9'],
                   assets=[200 * f24, 260, 300 * f25, 400], equity=[100 * f24, 130, 150 * f25, 200],
                   currentAssets=[80 * f24, 90, 120 * f25, 150], revenue=[100 * f24, 100 * f9, 150 * f25, 160],
                   netIncome=[10 * f24, 9 * f9, 12 * f25, 14])
    up = f24 if restates else 1
    kap = {'fields': FIELDS, 'companies': {'AAA': {'periods': {'2025/12': notice(
        dict(assets=300, equity=150, currentAssets=120, revenue=150, netIncome=12),
        dict(assets=200 * up, equity=100 * up, currentAssets=80 * up, revenue=100 * up, netIncome=10 * up))}}}}
    return {'companies': {'AAA': record}}, kap


def test_restating_company_as_filed_and_in_one_money(cpi):
    r = sb.build(*company(cpi, True), cpi)['AAA']
    assert r['mode'] == 'tms29'
    v = dict(zip(r['periods'], r['values']['revenue']))
    assert v['2025/12'] == 150 and v['2024/12'] == pytest.approx(100, abs=.01)      # the table's own rescaling is undone
    k = dict(zip(r['periods'], r['k']))
    real = v['2025/12'] * k['2025/12'] / (v['2024/12'] * k['2024/12']) - 1
    assert real == pytest.approx(1.5 / cpi.factor('2024/12', '2025/12') - 1, abs=1e-3)
    assert r['filed'] == ['2025/12'] and k['2026/9'] == 1


def test_interim_column_has_one_purchasing_power(cpi):
    r = sb.build(*company(cpi, True), cpi)['AAA']
    i = r['periods'].index('2025/9')
    # Restated income (x CPI) next to the balance sheet as filed made last year's return on assets too high.
    assert r['values']['netIncome'][i] == pytest.approx(9, abs=.01) and r['values']['assets'][i] == 260


def test_company_without_inflation_accounting_is_nominal(cpi):
    r = sb.build(*company(cpi, False), cpi)['AAA']
    assert r['mode'] == 'nominal' and r['k'] == [1.0] * 4
    assert r['values']['revenue'][0] == pytest.approx(100, abs=.01) and r['values']['revenue'][1] == 100


def test_reclassified_comparatives_do_not_hide_the_mode(cpi):
    history, kap = company(cpi, True)
    kap['companies']['AAA']['periods']['2025/12']['c'] = [x * .92 for x in kap['companies']['AAA']['periods']['2025/12']['c']]
    assert sb.build(history, kap, cpi)['AAA']['mode'] == 'tms29'


def test_no_notice_no_growth(cpi):
    history, _ = company(cpi, True)
    r = sb.build(history, {}, cpi)['AAA']
    assert r['mode'] == 'unknown' and r['k'] == [None] * 4
    assert sb.trailing_net_income(r) is None


def test_new_listing_is_judged_by_its_interim_notice(cpi):
    history, _ = company(cpi, True)
    f = cpi.factor('2025/12', '2026/9')
    for up, mode in ((f, 'tms29'), (1, 'nominal')):
        kap = {'fields': FIELDS, 'companies': {'AAA': {'periods': {'2026/9': notice(dict(assets=400, equity=200), dict(assets=300 * up))}}}}
        assert sb.build(history, kap, cpi, summary={'AAA:2026/9': {'previous': {'assets': 300}}})['AAA']['mode'] == mode


def test_2022_original_for_backtests_only(cpi):
    history, kap = company(cpi, True)
    rec = history['companies']['AAA']
    rec['periods'] = ['2021/12', '2022/12'] + rec['periods']
    for f, col in rec['values'].items():
        rec['values'][f] = [50, 90] + col
    r = sb.build(history, kap, cpi)
    assert r['AAA']['power'][1] == '2023/12' and r['AAA']['k'][0] is None
    assert r['AAA']['values']['assets'][0] is None and r['AAA']['values']['revenue'][0] == 50   # 2021 balance is in 2023 money
    assert '2022/12' not in sb.as_known(r)['AAA']['periods']                                    # restated later: unknown then
    kap['companies']['AAA']['periods']['2022/12'] = notice(dict(assets=60, equity=30, revenue=40, netIncome=4), {})
    known = sb.as_known(sb.build(history, kap, cpi))['AAA']
    assert known['values']['revenue'][known['periods'].index('2022/12')] == 40


def test_share_class_table(cpi):
    """KRDMD: the table is the D class's part of the company; the site shows the company, backtests the class."""
    full = dict(assets=1000.0, equity=600.0, currentAssets=300.0, revenue=500.0, netIncome=50.0)
    part = {f: v * .684 for f, v in full.items()}
    history = {'companies': {'KRD': table(['2026/9'], **{f: [v] for f, v in part.items()})}}
    kap = {'fields': FIELDS, 'companies': {'KRD': {'periods': {'2026/9': notice(full, {})}}}}
    r = sb.build(history, kap, cpi, differing={'KRD'}, summary={'KRD:2026/9': {**full, 'basis': 'Konsolide'}})
    assert r['KRD']['classShare'] == .684 and r['KRD']['values']['assets'] == [1000.0] and r['KRD']['origin'] == 'kap'
    assert sb.as_known(r)['KRD']['values']['assets'][0] == pytest.approx(684)
    quotes = {'KRA': {'marketCap': 60.0, 'price': 2.0}, 'KRD': {'marketCap': 140.0, 'price': 2.8}}
    assert sb.issuer_cap(['KRA', 'KRD'], quotes, r['KRD']) == (200.0, pytest.approx(80))
    assert sb.issuer_cap(['KRA', 'KRD'], {'KRD': quotes['KRD']}, r['KRD']) == (None, None)     # a class without a quote


def test_unconsolidated_table_is_replaced_not_mixed(cpi):
    history, kap = company(cpi, True)
    kap['companies']['AAA']['periods']['2026/9'] = notice(dict(assets=500, equity=210, currentAssets=170, revenue=180, netIncome=9), {})
    r = sb.build(history, kap, cpi, differing={'AAA'}, summary={'AAA:2026/9': {'assets': 500, 'basis': 'Konsolide'}})['AAA']
    assert r['periods'] == ['2025/12', '2026/9'] and r['values']['netIncome'] == [12, 9]        # no column from the other report


def test_empty_pe_has_a_reason(cpi):
    history, kap = company(cpi, True)
    r = sb.build(history, kap, cpi)['AAA']
    trailing = 12 * cpi.factor('2025/12', '2026/9') + 14 - 9 * cpi.factor('2025/9', '2026/9')
    assert sb.trailing_net_income(r) == pytest.approx(trailing, abs=.05)
    assert sb.multiples(r, {'pe': 7.0, 'pb': 1.0}, 100) == {'pe': 7.0, 'pb': 1.0}
    assert sb.multiples(r, {'pe': None, 'pb': 1.0}, 100)['peOwn'] is True
    # The source inflates last year's profit of a company that does not restate: its P/E is not used.
    n = sb.build(*company(cpi, False), cpi)['AAA']
    assert sb.multiples(n, {'pe': 4.0, 'pb': 1.0}, 170) == {'pe': 10.0, 'pb': 1.0, 'peOwn': True}
    r['values']['netIncome'][-1] = -100
    assert sb.multiples(r, {'pe': None}, 100)['peWhy'] == 'zarar'
    assert 'peWhy' not in sb.multiples({**r, 'k': [None] * 4}, {'pe': None}, 100)               # unknown is not a loss


def test_free_cash_is_operating_cash_less_net_spending():
    assert sb.free_cash({'ocf': 7853.904, 'capex': -15392.9, 'fcf': 8583.175}) == -7538.996      # SISE 2026/9
    assert sb.free_cash({'ocf': 10.0}) is None and sb.free_cash({'capex': -10.0, 'fcf': 5.0}) is None


def test_a_wrong_currency_unit_is_put_right():
    notices = {'2025/12': {'v': {'assets': 624159560.0, 'revenue': 709077088.0}, 'c': {'assets': 501243535.0}},   # ONCSM
               '2023/12': {'v': {'assets': 1138166.97}, 'c': {}},                                                  # BURCE
               '2024/12': {'v': {'assets': 382.943}, 'c': {}}, '2022/12': {'v': {'assets': 5e9}, 'c': {}}}
    raw = {'2025/12': {'assets': 775.938}, '2023/12': {'assets': 1643.274}, '2024/12': {'assets': 501.244}}
    assert sb.correct_units(raw, notices) == ['2023/12', '2025/12']
    assert notices['2025/12']['v'] == {'assets': 624.16, 'revenue': 709.077} and notices['2025/12']['c'] == {'assets': 501.244}
    assert notices['2023/12']['v']['assets'] == 1138.167 and notices['2024/12']['v']['assets'] == 382.943
    assert notices['2022/12']['v']['assets'] == 5e9                                              # nothing to compare with


def test_trailing_cash_flow_in_one_money():
    record = {'periods': ['2025/9', '2025/12', '2026/9'], 'k': [1.3, 1.25, 1.0], 'values': {'ocf': [100.0, 200.0, 90.0], 'capex': [None, 1.0, 1.0]}}
    assert sb.trailing(record, 'ocf') == 200 * 1.25 + 90 - 100 * 1.3 and sb.trailing(record, 'capex') is None


def test_depreciation_is_an_add_back():
    entry = {'periods': {'2025/12': {'v': [-341.619, 5.0], 'c': [-73.21, None]}}}      # VBTYZ
    n = sb.notice_columns(entry, ['depreciation', 'assets'])['2025/12']
    assert n['v'] == {'depreciation': 341.619, 'assets': 5.0} and n['c'] == {'depreciation': 73.21}


def test_the_balance_sheet_decides_the_parents_profit():
    fields = ['netIncome', 'periodEarnings', 'groupNetIncome']
    read = lambda *v: sb.notice_columns({'periods': {'2025/12': {'v': list(v), 'c': [None] * 3}}}, fields)['2025/12']['v']['netIncome']
    assert read(10.939, -387.72, -376.781) == -387.72          # ARSAN: the minority's figure on the parent's line
    assert read(0.0, -291.491, -291.491) == -291.491           # MRSHL: left at zero
    assert read(72.609, 179.513, 72.609) == 72.609             # TURGG: the income statement itself differs, left as filed
    assert read(100.0, 100.2, 130.0) == 100.0


def test_core_operating_profit_leaves_other_income_out():
    sise = {'grossProfit': 51051.161, 'marketingExpense': -34235.718, 'adminExpense': -19106.299, 'rdExpense': -1165.033, 'operating': 1056.746}
    assert sb.core_operating(sise) == -3455.889                    # SISE 2026/9, the source's own "net operating profit"
    assert sb.core_operating({**sise, 'rdExpense': None}) is None


def test_price_to_book_keeps_two_decimals_where_it_is_the_sources():
    record = {'group': 'XI_29', 'mode': 'tms29', 'periods': ['2025/12'], 'k': [1.0], 'values': {'netIncome': [10.0], 'equity': [1000.0], 'parentEquity': [1000.0]}}
    assert sb.multiples(record, {'pe': 7.0, 'pb': 0.1}, 70.0)['pb'] == 0.07
    assert sb.multiples(record, {'pe': 7.0, 'pb': 0.1}, 142.0)['pb'] == 0.14
    assert sb.multiples(record, {'pe': 7.0, 'pb': 0.4}, 70.0)['pb'] == 0.4       # another equity than ours: the source's stays


def test_a_new_line_enters_in_the_stored_columns_money():
    import history
    stored = {'revenue': 33580.439, 'grossProfit': 17311.542, 'adminExpense': -2268.056}      # MAVI 2025/9
    fresh = {'revenue': 43570.62, 'grossProfit': 22461.726, 'adminExpense': -2942.803}
    assert history.same_money(fresh, stored, -766.035) == pytest.approx(-590.39, abs=0.01)
    assert history.same_money({**fresh, 'grossProfit': 20000.0}, stored, -766.035) is None     # another version of the figures
    assert history.same_money({}, stored, 0) == 0


def test_a_first_filing_without_a_line_reads_zero_only_with_the_table():
    filed = {'grossProfit': 100.0, 'adminExpense': -20.0, 'rdExpense': -5.0}
    assert sb.first_filing(filed, {'marketingExpense': 0})['coreOperating'] == 75.0
    assert sb.first_filing(filed, {'marketingExpense': -3.0})['coreOperating'] is None


def test_a_notice_read_for_rd_without_the_line_has_none():
    fields = ['grossProfit', 'rdExpense']
    read = lambda v: sb.notice_columns({'periods': {'2026/9': {'v': v, 'c': [None, None]}}}, fields)['2026/9']['v']
    assert read([50.0, None]) == {'grossProfit': 50.0, 'rdExpense': 0.0}
    assert read([50.0]) == {'grossProfit': 50.0} and read([50.0, -4.0])['rdExpense'] == -4.0      # not read yet; read


def test_a_nine_month_income_statement_in_a_year_end_notice():
    sheet = {'assets': 3000.0, 'equity': 2220.722, 'currentAssets': 100.0}
    filed = {**sheet, 'netIncome': 72.609, 'operating': -15.0, 'pretax': 202.646, 'periodEarnings': 179.513}
    f, up = 1.24317, 1.29732                                                                       # TURGG 2025
    raw = {'2025/12': {**{k: v * f for k, v in sheet.items()}, 'netIncome': 223.166, 'operating': -30.0, 'pretax': 400.0},
           '2025/9': {'netIncome': 72.609 * up, 'operating': -15.0 * up, 'pretax': 202.646 * up}}
    notices = {'2025/12': {'v': dict(filed), 'c': {}}}
    assert sb.correct_income(raw, notices) == ['2025/12']
    assert notices['2025/12']['v']['netIncome'] == pytest.approx(179.513, abs=0.01) and notices['2025/12']['v']['equity'] == 2220.722
    for change in ({'netIncome': 300.0}, {'assets': 5000.0}):                  # the table does not confirm, or is another statement
        notices = {'2025/12': {'v': dict(filed), 'c': {}}}
        assert sb.correct_income({**raw, '2025/12': {**raw['2025/12'], **change}}, notices) == [] and notices['2025/12']['v'] == filed


def test_profit_source_agrees_with_the_page():
    import subprocess
    from pathlib import Path
    script = Path(__file__).resolve().parents[1] / 'site/static/statements.js'
    cases = [(90, 95, 100, 'core'), (20, 95, 100, 'other'), (90, 60, 100, 'other'), (90, 95, -5, None), (None, 95, 100, None)]
    for operating, pretax, net, want in cases:
        values = {'operating': [operating], 'pretax': [pretax], 'groupNetIncome': [net], 'netIncome': [net]}
        record = {'group': 'XI_29', 'periods': ['2025/12'], 'k': [1.0], 'values': values}
        page = {'g': 'XI_29', 'p': ['2025/12'], 'k': [1.0], 'v': values, 'm': 'tms29'}
        code = (f'const m={{exports:{{}}}};new Function("module",require("fs").readFileSync({json.dumps(str(script))},"utf8"))(m);'
                f'console.log(m.exports.profitSource({json.dumps(page)}) ? "other" : "")')
        shown = subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout.strip()
        assert sb.profit_source(record) == want and (shown == 'other') == (want == 'other')


def test_profit_turn_since_the_last_full_year():
    record = lambda year, before, now: {'periods': ['2025/9', '2025/12', '2026/9'], 'k': [1.2, 1.1, 1.0], 'values': {'netIncome': [before, year, now]}}
    assert sb.profit_turn(record(100.0, 90.0, -50.0)) == 'loss'          # 110 - 50 - 108
    assert sb.profit_turn(record(-100.0, -80.0, 50.0)) == 'profit'
    assert sb.profit_turn(record(100.0, 70.0, 80.0)) is None and sb.profit_turn(record(None, 70.0, 80.0)) is None
    assert sb.profit_turn({'periods': ['2025/12'], 'k': [1.0], 'values': {'netIncome': [5.0]}}) is None
