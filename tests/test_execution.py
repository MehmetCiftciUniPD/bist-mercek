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
