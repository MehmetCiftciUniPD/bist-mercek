"""Merge the published MADP detail files into a new build (called by publish-site.sh).

data/madp/<CODE>.json is rebuilt by CI on the night and close duties and not committed. For every
stock in the build's madp.json index, the detail file must match the index entry: same version and
the same date as the entry's `d`. The build's own file is kept when it matches; otherwise a matching
published file is used (a run without MADP, a hand publish). A file that matches neither is removed,
so the page never shows odds from one day with detail from another. Stocks that left the index are
not brought back.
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
    restored = dropped = 0
    for code, entry in codes.items():
        want = (version, (entry or {}).get('d') or '')
        mine, theirs = folder / f'{code}.json', published / f'{code}.json'
        if mine.exists() and head(mine) == want:
            continue
        if theirs.exists() and head(theirs) == want:
            shutil.copy(theirs, mine)
            restored += 1
        elif mine.exists():
            mine.unlink()
            dropped += 1
    return restored, dropped


if __name__ == '__main__':
    r, n = merge(sys.argv[1], sys.argv[2])
    print(f'madp: {r} ayrıntı dosyası yayından alındı, dizinle tarihi uyuşmayan {n} dosya çıkarıldı')
