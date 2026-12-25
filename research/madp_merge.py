"""Merge the published MADP detail files into a new build (called by publish-site.sh).

data/madp/<CODE>.json is rebuilt by CI on the night and close duties and not committed. For every
stock in the build's madp.json index, the detail file must match the index entry: same version and
the same date as the entry's `d`. The build's own file is kept when it matches; otherwise a matching
published file is used (a run without MADP, a hand publish). When neither matches, because a run committed
its index and stopped before it published the detail (25 December 2026), the stock keeps its published pair:
index entry and detail of the published day, with that day's date. Without such a pair the file is removed,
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
        return 0, 0, 0
    try:
        live = json.loads((published.parent / 'madp.json').read_text())
    except (OSError, ValueError):
        live = {}
    version, codes = index.get('version'), index.get('companies') or {}
    folder = build / 'madp'
    folder.mkdir(exist_ok=True)
    earlier = (live.get('companies') or {}) if live.get('version') == version else {}
    restored = dropped = kept = 0
    for code, entry in codes.items():
        want = (version, (entry or {}).get('d') or '')
        mine, theirs = folder / f'{code}.json', published / f'{code}.json'
        if mine.exists() and head(mine) == want:
            continue
        if theirs.exists() and head(theirs) == want:
            shutil.copy(theirs, mine)
            restored += 1
        elif (earlier.get(code) or {}).get('d') and theirs.exists() and head(theirs) == (version, earlier[code]['d']):
            shutil.copy(theirs, mine)
            codes[code] = earlier[code]
            kept += 1
        elif mine.exists():
            mine.unlink()
            dropped += 1
    if kept:
        (build / 'madp.json').write_text(json.dumps(index, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return restored, dropped, kept


if __name__ == '__main__':
    r, n, k = merge(sys.argv[1], sys.argv[2])
    print(f'madp: {r} ayrıntı dosyası yayından alındı, dizinle tarihi uyuşmayan {n} dosya çıkarıldı, {k} hisse yayındaki son tutarlı gününde kaldı')
