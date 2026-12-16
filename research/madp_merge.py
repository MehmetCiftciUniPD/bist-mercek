"""Merge the published MADP detail files into a new build (called by publish-site.sh).

data/madp/<CODE>.json is rebuilt by CI on the night and close duties and not committed. For every
stock in the build's madp.json index, keep the published file when the build has none (a run
without MADP, a hand publish) or when the published one is of the same version and has a newer
date. Stocks that left the index are not brought back.
Usage: python research/madp_merge.py <build dir> <published madp dir>
"""
import json
import shutil
import sys
from pathlib import Path


def head(path):
    try:
        doc = json.loads(Path(path).read_text())
        return doc.get('version'), doc.get('date') or ''
    except (OSError, ValueError, AttributeError):
        return None, ''


def merge(build, published):
    build, published = Path(build), Path(published)
    try:
        index = json.loads((build / 'madp.json').read_text())
    except (OSError, ValueError):
        return 0, 0
    version, codes = index.get('version'), index.get('companies') or {}
    folder = build / 'madp'
    folder.mkdir(exist_ok=True)
    restored = newer = 0
    for code in codes:
        theirs = published / f'{code}.json'
        if not theirs.exists():
            continue
        v, d = head(theirs)
        if v != version:
            continue
        mine = folder / f'{code}.json'
        if not mine.exists():
            shutil.copy(theirs, mine)
            restored += 1
        elif d > head(mine)[1]:
            shutil.copy(theirs, mine)
            newer += 1
    return restored, newer


if __name__ == '__main__':
    r, n = merge(sys.argv[1], sys.argv[2])
    print(f'madp: {r} ayrıntı dosyası yayından alındı, {n} dosyada yayındaki daha yeni sürüm korundu')
