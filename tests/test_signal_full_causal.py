"""Full prefix causality test of signal-lab on synthetic indicators."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research'))
spec = importlib.util.spec_from_file_location('signal_lab', ROOT / 'research' / 'signal-lab.py')
sl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sl)

N = 200
S = {'d': list(range(N)), 'o': [1.0] * N, 'h': [1.0] * N, 'l': [1.0] * N, 'c': [1.0] * N, 'v': [1.0] * N}
MARKED = [130, 150, 170, 185]


def run(fn):
    sl.marks = fn
    sl.frame = lambda s, end=None: len(s['d']) if end is None else end   # the indicators only need the prefix length
    return sl.full_causal_stock(('X', S, 'k', False))


def test_causal_indicator_passes():
    _, delays, rt, gone = run(lambda key, n, sw: ([i for i in MARKED if i < n], []))
    assert delays == [0, 0, 0, 0] and rt == 4 and gone == 0
    assert sl.full_summary(delays, rt, gone, 0)['ok']


def test_delayed_marks_fail_when_lag_too_short():
    # each mark is drawn only once three later bars exist (a pivot)
    _, delays, rt, gone = run(lambda key, n, sw: ([i for i in MARKED if i + 3 < n], []))
    assert delays == [3, 3, 3, 3] and rt == 0
    assert not sl.full_summary(delays, rt, gone, 0)['ok'] and sl.full_summary(delays, rt, gone, 3)['ok']


def test_repainting_marks_fail():
    # marks the last bar of every prefix, but the full run keeps only MARKED: real-time marks vanish
    _, delays, rt, gone = run(lambda key, n, sw: (sorted(set([i for i in MARKED if i < n] + [n - 1])), []))
    assert delays == [0, 0, 0, 0] and rt > 50 and gone == rt - 4
    assert not sl.full_summary(delays, rt, gone, 0)['ok']


def test_full_failure_makes_class_invalid():
    x = {'status': 'evaluated', 'months21': 40, 'fullCausal': {'ok': False},
         'train21': {'q': 0.01, 'ex': 0.5}, 'test21': {'t': 3, 'q': 0.01}, 'ex21NetHigh': 0.2}
    assert sl.research_class(x) == 'Methodologically invalid'
    x['fullCausal']['ok'] = True
    assert sl.research_class(x) == 'Robustness tested'


def test_tail_cuts_only_per_day_lists():
    # dividends.adjust_all adds divYield (a dict) since 2026-12-08; slicing it broke the weekly run on 12-12.
    s = {**S, 'craw': [1.0] * N, 'splits': [[5, 2.0]], 'divs': [[7, 0.1], [90, 0.2]], 'divYield': {'2026': 0.03}}
    t = sl.tail(s, 50)
    assert t['d'] == list(range(150, 200)) and len(t['c']) == len(t['craw']) == 50
    assert t['splits'] == s['splits'] and t['divs'] == s['divs'] and t['divYield'] == {'2026': 0.03}
    assert sl.tail(s, 500)['d'] == S['d']


def test_outdated_study_triggers_full_run():
    # The study on the site from 2026-12-05 had neither field; a current full run writes both.
    assert sl.outdated({'maxDelay': 3, 'indicators': []})
    assert sl.outdated({'execution': None, 'fullCausality': None})
    assert sl.outdated({'execution': {'entryLag': 1}, 'fullCausality': None})                 # no studyAsOf
    assert not sl.outdated({'execution': {'entryLag': 1}, 'fullCausality': None, 'studyAsOf': '2026-12-11'})
    assert not sl.outdated({'execution': {'entryLag': 1}, 'fullCausality': {'016': {}}, 'studyAsOf': '2026-12-11'})
