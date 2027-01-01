"""Parser of full KAP notices (the markup comes escaped inside a script)."""
import pytest


@pytest.fixture(scope='module')
def ks(research):
    return research('kap-statements')


def row(role, name, *cells, template='general'):
    tds = ''.join(f'<td class="taxonomy-context-value col-order-class-{i}"><div>{c}</div></td>' for i, c in enumerate(cells))
    return (f'<tr class="{template}_role_{role}-row-1 data-input-row"><td><div class="gwt-Label taxonomy-field-name">{name}|http://x</div></td>{tds}</tr>')


def page(template='general', unit='1.000 TL', basis='Konsolide', **over):
    v = {'ifrs-full_Assets': ('153.415.210', '162.071.285'), 'ifrs-full_CurrentLiabilities': ('62.318.541', '57.321.772'),
         'ifrs-full_NoncurrentLiabilities': ('11.935.800', '20.077.490'), 'ifrs-full_Equity': ('79.160.869', '84.672.023'), **over.get('balance', {})}
    body = ''.join(row('210015', k, *c, template=template) for k, c in v.items())
    body += row('310000', 'ifrs-full_Revenue', '168.708.906', '221.659.384', '49.263.223', '75.629.994', template=template)
    body += ''.join(row('310000', k, *c, template=template) for k, c in over.get('income', {
        'ifrs-full_ProfitLoss': ('2.013.760', '6.551.669'), 'ifrs-full_ProfitLossAttributableToOwnersOfParent': ('2.053.494', '6.554.183')}).items())
    body += row('520003', 'ifrs-full_CashFlowsFromUsedInOperatingActivities', '-4.395.408', '-16.131.888', template=template)
    head = f'<div>Sunum Para Birimi</div><div>{unit}</div><div>Finansal Tablo Niteliği</div><div>{basis}</div>'
    return (head + '<table>' + body + '</table>').replace('<', '\\u003c').replace('>', '\\u003e').replace('"', '\\"')


@pytest.mark.parametrize('template', ['general', 'holding'])
def test_columns_units_and_basis(ks, template):
    r = ks.parse(page(template))
    assert r['basis'] == 'Konsolide' and r['v']['assets'] == 153415.21 and r['c']['assets'] == 162071.285
    assert r['v']['revenue'] == 168708.906 and r['c']['netIncome'] == 6554.183 and r['v']['ocf'] == -4395.408
    assert 'inventories' not in r['v'] and 'fcf' not in r['v']          # a missing line stays missing


def test_unconsolidated_and_plain_lira(ks):
    r = ks.parse(page(unit='TL', basis='Konsolide Olmayan'))
    assert r['basis'] == 'Konsolide olmayan' and r['v']['assets'] == 153.415


def test_other_currency_and_open_balance_are_refused(ks):
    assert ks.parse(page(unit='1.000 USD')) is None
    assert ks.parse(page(balance={'ifrs-full_Equity': ('70.000.000', '1')})) is None


def test_parent_share_left_at_zero(ks):
    r = ks.parse(page(balance={'kap-fr_CurrentPeriodNetProfitOrLossClassifiedInEquity': ('179.100', '1')},
                      income={'ifrs-full_ProfitLoss': ('179.100', '1'), 'ifrs-full_ProfitLossAttributableToOwnersOfParent': ('0', '0')}))
    assert r['v']['netIncome'] == 179.1


def test_consolidated_first_then_first_published(ks):
    a = {'basis': 'Konsolide olmayan', 'published': '2026-11-07T01:00', 'notice': '1694499'}
    b = {'basis': 'Konsolide', 'published': '2026-11-07T01:01', 'notice': '1694500'}
    c = {'basis': 'Konsolide', 'published': '2026-12-01T01:01', 'notice': '1700000'}
    assert ks.choose([a, c, b]) is b and ks.choose([]) is None


def test_most_useful_first(ks):
    registry = {'notices': {'1': {'codes': ['A'], 'period': '2025/12', 'published': '1'}, '2': {'codes': ['B'], 'period': '2026/9', 'published': '1'},
                            '3': {'codes': ['A'], 'period': '2026/9', 'published': '1'}, '4': {'codes': ['N'], 'period': '2026/9', 'published': '1'},
                            '5': {'codes': ['BANK'], 'period': '2025/12', 'published': '1'}}}
    universe = [{'codes': [c]} for c in ('A', 'B', 'N', 'BANK')]
    history = {c: {'group': 'XI_29', 'periods': ['2025/9', '2025/12', '2026/9']} for c in ('A', 'B', 'N')}
    history['BANK'] = {'group': 'UFRS_K', 'periods': ['2025/12']}
    got = [j[:2] for j in ks.wanted(registry, universe, history, {'B'})]
    assert got == [('B', '2026/9'), ('A', '2025/12'), ('N', '2026/9')]   # A's interim report adds nothing, banks are out of scope
    # The table lacks the same months a year earlier: the notice's comparative is wanted.
    history['A']['periods'] = ['2025/12', '2026/9']
    assert ('A', '2026/9') in [j[:2] for j in ks.wanted(registry, universe, history, set())]
    # A company not known to restate: its interim reports of the newest year decide it.
    undecided = [j[:2] for j in ks.wanted(registry, universe, {**history, 'N': {'group': 'XI_29', 'periods': ['2026/6', '2026/9']}}, set(), {'N'})]
    assert all(p.startswith('2026') for c, p in undecided if c == 'N') and ('N', '2026/9') in undecided


