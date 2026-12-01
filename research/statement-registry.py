"""Registry of financial statements published on KAP, with their actual publication times.

Why: prices are refreshed daily, statements are not (history.py and
kap-summary.py collect fixed periods). Without a registry, a fresh price
could make a company page look current while its statements are a period
behind, and backtests had to assume publication dates (1 Apr, 1 Sep, 15 Nov).

What it does:
- reads KAP's "Finansal Rapor" notices (the search endpoint its own Bildirim
  Sorgu page uses, via insiders.py) for the last `--days` days, or a longer
  `--backfill`, and appends them to data/statement-registry.json. Notices are
  keyed by KAP's disclosure index, so re-running adds nothing twice; a failed
  search keeps the stored notices.
- per company: every statement period with the time it was first published,
  how many later notices exist for the same period (corrections or
  restatements), the latest period on KAP, the latest period normalized in
  data/history.json, and a status:
    current     the normalized data has the latest KAP period,
    pending     KAP has a newer period that is not normalized yet,
    no_notice   no statement notice in the registry window,
    not_normalized  no normalized statements at all.

Periods are written as in history.json: "2026/9" for the nine-month report.
KAP numbers the terms of a company's own fiscal year; for a fiscal year that
does not end in December (football clubs: June-May) "2026/3" is the first
quarter of that fiscal year, not March. Such a company is flagged
`offCalendar` when a period was first published more than 150 days after the
calendar end of its label (the legal deadline is about 70 days).
Nothing is estimated: a company without a notice keeps no date.
"""
import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import insiders as ins
import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'statement-registry.json'
REPORTS = '4028328c594bfdca01594c0af9aa0057'   # KAP subject "Finansal Rapor"
ISTANBUL = timezone(timedelta(hours=3))
QUARTER_MONTH = {1: 3, 2: 6, 3: 9, 4: 12}
SCHEMA = 1


def period_of(row):
    """'2026/9' from KAP's year and term (1-4), or None."""
    try:
        year, term = int(row.get('year')), int(row.get('period') if 'period' in row else row.get('term'))
    except (TypeError, ValueError):
        return None
    return f'{year}/{QUARTER_MONTH[term]}' if term in QUARTER_MONTH else None


def calendar_end(period):
    y, m = map(int, period.split('/'))
    return datetime(y + (m == 12), 1 if m == 12 else m + 1, 1) - timedelta(days=1)


def off_calendar(periods):
    """True when a period was first published too long after the calendar end of its label."""
    return any((datetime.fromisoformat(v['first']) - calendar_end(p)).days > 150 for p, v in periods.items())


def sort_key(period):
    y, m = period.split('/')
    return int(y), int(m)


def normalized_periods(history):
    """code -> latest period with a reported total in history.json."""
    out = {}
    for code, v in (history.get('companies') or {}).items():
        per, vals = v.get('periods') or [], v.get('values') or {}
        filled = [p for i, p in enumerate(per)
                  if any(isinstance(vals.get(k), list) and i < len(vals[k]) and vals[k][i] is not None
                         for k in ('assets', 'revenue', 'netIncome'))]
        if filled:
            out[code] = max(filled, key=sort_key)
    return out


def summarize(notices, universe, normalized):
    """Per-company view of the stored notices."""
    by_code = {}
    for index, n in notices.items():
        for code in n['codes']:
            by_code.setdefault(code, []).append((n['published'], n['period'], index))
    companies, counts = {}, {}
    for issuer in universe:
        codes = issuer['codes']
        rows = sorted(x for c in codes for x in by_code.get(c, []) if x[1])
        periods = {}
        for published, period, index in rows:
            p = periods.setdefault(period, {'first': published, 'index': index, 'notices': 0})
            p['notices'] += 1
        norm = next((normalized[c] for c in codes if c in normalized), None)
        latest = max(periods, key=sort_key) if periods else None
        if norm is None:
            status = 'not_normalized'
        elif latest is None:
            status = 'no_notice'
        elif sort_key(latest) > sort_key(norm):
            status = 'pending'
        else:
            status = 'current'
        counts[status] = counts.get(status, 0) + 1
        companies[codes[0]] = {'normalized': norm, 'kapLatest': latest, 'status': status, 'offCalendar': off_calendar(periods),
                               'periods': {p: [v['first'], v['index'], v['notices']]
                                           for p, v in sorted(periods.items(), key=lambda x: sort_key(x[0]))}}
    return companies, counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=20, help='Days of KAP notices to read (incremental run)')
    parser.add_argument('--backfill', type=int, help='Read this many days instead (one-off history)')
    parser.add_argument('--offline', action='store_true', help='Only re-summarize the stored notices')
    args = parser.parse_args()
    universe = json.loads((DATA / 'kap-universe.json').read_text())['companies']
    known = {c for i in universe for c in i['codes']}
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    notices = old.get('notices', {})
    windows = [] if args.offline else list(ins.windows(args.backfill or args.days))
    added = failed = 0
    for start, end in windows:
        try:
            rows = ins.search([REPORTS], start, end)
        except Exception as error:   # keep what is stored; the health check reports a stale registry
            failed += 1
            print(f'{start}–{end}: arama başarısız ({type(error).__name__})')
            continue
        for row in rows:
            index = str(row.get('disclosureIndex') or '')
            listed = str(row.get('stockCodes') or '') or str(row.get('relatedStocks') or '')
            codes = [c.strip().removesuffix('.E') for c in listed.split(',') if c.strip().removesuffix('.E') in known]
            published = ins.stamp(row.get('publishDate'))
            if not index.isdigit() or not codes or not published or index in notices:
                continue
            notices[index] = {'codes': codes, 'published': published, 'period': period_of(row),
                              'rule': re.sub(r'\s+', ' ', str(row.get('ruleType') or '')).strip() or None}
            added += 1
    normalized = normalized_periods(json.loads((DATA / 'history.json').read_text()))
    companies, counts = summarize(notices, universe, normalized)
    stamps = [n['published'] for n in notices.values()]
    meta = contract.envelope('BIST', as_of=(max(stamps) if stamps else datetime.now(ISTANBUL).isoformat())[:10], sources=['KAP bildirim sorgusu (Finansal Rapor)'],
                             coverage={'notices': len(notices), **counts}, validation='passed' if not failed else 'partial',
                             methodology='statement-registry@1', schema_version=SCHEMA,
                             limitations=['Kayıt Eylül 2021\'de başlar; daha eski dönemler için yayım tarihi tahmindir (point_in_time.py).'])
    OUT.write_text(json.dumps({
        **meta, 'schemaVersion': SCHEMA, 'market': 'BIST', 'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'),
        'source': ins.SEARCH, 'notice': ins.NOTICE, 'window': {'from': min(stamps) if stamps else None, 'to': max(stamps) if stamps else None},
        'lastRun': {'windows': len(windows), 'failed': failed, 'added': added},
        'counts': counts, 'companies': companies, 'notices': dict(sorted(notices.items()))},
        ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{added} yeni bildirim · {len(notices)} kayıt · {failed} başarısız arama · {counts}')


if __name__ == '__main__':
    main()
