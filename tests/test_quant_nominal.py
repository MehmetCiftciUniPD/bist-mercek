"""Profits without inflation accounting (banks, insurers) are ranked among themselves."""


def test_nominal_profits_do_not_enter_the_others_list(research):
    q = research('quant')
    others = {f'I{i:02d}': {'roe': i / 100} for i in range(11)}
    banks = {f'B{i}': {'roe': 0.2 + i / 10, 'nominal': True} for i in range(5)}
    got = q.apart({**others, **banks}, 'roe')
    assert got['I10'] == 100 and got['I00'] == 0                      # as if the banks were not there
    assert [got[f'B{i}'] for i in range(5)] == [0, 25, 50, 75, 100]
    few = q.apart({**others, 'B0': banks['B0']}, 'roe')
    assert 'B0' not in few and few['I05'] == 50                       # too few of them: no rank, never a mixed one


def test_the_mark_starts_with_the_2023_year_end(research, monkeypatch):
    q = research('quant')
    monkeypatch.setattr(q, 'NOMINAL', {'B'})
    values = {'netIncome': 5.0, 'equity': 50.0, 'assets': 500.0}
    grid = [20000 + 7 * i for i in range(60)]
    px = {c: [10.0 + (i % 3) for i in range(60)] for c in 'AB'}
    for year, expected in (('2022/12', None), ('2023/12', True)):
        rows = {c: [(q.day(grid[0]), year, dict(values))] for c in 'AB'}
        got = q.factor_values(59, ['A', 'B'], px, grid, rows, {'A': 1.0, 'B': 1.0})
        assert got['B'].get('nominal') is expected and got['A'].get('nominal') is None