def test_the_real_end_of_the_period_is_read(ks):
    """MARTI's 2025/12 ends in March 2026: the notice says so above its balance sheet."""
    heading = '<th>Cari Dönem</th><th>31.03.2026</th><th>Önceki Dönem</th><th>31.03.2025</th>'.replace('<', '\\u003c').replace('>', '\\u003e')
    assert ks.period_end(heading + page()) == '2026-03'
    assert ks.period_end(page()) is None and ks.period_end('Cari Dönem 01.04.2025 - 31.03.2026') is None   # a period, not a balance sheet date


def test_year_ends_are_added_to_stored_notices_without_changing_them(ks, monkeypatch):
    stored = lambda assets: {'v': [assets, *[None] * (len(ks.FIELDS) - 1)], 'c': [], 'notice': '1'}
    companies = {'AAA': {'periods': {'2025/12': stored(153415.21), '2026/6': stored(1.0)}}, 'BBB': {'periods': {'2025/12': stored(153415.21)}}}
    monkeypatch.setattr(ks, 'fetch', lambda index: ('Cari Dönem 31.03.2026 ' + page()).encode())
    before = {**companies['AAA']['periods']['2025/12']}
    assert ks.add_ends(companies, {'companies': {'AAA': {'offCalendar': True}, 'BBB': {'offCalendar': False}}}, 10, 1) == (1, 1)
    assert companies['AAA']['periods']['2025/12'] == {**before, 'end': '2026-03'}
    assert 'end' not in companies['AAA']['periods']['2026/6'] and 'end' not in companies['BBB']['periods']['2025/12']   # another balance sheet; calendar year


def test_other_notices_of_a_year_end_are_kept_beside_the_first(ks):
    column = lambda x: [x] + [None] * (len(ks.FIELDS) - 1)
    first = {'basis': 'Konsolide', 'unit': 'TL', 'v': column(100.0), 'c': column(80.0), 'notice': '5', 'published': '2026-02-26T18:14'}
    companies = {'AAA': {'periods': {'2025/12': dict(first), '2020/12': dict(first), '2026/6': dict(first)}}}
    jobs = [('AAA', p, ['5', '9', '7']) for p in ('2020/12', '2025/12', '2026/6')]
    assert ks.unread(jobs, companies) == [('AAA', '2025/12', ['9', '7'])]
    stored = companies['AAA']['periods']['2025/12']
    record = lambda n, x, basis='Konsolide': {'basis': basis, 'unit': 'TL', 'v': {'assets': x}, 'c': {}, 'notice': n, 'published': f'2026-03-0{n}T10:00'}
    ks.add_later(stored, ['9', '7'], [record('9', 120.0), record('7', 100.0)])
    assert stored['seen'] == ['7', '9'] and [x['notice'] for x in stored['later']] == ['9']      # 7 repeats the figures
    assert {k: stored[k] for k in first} == first and ks.unread(jobs, companies) == []           # the first stays, none is read twice
    ks.add_later(stored, ['8'], [record('8', 100.0, 'Konsolide olmayan')])
    assert [x['notice'] for x in stored['later']] == ['8', '9']                                   # another scope is kept too


def test_a_period_the_table_does_not_have_is_read_first(research):
    k = research('kap-statements')
    history = {'AAA': {'group': 'XI_29', 'periods': ['2025/12', '2026/9']}}
    registry = {'notices': {'1': {'codes': ['AAA'], 'period': '2025/12', 'published': '2026-03-01T18:00'},
                            '2': {'codes': ['AAA'], 'period': '2026/12', 'published': '2027-02-20T18:00'}}}
    assert k.wanted(registry, [{'codes': ['AAA']}], history, set())[0] == ('AAA', '2026/12', ['2'])
    # The separate report of a company that files a consolidated one waits for it; a company with separate reports only does not.
    stored = {'periods': {'2025/12': {'basis': 'Konsolide'}}}
    alone = {'basis': 'Konsolide olmayan'}
    assert k.too_early(alone, stored, '2026/12', history['AAA']) and not k.too_early({'basis': 'Konsolide'}, stored, '2026/12', history['AAA'])
    assert not k.too_early(alone, {'periods': {'2025/12': alone}}, '2026/12', history['AAA'])
    assert not k.too_early(alone, stored, '2026/9', history['AAA'])


def lender_page(template, unit, balance, income, basis='Konsolide'):
    cells = lambda xs: ''.join(f'<td class="taxonomy-context-value">{x}</td>' for x in xs)
    line = lambda role, name, xs: f'<tr class="{template}_role_{role}-row-1"><td><span class="taxonomy-field-name"> {name}|</span></td>{cells(xs)}</tr>'
    body = ''.join(line('210011', n, xs) for n, xs in balance) + ''.join(line('310017', n, xs) for n, xs in income)
    head = f'<div>Sunum Para Birimi</div><div>{unit}</div><div>Finansal Tablo Niteliği</div><div>{basis}</div>'
    return (head + '<table>' + body + '</table>').replace('<', '\\u003c').replace('>', '\\u003e').replace('"', '\\"')


