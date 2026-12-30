"""keep_stores.py: statements released during a scheduled run stay (2026-12-30: eleven KAP reports were lost)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import keep_stores as ks

ROOT = Path(__file__).resolve().parents[1]
report = lambda x, *more: {'basis': 'Konsolide', 'v': [x, *more], 'c': [x]}


def store(at, **companies):
    return {'updatedAt': at, 'coverage': {'companies': 0, 'periods': 0, 'waiting': 0}, 'companies': {c: {'periods': p} for c, p in companies.items()}, 'unreadable': {}}


def test_both_sides_keep_their_reports():
    base = store('1', A={'2026/9': report(1)}, B={'2026/9': report(2)})
    main = store('2', A={'2026/6': report(9), '2026/9': report(1, 5)}, B={'2026/9': report(2)})      # a report and a line added
    run = store('3', A={'2026/9': report(1)}, B={'2026/9': report(2), '2026/12': report(7)}, C={'2026/9': report(3)})
    got = ks.merge_store('kap-statements.json', base, main, run)
    assert list(got['companies']['A']['periods']) == ['2026/6', '2026/9'] and got['companies']['A']['periods']['2026/9']['v'] == [1, 5]
    assert list(got['companies']['B']['periods']) == ['2026/9', '2026/12'] and 'C' in got['companies']
    assert got['updatedAt'] == '3' and got['coverage'] == {'companies': 3, 'periods': 5, 'waiting': 0}
    assert ks.merge_store('kap-statements.json', base, base, run) == run                              # main left it alone


def test_a_record_changed_by_both_is_the_runs_and_a_dropped_one_stays_dropped():
    row = lambda n: {'periods': ['2026/9'], 'values': {'assets': [n]}}
    got = ks.merge_store('history.json', {'companies': {'A': row(1), 'B': row(1), 'OLD': row(1)}}, {'companies': {'A': row(2), 'B': row(2), 'OLD': row(1)}},
                         {'companies': {'A': row(3), 'B': row(1)}})
    assert got == {'companies': {'A': row(3), 'B': row(2)}}


def test_replayed_on_a_newer_main(tmp_path, monkeypatch):
    for who in ('AUTHOR', 'COMMITTER'):
        monkeypatch.setenv(f'GIT_{who}_NAME', 't')
        monkeypatch.setenv(f'GIT_{who}_EMAIL', 't@example.com')
    git = lambda cwd, *a: subprocess.run(['git', *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()
    dev, run, origin = tmp_path / 'dev', tmp_path / 'run', (tmp_path / 'origin.git').as_uri()
    git(tmp_path, 'init', '-q', '--bare', '-b', 'main', 'origin.git')
    (dev / 'research').mkdir(parents=True)
    (dev / 'data').mkdir()
    shutil.copy(ROOT / 'research' / 'keep_stores.py', dev / 'research')
    write = lambda at, d: (at / 'data' / 'kap-statements.json').write_text(json.dumps(d, separators=(',', ':')) + '\n')
    write(dev, store('1', A={'2026/9': report(1)}))
    git(dev, 'init', '-q', '-b', 'main')
    git(dev, 'remote', 'add', 'origin', origin)
    git(dev, 'add', '-A')
    git(dev, 'commit', '-qm', 'first')
    git(dev, 'push', '-q', 'origin', 'main')
    git(tmp_path, 'clone', '-q', '--depth', '1', origin, 'run')
    write(dev, store('2', A={'2026/6': report(9), '2026/9': report(1)}))
    git(dev, 'commit', '-qam', 'release')
    git(dev, 'push', '-q', 'origin', 'main')
    write(run, store('3', A={'2026/9': report(1)}))
    git(run, 'commit', '-qam', 'Update market data')
    mine = git(run, 'rev-parse', 'HEAD')
    git(run, 'pull', '-q', '--rebase', '-X', 'theirs', 'origin', 'main')
    stored = lambda: json.loads((run / 'data' / 'kap-statements.json').read_text())
    assert list(stored()['companies']['A']['periods']) == ['2026/9']                                  # what happened that day
    out = subprocess.run([sys.executable, 'research/keep_stores.py', mine], cwd=run, capture_output=True, text=True)
    assert out.returncode == 0 and 'korundu' in out.stdout, out.stdout + out.stderr
    assert list(stored()['companies']['A']['periods']) == ['2026/6', '2026/9'] and stored()['updatedAt'] == '3'
    assert git(run, 'status', '--porcelain') == '' and git(run, 'log', '-1', '--format=%s').startswith('Keep the stored')
    before = git(run, 'rev-parse', 'HEAD')
    subprocess.run([sys.executable, 'research/keep_stores.py', mine], cwd=run, check=True, capture_output=True)
    assert git(run, 'rev-parse', 'HEAD') == before                                                     # once is enough
