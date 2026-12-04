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


def test_index_yield_weights_by_market_cap_and_uses_only_earlier_prices():
    # days 0..39: month starts on day 0 (1970-01-01) and day 31 (1970-02-01)
    days = list(range(40))
    big = {'d': days, 'c': [10.0] * 35 + [9.0] * 5, 'v': [1] * 40, 'divs': [[35, 1.0]]}      # 10% dividend on day 35
    small = {'d': days, 'c': [10.0] * 35 + [9.5] * 5, 'v': [1] * 40, 'divs': [[35, 0.5]]}    # 5%
    daily, _ = dividends.adjust_all({'BIG': big, 'SMALL': small})
    shares = {'BIG': 3.0, 'SMALL': 1.0}
    d = dividends.index_yield(daily, lambda c, day: shares[c], top=2)
    assert abs(d[35] - (0.75 * 0.10 + 0.25 * 0.05)) < 1e-12
    # a later price move of a member (after the ex-date) does not change the dividend return
    later = {k: dict(v) for k, v in daily.items()}
    later['BIG'] = dict(later['BIG']); later['BIG']['craw'] = list(later['BIG']['craw'][:36]) + [50.0] * 4
    assert dividends.index_yield(later, lambda c, day: shares[c], top=2)[35] == d[35]
    # top 1: only the largest share is in the proxy
    assert abs(dividends.index_yield(daily, lambda c, day: shares[c], top=1)[35] - 0.10) < 1e-12


def test_total_return_factor_compounds_up_to_each_day():
    f = dividends.total_return_factor([1, 5, 10, 20], {5: 0.02, 6: 0.01, 30: 0.5})
    assert f[0] == 1.0 and f[1] == 1.02 and abs(f[2] - 1.02 * 1.01) < 1e-12 and abs(f[3] - 1.02 * 1.01) < 1e-12