def test_a_banks_notice(ks):
    """GARAN 2026/9 shape: lira, currency, total for this year and the last; the outside owners come off the equity."""
    total = lambda a, b: ('1', '2', a, '3', '4', b)
    balance = [('ifrs-full_Assets', total('4.197.902', '3.558.950')), ('kap-fr_Loans', total('2.334.451', '1.920.958')), ('kap-fr_Deposits', total('2.641.432', '2.173.421')),
               ('ifrs-full_Equity', total('330.260', '310.170')), ('ifrs-full_NoncontrollingInterests', total('260', '170')),
               ('kap-fr_CurrentPeriodNetProfitOrLossClassifiedInEquity', total('45.950', '57.255')), ('ifrs-full_EquityAndLiabilities', total('4.197.902', '3.558.950'))]
    income = [('kap-fr_InterestIncomeOrExpense', ('130.373', '80.000', '1', '2')), ('kap-fr_FeeAndCommissionIncomeOrExpenses', ('106.531', '9', '1', '2')),
              ('ifrs-full_ProfitLossFromOperatingActivities', ('62.474', '48.494', '1', '2')), ('ifrs-full_ProfitLossBeforeTax', ('62.830', '48.566', '1', '2')),
              ('ifrs-full_ProfitLoss', ('45.933', '38.908', '1', '2')), ('ifrs-full_ProfitLossAttributableToOwnersOfParent', ('45.950', '38.923', '1', '2'))]
    r = ks.parse(lender_page('banks', '1.000.000 TL', balance, income))
    assert r['basis'] == 'Konsolide' and r['v']['assets'] == 4197902 and r['v']['deposits'] == 2641432 and r['v']['loans'] == 2334451
    assert r['v']['equity'] == 330260 and r['v']['parentEquity'] == 330000 and r['v']['netInterest'] == 130373 and r['v']['netIncome'] == 45950
    assert r['c']['netIncome'] == 38923 and r['c']['assets'] == 3558950
    assert 'total' not in r['v'] and 'outside' not in r['v'] and set(r['v']) <= set(ks.FIELDS)
    broken = [(n, total('4.000.000', '1') if n.endswith('EquityAndLiabilities') else xs) for n, xs in balance]
    assert ks.parse(lender_page('banks', '1.000.000 TL', broken, income)) is None
    # A participation bank names its deposits and its net interest otherwise.
    swap = {'kap-fr_Deposits': 'kap-fr_ParticipationFunds', 'kap-fr_InterestIncomeOrExpense': 'kap-fr_ProfitShareIncomeOrExpense'}
    other = ks.parse(lender_page('par-banks', '1.000 TL', *[[(swap.get(n, n), xs) for n, xs in part] for part in (balance, income)]))
    assert other['v']['deposits'] == 2641.432 and other['v']['netInterest'] == 130.373


def test_an_insurers_notice(ks):
    balance = [('ifrs-full_Assets', ('46.729.683.000', '9')), ('ifrs-full_EquityAndLiabilities', ('46.729.683.000', '9')), ('ifrs-full_Equity', ('11.094.461.000', '5')),
               ('ifrs-full_CurrentAssets', ('44.847.908.000', '5')), ('kap-fr_CurrentPeriodNetProfitOrLossClassifiedInEquity', ('2.643.711.000', '5'))]
    income = [('kap-fr_TechnicalPartBalance', ('2.934.281.000', '5')), ('ifrs-full_ProfitLoss', ('2.643.711.000', '5')),
              ('ifrs-full_ProfitLossAttributableToOwnersOfParent', ('2.643.711.000', '5'))]
    r = ks.parse(lender_page('insurance', 'TL', balance, income, 'Konsolide Olmayan'))
    assert r['basis'] == 'Konsolide olmayan' and r['v']['operating'] == 2934.281 and r['v']['parentEquity'] == 11094.461 and r['v']['currentAssets'] == 44847.908


def test_lenders_are_read_only_ahead_of_the_table_and_in_its_scope(ks):
    bank = {'group': 'UFRS_K', 'periods': ['2025/9', '2025/12', '2026/9']}
    assert ks.for_lender('2026/12', bank) and not ks.for_lender('2026/9', bank) and not ks.for_lender('2025/12', bank)
    assert ks.for_lender('2027/3', {**bank, 'periods': ['2025/12', '2026/12', '2027/3']})       # the same months a year earlier are missing
    alone, whole = {'basis': 'Konsolide olmayan'}, {'basis': 'Konsolide'}
    assert ks.same_scope([alone, whole], bank, False) == [whole] and ks.same_scope([alone], bank, False) == []
    assert ks.same_scope([alone, whole], {'group': 'UFRS'}, False) == [alone] and ks.same_scope([alone, whole], {'group': 'UFRS'}, True) == [whole]
