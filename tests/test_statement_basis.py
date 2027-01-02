import json
"""Figures as filed, one purchasing power, KAP first. The numbers are real (KAP notices, December 2026)."""
from datetime import date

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
    assert sb.multiples(r, {'pe': 5.9, 'pb': 1.0}, 100) == {'pe': 5.9, 'pb': 1.0}
    # The table counts the first of two notices of one day (ULUSE): our own statements decide.
    assert sb.multiples(r, {'pe': 7.0, 'pb': 1.0}, 100) == {'pe': 5.8, 'pb': 1.0, 'peOwn': True}
    assert sb.multiples(r, {'pe': None, 'pb': 1.0}, 100)['peOwn'] is True
    # The source inflates last year's profit of a company that does not restate: its P/E is not used.
    n = sb.build(*company(cpi, False), cpi)['AAA']
    assert sb.multiples(n, {'pe': 4.0, 'pb': 1.0}, 170) == {'pe': 10.0, 'pb': 1.0, 'peOwn': True}
    r['values']['netIncome'][-1] = -100
    assert sb.multiples(r, {'pe': None}, 100)['peWhy'] == 'zarar'
    assert sb.multiples({**r, 'k': [None] * 4, 'mode': 'unknown'}, {'pe': None}, 100)['peWhy'] == 'para'               # unknown is not a loss
    assert sb.multiples(None, {'pe': None}, 100)['peWhy'] == 'tablo' and 'peWhy' not in sb.multiples(None, {'pe': 5.0}, 100)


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


def test_a_balance_sheet_line_does_not_take_the_income_factor(monkeypatch):
    """TMSN 2025/9: the source carried the income lines alone to 2026/9 money (1.2973); the investments stay 1,198.01."""
    import history
    sheet = {'assets': 26714.85, 'equity': 15000.0, 'currentAssets': 12000.0, 'cash': 144.134}
    stored = {**sheet, 'revenue': 2449.0, 'grossProfit': 600.0, 'adminExpense': -100.0, 'netIncome': 100.0}
    fresh = {**sheet, **{f: stored[f] * 1.2973 for f in ('revenue', 'grossProfit', 'adminExpense', 'netIncome')}, 'shortInvestments': 1198.01}
    book = {'companies': {'TMSN': {'group': 'XI_29', 'periods': ['2025/9'], 'values': {f: [v] for f, v in stored.items()}}}}
    monkeypatch.setattr(history, 'BATCHES', [['2025/9']])
    monkeypatch.setattr(history, 'download', lambda *a: '{"value": []}')
    monkeypatch.setattr(history, 'extract', lambda *a: (fresh,))
    history.fill_field(book, 'shortInvestments', None, True, 1)
    assert book['companies']['TMSN']['values']['shortInvestments'] == [1198.01]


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


def test_new_listing_year_in_two_moneys_is_put_into_one():
    """VEYAS: the balance sheet of 2025/12 stands in September 2026 money, the income lines still in March 2026 money."""
    cpi = sb.Cpi({'m': ['2024-12', '2025-09', '2025-12', '2026-03', '2026-06', '2026-09'], 'v': [58.69, 73.6, 76.82, 84.53, 90.46, 95.5]})
    up = cpi.factor('2026/3', '2026/9')
    fields = ['assets', 'equity', 'periodEarnings', 'revenue', 'netIncome', 'ocf']

    def build(profit, assets=36000.0, comparative=True):
        record = table(['2024/12', '2025/12', '2026/9'], assets=[24000, assets, 41000], equity=[12000, 17000, 23000],
                       periodEarnings=[4000, 3000 * up, 1800], revenue=[24000, 26000, 21000], netIncome=[4000, profit, 1800], ocf=[1, 5000, -3900],
                       rdExpense=[0.0, 0.0, 0.0])
        n = {'v': [41000, 23000, 1800, 21000, 1800, -3900], 'c': [36000.0 if comparative else None, 17000, 3000 * up, 17000, 2200, 2000], 'basis': 'Konsolide'}
        return sb.build({'companies': {'AAA': record}}, {'fields': fields, 'companies': {'AAA': {'periods': {'2026/9': n}}}}, cpi)['AAA']

    r = build(3000)
    assert r['yearLifted']['from'] == '2026/3' and r['mode'] == 'tms29' and r['periods'] == ['2024/12', '2025/9', '2025/12', '2026/9']
    assert r['k'][0] is None and None not in r['k'][1:]                                    # the prospectus years' money is not known
    year = r['periods'].index('2025/12')
    assert r['values']['netIncome'][year] == pytest.approx(r['values']['periodEarnings'][year], rel=1e-6)
    assert r['values']['equity'][year] * r['k'][year] == pytest.approx(17000, rel=1e-4)
    assert sb.trailing(r, 'netIncome') == pytest.approx(3000 * up + 1800 - 2200, rel=1e-4)
    assert sb.trailing(r, 'ocf') == pytest.approx(5000 * up - 3900 - 2000, abs=0.1)
    assert r['values']['rdExpense'][1] == 0 and r['values']['assets'][1] is None           # a zero line; no balance sheet of that day
    assert sb.multiples(r, {'pe': 18.5, 'pb': 2.1}, 48000)['pe'] == round(48000 / sb.trailing(r, 'netIncome'), 1)   # not the source's sum
    # No CPI step between the two profits, or a balance sheet that is not the report's comparative: nothing is changed.
    for other in (build(2900), build(3000 * up), build(3000, assets=30000.0), build(3000, comparative=False)):
        assert 'yearLifted' not in other and other['mode'] == 'unknown' and other['values']['ocf'][1] == 5000


