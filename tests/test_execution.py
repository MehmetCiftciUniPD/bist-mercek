"""Execution assumptions."""
import pytest
import execution as ex


def test_costs():
    assert ex.round_trip('base') == pytest.approx(0.004)
    assert ex.rebalance_cost(0.5, 'high') == pytest.approx(0.004)
    assert ex.rebalance_cost(0.0) == 0


def test_capacity_is_set_by_least_liquid_holding():
    assert ex.capacity([100.0, 10.0, 50.0]) == pytest.approx(3 * 10.0 * 0.10)
    assert ex.capacity([None, 0]) is None


def test_limit_locks_and_fills():
    import numpy as np
    days = np.array([10, 11, 12, 13, 14, 15])
    c = np.array([100, 110, 121, 109, 98.1, 99.0])       # +10% at the high, +10% at the high, -10% at the low, -10% at the low, +0.9%
    h = np.array([101, 110, 121, 115, 105, 100])
    l = np.array([99, 104, 112, 109, 98.1, 97])
    up, down = ex.limit_locks(c, h, l)
    assert list(up) == [False, True, True, False, False, False]
    assert list(down) == [False, False, False, True, True, False]
    assert ex.buy_at(days, c, up, 11) is None            # limit-up close: buy rejected
    assert ex.buy_at(days, c, up, 13) == 3
    assert ex.buy_at(days, c, up, 16) is None            # no bar that day (halt): rejected, never a stale close
    assert ex.sell_at(days, c, down, 13) == (5, False)          # waits through two limit-down closes
    assert ex.sell_at(days[:5], c[:5], down[:5], 13) == (4, True)   # still locked when the data end: last close, unsold
    assert ex.sell_at(days, c, down, 20) == (5, True)            # no bar after the day: marked at the last close
    # a +10% close below the day's high traded both ways: not a limit close
    up2, _ = ex.limit_locks([100, 110], [100, 112], [99, 104])
    assert not up2[1]


def test_sell_prices_matrix():
    import numpy as np
    close = np.array([[1.0, np.nan, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0], [9.0, 8.0, 7.0, np.nan]])
    down = np.array([[False, False, True, False], [False] * 4, [False, True, True, False]])
    px, waited, unsold = ex.sell_prices(close, down)
    assert px[0, 0] == 1.0 and px[0, 1] == 4.0 and waited[0, 1] == 2   # no bar, then a limit-down close: waits two columns
    assert list(px[1]) == [5.0, 6.0, 7.0, 8.0] and list(waited[1]) == [0, 0, 0, 0] and not unsold[1].any()
    # locked to the end of the data: marked at the last close (7.0), unsold, never dropped
    assert px[2, 1] == 7.0 and unsold[2, 1] and waited[2, 1] == -1 and px[2, 0] == 9.0
