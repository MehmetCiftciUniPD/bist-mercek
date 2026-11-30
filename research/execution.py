"""Execution assumptions shared by the backtests (screens, indicator lab, factors).

Timing: a signal computed from a session's closing prices is executed at the
close of the next session (ENTRY_LAG = 1). Trading at the very close that
produced the signal would use a price nobody could still get.

Costs are assumptions, not observed fills. Per side (one buy or one sell):
  low   0.10%  liquid share, low-commission account, tight spread
  base  0.20%  typical retail commission plus half a spread in BIST's liquid half
  high  0.40%  wider spreads (smaller caps), higher commission
A round trip costs twice that; a monthly rebalance costs 2 x side x turnover.

Capacity: the portfolio size (million TL) at which, with equal weights, the
least liquid holding would be `PARTICIPATION` of its 60-day average daily
traded value. Above it, fills would move the price and the results overstate
what is achievable. Historical liquidity at the decision date is used.
"""
ENTRY_LAG = 1
SCENARIOS = {'low': 0.001, 'base': 0.002, 'high': 0.004}
PARTICIPATION = 0.10


def round_trip(scenario='base'):
    return 2 * SCENARIOS[scenario]


def rebalance_cost(turnover, scenario='base'):
    """Cost of replacing `turnover` (0-1, one-way share of the portfolio) at a rebalance."""
    return 2 * SCENARIOS[scenario] * turnover


def capacity(advs, participation=PARTICIPATION):
    """Equal-weight portfolio size (same unit as advs) before the least liquid holding exceeds `participation` of ADV."""
    advs = [a for a in advs if a is not None and a > 0]
    if not advs:
        return None
    return len(advs) * min(advs) * participation
