"""Which duties a scheduled run should do (called by the first job of analyses.yml).

GitHub starts scheduled runs hours late and drops many of them (2026-12-05 to 12-08: 7 of 11 BIST triggers ran,
5-21 h late; the nightly AI analyses did not run for three days because no run came from the 02:23 trigger).
So the workflow has extra triggers, and no trigger means a fixed job any more: every scheduled run asks this
script what is due and does only that. A duty is due when its slot has passed since it last ran:

  night     02:23 UTC every day        AI analyses, SPK bulletins, daily summary
  close     16:20 UTC Monday-Friday    official closes, Smart Money, daily summary (16:40 until 2026-12-30: that evening the
                                       only trigger for hours came at 16:29 and found nothing due; the table is new by 19:13 Istanbul)
  saturday  05:07 UTC Saturday         five-year price history, full indicator lab, SPK bulletins
  noon      08:37 UTC Monday-Friday    brokers' morning reports (the common steps only)

Nothing due: the run stops after this check (no collection, no quota). A dispatch does every duty. The common
steps (prices, KAP, brokers, delayed prices) run whenever any duty runs. `mark` records the duties a run takes
in data/run-plan.json when it starts (committed with the data), so a duty whose step fails is not retried on
every extra trigger (the AI step spends the free OpenRouter quota); it is retried at its next slot. Before the
first mark, the product of each duty dates its last run (FALLBACK). The exception is `unmark`: when the close run's
price step fails (2026-12-14: İş Yatırım timed out three times, and the day's close was otherwise lost until the next
weekday), the workflow puts the close mark back, so the next extra trigger retries it. Only within RETRY_HOURS of the
slot, so a source that stays down costs a few runs, not one every two hours until the next slot.

  python research/run_plan.py plan [--event schedule|workflow_dispatch] [--now ISO]   # key=value lines for GITHUB_OUTPUT
  python research/run_plan.py mark night close
  python research/run_plan.py unmark close
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = 'run-plan.json'
# duty: (hour, minute, weekdays with Monday = 0), UTC, as the cron lines of analyses.yml
SLOTS = {
    'night': (2, 23, range(7)),
    'close': (16, 20, range(5)),
    'saturday': (5, 7, (5,)),
    'noon': (8, 37, range(5)),
}
RETRY_HOURS = 12
FALLBACK = {'night': 'ai-analyses.meta.json', 'close': 'smc-summary.json', 'saturday': 'price-history.json',
            'noon': 'health.json'}


def last_slot(now, hour, minute, weekdays):
    """The latest slot time at or before `now`."""
    day = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if day > now:
        day -= timedelta(days=1)
    while day.weekday() not in weekdays:
        day -= timedelta(days=1)
    return day


def stamp(value):
    """An ISO time (with or without offset) as UTC; None when missing or unreadable."""
    try:
        t = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def last_runs(data, extra=()):
    """duty -> time it last ran: the latest mark in data/run-plan.json and in `extra` (copies of it saved as soon as
    a run starts), else the generatedAt of the duty's product."""
    def read(path):
        try:
            return json.loads(Path(path).read_text())
        except (OSError, ValueError):
            return {}
    marked = [read(data / FILE).get('lastRun') or {}] + [read(x).get('lastRun') or {} for x in extra]
    out = {}
    for duty in SLOTS:
        times = [t for t in (stamp(m.get(duty)) for m in marked if m.get(duty)) if t]
        out[duty] = max(times) if times else stamp(read(data / FALLBACK[duty]).get('generatedAt'))
    return out


def plan(event, now, data, extra=()):
    """Sorted list of due duties."""
    if event == 'workflow_dispatch':
        return sorted(SLOTS)
    runs = last_runs(data, extra)
    return sorted(d for d, slot in SLOTS.items() if runs[d] is None or runs[d] < last_slot(now, *slot))


def mark(duties, now, data):
    path = data / FILE
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        doc = {}
    before = doc.get('lastRun') or {}
    runs = {**before, **{d: now.isoformat(timespec='seconds') for d in duties}}
    # The marks these duties replace, for unmark (a duty never marked before has none).
    previous = {**(doc.get('previous') or {}), **{d: before.get(d) for d in duties}}
    sys.path.insert(0, str(ROOT / 'research'))
    import contract
    meta = contract.envelope('BIST', as_of=now, sources=['GitHub Actions planlı çalışmaları'],
                             coverage={'duties': len(runs)}, validation='not_validated', methodology='run-plan@1',
                             limitations=['Görevin başladığı zamandır, başarıyla bittiği değil.'])
    path.write_text(json.dumps({**meta, 'lastRun': dict(sorted(runs.items())), 'previous': dict(sorted(previous.items()))},
                               ensure_ascii=False, indent=1) + '\n')


def unmark(duties, now, data):
    """Put back the marks these duties had before this run, so the next trigger takes them again; only within
    RETRY_HOURS of the duty's slot. Returns the duties put back."""
    path = data / FILE
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return []
    runs, previous, done = dict(doc.get('lastRun') or {}), doc.get('previous') or {}, []
    for d in duties:
        slot = last_slot(now, *SLOTS[d])
        if d not in runs or now - slot > timedelta(hours=RETRY_HOURS):
            continue
        if (stamp(previous.get(d)) or slot) >= slot and previous.get(d):
            continue                    # marked twice for this slot (a re-run): the earlier mark is this slot's too
        if previous.get(d):
            runs[d] = previous[d]
        else:
            runs.pop(d)
        done.append(d)
    if done:
        path.write_text(json.dumps({**doc, 'lastRun': dict(sorted(runs.items()))}, ensure_ascii=False, indent=1) + '\n')
    return done


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('action', choices=('plan', 'mark', 'unmark'))
    ap.add_argument('duties', nargs='*')
    ap.add_argument('--event', default='schedule')
    ap.add_argument('--now')
    ap.add_argument('--data', default=str(ROOT / 'data'))
    ap.add_argument('--marks', action='append', default=[], help='another copy of run-plan.json to read')
    args = ap.parse_args(argv)
    now = stamp(args.now) if args.now else datetime.now(timezone.utc)
    data = Path(args.data)
    if args.action in ('mark', 'unmark'):
        unknown = set(args.duties) - set(SLOTS)
        if unknown:
            raise SystemExit(f'unknown duties: {sorted(unknown)}')
        if args.action == 'mark':
            mark(args.duties, now, data)
        else:
            back = unmark(args.duties, now, data)
            print(f"retry at the next trigger: {' '.join(back) or 'none (past the retry window)'}")
        return
    due = plan(args.event, now, data, args.marks)
    print(f"duties={' '.join(due)}")
    print(f"run={'true' if due else 'false'}")
    for d in SLOTS:
        print(f"{d}={'true' if d in due else 'false'}")
    runs = last_runs(data, args.marks) if args.event != 'workflow_dispatch' else {}
    print('due: ' + (', '.join(due) or 'nothing') + '; last runs: '
          + ', '.join(f"{d} {runs[d].isoformat(timespec='minutes') if runs.get(d) else '-'}" for d in SLOTS), file=sys.stderr)


if __name__ == '__main__':
    main()
