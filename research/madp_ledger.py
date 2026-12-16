"""Append-only MADP forecast ledger: the prospective test that development cannot have seen.

Each scheduled run freezes the forecasts made after the close of the latest completed session, one
entry per (date, code). An entry is written once and never changed; only its outcome fields are
filled, once. Forecasts are never backfilled: an entry is recorded only between the close of its
date and the close of the next weekday session. Monthly files <kind>-YYYY-MM.json (kind = model and
market, e.g. stock-BIST) keep one date per line and a running entry count, so the public git history
shows every addition and a missing month is detected.

Entry (madp-ledger@2, one flat list per code, ~1,850 stocks a day):
  [run, band x5 (1e-6 log units), final (down, up) x5, base (down, up) x5, outcome x5]
  probabilities are per thousand, flat = 1000 - down - up; run indexes the file's `runs`
  [model version, source hash, recorded at]. Outcome: 0 down, 1 flat, 2 up, -1 void (jump),
  -2 void (left the series), null pending.

Outcomes: settled only when CONFIRM further bars exist after the horizon, so a provisional last
close cannot freeze it. A window with a daily move of JUMP or more (a split the source has not
adjusted yet looks like this) is void. An entry whose date or stock left the series is void once it
is more than 1.5 h + 30 calendar days old. Void outcomes are counted and shown, never dropped.
Files of madp-ledger@1 (2026-12, before v4) are kept as they are and not read.
"""
import hashlib
import json
import math
import os
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from stats import benjamini_hochberg, newey_west_t, p_two_sided

VERSION = 'madp-ledger@2'
HORIZONS = (1, 3, 5, 10, 20)
CLOSE = {'BIST': ('Europe/Istanbul', 18, 10), 'ABD': ('America/New_York', 16, 0)}
CONFIRM = 5
JUMP = .4
N = len(HORIZONS)
FROZEN = 1 + 5 * N            # run, band, final (d, u), base (d, u)
JUMPED, MISSING = -1, -2


def fingerprint(*files):
    """First 12 hex digits of the SHA-256 of the model source files, in order."""
    digest = hashlib.sha256()
    for f in files:
        digest.update(Path(f).read_bytes())
    return digest.hexdigest()[:12]


def close_of(day, market):
    zone, hour, minute = CLOSE[market]
    d = date.fromisoformat(day) if isinstance(day, str) else day
    return datetime(d.year, d.month, d.day, hour, minute, tzinfo=ZoneInfo(zone))


def window_open(day, market, now):
    """True from the regular close of `day` until the regular close of the next weekday session.
    A holiday makes this stricter, never looser; a half-day close leaves a few hours more."""
    d = date.fromisoformat(day) + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return close_of(day, market) <= now < close_of(d, market)


def permille(p):
    return int(round(1000 * float(p)))