def test_a_quarter_filed_as_last_years_nine_months_is_not_used():
    """CITAS 2026/9 on KAP: the second income column holds the third quarter of 2026."""
    cpi = sb.Cpi({'m': ['2026-06', '2026-09'], 'v': [100.0, 105.57]})
    raw = {'2026/6': {'revenue': 5267.042, 'netIncome': 899.466}}
    filed = {'v': {'revenue': 8089.023, 'netIncome': 1098.534}, 'c': {'revenue': 2528.624, 'netIncome': 148.971}}
    assert sb.current_quarter(raw, filed, '2026/9', cpi)
    assert not sb.current_quarter(raw, {**filed, 'c': {'revenue': 6968.3, 'netIncome': 821.9}}, '2026/9', cpi)
    assert not sb.current_quarter({}, filed, '2026/9', cpi)


def test_mode_rests_on_most_lines_not_on_total_assets():
    """OYYAT 2025: assets reclassified, income lines moved by the CPI. SNICA 2025: balance sheet moved, income left as filed."""
    cpi = sb.Cpi({'m': ['2023-12', '2024-12', '2025-12'], 'v': [40.65, 58.69, 76.82]})
    f = cpi.factor('2024/12', '2025/12')
    filed = dict(assets=21610.0, equity=9000.0, currentAssets=20000.0, revenue=25995.0, grossProfit=900.0, netIncome=230.6, adminExpense=-300.0)
    shown = lambda **moved: {k: v * moved.get(k, moved['rest']) for k, v in filed.items()}
    mode = lambda c: sb.own_comparatives({'2024/12': {'v': filed, 'c': {}}, '2025/12': {'v': {}, 'c': c}}, cpi)
    assert mode(shown(assets=0.964, currentAssets=0.955, rest=f)) == 'tms29'
    assert mode(shown(assets=f, equity=f, currentAssets=f, rest=1.0)) == 'tms29'
    assert mode(shown(equity=0.95, rest=1.0)) == 'nominal'
    assert mode(shown(rest=1.15)) is None and mode({'assets': filed['assets'] * f}) is None
    # The newest report says nothing (KUVVA 2025, corrected comparatives): the one before decides.
    before = {k: v * cpi.factor('2023/12', '2024/12') for k, v in filed.items()}
    notices = {'2023/12': {'v': filed, 'c': {}}, '2024/12': {'v': filed, 'c': before}, '2025/12': {'v': {}, 'c': shown(rest=1.15)}}
    assert sb.own_comparatives(notices, cpi) == 'tms29'


