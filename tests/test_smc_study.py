"""smc-study.py measures the events the site itself reads (smc.structure), on prices put right first."""
import importlib.util
from pathlib import Path

import pandas as pd

import smc

spec = importlib.util.spec_from_file_location('smc_study', Path(__file__).resolve().parents[1] / 'research' / 'smc-study.py')
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def series(closes, wick=0.0):
    return {'d': list(range(100, 100 + len(closes))), 'c': closes, 'h': [c + .1 for c in closes], 'l': [c - .1 - wick for c in closes], 'v': [1] * len(closes)}


def wave():
    """Up to 20, down to 10, over the top, back under the last low."""
    return [*range(10, 21), *range(19, 9, -1), *range(11, 26), *range(24, 4, -1)]


def test_events_are_the_sites_own_and_dated_by_the_break():
    s = series([float(x) for x in wave()])
    out = study.found({'A': s})
    events = smc.structure(s['d'], s['h'], s['l'], s['c'])[0]
    assert events and [e['d'] for e in events] == sorted(d for name, days in out.items() if 'süpürme' not in name for d in days.get('A', []))
    up = out['yukarı BOS']['A'][0]
    assert s['c'][up - 100] > 20.1 >= s['c'][up - 101]          # the first close beyond the swing high, not the swing itself
    assert out['aşağı CHoCH']['A'] == [d for d in (e['d'] for e in events if e['dir'] == -1)][:1]


def test_no_event_needs_a_later_bar():
    s = series([float(x) for x in wave()])
    whole = smc.structure(s['d'], s['h'], s['l'], s['c'])[0]
    for t in range(25, len(s['c'])):
        part = smc.structure(s['d'][:t], s['h'][:t], s['l'][:t], s['c'][:t])[0]
        assert part == [e for e in whole if e['d'] < s['d'][t - 1] + 1]


def test_every_sweep_counts():
    s = series([float(x) for x in [*range(20, 9, -1), *range(11, 24)]] + [15.0] * 6)
    for t in (25, 27):
        s['l'][t] = 9.0           # twice below the low of 9.9, closing back above it
    assert study.found({'A': s})['dip süpürmesi']['A'] == [125, 127]


def test_marked_ignores_shares_and_days_without_prices():
    like = pd.DataFrame(1.0, [100, 101, 102], ['A', 'B'])
    table = study.marked({'A': [101, 999], 'C': [100]}, like)
    assert table['A'].tolist() == [False, True, False] and not table['B'].any()
