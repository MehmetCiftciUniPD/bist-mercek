"""Share count per statement period: paid-in capital ("Ödenmiş Sermaye") at 1 TL nominal per share.

Reads the same İş Yatırım statement tables as history.py (item 2OA in the
industrial template, the "Ödenmiş sermaye" line in financial ones) for every
period stored in data/history.json, and writes data/share-history.json:
{code: {period: shares}}. Paid-in capital stays nominal under TMS 29 (the
restatement goes to a separate equity line), so it is a share count.

Also stores `steps`: the same paid-in capital from İş Yatırım's daily series
(HisseTekil, SERMAYE), as change points [[day, shares], ...] — the exact count
in force on every trading day since 2000, not only at statement dates. It is
the same quantity as the periods (checked 2026-12-17: latest SERMAYE equals
market value / price for every sampled share, and it is current where the
statements lag: BUCIM 4.5 bn against 1.5 bn, PKART 300 mn against 22.75 mn,
SKBNK 3.5 bn against 2.5 bn). point_in_time.Shares prefers the steps, so no
split ratio has to be applied to a dated count. Incremental: each run reads
the last 30 days; a count that no longer matches the last stored step sends
it back for the whole history (2000) to find the day of the change.

Used by point_in_time.Shares with Yahoo's split/bonus events
(data/splits.json from daily-prices.py) to get market value at past dates.
A failed download keeps the stored values; nothing is estimated.

Guard (2026-12-18): a run hung for 4 hours when İş Yatırım stopped answering the GitHub runner (every share
waited 3 x 60 s). New downloads stop after LIMIT failures in a row or when --minutes is spent; the shares
not read keep their stored values and the file says how many were skipped (validation: partial).
A download already running is waited for GRACE seconds more, then left (2026-12-29: one that never ended cost the
step its whole result).
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import contract
import isyatirim
from netread import GZIP, read_all

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'share-history.json'
ISTANBUL = timezone(timedelta(hours=3))
EPOCH = date(1970, 1, 1)
STEP = 0.005      # a share-count change above 0.5% starts a new step
LIMIT = 12        # failures in a row that mean the source is down
GRACE = 120       # seconds a running download may take after the time budget

_spec = importlib.util.spec_from_file_location('history', Path(__file__).with_name('history.py'))
history = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(history)


def paid_in(items, group, slot):
    for item in items:
        if group == 'XI_29':
            hit = item.get('itemCode') == '2OA'
        else:
            hit = re.search(r'^odenmis sermaye$', history.norm(' '.join((item.get('itemDescTr') or '').split())))
        if hit:
            value = history.number(item.get(f'value{slot}'))
            return value if value and value > 0 else None
    return None


class Guard:
    """Lets a download start only while the source answers (fewer than `limit` failures in a row) and the
    time budget lasts. Thread-safe; `skipped` counts the downloads it refused."""

    def __init__(self, minutes, limit=LIMIT, clock=time.monotonic):
        self.clock, self.limit = clock, limit
        self.end = clock() + minutes * 60
        self.row = self.skipped = self.hung = 0
        self.lock = threading.Lock()

    def allow(self):
        with self.lock:
            if self.row >= self.limit or self.clock() >= self.end:
                self.skipped += 1
                return False
            return True

    def done(self, ok):
        with self.lock:
            self.row = 0 if ok else self.row + 1


def run_all(fn, items, guard, workers, grace=GRACE):
    """[(item, result)] of fn over the items; the result is None for those not finished `grace` seconds after the guard's
    time budget. Such threads cannot be stopped: main() leaves the process without waiting for them."""
    pool = ThreadPoolExecutor(max_workers=workers)
    jobs = [(item, pool.submit(fn, item)) for item in items]
    left = wait([f for _, f in jobs], timeout=max(0, guard.end - guard.clock()) + grace).not_done
    pool.shutdown(wait=False, cancel_futures=True)
    with guard.lock:
        guard.hung += len(left)
    return [(item, None if f in left else f.result()) for item, f in jobs]


def collect(code, group, periods):
    out = {}
    for start in range(0, len(periods), 4):
        batch = periods[start:start + 4]
        padded = (batch + [batch[0]] * 4)[:4]
        request = Request(history.url_for(code, group, padded), headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', **GZIP})
        with urlopen(request, timeout=30) as response:
            items = json.loads(read_all(response, 60)).get('value') or []
        for slot, period in enumerate(padded, start=1):
            if period not in out:
                shares = paid_in(items, group, slot)
                if shares:
                    out[period] = shares
    return out


def points(s):
    """Change points [[day, shares]] of a SERMAYE series: the count in force from that day on."""
    out = []
    for d, cap in zip(s['d'], s['cap']):
        if not cap or cap <= 0:
            continue
        if not out or abs(cap / out[-1][1] - 1) > STEP:
            out.append([d, cap])
    return out


def share_steps(code, old, today, history=None):
    """[[day, shares]] from İş Yatırım's daily SERMAYE (paid-in capital, 1 TL nominal per share).

    Incremental: the last 30 days when steps are stored (a count that no longer matches the last stored
    step sends it back for the whole history, 2000, to find the day of the change); the whole history when
    nothing is stored. `old` is kept when the source has no data for the code."""
    history = history or (lambda c, start, end: isyatirim.history(c, start, end, cache={}))
    start = today - timedelta(days=30) if old else date(2000, 1, 1)
    s = history(code, start, today)
    pts = points(s) if s else []
    if old and pts and abs(pts[0][1] / old[-1][1] - 1) > STEP:      # revised history: read it all again
        s = history(code, date(2000, 1, 1), today)
        pts = points(s) if s else []
    if not pts:
        return old
    kept = [p for p in old or [] if p[0] < pts[0][0]]
    if kept and abs(pts[0][1] / kept[-1][1] - 1) <= STEP:
        pts = pts[1:]                      # same count as the last stored step: nothing changed
    return kept + pts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=6)
    parser.add_argument('--only-missing', action='store_true', help='Fetch only periods not stored yet')
    parser.add_argument('--minutes', type=float, default=15, help='No new download after this many minutes')
    args = parser.parse_args()
    hist = json.loads((DATA / 'history.json').read_text())['companies']
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    stored = old.get('companies', {})
    jobs = []
    for code, c in hist.items():
        periods = [p for p in c['periods'] if not args.only_missing or p not in stored.get(code, {})]
        if periods:
            jobs.append((code, c['group'], periods))
    failed = 0
    guard = Guard(args.minutes)

    def run(job):
        code, group, periods = job
        if not guard.allow():
            return None
        try:
            got = collect(code, group, periods)
        except (OSError, ValueError):
            got = None
        guard.done(got is not None)
        return got
    for (code, _, _), got in run_all(run, jobs, guard, args.workers):
        if got is None:
            failed += 1
            continue
        stored.setdefault(code, {}).update(got)
    # Daily share counts (SERMAYE): exact, dated, and current where the statements lag.
    # Every share in the market list is read, not only those with statements (QNBFK, QNBTR, KSTUR, ISATR
    # have no statement periods here but do have a daily SERMAYE series).
    old_steps = old.get('steps', {})
    today = datetime.now(ISTANBUL).date()
    market = DATA / 'market-latest.json'
    universe = set(hist)
    if market.exists():
        universe |= {c['code'] for c in json.loads(market.read_text())['companies']}

    skipped_before = guard.skipped + guard.hung

    def run_steps(code):
        if not guard.allow():
            return old_steps.get(code)
        try:
            got = share_steps(code, old_steps.get(code), today)
            guard.done(True)
            return got
        except Exception:      # one share's timeout keeps its stored steps
            guard.done(False)
            return old_steps.get(code)
    steps = {c: got for c, v in run_all(run_steps, sorted(universe), guard, args.workers) if (got := v or old_steps.get(c))}
    steps_skipped = guard.skipped + guard.hung - skipped_before
    if guard.skipped or guard.hung:
        print(f'::warning::share-history: {guard.skipped + guard.hung} indirme yapılmadı ya da bitmedi (kaynak yanıt vermiyor ya da süre doldu); '
              'saklı değerler kaldı.')
    meta = contract.envelope('BIST', as_of=today, sources=['İş Yatırım mali tablolar (ödenmiş sermaye)', 'İş Yatırım günlük sermaye (HisseTekil)'],
                             coverage={'companies': len(stored), 'periods': sum(len(v) for v in stored.values()), 'failed': failed,
                                       'steps': len(steps), 'stepPoints': sum(len(v) for v in steps.values()),
                                       'stepsNotRead': steps_skipped},
                             validation='partial' if failed or steps_skipped else 'passed', methodology='share-history@2',
                             limitations=['Pay sayısı 1 TL nominal ödenmiş sermayedir; bölünme ve bedelsizler point_in_time.Shares ile eklenir.',
                                          'steps: İş Yatırım günlük SERMAYE değişim noktaları [gün, pay]; dönem değerleri yerine bu kullanılır (bölünme oranı uygulanmaz).'])
    OUT.write_text(json.dumps({**meta, 'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'),
                               'source': history.CARD, 'unit': 'adet (1 TL nominal pay)', 'failed': failed,
                               'companies': dict(sorted(stored.items())), 'steps': dict(sorted(steps.items()))},
                              ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{len(stored)} şirket · {sum(len(v) for v in stored.values())} dönem · {failed} başarısız · '
          f'{len(steps)} hissede {sum(len(v) for v in steps.values())} pay sayısı adımı')
    if guard.hung:           # threads that still wait for the source would keep the finished script alive
        sys.stdout.flush()
        os._exit(0)


if __name__ == '__main__':
    main()
