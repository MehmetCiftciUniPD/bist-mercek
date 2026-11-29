"""Indicator look-ahead test on synthetic indicators with known behaviour."""
import numpy as np
import pytest

CAUSAL = '''
c = df['close']; m = c.rolling(5).mean()
buy = [c.iloc[i] if i > 5 and c.iloc[i] > m.iloc[i] and c.iloc[i-1] <= m.iloc[i-1] else None for i in range(len(df))]
output = {'signals': [{'type': 'buy', 'data': buy}]}
'''
PIVOT = '''
l = df['low'].tolist(); n = len(l); R = {right}
buy = [None] * n
for i in range(R, n - R):
    if l[i] == min(l[i - R:i + R + 1]):
        buy[i] = l[i]
output = {{'signals': [{{'type': 'buy', 'data': buy}}]}}
'''


HIDDEN_ONLY = '''
n = len(df); buy = [1.0 if i % 50 == 0 else None for i in range(n)]
output = {'signals': [{'type': 'buy', 'data': buy, 'renderMode': 'hidden'}]}
'''
VISIBLE_AND_HIDDEN = '''
n = len(df)
main = [1.0 if i % 50 == 0 else None for i in range(n)]
retest = [1.0 if i % 7 == 0 else None for i in range(n)]
output = {'signals': [{'type': 'buy', 'data': main, 'renderMode': 'events'}, {'type': 'buy', 'data': retest, 'renderMode': 'hidden'}]}
'''


@pytest.fixture(scope='module')
def lab(research):
    module = research('signal-lab')
    module.SOURCES = {
        'causal': {'code': compile(CAUSAL, 'causal', 'exec'), 'switches': {}},
        'pivot2': {'code': compile(PIVOT.format(right=2), 'pivot2', 'exec'), 'switches': {}},
        'pivot10': {'code': compile(PIVOT.format(right=10), 'pivot10', 'exec'), 'switches': {}},
        'hidden': {'code': compile(HIDDEN_ONLY, 'hidden', 'exec'), 'switches': {}},
        'both': {'code': compile(VISIBLE_AND_HIDDEN, 'both', 'exec'), 'switches': {}},
    }
    return module


@pytest.fixture(scope='module')
def share():
    rng = np.random.default_rng(1)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 400)))
    return {'d': list(range(400)), 'o': list(c), 'h': list(c * 1.01), 'l': list(c * 0.99), 'c': list(c), 'v': [1e6] * 400}


def run(lab, share, key):
    out = lab.causal_stock(('T', share, {key: False}, 0))
    return out[key]


def test_causal_indicator_appears_on_its_own_bar(lab, share):
    delays, spurious, n_clean = run(lab, share, 'causal')
    assert delays and all(d == 0 for d in delays) and spurious == 0 and n_clean > 0


def test_pivot_with_two_bar_confirmation_has_delay_two(lab, share):
    delays, spurious, _ = run(lab, share, 'pivot2')
    assert delays and all(d == 2 for d in delays) and spurious == 0


def test_pivot_confirmed_after_ten_bars_is_never_seen_in_time(lab, share):
    delays, _, _ = run(lab, share, 'pivot10')
    assert delays and all(d is None for d in delays)


def test_alert_only_indicator_uses_its_hidden_series(lab, share):
    buys, _ = lab.marks('hidden', lab.frame(share), False)
    assert buys == list(range(0, 400, 50))


def test_hidden_secondary_series_is_ignored_when_a_visible_one_exists(lab, share):
    buys, _ = lab.marks('both', lab.frame(share), False)
    assert buys == list(range(0, 400, 50))


def test_frame_carries_session_time_in_seconds(lab, share):
    df = lab.frame(share, 3)
    assert list(df.columns)[:2] == ['time', 'open'] and df['time'].tolist() == [0.0, 86400.0, 172800.0]
