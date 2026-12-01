"""Share count per statement period: paid-in capital ("Ödenmiş Sermaye") at 1 TL nominal per share.

Reads the same İş Yatırım statement tables as history.py (item 2OA in the
industrial template, the "Ödenmiş sermaye" line in financial ones) for every
period stored in data/history.json, and writes data/share-history.json:
{code: {period: shares}}. Paid-in capital stays nominal under TMS 29 (the
restatement goes to a separate equity line), so it is a share count.

Used by point_in_time.shares_at() with Yahoo's split/bonus events
(data/splits.json from daily-prices.py) to get market value at past dates.
A failed download keeps the stored values; nothing is estimated.
"""
import argparse
import importlib.util
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'share-history.json'
ISTANBUL = timezone(timedelta(hours=3))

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


def collect(code, group, periods):
    out = {}
    for start in range(0, len(periods), 4):
        batch = periods[start:start + 4]
        padded = (batch + [batch[0]] * 4)[:4]
        request = Request(history.url_for(code, group, padded), headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
        with urlopen(request, timeout=30) as response:
            items = json.loads(response.read()).get('value') or []
        for slot, period in enumerate(padded, start=1):
            if period not in out:
                shares = paid_in(items, group, slot)
                if shares:
                    out[period] = shares
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=6)
    parser.add_argument('--only-missing', action='store_true', help='Fetch only periods not stored yet')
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

    def run(job):
        code, group, periods = job
        try:
            return code, collect(code, group, periods)
        except (OSError, ValueError):
            return code, None
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for code, got in pool.map(run, jobs):
            if got is None:
                failed += 1
                continue
            stored.setdefault(code, {}).update(got)
    meta = contract.envelope('BIST', as_of=datetime.now(ISTANBUL).date(), sources=['İş Yatırım mali tablolar (ödenmiş sermaye)'],
                             coverage={'companies': len(stored), 'periods': sum(len(v) for v in stored.values()), 'failed': failed},
                             validation='partial' if failed else 'passed', methodology='share-history@1',
                             limitations=['Pay sayısı 1 TL nominal ödenmiş sermayedir; bölünme ve bedelsizler point_in_time.Shares ile eklenir.'])
    OUT.write_text(json.dumps({**meta, 'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'),
                               'source': history.CARD, 'unit': 'adet (1 TL nominal pay)', 'failed': failed,
                               'companies': dict(sorted(stored.items()))}, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{len(stored)} şirket · {sum(len(v) for v in stored.values())} dönem · {failed} başarısız')


if __name__ == '__main__':
    main()
