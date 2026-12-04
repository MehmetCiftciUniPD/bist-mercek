"""Dividend (total-return) adjustment of the daily series used by the backtests."""
import numpy as np

import dividends
import price_checks


def series(divs=None):
    return {'d': [1, 2, 3, 4, 5], 'c': [100.0, 100.0, 95.0, 96.0, 97.0], 'o': [100.0] * 5,
            'h': [101.0, 101.0, 96.0, 97.0, 98.0], 'l': [99.0, 99.0, 94.0, 95.0, 96.0],
            'v': [10] * 5, 'divs': divs if divs is not None else [[3, 5.0]]}


def test_return_across_the_ex_date_includes_the_dividend():
    out, applied, skipped = dividends.adjust(series())
    assert (applied, skipped) == (1, 0)
    c = np.array(out['c'])
    # 5 TL paid on a 100 TL close, then the price falls to 95: the total return is zero
    assert abs(c[2] / c[1] - 1) < 1e-12
    # prices before the ex-date scale by 0.95 (open, high and low with them); from the ex-date on, unchanged
    assert np.allclose(out['c'], [95, 95, 95, 96, 97])
    assert np.allclose(out['h'][:2], [95.95, 95.95]) and out['h'][2:] == [96.0, 97.0, 98.0]
    # the traded close is kept for traded value and market cap
    assert out['craw'] == series()['c']
    assert series()['c'] == [100.0, 100.0, 95.0, 96.0, 97.0]   # input not modified


def test_a_later_dividend_does_not_change_earlier_returns():
    one, _, _ = dividends.adjust(series([[3, 5.0]]))
    two, _, _ = dividends.adjust(series([[3, 5.0], [5, 2.0]]))
    r1, r2 = np.diff(np.log(one['c'][:4])), np.diff(np.log(two['c'][:4]))
    assert np.allclose(r1, r2)        # only levels move; no future information in a ratio of earlier prices


def test_implausible_events_are_skipped_and_counted():
    # half the price or more
    _, a, k = dividends.adjust(series([[3, 60.0]]))
    assert (a, k) == (0, 1)
    # a 10% dividend after which the price rises: the ex-date would show a +5.6% jump, kept (under 10%)
    s = series([[3, 10.0]])
    _, a, k = dividends.adjust(s)
    assert (a, k) == (1, 0)
    # a 20% dividend with no fall in the price: mis-scaled amount, skipped
    s = series([[3, 20.0]])
    s['c'] = [100.0, 100.0, 100.0, 100.0, 100.0]
    out, a, k = dividends.adjust(s)
    assert (a, k) == (0, 1) and out['c'] == s['c']
    # ex-date on the first bar: no previous close
    _, a, k = dividends.adjust(series([[1, 1.0]]))
    assert (a, k) == (0, 1)
    # ex-date after the last bar: not in the data yet, neither applied nor skipped
    _, a, k = dividends.adjust(series([[9, 1.0]]))
    assert (a, k) == (0, 0)


def test_adjust_all_and_trim_keep_the_events_and_lengths():
    daily = {'A': series(), 'B': {'d': [1, 2], 'c': [5.0, 5.0], 'v': [1, 1]}}   # B: older cache, no divs
    out, info = dividends.adjust_all(daily)
    assert info == {'shares': 1, 'applied': 1, 'skipped': 0, 'source': 'Yahoo Finance (events=div)'}
    assert out['B']['c'] == [5.0, 5.0] and out['B']['craw'] == [5.0, 5.0]
    trimmed = price_checks.trim(out, {'A': 3})
    assert trimmed['A']['d'] == [3, 4, 5] and len(trimmed['A']['craw']) == 3 and len(trimmed['A']['c']) == 3
    assert trimmed['A']['divs'] == [[3, 5.0]]


def test_on_market_days_drops_a_session_only_a_few_shares_have():
    daily = {f'X{i}': {'d': [1, 2], 'c': [1.0, 1.0], 'v': [1, 1], 'divs': [[2, 0.1]]} for i in range(price_checks.MARKET_MIN)}
    daily['A'] = {'d': [1, 2, 3], 'c': [1.0, 1.0, 1.1], 'v': [1, 1, 1], 'divs': [[3, 0.1]]}
    out = price_checks.on_market_days(daily)
    assert out['A']['d'] == [1, 2] and out['A']['c'] == [1.0, 1.0] and out['A']['divs'] == [[3, 0.1]]
    assert out['X0'] is daily['X0']