class Ledger:
    """One kind (e.g. stock-BIST): {date: {code: entry}} plus the runs table."""

    def __init__(self, kind):
        self.kind, self.runs, self.days, self.run = kind, [], {}, None

    def count(self):
        return sum(len(rows) for rows in self.days.values())

    def start(self, model, engine, at):
        self.runs.append([model, engine, at])
        self.run = len(self.runs) - 1

    def record(self, day, code, band, final, base):
        """Freeze one forecast unless (date, code) exists. Returns True when added."""
        if code in self.days.get(day, {}):
            return False
        row = [self.run] + [int(round(1e6 * float(b))) for b in band]
        for probs in (final, base):
            for p in probs:
                row += [permille(p[0]), permille(p[2])]
        self.days.setdefault(day, {})[code] = row + [None] * N
        return True

    def settle(self, lookup, today):
        """Fill outcomes once. lookup(code) -> (dates 'YYYY-MM-DD', total-return closes) or None,
        on the same traded-bar series the model used. Returns the number filled (scored or void)."""
        filled, cache = 0, {}
        today = date.fromisoformat(today)
        for day in sorted(self.days):
            for code, row in self.days[day].items():
                if all(v is not None for v in row[FROZEN:]):
                    continue
                if code not in cache:
                    got = lookup(code)
                    cache[code] = None if got is None else ({d: i for i, d in enumerate(got[0])}, np.asarray(got[1], float))
                found = cache[code] is not None and day in cache[code][0]
                for k, h in enumerate(HORIZONS):
                    if row[FROZEN + k] is not None:
                        continue
                    if not found:
                        if (today - date.fromisoformat(day)).days > 1.5 * h + 30:
                            row[FROZEN + k] = MISSING
                            filled += 1
                        continue
                    where, c = cache[code]
                    i = where[day]
                    if i + h + CONFIRM >= len(c):
                        # A stock that stays in the series without new bars (a long halt) is void too.
                        if (today - date.fromisoformat(day)).days > 1.5 * h + 30:
                            row[FROZEN + k] = MISSING
                            filled += 1
                        continue
                    window = c[i:i + h + 1]
                    if not (window > 0).all() or (np.abs(np.diff(window) / window[:-1]) >= JUMP).any():
                        row[FROZEN + k] = JUMPED
                    else:
                        r = math.log(c[i + h] / c[i])
                        band = row[1 + k] / 1e6
                        row[FROZEN + k] = 2 if r > band else 0 if r < -band else 1
                    filled += 1
        return filled

    def probs(self, row, k, base=False):
        d, u = row[1 + N + 2 * k + (2 * N if base else 0): 3 + N + 2 * k + (2 * N if base else 0)]
        p = np.array([d, max(1000 - d - u, 0), u], float)
        return p / p.sum()


def load(root, kind):
    """The ledger of one kind. Months must be contiguous, each file's running count must match and
    the runs table may only grow, so a lost or rewritten month is refused."""
    led = Ledger(kind)
    months = []
    for f in sorted(Path(root).glob(kind + '-????-??.json')):
        doc = json.loads(f.read_text())
        if doc.get('version') != VERSION or doc.get('kind') != kind:
            raise ValueError('unexpected ledger file ' + f.name)
        # Every file carries the whole runs table. A run stopped between two files leaves one table a
        # run longer than another, so tables must agree on their common prefix and the longest wins.
        n = min(len(doc['runs']), len(led.runs))
        if doc['runs'][:n] != led.runs[:n]:
            raise ValueError('ledger runs table rewritten in ' + f.name)
        if len(doc['runs']) > len(led.runs):
            led.runs = doc['runs']
        month = f.stem[len(kind) + 1:]
        for day, rows in doc['entries'].items():
            if day[:7] != month or day in led.days:
                raise ValueError('misfiled ledger date ' + day)
            led.days[day] = rows
        if doc.get('total') != led.count():
            raise ValueError(f'ledger running count broken at {f.name}: {doc.get("total")} != {led.count()}')
        months.append(month)
    for a, b in zip(months, months[1:]):
        y, m = map(int, a.split('-'))
        if b != f'{y + m // 12}-{m % 12 + 1:02d}':
            raise ValueError(f'ledger month missing between {a} and {b}')
    if any(not 0 <= row[0] < len(led.runs) for rows in led.days.values() for row in rows.values()):
        raise ValueError('ledger entry refers to an unknown run')
    return led


def open_ledger(root, kind, known):
    """Load; refuse (snapshot unchanged) when it holds fewer entries than the previous snapshot
    reported for this kind, so a lost ledger is never restarted silently."""
    led = load(root, kind)
    if led.count() < (known or 0):
        raise SystemExit(f'{kind} ledger has {led.count()} entries, the last snapshot reported {known}; snapshot unchanged')
    return led


