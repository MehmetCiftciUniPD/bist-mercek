"""Exit 0 when the Smart Money reading is older than the latest close (or missing), 1 otherwise.

smc.py runs on the weekday after-close schedule. GitHub sometimes skips that trigger; a later run
(the night or Saturday schedule) then finds the reading a session behind and catches it up. smc.py
reads bars only up to market-latest.json's date, so a catch-up never uses an unfinished session.
"""
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'


def due(data=DATA):
    try:
        latest = json.loads((data / 'market-latest.json').read_text()).get('date')
    except (OSError, ValueError):
        return False                       # no closes to read: smc.py could not run either
    try:
        done = json.loads((data / 'smc-summary.json').read_text()).get('date')
    except (OSError, ValueError):
        return bool(latest)
    return bool(latest) and (not done or done < latest)


if __name__ == '__main__':
    sys.exit(0 if due() else 1)
