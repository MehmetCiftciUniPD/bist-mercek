"""Exit 0 when the Smart Money reading is older than the latest close (or missing), when more than
10% of shares were left out for a transient reason, or when the published per-share files are older than the
reading; 1 otherwise.

smc.py runs on the weekday after-close schedule. GitHub sometimes skips that trigger; a later run
(the night or Saturday schedule) then finds the reading a session behind and catches it up. smc.py
reads bars only up to market-latest.json's date, so a catch-up never uses an unfinished session.

The per-share files (data/smc/) are not committed: they reach the site only through the publish step of the
run that made them. 2026-12-18: a run read the 18th, committed the summary, then failed to publish; every
later run found the summary current, and the site kept the 17th's files (bars, zones) under a list dated
the 18th. So the published files are checked too (a sample from the live gh-pages tree).
"""
import subprocess
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from smc_merge import TRANSIENT

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
RETRY_SHARE = 0.1
SAMPLE = 20


def day(iso):
    return int(datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).timestamp() // 86400)


def published_behind(summary, last_bar):
    """True when most of a sample of the reading's shares have a published file whose last bar is before the
    reading's date. last_bar(code) -> day number, or None when unknown (no file, unreadable)."""
    codes = sorted(summary.get('companies') or {})
    if not codes or not summary.get('date'):
        return False
    step = max(1, len(codes) // SAMPLE)
    days = [last_bar(c) for c in codes[::step][:SAMPLE]]
    known = [d for d in days if d is not None]
    return bool(known) and sum(d < day(summary['date']) for d in known) > len(known) / 2


def live_last_bar():
    """Reader of the live site's smc/<code>.json last bar day, or None when gh-pages cannot be fetched."""
    if subprocess.run(['git', '-C', str(ROOT), 'fetch', '-q', '--depth', '1', 'origin', 'gh-pages'],
                      capture_output=True, timeout=120).returncode:
        return None

    def read(code):
        r = subprocess.run(['git', '-C', str(ROOT), 'show', f'FETCH_HEAD:smc/{code}.json'], capture_output=True, timeout=60)
        try:
            return int(json.loads(r.stdout)['bars']['d'][-1]) if r.returncode == 0 else None
        except (ValueError, KeyError, IndexError, TypeError):
            return None
    return read


def due(data=DATA, published=None):
    try:
        latest = json.loads((data / 'market-latest.json').read_text()).get('date')
    except (OSError, ValueError):
        return False                       # no closes to read: smc.py could not run either
    try:
        summary = json.loads((data / 'smc-summary.json').read_text())
    except (OSError, ValueError):
        return bool(latest)
    done = summary.get('date')
    if not latest:
        return False
    if not done or done < latest:
        return True
    # Dated by the latest close but mostly left out for a transient reason (Yahoo had no bar for the
    # session yet, or its close did not match): read again.
    gaps = summary.get('gaps') or {}
    waiting = sum(any(t in (reason or '') for t in TRANSIENT) for reason in gaps.values())
    if waiting > RETRY_SHARE * (len(gaps) + len(summary.get('companies') or {})):
        return True
    # The reading is current, but did its files reach the site?
    return published is not None and published_behind(summary, published)


if __name__ == '__main__':
    try:
        reader = live_last_bar()
    except (OSError, subprocess.SubprocessError):
        reader = None
    if reader is None:
        print('smc_due: the live site could not be read; only the summary is checked', file=sys.stderr)
    sys.exit(0 if due(published=reader) else 1)