def test_financial_year_end_is_read_from_the_companys_own_factor():
    """The clubs: 2025/12 is May 2026. Their reports multiply last year's figures by the CPI change from May to May."""
    months = [f'{y}-{m:02d}' for y in range(2023, 2027) for m in range(1, 13)]
    cpi = sb.Cpi({'m': months, 'v': [30 * 1.05 ** i * 0.9995 ** (i * i) for i in range(len(months))]})
    club = sb.Shifted(cpi, 5)
    assert club.real_month('2025/12') == '2026-05' and club.real_month('2026/3') == '2026-08'
    filed = dict(assets=100.0, equity=50.0, currentAssets=40.0, revenue=80.0, grossProfit=20.0, netIncome=-9.0, adminExpense=-5.0)
    up = lambda p: {k: v * club.factor(sb.year_before(p), p) for k, v in filed.items()}
    notices = {'2023/12': {'v': filed, 'c': {}}, '2024/12': {'v': filed, 'c': up('2024/12')}, '2025/12': {'v': filed, 'c': up('2025/12')}}
    assert sb.fiscal_shift(notices, cpi) == 5
    assert sb.fiscal_shift({p: notices[p] for p in ('2024/12', '2025/12')}, cpi) is None                    # one report is no proof
    assert sb.fiscal_shift({**notices, '2025/12': {'v': filed, 'c': dict(filed)}}, cpi) is None             # MARTI: left as filed
    kap = {'fields': list(filed), 'companies': {'AAA': {'periods': {p: {'v': list(n['v'].values()), 'c': [n['c'].get(f) for f in filed], 'basis': 'Konsolide'}
                                                                  for p, n in notices.items()}}}}
    periods = ['2023/12', '2024/12', '2025/12', '2026/3']
    record = table(periods, **{f: [v] * 4 for f, v in filed.items()})
    for off in (True, False):       # MAVI (year-end January) files in time and is not flagged: its own factors are the proof either way
        r = sb.build({'companies': {'AAA': record}}, kap, cpi, {'companies': {'AAA': {'offCalendar': off}}})['AAA']
        assert r.get('fiscalShift') == 5
    r = sb.build({'companies': {'AAA': record}}, kap, cpi, {'companies': {'AAA': {'offCalendar': True}}})['AAA']
    assert r['mode'] == 'tms29' and r['k'][2] == pytest.approx(club.factor('2025/12', '2026/3'), abs=1e-5) and r['k'][3] == 1.0


def test_a_banks_pe_is_the_parents_profit_of_its_reports():
    bank = {'group': 'UFRS_K', 'mode': 'nominal', 'periods': ['2025/9', '2025/12', '2026/9'], 'k': [1.0, 1.0, 1.0],
            'values': {'netIncome': [11181.0, 15017.4, 5783.0], 'equity': [23881.0, 28681.0, 33847.0]}}
    got = sb.multiples(bank, {'pe': 2.2, 'pb': 0.6}, 16575)
    assert got['pe'] == 1.7 and got['peOwn'] is True      # ALBRK
    assert got['pb'] == 0.49 and got['pbOwn'] is True
    assert sb.multiples(bank, {'pe': 2.2, 'pb': 0.5}, None)['pe'] == 2.2   # no market value: the source's


def test_year_ago_months_come_from_the_newest_report_when_the_table_lacks_them(cpi):
    """20 companies whose newest report is a half year or a first quarter had no last twelve months (2026-12-30)."""
    for restates in (True, False):
        history, kap = company(cpi, restates)
        full = sb.trailing_net_income(sb.build(history, kap, cpi)['AAA'])
        rec, periods = history['companies']['AAA'], history['companies']['AAA']['periods']
        gone, last = periods.index('2025/9'), periods[-1]
        history['companies']['AAA'] = {**rec, 'periods': [p for p in periods if p != '2025/9'], 'values': {f: [x for i, x in enumerate(v) if i != gone] for f, v in rec['values'].items()}}
        assert sb.trailing_net_income(sb.build(history, kap, cpi)['AAA']) is None                  # no notice of the period: still none
        f = cpi.factor('2025/9', last) if restates else 1
        now = {k: v[-1] for k, v in rec['values'].items()}
        kap['companies']['AAA']['periods'][last] = notice(now, dict(assets=400, revenue=100 * f, netIncome=9 * f))
        r = sb.build(history, kap, cpi)['AAA']
        assert r['periods'][-3:] == ['2025/9', '2025/12', last] and sb.trailing_net_income(r) == pytest.approx(full, abs=.05)
        assert r['values']['assets'][r['periods'].index('2025/9')] is None                         # the comparative balance sheet is the year-end's
        # Published in 2026: a back-test does not know it in 2025, and keeps the balance sheet it knew.
        assert '2025/9' not in sb.as_known({'AAA': r})['AAA']['periods'] and '2025/9' in r['periods']
        # Nine months above the whole year (TRHOL): another scope, not used.
        kap['companies']['AAA']['periods'][last] = notice(now, dict(assets=400, revenue=900 * f, netIncome=9 * f))
        assert '2025/9' not in sb.build(history, kap, cpi)['AAA']['periods']