def check_append(old, new):
    """Raise unless `new` only adds entries and runs and fills empty outcomes of `old`."""
    if new.runs[:len(old.runs)] != old.runs:
        raise ValueError('ledger runs changed')
    for day, rows in old.days.items():
        for code, a in rows.items():
            b = new.days.get(day, {}).get(code)
            if b is None or a[:FROZEN] != b[:FROZEN]:
                raise ValueError(f'ledger entry changed: {day} {code}')
            if any(x is not None and x != z for x, z in zip(a[FROZEN:], b[FROZEN:])):
                raise ValueError(f'ledger outcome changed: {day} {code}')


def save(root, led):
    """Write every month atomically after checking that the files on disk are only extended.
    Temporary files go to the parent folder, so a killed run leaves nothing in the ledger folder."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    check_append(load(root, led.kind), led)
    months, total = {}, 0
    for day in sorted(led.days):
        months.setdefault(day[:7], []).append(day)
    runs = json.dumps(led.runs, separators=(',', ':'))
    for month, days in months.items():
        lines = [json.dumps(d) + ':' + json.dumps(led.days[d], sort_keys=True, separators=(',', ':'), allow_nan=False) for d in days]
        total += sum(len(led.days[d]) for d in days)
        text = '{"version":%s,"kind":%s,"total":%d,"runs":%s,"entries":{\n%s\n}}\n' % (
            json.dumps(VERSION), json.dumps(led.kind), total, runs, ',\n'.join(lines))
        path = root / f'{led.kind}-{month}.json'
        if path.exists() and path.read_text() == text:
            continue
        fd, tmp = tempfile.mkstemp(prefix='.madp-ledger-', dir=root.parent)
        with os.fdopen(fd, 'w') as out:
            out.write(text)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)


def summary(led, minimum=60):
    """Settled forecasts by horizon: Brier (base, model), hit rate (base, model) and a Newey-West t
    of the date-averaged Brier difference (positive: the model had lower loss). The t is reported
    only from `minimum` forecast dates, with max(5, 2h) lags for the overlapping outcomes. q (BH) is
    added across all kinds by adjust()."""
    rows = []
    for k, h in enumerate(HORIZONS):
        days, base_b, model_b, base_hit, model_hit, diffs, pending, void = [], [], [], [], [], [], 0, 0
        for day in sorted(led.days):
            gaps = []
            for row in led.days[day].values():
                y = row[FROZEN + k]
                if y is None:
                    pending += 1
                    continue
                if y < 0:
                    void += 1
                    continue
                target = np.eye(3)[y]
                p, b = led.probs(row, k), led.probs(row, k, base=True)
                bp, bb = ((p - target) ** 2).sum(), ((b - target) ** 2).sum()
                model_b.append(bp)
                base_b.append(bb)
                model_hit.append(p.argmax() == y)
                base_hit.append(b.argmax() == y)
                gaps.append(bb - bp)
            if gaps:
                days.append(day)
                diffs.append(float(np.mean(gaps)))
        t = newey_west_t(diffs, max(5, 2 * h)) if len(days) >= minimum else None
        rows.append(dict(h=h, n=len(model_b), days=len(days), pending=pending, void=void,
                         brier=[float(np.mean(base_b)), float(np.mean(model_b))] if model_b else None,
                         hit=[float(np.mean(base_hit)), float(np.mean(model_hit))] if model_b else None,
                         t=t, p=p_two_sided(t), q=None))
    recorded = sorted(led.days)
    return dict(version=VERSION, count=led.count(), first=recorded[0] if recorded else None,
                last=recorded[-1] if recorded else None, minimum=minimum, confirm=CONFIRM,
                models=sorted({r[0] + ' ' + r[1] for r in led.runs}), horizons=rows)


def adjust(summaries):
    """BH q across every horizon of every kind given ({kind: summary})."""
    cells = [r for s in summaries.values() for r in s['horizons']]
    for r, q in zip(cells, benjamini_hochberg([r['p'] for r in cells])):
        r['q'] = q
    return summaries
