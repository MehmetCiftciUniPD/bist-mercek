"""Merge the published crypto chart files into a new build (called by publish-site.sh).

data/crypto/<SYMBOL>.json is rebuilt by CI on the night duty and not committed (the 365-day window moves
every day). For every coin in the build's crypto.json, the chart file must match the index: same version and
the same date as `asOf`. The build's own file is kept when it matches; otherwise a matching published file
is used. A file that matches neither is removed, so a chart never belongs to another day than the table.
Usage: python research/crypto_merge.py <build dir> <published crypto dir>
"""
import json
import shutil
import sys
from pathlib import Path


def head(path):
    try:
        doc = json.loads(Path(path).read_text(encoding='utf-8'))
        return doc.get('version'), doc.get('date') or ''
    except (OSError, ValueError, AttributeError):
        return None, ''


def merge(build, published):
    build, published = Path(build), Path(published)
    try:
        index = json.loads((build / 'crypto.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return 0, 0
    want = (index.get('version'), index.get('asOf') or '')
    folder = build / 'crypto'
    folder.mkdir(exist_ok=True)
    restored = dropped = 0
    for coin in index.get('coins') or []:
        mine, theirs = folder / f"{coin['sym']}.json", published / f"{coin['sym']}.json"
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
    print(f'crypto: {r} grafik dosyası yayından alındı, tarihi uymayan {n} dosya çıkarıldı')