@pytest.mark.parametrize('restates', [True, False])
def test_two_interim_reports_decide_the_basis_of_a_new_listing(cpi, restates):
    """AAGYO, EKDMR and eight more had no growth, no P/E of their own and no last twelve months (2026-12-30): no year-end notice.
    The same 2025/12 balance sheet beside two interim reports moves by the CPI or stands still."""
    names = ['assets', 'parentEquity', 'currentAssets', 'cash', 'priorYearsEarnings', 'periodEarnings', 'revenue', 'netIncome']
    year = dict(assets=300, parentEquity=150, currentAssets=120, cash=20, priorYearsEarnings=40, periodEarnings=12)
    half, nine, last = ((cpi.factor('2025/12', p) if restates else 1) for p in ('2026/6', '2026/9', '2026/9'))
    def filed(up, now, months):
        return {'v': [now.get(k) for k in names], 'c': [({k: v * up for k, v in year.items()} | months).get(k) for k in names], 'basis': 'Konsolide'}
    reports = {'2026/6': filed(half, dict(assets=350, revenue=80, netIncome=5), dict(revenue=60, netIncome=4)),
               '2026/9': filed(nine, dict(assets=400, revenue=160, netIncome=14), dict(revenue=100, netIncome=9))}
    kap = {'fields': names, 'companies': {'AAA': {'periods': reports}}}

    def built(table_2025, table_2024, periods=reports, cpi=cpi):
        rows = {'2024/12': {k: v * table_2024 for k, v in dict(assets=200, priorYearsEarnings=30, periodEarnings=10, revenue=90, netIncome=10).items()},
                '2025/12': {k: v * table_2025 for k, v in (year | dict(revenue=150, netIncome=12)).items()},
                '2026/6': dict(assets=350, revenue=80, netIncome=5), '2026/9': dict(assets=400, revenue=160, netIncome=14)}
        if '2026/12' in periods:
            rows['2026/12'] = dict(assets=450, revenue=220, netIncome=20)
        record = table(list(rows), **{k: [r.get(k) for r in rows.values()] for k in names})
        return sb.build({'companies': {'AAA': record}}, {**kap, 'companies': {'AAA': {'periods': periods}}}, cpi)['AAA']

    up, up24 = cpi.factor('2025/12', '2026/9'), cpi.factor('2024/12', '2025/12')
    r = built(up, up24)
    at = {p: i for i, p in enumerate(r['periods'])}
    assert r['mode'] == ('tms29' if restates else 'nominal')
    assert r['values']['assets'][at['2025/12']] == pytest.approx(300, abs=.01) and r['values']['revenue'][at['2025/12']] == pytest.approx(150, abs=.01)
    assert sb.trailing(r, 'revenue') == pytest.approx(150 * nine + 160 - 100, abs=.05)
    if restates:
        assert r['k'][at['2024/12']] is None                     # the money of the prospectus's older year is not known
    else:
        # The table's own rescaling is judged, not assumed: EKDMR's years were multiplied, KARCL's were not.
        for table_2025, table_2024 in ((up, 1), (1, up24), (1, 1)):
            x = built(table_2025, table_2024)
            assert x['values']['revenue'][:1] == [pytest.approx(90, abs=.01)] and x['values']['revenue'][at['2025/12']] == pytest.approx(150, abs=.01)
        assert '2024/12' not in built(1, 1.1)['periods']         # fits neither: left out
    assert built(up, up24, {'2026/9': reports['2026/9']})['mode'] == 'unknown'      # one report does not decide
    # The year-end report of 2026 arrives: the basis stands, and the year before keeps its column (KARCL, EKDMR).
    later = sb.Cpi({'m': CPI['m'] + ['2026-12'], 'v': CPI['v'] + [101.0]})
    whole = later.factor('2025/12', '2026/12') if restates else 1
    annual = {**reports, '2026/12': filed(whole, dict(assets=450, revenue=220, netIncome=20), dict(revenue=150 * whole, netIncome=12 * whole))}
    for table_2025 in (up,) if restates else (up, 1):
        x = built(table_2025, up24, annual, later)
        assert x['mode'] == r['mode'] and x['values']['assets'][x['periods'].index('2025/12')] == pytest.approx(300, abs=.01)


def test_two_reports_that_disagree_decide_nothing(cpi):
    f = cpi.factor('2026/6', '2026/9')
    pair = lambda *x: {'2026/6': {'c': dict(assets=100, cash=100, inventories=100, receivables=100)}, '2026/9': {'c': dict(zip(('assets', 'cash', 'inventories', 'receivables'), x))}}
    assert sb.interim_pair(pair(100 * f, 100 * f, 100 * f, 90), cpi) == 'tms29'        # one line reclassified
    assert sb.interim_pair(pair(100 * f, 100 * f, 100 * f, 100), cpi) is None
    assert sb.interim_pair(pair(100, 100, 90, 90), cpi) is None


@pytest.fixture()
def curve():
    months = [f'{y}-{m:02d}' for y in range(2021, 2027) for m in range(1, 13)]
    return sb.Cpi({'m': months, 'v': [30 * 1.05 ** i * 0.9998 ** (i * i) for i in range(len(months))]})


