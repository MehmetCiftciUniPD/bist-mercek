"""quant.to_latest_close: today's scores use the newest daily close on the right split scale (offline)."""

GRID = [20777, 20784, 20791, 20798, 20805]         # Fridays, the last one 2026-12-18


def bars(px, grid=GRID):
    return {c: {'d': list(grid), 'c': p} for c, p in px.items()}


def daily(closes, days=(20784, 20791, 20798, 20805, 20810)):
    return {'d': list(days), 'c': list(closes)}


def test_a_new_week_is_appended_and_the_same_week_replaced(research):
    qt = research('quant')
    px = {'AAA': [9.0, 10.0, 11.0, 12.0, 13.0]}
    grid, out = qt.to_latest_close(GRID, px, bars(px), {'AAA': daily([10.0, 11.0, 12.0, 13.0, 14.0])})      # Wednesday 23 December
    assert grid == GRID + [20810] and out['AAA'] == [9.0, 10.0, 11.0, 12.0, 13.0, 14.0]
    monday = GRID[:-1] + [20808]
    grid, out = qt.to_latest_close(monday, px, bars(px, monday), {'AAA': daily([10.0, 11.0, 12.0, 13.0, 14.0], (20784, 20791, 20798, 20808, 20810))})
    assert grid == GRID[:-1] + [20810] and out['AAA'] == [9.0, 10.0, 11.0, 12.0, 14.0]


def test_a_bonus_issue_after_saturday_is_carried_back(research):
    qt = research('quant')
    px = {'AAA': [26.0] * 5}
    _, out = qt.to_latest_close(GRID, px, bars(px), {'AAA': daily([2.0, 2.0, 2.0, 2.0, 2.2])})   # 13:1
    assert [round(x, 6) for x in out['AAA']] == [2.0] * 5 + [2.2]


def test_no_price_without_one_scale_or_a_fresh_close(research):
    qt = research('quant')
    px = {c: [10.0] * 5 for c in ('CUT', 'FROZEN', 'OLD', 'NONE', 'OK')}
    _, out = qt.to_latest_close(GRID, px, bars(px), {
        'CUT': daily([5.0], (20810,)),                                         # series starts after a flagged jump
        'FROZEN': daily([50.0, 48.0, 45.0, 40.0, 10.0]),
        'OLD': daily([10.0] * 3, (20784, 20791, 20798)),
        'OK': daily([10.0] * 5)})
    assert {c: p[-1] for c, p in out.items()} == {'CUT': None, 'FROZEN': None, 'OLD': None, 'NONE': None, 'OK': 10.0}


def test_bars_on_another_weekday_are_compared_on_their_own_dates(research):
    qt = research('quant')
    own = {'AAA': {'d': [20795, 20802], 'c': [50.0, 40.0]}}                     # Tuesdays; the grid's Friday close differs
    _, out = qt.to_latest_close(GRID, {'AAA': [None, None, None, 50.0, 40.0]}, own, {'AAA': daily([50.0, 40.0, 37.0, 41.0], (20795, 20802, 20805, 20810))})
    assert out['AAA'][-1] == 41.0


def test_a_monday_bar_is_not_the_friday_before(research):
    qt = research('quant')
    s = {'d': [20798, 20805, 20808], 'c': [1.0, 2.0, 3.0]}
    assert qt.series_on([20798, 20805, 20808], s) == [1.0, 2.0, 3.0]            # Friday took Monday's close until 2026-12-24
    assert qt.series_on([20804, 20812], s) == [2.0, None]
