"""Stores that only grow keep what was released while a scheduled run worked.

The run replays its data commit on the newest main with `-X theirs`: right for prices and results, which it has just read,
wrong for a store. On 2026-12-30 the noon run read no new KAP report, wrote kap-statements.json again with its own time, and
eleven reports released during the run were gone. Here the stores are put together record by record (three-way: what only one
side changed is taken from that side; what both changed is the run's, the later reading).

  python3 research/keep_stores.py <commit>    # the run's own data commit, after `git pull --rebase -X theirs origin main`
Commits the result; does nothing when main did not touch a store.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# file -> {key of a record table: levels below it at which one record starts}
STORES = {'kap-statements.json': {'companies': 3, 'unreadable': 1},            # companies / code / 'periods' / period
          'history.json': {'companies': 1},                                    # a company's columns belong together
          'statement-registry.json': {'companies': 1, 'notices': 1},
          'share-history.json': {'companies': 2, 'steps': 1}}
NONE = object()


def merge(base, main, run, depth=0):
    """One value from three versions; tables are merged key by key for `depth` levels."""
    if run == main or main == base:
        return run
    if run == base:
        return main
    if depth and isinstance(main, dict) and isinstance(run, dict):
        old = base if isinstance(base, dict) else {}
        out = {k: merge(old.get(k, NONE), main.get(k, NONE), run.get(k, NONE), depth - 1) for k in {**main, **run}}
        return {k: v for k, v in out.items() if v is not NONE}
    return main if run is NONE else run            # one side changed the record, the other dropped it: kept


def ordered(table):
    """Keys sorted: codes by letter, periods by date."""
    period = lambda k: tuple(int(x) if x.isdigit() else 0 for x in k.split('/')) if '/' in k else (0,)
    return dict(sorted(table.items(), key=lambda x: (period(x[0]), x[0])))


def merge_store(name, base, main, run):
    tables = STORES[name]
    out = {k: v for k in {**run, **main} if (v := merge(base.get(k, NONE), main.get(k, NONE), run.get(k, NONE), tables.get(k, 0))) is not NONE}
    out = {k: out[k] for k in {**run, **out} if k in out}
    if out != run:
        for k in tables:
            if isinstance(out.get(k), dict):
                out[k] = ordered(out[k])
        if name == 'kap-statements.json':
            for c in out['companies'].values():
                c['periods'] = ordered(c['periods'])
            out['coverage'] = {**out['coverage'], 'companies': len(out['companies']), 'periods': sum(len(c['periods']) for c in out['companies'].values())}
    return out


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')


def main(mine):
    newest = git('rev-parse', 'FETCH_HEAD').stdout.strip()                 # main as the pull before this read it
    base = git('merge-base', mine, newest).stdout.strip() or git('rev-parse', f'{mine}^').stdout.strip()
    if not base or base == newest:
        return
    kept = []
    for name in STORES:
        versions = [git('show', f'{commit}:data/{name}') for commit in (base, newest, mine)]
        if any(v.returncode for v in versions):
            continue
        base_, main_, run_ = (json.loads(v.stdout) for v in versions)
        merged = merge_store(name, base_, main_, run_)
        path = ROOT / 'data' / name
        if merged != json.loads(path.read_text(encoding='utf-8')):
            path.write_text(json.dumps(merged, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
            kept.append(name)
            git('add', '--', f'data/{name}')
    if kept:
        done = git('commit', '-q', '-m', 'Keep the stored statements released during the run')
        print(('Çalışma sırasında yayınlanan kayıtlar korundu: ' if not done.returncode else '::warning::korunan kayıtlar kaydedilemedi: ') + ', '.join(kept))


if __name__ == '__main__':
    main(sys.argv[1])