def filed_years(cpi, columns, ends, table_periods, off=True):
    """build() of a company from {period: (own column, comparative)}; İş Yatırım's table holds the own columns."""
    names = ['assets', 'parentEquity', 'equity', 'currentAssets', 'cash', 'revenue', 'grossProfit', 'netIncome', 'adminExpense']
    reports = {p: {'v': [v.get(f) for f in names], 'c': [c.get(f) for f in names], 'basis': 'Konsolide', **({'end': ends[p]} if p in ends else {})}
               for p, (v, c) in columns.items()}
    record = table(table_periods, **{f: [columns[p][0].get(f) if p in columns else 7.0 for p in table_periods] for f in names})
    return sb.build({'companies': {'AAA': record}}, {'fields': names, 'companies': {'AAA': {'periods': reports}}}, cpi,
                    {'companies': {'AAA': {'offCalendar': off}}})['AAA']


FULL = dict(assets=100.0, parentEquity=45.0, equity=50.0, currentAssets=40.0, cash=5.0, revenue=80.0, grossProfit=20.0, netIncome=9.0, adminExpense=-5.0)


def test_a_company_with_another_year_that_does_not_restate(curve):
    """MARTI, MRGYO: the year ends in March, the comparatives are last year's figures to the lira."""
    half, ago = {**FULL, 'revenue': 50.0, 'netIncome': 4.0}, {'revenue': 40.0, 'netIncome': 3.0}
    columns = {'2024/12': (FULL, {}), '2025/12': (FULL, FULL), '2026/6': (half, {**FULL, **ago})}
    ends = {'2024/12': '2025-03', '2025/12': '2026-03', '2026/6': '2026-09'}
    r = filed_years(curve, columns, ends, list(columns))
    assert r['mode'] == 'nominal' and r['fiscalShift'] == 3 and set(r['k']) == {1.0} and 'yearMoved' not in r
    assert sb.trailing(r, 'netIncome') == 9 + 4 - 3
    assert filed_years(curve, columns, {}, list(columns))['mode'] == 'unknown'                  # no date read, no factor: not known


def test_a_company_that_moved_its_year_end(curve):
    """BALSU: 2024/12 ends in December 2024, 2025/12 in June 2026. The year before is the newer report's comparative."""
    june = sb.Shifted(curve, 6)
    up = lambda c, f: {k: v * f for k, v in c.items()}
    before = {**FULL, 'assets': 150.0, 'revenue': 95.0}                                          # July 2024 to June 2025, in June 2025 money
    year = {**FULL, 'assets': 300.0, 'revenue': 200.0, 'netIncome': 21.0}
    g = june.factor('2025/12', '2026/3')
    first = ({**year, 'revenue': 30.0, 'netIncome': 2.0}, {**up(year, g), 'revenue': 25.0, 'netIncome': 1.0})
    columns = {'2024/12': (FULL, {}), '2025/12': (year, up(before, june.factor('2024/12', '2025/12'))), '2026/3': first}
    ends = {'2024/12': '2024-12', '2025/12': '2026-06', '2026/3': '2026-09'}
    r = filed_years(curve, columns, ends, ['2023/12', '2024/12', '2025/9', '2025/12', '2026/3'])
    at = {p: i for i, p in enumerate(r['periods'])}
    assert r['mode'] == 'tms29' and r['fiscalShift'] == 6 and r['yearMoved'] == '2024/12' and '2024/12' not in r['filed']
    assert r['values']['revenue'][at['2024/12']] == pytest.approx(95, abs=.01) and r['k'][at['2024/12']] == pytest.approx(june.factor('2024/12', '2026/3'), abs=1e-5)
    assert r['k'][at['2023/12']] is None and r['values']['revenue'][at['2023/12']] == 7.0         # a calendar year: beside no other
    assert r['k'][at['2025/9']] == pytest.approx(june.factor('2025/9', '2026/3'), abs=1e-5)       # no notice: the shift of the next one
    assert sb.trailing(r, 'revenue') == pytest.approx(200 * g + 30 - 25, abs=.02)
    known = sb.as_known({'AAA': r})['AAA']                                                        # in 2025 only the calendar year was public
    i = known['periods'].index('2024/12')
    assert known['values']['revenue'][i] == 80.0 and known['k'][i] is None and '2025/3' not in known['periods']
    part = filed_years(curve, columns, {'2024/12': '2024-12'}, ['2024/12', '2025/12', '2026/3'])      # the newest date not read yet
    assert part['mode'] == 'unknown' and 'calendarYear' not in part
    # Nothing shows whether it restates: no year is put together.
    odd = {**columns, '2026/3': (first[0], up(first[1], 1.3))}
    r = filed_years(curve, odd, ends, ['2024/12', '2025/12', '2026/3'])
    assert r['mode'] == 'unknown' and 'yearMoved' not in r and r['values']['revenue'][0] == 80.0


