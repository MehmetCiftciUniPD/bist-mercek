"""Revenue counts the finance arm's line (statement_basis.total_revenue)."""


def test_the_finance_arm_belongs_to_revenue(research):
    sb = research('statement_basis')
    got = sb.total_revenue({'2025/12': {'revenue': 100.0, 'financeRevenue': 300.0, 'grossProfit': 120.0},
                            '2024/12': {'revenue': 90.0}, '2023/12': {'revenue': 0.0, 'financeRevenue': 50.0}, '2022/12': {'revenue': 80.0, 'financeRevenue': 0.0}})
    assert got['2025/12'] == {'revenue': 400.0, 'financeRevenue': 300.0, 'grossProfit': 120.0}
    assert got['2024/12']['revenue'] is None            # the arm's line of that year is not known: not the part as the whole
    assert got['2023/12']['revenue'] == 50.0 and got['2022/12']['revenue'] == 80.0


def test_companies_without_an_arm_stay_as_they_are(research):
    sb = research('statement_basis')
    columns = {'2025/12': {'revenue': 100.0, 'financeRevenue': 0.0}, '2024/12': {'revenue': 90.0}}
    assert sb.total_revenue(columns) == columns
    cost = {'2026/6': {'revenue': 1051.8, 'financeRevenue': -947.4}, '2026/9': {'revenue': 1482.0, 'financeRevenue': 0.0}}
    assert sb.total_revenue(cost) == cost                # AGROT: a cost filed on the finance line


def test_a_line_not_found_in_the_notice_gives_way_to_the_table(research):
    sb = research('statement_basis')
    assert sb.merge({'revenue': 5.0, 'financeRevenue': 0.0}, {'revenue': 5.1, 'financeRevenue': 2.0}, True) == {'revenue': 5.0, 'financeRevenue': 2.0}
    assert sb.merge({'financeRevenue': 0.0}, {'financeRevenue': 2.0}, False) == {'financeRevenue': 0.0}
    assert sb.merge({'financeRevenue': 3.0}, {'financeRevenue': 2.0}, True) == {'financeRevenue': 3.0}


def test_a_notice_read_for_the_line_and_without_it_is_zero(research):
    sb = research('statement_basis')
    fields = ['revenue', 'netIncome', 'rdExpense', 'financeRevenue']
    read = lambda v: sb.notice_columns({'periods': {'2025/12': {'v': v, 'c': [None] * len(v)}}}, fields)['2025/12']['v']
    assert read([5.0, 1.0, None, None])['financeRevenue'] == 0.0
    assert 'financeRevenue' not in read([5.0, 1.0, None]) and read([5.0, 1.0, None, 7.0])['financeRevenue'] == 7.0
