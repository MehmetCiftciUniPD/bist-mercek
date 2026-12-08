"""Exit 0 when the Smart Money reading is older than the latest close (or missing), or when more than
10% of shares were left out for a transient reason; 1 otherwise.

smc.py runs on the weekday after-close schedule. GitHub sometimes skips that trigger; a later run
(the night or Saturday schedule) then finds the reading a session behind and catches it up. smc.py
reads bars only up to market-latest.json's date, so a catch-up never uses an unfinished session.
"""
import json
import sys
from pathlib import Path

from smc_merge import TRANSIENT

DATA = Path(__file__).resolve().parents[1] / 'data'
RETRY_SHARE = 0.1


def due(data=DATA):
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
    return waiting > RETRY_SHARE * (len(gaps) + len(summary.get('companies') or {}))


if __name__ == '__main__':
    sys.exit(0 if due() else 1)