def test_stated_year_ends_confirm_the_factor_and_a_calendar_year(curve):
    club = sb.Shifted(curve, 5)
    columns = {p: (FULL, {k: v * club.factor(sb.year_before(p), p) for k, v in FULL.items()}) for p in ('2024/12', '2025/12')} | {'2023/12': (FULL, {})}
    columns = dict(sorted(columns.items()))
    ends = {'2023/12': '2024-05', '2024/12': '2025-05', '2025/12': '2026-05'}
    assert filed_years(curve, columns, ends, list(columns)) == filed_years(curve, columns, {}, list(columns))
    late = {p: (FULL, {k: v * curve.factor(sb.year_before(p), p) for k, v in FULL.items()} if p > '2023/12' else {}) for p in columns}
    r = filed_years(curve, late, {p: p.replace('/', '-') for p in columns}, list(columns))        # filed late, a calendar year after all
    assert r['mode'] == 'tms29' and 'fiscalShift' not in r and r['calendarYear'] is True


def test_screens_do_not_pair_years_eighteen_months_apart(research):
    quant, screens = research('quant'), research('screens')
    values = {'assets': [100.0, 150.0], 'netIncome': [5.0, 9.0], 'ocf': [4.0, 8.0], 'revenue': [80.0, 160.0], 'grossProfit': [20.0, 50.0], 'equity': [50.0, 70.0],
              'currentAssets': [40.0, 60.0], 'ppe': [30.0, 40.0], 'receivables': [10.0, 20.0], 'depreciation': [3.0, 4.0], 'currentLiabilities': [30.0, 50.0],
              'noncurrentLiabilities': [20.0, 30.0], 'marketingExpense': [-2.0, -4.0], 'adminExpense': [-5.0, -9.0]}
    record = {'periods': ['2024/12', '2025/12'], 'values': values}
    ratios = lambda **more: screens.fundamentals(quant.statements({'BALSU': {**record, **more}})['BALSU'], date(2027, 6, 1), 100.0)
    assert ratios()['sgi'] == 2.0 and 'sgi' not in ratios(yearMoved='2024/12')


def filed(v, number, published, basis='Konsolide'):
    return {**notice(v, {}, basis), 'notice': number, 'published': published}


def test_a_corrected_year_is_used_today_and_the_first_filing_in_the_past(cpi):
    """TUKAS filed 2025 twice: a loss first, a profit four days later."""
    history, kap = company(cpi, True)
    year = kap['companies']['AAA']['periods']['2025/12']
    year.update(notice='1', published='2026-02-26T18:14')
    year['later'] = [filed(dict(assets=310, equity=160, currentAssets=120, revenue=150, netIncome=30), '2', '2026-03-02T23:39'),
                     filed(dict(assets=250, equity=110, currentAssets=90, revenue=90, netIncome=5), '3', '2026-03-05T10:00', 'Konsolide olmayan')]
    r = sb.build(history, kap, cpi)['AAA']
    i = r['periods'].index('2025/12')
    assert r['values']['netIncome'][i] == 30 and r['values']['assets'][i] == 310      # the last correction of the same scope
    known = sb.as_known({'AAA': r})['AAA']
    assert known['values']['netIncome'][known['periods'].index('2025/12')] == 12     # what was public first
    rows = sorted([(date(2025, 3, 1), '2024/12', {'netIncome': 10}), (date(2026, 2, 27), '2025/12', {'netIncome': 12}),
                   (date(2026, 5, 9), '2026/3', {'netIncome': 1})] + sb.corrections(known), key=lambda x: x[:2])
    at = lambda *d: [(p, v['netIncome']) for _, p, v in sb.latest_rows(rows, date(*d))]
    assert at(2026, 3, 2) == [('2024/12', 10), ('2025/12', 12)]                       # published that evening: not yet
    assert at(2026, 3, 3) == [('2024/12', 10), ('2025/12', 30)]
    assert at(2026, 6, 1) == [('2024/12', 10), ('2025/12', 30), ('2026/3', 1)]        # the newest report stays last


def test_a_trust_that_files_the_standalone_report_alone_is_compared_with_its_standalone_year(cpi):
    history, kap = company(cpi, True)
    year = kap['companies']['AAA']['periods']['2025/12']
    year.update(notice='1', published='2026-03-06T02:32')
    year['later'] = [filed(dict(assets=250, equity=110, currentAssets=90, revenue=90, netIncome=5), '2', '2026-03-06T02:31', 'Konsolide olmayan')]
    registry = lambda reports: {'companies': {'AAA': {'periods': {'2026/9': ['2026-10-27T19:26', '9', reports]}}}}
    summary = {'AAA:2026/9': {'basis': 'Konsolide Olmayan'}}
    revenue = lambda reports: sb.build(history, kap, cpi, registry(reports), (), summary)['AAA']['values']['revenue'][2]
    assert revenue(1) == 90 and revenue(2) == 150                                     # still files both: the consolidated one
    r = sb.build(history, kap, cpi, registry(1), (), summary)['AAA']
    assert sb.corrections(r)[0][0] == date(2026, 10, 28)                              # from the newest report's day on


