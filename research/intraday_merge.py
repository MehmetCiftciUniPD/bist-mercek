"""Carry the published intraday chart files into a new build (called by publish-site.sh).

data/intraday/<CODE>.json is rebuilt by CI with the Smart Money reading and not committed. Per published file:
- the build has no file for the share (a run without the intraday step, a share Yahoo skipped this time): keep the
  published one; its bars end earlier but were checked when they were written;
- the build's file ends on an older session than the published one (a hand publish from an older checkout): keep
  the published one.
- the build's file lacks the hourly or the 15-minute series (it failed its checks this time) and the published file
  has it: that series is copied in with its own session date (d), so one failed series does not remove the other.
The chart labels every series with the session its bars end on and ignores a series far behind the daily bars.
Files of shares that left the universe stay until removed by hand (no list of current shares here).
Usage: python research/intraday_merge.py <build intraday dir> <published intraday dir>
"""
import json
import shutil
import sys
from pathlib import Path


def read(path):
    try:
        doc = json.loads(Path(path).read_text())
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def date(path):
    return str(read(path).get('date') or '')


def fill(own, theirs):
    """Copy a series the build lacks from the published file; True when the build file changed."""
    mine, pub = read(own), read(theirs)
    missing = [k for k in ('h', 'm') if k not in mine and isinstance(pub.get(k), dict)]
    if not mine or not missing:
        return False
    for k in missing:
        mine[k] = {**pub[k], 'd': pub[k].get('d') or pub.get('date')}
    Path(own).write_text(json.dumps(mine, separators=(',', ':')))
    return True


def merge(mine, published):
    """Returns (files added, files replaced by a newer published one, files given a published series)."""
    mine, published = Path(mine), Path(published)
    mine.mkdir(parents=True, exist_ok=True)
    added = newer = filled = 0
    for theirs in sorted(published.glob('*.json')):
        own = mine / theirs.name
        if not own.exists():
            shutil.copy(theirs, own)
            added += 1
        elif date(own) < date(theirs):
            shutil.copy(theirs, own)
            newer += 1
        elif fill(own, theirs):
            filled += 1
    return added, newer, filled


if __name__ == '__main__':
    a, n, f = merge(sys.argv[1], sys.argv[2])
    print(f'intraday: {a} published files carried over, {n} newer published files kept, {f} given a published series')
