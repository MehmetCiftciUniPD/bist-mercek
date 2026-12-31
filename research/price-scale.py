"""How much Yahoo's split-adjusted closes were divided by, measured day by day against İş Yatırım's traded close.

Yahoo divides past closes by every bonus issue and by the theoretical effect of most rights issues, but records only
some of them (`splits.json`), sometimes with a wrong ratio. A market value at a past date needs the traded price:

    traded close = Yahoo close x multiplier(day)

The multiplier is İş Yatırım HG_KAPANIS / Yahoo close on the same day (daily-prices.py cache, before dividends). It is
stored as change points: {code: {'to': last day measured, 'm': [[first day, multiplier], ...]}}. A split recorded after
`to` is applied on top by point_in_time.Shares. 'x' holds the changes of the multiplier that are not the exchange's own
adjustment (price_checks.hidden_steps; [day, Yahoo's return, the official adjusted return, the traded return]); 'y'
the dividends whose share of the close differs from the exchange's (price_checks.official_yields; [ex-day, share]); 'z'
the days with a wrong Yahoo close (price_checks.wrong_closes; [day, official / Yahoo close, Yahoo's return, its weekly return]). Nothing is estimated: a share that could not be read keeps its stored
values, or has none and falls back to the recorded splits.

Every share is read once (the wrong closes of 2022-2025 are in shares without any issue too), then again when its share count or its recorded splits changed after `to`; each run also re-reads the
ROLL shares measured longest ago, because Yahoo can restate old closes. Output: data/price-scale.json.
"""
import argparse
import gzip
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median
import contract
import dividends
import isyatirim
import price_checks

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'price-scale.json'
CACHE = Path('/tmp/mercek-daily.json.gz')
ISTANBUL = timezone(timedelta(hours=3))
EPOCH = date(1970, 1, 1)
TOLERANCE = 0.025   # a change of the ratio below this is rounding (İş Yatırım prints two decimals)
CONFIRM = 2         # following days that must show the new ratio; a single odd print starts nothing
ROLL = 15


def segments(days, traded, closes):
    """[[first day, multiplier], ...] of traded / closes; None without a common day."""
    pts = [(d, t / c) for d, t, c in zip(days, traded, closes) if t and c and t > 0 and c > 0]
    out, current = [], []
    near = lambda a, b: abs(a / b - 1) <= TOLERANCE
    for i, (d, r) in enumerate(pts):
        if current and not near(r, median(x for _, x in current[-20:])):
            following = [x for _, x in pts[i + 1:i + 1 + CONFIRM]]
            # On the newest days there is nothing to confirm with: only a return to 1 (the traded price itself) counts
            # (DUNYH 2026-12-23: Yahoo froze at 109.10 for months, then the official 10.07 was stored).
            if not all(near(x, r) for x in following) or (len(following) < CONFIRM and not near(r, 1)):
                continue
            out.append(current)
            current = []
        current.append((d, r))
    if current:
        out.append(current)
    return [[seg[0][0], round(median(x for _, x in seg), 6)] for seg in out] or None


def measure(official, series):
    """{'to', 'm'} for one share from İş Yatırım's {d, c} and the daily cache's {d, craw}; None without common days."""
    raw = dict(zip(official['d'], official['c']))
    closes = series.get('craw') or series['c']
    days = [d for d in series['d'] if d in raw]
    at = dict(zip(series['d'], closes))
    m = segments(days, [raw[d] for d in days], [at[d] for d in days])
    if not m:
        return None
    if not official.get('a'):
        return {'to': days[-1], 'm': m}
    wrong = price_checks.wrong_closes({'d': series['d'], 'c': closes}, official, m)
    closes = [r[1] for r in price_checks.right_rows(list(zip(series['d'], closes)), wrong, close=1, high=None, low=None)]
    steps = price_checks.hidden_steps(dividends.adjust({**series, 'c': closes})[0], official, [d for d, _ in m[1:]])
    whole = price_checks.mended({'': {**series, 'c': closes}}, {'': [{'d': d, 'r': r, 'adj': a, 'kind': 'source_error'} for d, r, a, _ in steps]})['']
    yields = price_checks.official_yields(whole, official)
    return {'to': days[-1], 'm': m, **({'z': wrong} if wrong else {}), **({'x': steps} if steps else {}), **({'y': yields} if yields else {})}


def due(codes, stored, steps, splits, start, roll=ROLL):
    """Shares to read: never measured although the count or a split changed since `start`, changed after the last
    measurement, then the `roll` measured longest ago and up to `roll` never measured."""
    def changed(code, day):
        return any(d > day for d, _ in steps.get(code, [])[1:]) or any(d > day for d, _ in splits.get(code, []))
    first = [c for c in codes if changed(c, stored[c]['to'] if c in stored else start)]
    rest = sorted((c for c in codes if c in stored and c not in set(first)), key=lambda c: stored[c]['to'])
    new = [c for c in codes if c not in stored and c not in set(first)]
    return first + rest[:roll] + new[:roll]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--minutes', type=float, default=8, help='No new download after this many minutes')
    args = parser.parse_args()
    if not CACHE.exists():
        raise SystemExit('Önce research/daily-prices.py çalıştırılmalı (günlük önbellek yok).')
    with gzip.open(CACHE, 'rt') as f:
        daily = json.load(f)
    stored = json.loads(OUT.read_text())['companies'] if OUT.exists() else {}
    steps = json.loads((DATA / 'share-history.json').read_text()).get('steps', {})
    splits = json.loads((DATA / 'splits.json').read_text())['companies']
    start = min(s['d'][0] for s in daily.values() if s['d'])
    todo = due(sorted(daily), stored, steps, splits, start)
    end, today = time.monotonic() + args.minutes * 60, datetime.now(ISTANBUL).date()

    def run(code):
        if time.monotonic() > end:
            return code, None
        try:
            got = isyatirim.fetch(code, EPOCH + timedelta(days=daily[code]['d'][0]), today)
            return code, measure(got, daily[code]) if got else None
        except Exception:      # one share's failure keeps its stored values
            return code, None
    read = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for code, got in pool.map(run, todo):
            if got:
                stored[code], read = got, read + 1
    missing = [c for c in todo if c not in stored]
    write(stored, len(todo) - len(missing), read, today)      # a share the source does not know is no failure of the run
    print(f'{read}/{len(todo)} hisse okundu · {len(stored)} hissede çarpan · {len(missing)} ölçülemedi')


def write(stored, due_count, read, today):
    meta = contract.envelope('BIST', as_of=EPOCH + timedelta(days=max(v['to'] for v in stored.values())) if stored else today,
                             sources=['İş Yatırım günlük kapanış (HisseTekil, HG_KAPANIS)', 'Yahoo Finance günlük kapanış'],
                             coverage={'shares': len(stored), 'due': due_count, 'read': read},
                             validation='passed' if read == due_count else 'partial', methodology='price-scale@3',
                             limitations=['İş Yatırım\'da günlük serisi olmayan hisseler ölçülmez (çarpan 1 kabul edilir).',
                                          'Oranın %2,5 altındaki değişimi yuvarlama sayılır.'])
    OUT.write_text(json.dumps({**meta, 'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'),
                               'note': 'işlem gören kapanış = Yahoo kapanışı x çarpan; [ilk gün (1970-01-01 sonrası), çarpan]',
                               'companies': dict(sorted(stored.items()))}, ensure_ascii=False, separators=(',', ':')) + '\n')


if __name__ == '__main__':
    main()