def test_a_second_notice_with_the_same_figures_changes_nothing(cpi):
    history, kap = company(cpi, True)
    year = kap['companies']['AAA']['periods']['2025/12']
    year.update(notice='1', published='2026-02-26T18:14')
    before = sb.build(history, kap, cpi)['AAA']
    year['later'] = [filed(dict(assets=300, equity=150, currentAssets=120, revenue=150, netIncome=12), '2', '2026-03-02T23:39')]
    assert sb.build(history, kap, cpi)['AAA'] == before and 'revised' not in before
    year['end'] = '2025-12'
    year['later'] = [{**filed(dict(assets=310, equity=160, currentAssets=120, revenue=150, netIncome=30), '2', '2026-08-29T18:10'), 'end': '2026-06'}]
    assert 'revised' not in sb.build(history, kap, cpi)['AAA']                         # another period under the same label


def test_a_notice_ahead_of_the_table_is_used_at_once():
    """KONTR filed its nine months on 2026-12-30: a loss of 11.8 billion and negative equity. The table takes two to seven days."""
    b, cpi = sb, sb.Cpi(CPI)
    u = cpi.factor('2025/12', '2026/9')
    fields = ['assets', 'equity', 'currentAssets', 'netIncome', 'periodEarnings', 'revenue', 'rdExpense', 'financeRevenue', 'cash', 'shortInvestments', 'parentEquity']
    company = {'group': 'XI_29', 'basis': 'Konsolide', 'source': 's', 'periods': ['2025/9', '2025/12', '2026/6'],
               'values': {'assets': [700., 1000 * u, 1100.], 'equity': [300., 400 * u, 350.], 'currentAssets': [200., 300 * u, 250.],
                          'netIncome': [5., 8 * u, -90.], 'revenue': [50., 80 * u, 30.], 'capitalIncrease': [0., 0., 0.], 'longDebt': [3., 4., 5.]}}
    notice = lambda v, c, day: {'basis': 'Konsolide', 'notice': '1', 'published': day, 'v': v, 'c': c}
    year = notice([1000., 400., 300., 8., 8., 80., 0., 0., 9., 0., 400.], [900., 380., 280., 7., 7., 70., 0., 0., 9., 0., 380.], '2026-03-10T18:00')
    nine = notice([900., -60., 210., -500., -500., 45., None, None, 2., None, -60.], [1000 * u, 400 * u, 300 * u, 6.5, 6.5, 65., None, None, 9 * u, 1., 400 * u], '2026-12-30T20:37')
    build = lambda p: b.build({'companies': {'AAA': json.loads(json.dumps(company))}}, {'fields': fields, 'companies': {'AAA': {'periods': p}}}, cpi)['AAA']
    r = build({'2025/12': year, '2026/9': nine})
    assert r['periods'][-1] == '2026/9' and r['early'] == ['2026/9'] and r['k'][-1] == 1.0
    last = {f: v[-1] for f, v in r['values'].items()}
    assert last['equity'] == -60 and last['netIncome'] == -500 and last['shortInvestments'] == 0
    assert last['capitalIncrease'] == 0 and last['longDebt'] is None      # zero in the report before; five in it: unknown
    assert r['provenance']['2026/9']['source'].endswith('/Bildirim/1') and 'provenance' not in company
    assert b.trailing(r, 'netIncome') == pytest.approx(r['values']['netIncome'][1] * r['k'][1] - 500 - 5 * r['k'][0])
    # The source's ratios rest on the report before: none of them is taken, and negative equity has no P/B.
    m = b.multiples(r, {'pe': 7.0, 'pb': 0.4}, 1700.)
    assert m == {'pe': None, 'pb': None, 'peWhy': 'zarar', 'pbWhy': 'eksi'}
    # A notice that contradicts itself waits for the table: another profit in the balance sheet, or a wrong unit.
    other = {**nine, 'v': [900., -60., 210., -500., -20., *nine['v'][5:]]}
    unit = {**nine, 'v': [None if x is None else x / 1000 for x in nine['v']]}
    for bad in (other, unit):
        assert build({'2025/12': year, '2026/9': bad})['periods'][-1] == '2026/6'


