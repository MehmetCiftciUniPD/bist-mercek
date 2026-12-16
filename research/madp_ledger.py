"""Append-only MADP forecast ledger: the prospective test that development cannot have seen.

Each scheduled run freezes the forecasts made after the close of the latest completed session, one
entry per (date, code). An entry is written once and never changed; only its outcome fields are
filled, once. Forecasts are never backfilled: an entry is recorded only between the close of its
date and the close of the next weekday session. Monthly files <kind>-YYYY-MM.json keep one date per
line and a running entry count, so the public git history shows every addition and a missing month
is detected.

Outcomes: the h-day outcome is settled only when CONFIRM further bars exist after the horizon, so a
provisional last close cannot freeze it. A window with a daily move of JUMP or more (a split the
source has not adjusted yet looks like this) is void, not scored. An entry whose date or stock left
the series is void once it is more than 1.5 h + 30 calendar days old. Void outcomes are counted and
shown, never dropped silently.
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

VERSION = 'madp-ledger@1'
CLOSE = {'BIST': ('Europe/Istanbul', 18, 10), 'ABD': ('America/New_York', 16, 0)}
FROZEN = ('m', 'v', 'e', 'at', 'band', 'p', 'b')
OUTCOME = ('y', 'r', 'x')
CONFIRM = 5
JUMP = .4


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
    """Three probabilities as integers per thousand (scored after renormalising)."""
    return [int(round(1000 * float(v))) for v in p]


def entry(market, model, engine, at, band, forecasts, base):
    n = len(band)
    return dict(m=market, v=model, e=engine, at=at, band=[round(float(b), 6) for b in band],
                p=[permille(f) for f in forecasts], b=[permille(f) for f in base],
                y=[None] * n, r=[None] * n, x=[None] * n)


def load(root, kind):
    """{date: {code: entry}} from every monthly file of this kind. Months must be contiguous and
    each file's running count must match, so a lost month in the middle is refused."""
    db, total, months = {}, 0, []
    for f in sorted(Path(root).glob(kind + '-*.json')):
        doc = json.loads(f.read_text())
        if doc.get('version') != VERSION or doc.get('kind') != kind:
            raise ValueError('unexpected ledger file ' + f.name)
        month = f.stem[len(kind) + 1:]
        for day, rows in doc['entries'].items():
            if day[:7] != month or day in db:
                raise ValueError('misfiled ledger date ' + day)
            db[day] = rows
            total += len(rows)
        if doc.get('total') != total:
            raise ValueError(f'ledger running count broken at {f.name}: {doc.get("total")} != {total}')
        months.append(month)
    for a, b in zip(months, months[1:]):
        y, m = map(int, a.split('-'))
        if b != f'{y + m // 12}-{m % 12 + 1:02d}':
            raise ValueError(f'ledger month missing between {a} and {b}')
    return db


def count(db):
    return sum(len(rows) for rows in db.values())


def open_db(root, kind, prior):
    """Load the ledger; refuse (snapshot unchanged) when it holds fewer entries than the previous
    snapshot reported, so a lost ledger is never restarted silently."""
    db = load(root, kind)
    known = (prior.get('ledger') or {}).get('count', 0)
    if count(db) < known:
        raise SystemExit(f'{kind} ledger has {count(db)} entries, the last snapshot reported {known}; snapshot unchanged')
    return db


def record(db, day, code, row):
    """Add a forecast unless this (date, code) is already frozen. Returns True when added."""
    if code in db.get(day, {}):
        return False
    db.setdefault(day, {})[code] = row
    return True


def settle(db, lookup, horizons, today):
    """Fill outcomes once from the current series. lookup(code) -> (dates 'YYYY-MM-DD', closes) or None.

    The h-day outcome is log(c[i+h] / c[i]) on the same total-return series and traded-bar count as
    the model, classified against the band frozen with the forecast, once CONFIRM more bars exist.
    Returns the number of outcomes filled (scored or void)."""
    filled, cache = 0, {}
    today = date.fromisoformat(today)
    for day in sorted(db):
        for code, row in db[day].items():
            row.setdefault('x', [None] * len(row['y']))
            if all(v is not None for v in row['y']):
                continue
            if code not in cache:
                got = lookup(code)
                cache[code] = None if got is None else ({d: i for i, d in enumerate(got[0])}, np.asarray(got[1], float))
            found = cache[code] is not None and day in cache[code][0]
            for k, h in enumerate(horizons):
                if row['y'][k] is not None:
                    continue
                if not found:
                    if (today - date.fromisoformat(day)).days > 1.5 * h + 30:
                        row['y'][k], row['x'][k] = -1, 'missing'
                        filled += 1
                    continue
                where, c = cache[code]
                i = where[day]
                if i + h + CONFIRM >= len(c):
                    continue
                window = c[i:i + h + 1]
                if not (window > 0).all() or (np.abs(np.diff(window) / window[:-1]) >= JUMP).any():
                    row['y'][k], row['x'][k] = -1, 'jump'
                else:
                    r = math.log(c[i + h] / c[i])
                    band = row['band'][k]
                    row['r'][k] = round(r, 6)
                    row['y'][k] = 2 if r > band else 0 if r < -band else 1
                filled += 1
    return filled


