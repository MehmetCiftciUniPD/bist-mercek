"""Price-series checks: daily moves that the exchange's price limit cannot explain.

Borsa İstanbul's daily price limit is ±10%. A larger close-to-close move in the daily cache
(daily-prices.py, Yahoo) is classified:
  gap            the share had no close on one or more market days in between, or the market
                 itself was closed for days (February 2023): a multi-day move, kept as is
  split_day      Yahoo records a split that day but the series still jumps (wrong ratio or date)
  capital_event  a KAP capital-increase notice (bonus or rights issue) in the 20 days before
  unexplained    none of the above and at least ±25%: an unadjusted corporate action or a data error
  stale          none of the above and below ±25%: two limit days fit (at most about ±21%); such
                 moves cluster on whole-market days (a stale Yahoo close the day before), so the
                 return over a longer window is still right; recorded, not flagged
`split_day`, `capital_event` and `unexplained` are flagged. Backtests that read the daily cache call trim(): a flagged
share's series starts at its last flagged day, so no return window spans a flagged move and no
price is invented. Writes data/price-anomalies.json (with the data contract).

Run after daily-prices.py: python research/price_checks.py
"""
import gzip
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
DAILY = Path('/tmp/mercek-daily.json.gz')
OUT = DATA / 'price-anomalies.json'
LIMIT = 0.105            # 10% limit plus rounding of the base price
MARKET_MIN = 100         # a market day has closes for at least this many shares
EVENT_DAYS = 20
BREAK = 0.25           # beyond two limit days (1.1 x 1.1 - 1 = 21%)
FLAG = ('split_day', 'capital_event', 'unexplained')
EPOCH = date(1970, 1, 1)
ISTANBUL = timezone(timedelta(hours=3))


def market_days(series):
    count = {}
    for s in series.values():
        for d in s['d']:
            count[d] = count.get(d, 0) + 1
    return sorted(d for d, n in count.items() if n >= MARKET_MIN)


def capital_events(events):
    """code -> sorted day numbers of KAP capital-increase notices (market-events.json kind 'capital')."""
    out = {}
    for e in events.values():
        if e.get('kind') != 'capital':
            continue
        try:
            day = (date.fromisoformat(e['date'][:10]) - EPOCH).days
        except (KeyError, ValueError):
            continue
        for c in e.get('codes', []):
            out.setdefault(c, []).append(day)
    return {c: sorted(v) for c, v in out.items()}


def classify(series, events):
    """{code: [{'d': day, 'r': return, 'kind': ...}]} for every move beyond the limit."""
    cal = market_days(series)
    pos = {d: i for i, d in enumerate(cal)}
    cap = capital_events(events)
    out = {}
    for code, s in series.items():
        d, c = s['d'], s['c']
        split_days = {sp[0] for sp in s.get('splits') or []}
        for i in range(1, len(c)):
            if not (c[i - 1] and c[i]) or c[i - 1] <= 0 or c[i] <= 0:
                continue
            r = c[i] / c[i - 1] - 1
            if abs(r) <= LIMIT:
                continue
            a, b = pos.get(d[i - 1]), pos.get(d[i])
            skipped = (b - a - 1) if a is not None and b is not None else None
            if (skipped is not None and skipped > 0) or d[i] - d[i - 1] > 4:
                kind = 'gap'
            elif d[i] in split_days:
                kind = 'split_day'
            elif any(0 <= d[i] - e <= EVENT_DAYS for e in cap.get(code, [])):
                kind = 'capital_event'
            else:
                kind = 'unexplained' if abs(r) >= BREAK else 'stale'
            out.setdefault(code, []).append({'d': d[i], 'r': round(r, 4), 'kind': kind})
    return out


def flagged(anomalies):
    """{code: last flagged day} for the kinds in FLAG."""
    last = {}
    for code, items in anomalies.items():
        days = [x['d'] for x in items if x['kind'] in FLAG]
        if days:
            last[code] = max(days)
    return last


def load_flags(path=OUT):
    if not path.exists():
        return {}
    doc = json.loads(path.read_text())
    return {c: v['since'] for c, v in doc.get('companies', {}).items() if v.get('since') is not None}


def trim(series, flags):
    """Series dict with each flagged share starting at its last flagged day (that day's close is kept
    as the first point, so the move into it is not a return). Unflagged shares are unchanged."""
    out = {}
    for code, s in series.items():
        since = flags.get(code)
        if since is None:
            out[code] = s
            continue
        k = next((i for i, d in enumerate(s['d']) if d >= since), len(s['d']))
        out[code] = {key: (v[k:] if isinstance(v, list) and len(v) == len(s['d']) else v) for key, v in s.items()}
    return out


def main():
    with gzip.open(DAILY, 'rt') as f:
        series = json.load(f)
    events = json.loads((DATA / 'market-events.json').read_text()).get('events', {}) if (DATA / 'market-events.json').exists() else {}
    anomalies = classify(series, events)
    last = flagged(anomalies)
    counts = {}
    for items in anomalies.values():
        for x in items:
            counts[x['kind']] = counts.get(x['kind'], 0) + 1
    newest = max(max(s['d']) for s in series.values() if s['d'])
    companies = {c: {'since': last.get(c), 'moves': items} for c, items in sorted(anomalies.items())}
    doc = {**contract.envelope('BIST', as_of=EPOCH + timedelta(days=newest), sources=['Yahoo Finance günlük kapanış', 'KAP sermaye artırımı bildirimleri'],
                               coverage={'shares': len(series), 'moves': sum(counts.values()), 'flaggedShares': len(last), **counts},
                               validation='passed', methodology='price-checks@1',
                               limitations=['KAP olayları son 400 günle sınırlı; daha eski bedelsiz/bedelli artırımlar "açıklanamayan" görünür.',
                                            'Fiyat sınırı dışındaki hareket bir veri hatası ya da düzeltilmemiş bir sermaye işlemidir; seri o günden başlatılır.']),
           'limit': LIMIT, 'rule': 'flagged share series start at the last flagged day (trim)', 'companies': companies}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n')
    lost = sum(sum(1 for d in series[c]['d'] if d < day) for c, day in last.items())
    total = sum(len(s['d']) for s in series.values())
    print(f"{sum(counts.values())} sınır dışı hareket {counts} · işaretli {len(last)} hisse · "
          f"dışarıda kalan gözlem %{lost / total * 100:.1f}")


if __name__ == '__main__':
    main()