def test_a_banks_notice_ahead_of_the_table():
    fields = ['assets', 'equity', 'parentEquity', 'netIncome', 'periodEarnings', 'loans', 'financeRevenue']
    bank = {'group': 'UFRS_K', 'basis': 'Konsolide', 'source': 's', 'periods': ['2025/12', '2026/12'],
            'values': {'assets': [1000., 1500.], 'equity': [100., 140.], 'parentEquity': [90., 130.], 'netIncome': [30., 40.], 'loans': [500., 800.]}}
    notice = {'basis': 'Konsolide', 'notice': '7', 'published': '2027-04-28T18:00', 'v': [1600., 150., 139., 12., 12., 850., None], 'c': [1500., 140., 130., 9., 40., 800., None]}
    r = sb.build({'companies': {'BNK': bank}}, {'fields': fields, 'companies': {'BNK': {'periods': {'2027/3': notice}}}}, sb.Cpi(CPI))['BNK']
    assert r['periods'] == ['2025/12', '2026/3', '2026/12', '2027/3'] and r['early'] == ['2027/3'] and r['comparative'] == ['2026/3'] and set(r['k']) == {1.0}
    assert sb.trailing(r, 'netIncome') == 40 + 12 - 9
    assert r['values']['assets'][1] is None and 'financeRevenue' not in r['values']      # the year-ago column holds no balance sheet
    assert sb.as_known({'BNK': r})['BNK']['periods'] == ['2025/12', '2026/12', '2027/3']
    assert sb.multiples(r, {'pe': 9.0, 'pb': 0.1}, 430.) == {'pe': 10.0, 'pb': 3.09, 'pbOwn': True, 'peOwn': True}


def test_the_scope_of_a_company_that_files_alone_survives_its_next_report():
    """The KAP summary stops at 2026/9: read for the newest period alone, ALGYO's consolidated years came back with the 2026/12 report."""
    filings = {'2025/12': ['2026-03-06', '1', 2], '2026/6': ['2026-08-08', '2', 1], '2026/9': ['2026-10-27', '3', 1], '2026/12': ['2027-03-05', '4', 1]}
    summary = {'AAA:2026/9': {'basis': 'Konsolide Olmayan'}}
    alone = {'2026/12': {'basis': 'Konsolide olmayan'}}
    want = ('konsolide olmayan', '2026-10-27')
    assert sb.lone_scope('AAA', '2026/9', filings, {}, summary) == want                 # 2026/6: one report, its scope not read
    assert sb.lone_scope('AAA', '2026/12', filings, alone, summary) == want
    assert sb.lone_scope('AAA', '2026/12', filings, {}, summary) == want                # the new notice not read yet
    assert sb.lone_scope('AAA', '2026/12', filings, {'2026/12': {'basis': 'Konsolide'}}, summary) == ('konsolide', '2027-03-05')
    assert sb.lone_scope('AAA', '2026/12', {**filings, '2026/12': ['2027-03-05', '4', 2]}, alone, summary) == (None, None)


def test_rebased_takes_last_year_from_the_newest_report():
    k = {'2024/12': 1.6, '2025/12': 1.25}
    cols = {'2024/12': {'revenue': 100.0, 'netIncome': 5.0}, '2025/12': {'revenue': 110.0, 'netIncome': 6.0}}
    notice = lambda v, c: {'2025/12': {'v': v, 'c': c}}
    own = {'revenue': 110.0, 'netIncome': 6.0}
    assert sb.rebased(cols, k, notice(own, {'revenue': 80.0, 'netIncome': 6.4}), 'tms29') == {'revenue': 80.0}   # the profit moved by the CPI alone
    assert sb.rebased(cols, k, notice(own, {'revenue': 100.0, 'netIncome': 5.0}), 'tms29') == {}                  # SNICA: left without indexing
    assert sb.rebased(cols, k, notice({'revenue': 90.0, 'netIncome': 6.0}, {'revenue': 80.0, 'netIncome': 6.4}), 'tms29') == {}   # another notice's column
    assert sb.rebased(cols, {'2024/12': None, '2025/12': 1.25}, notice(own, {'revenue': 80.0}), 'tms29') == {}
    arm = {p: {**c, 'financeRevenue': 10.0} for p, c in cols.items()}
    assert sb.rebased(arm, k, notice(own, {'revenue': 80.0}), 'tms29') == {}                                      # the finance line was not read
    full = notice({'revenue': 100.0, 'financeRevenue': 10.0}, {'revenue': 70.0, 'financeRevenue': 10.0})
    assert sb.rebased(arm, k, full, 'tms29') == {'revenue': 80.0}
    flat = {'2024/12': 1.0, '2025/12': 1.0}
    assert sb.rebased(cols, flat, notice(own, {'revenue': 66.0, 'netIncome': 5.0}), 'nominal') == {'revenue': 66.0}   # CLEBI