def check_append(old, new):
    """Raise unless `new` only adds entries and fills empty outcomes of `old`."""
    for day, rows in old.items():
        for code, a in rows.items():
            b = new.get(day, {}).get(code)
            if b is None or any(a[k] != b[k] for k in FROZEN):
                raise ValueError(f'ledger entry changed: {day} {code}')
            for k in OUTCOME:
                if any(x is not None and x != z for x, z in zip(a.get(k, []), b.get(k, []))):
                    raise ValueError(f'ledger outcome changed: {day} {code}')


def save(root, kind, db):
    """Write every month atomically after checking that the files on disk are only extended.
    Temporary files go to the parent folder, so a killed run leaves nothing in the ledger folder."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    check_append(load(root, kind), db)
    months, total = {}, 0
    for day in sorted(db):
        months.setdefault(day[:7], []).append(day)
    for month, days in months.items():
        lines = [json.dumps(d) + ':' + json.dumps(db[d], sort_keys=True, separators=(',', ':'), allow_nan=False) for d in days]
        total += sum(len(db[d]) for d in days)
        text = '{"version":%s,"kind":%s,"total":%d,"entries":{\n%s\n}}\n' % (
            json.dumps(VERSION), json.dumps(kind), total, ',\n'.join(lines))
        path = root / f'{kind}-{month}.json'
        if path.exists() and path.read_text() == text:
            continue
        fd, tmp = tempfile.mkstemp(prefix='.madp-ledger-', dir=root.parent)
        with os.fdopen(fd, 'w') as out:
            out.write(text)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)


def summary(db, horizons, minimum=60):
    """Settled forecasts by market and horizon: Brier (base, model), hit rate (base, model) and a
    Newey-West t of the date-averaged Brier difference (positive: the model had lower loss). The t is
    reported only from `minimum` forecast dates, with max(5, 2h) lags for the overlapping outcomes;
    q is Benjamini-Hochberg across every market and horizon of this ledger."""
    out = {}
    markets = sorted({row['m'] for rows in db.values() for row in rows.values()})
    for market in markets:
        rows_h = []
        for k, h in enumerate(horizons):
            days, base_b, model_b, base_hit, model_hit, diffs, pending, void = [], [], [], [], [], [], 0, 0
            for day in sorted(db):
                gaps = []
                for row in db[day].values():
                    if row['m'] != market:
                        continue
                    y = row['y'][k]
                    if y is None:
                        pending += 1
                        continue
                    if y < 0:
                        void += 1
                        continue
                    target = np.eye(3)[y]
                    p = np.asarray(row['p'][k], float)
                    b = np.asarray(row['b'][k], float)
                    p, b = p / p.sum(), b / b.sum()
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
            rows_h.append(dict(h=h, n=len(model_b), days=len(days), pending=pending, void=void,
                               brier=[float(np.mean(base_b)), float(np.mean(model_b))] if model_b else None,
                               hit=[float(np.mean(base_hit)), float(np.mean(model_hit))] if model_b else None,
                               t=t, p=p_two_sided(t), q=None,
                               first=days[0] if days else None, last=days[-1] if days else None))
        out[market] = rows_h
    cells = [r for rows in out.values() for r in rows]
    for r, q in zip(cells, benjamini_hochberg([r['p'] for r in cells])):
        r['q'] = q
    recorded = sorted(db)
    return dict(version=VERSION, count=count(db), first=recorded[0] if recorded else None,
                last=recorded[-1] if recorded else None, minimum=minimum, confirm=CONFIRM,
                models=sorted({row['v'] + ' ' + row['e'] for rows in db.values() for row in rows.values()}),
                markets=out)
