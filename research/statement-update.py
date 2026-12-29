"""Add newly published statement periods to data/history.json, keeping what was known before.

statement-registry.py marks a company `pending` when KAP has a newer statement
period than history.json. For each such company this script reads that period
from İş Yatırım's statement table (the same endpoint and parser as
history.py), checks that the balance sheet closes, and appends the column.

Point in time: values already stored are never overwritten. İş Yatırım later
replaces older columns with restated figures (BFREN 2025/12 total assets:
1,468 → 1,550 million TL after its 2026/9 report), so a changed value is
written to the company's `versions` list (period, field, stored, new, seen)
instead. Backtests keep seeing what was published at the time.

TMS 29: a new report restates last year's figures into today's purchasing
power (2025/9 revenue and net income × 1.2973 in every 2026/9 report: the CPI
change over the year). Version entries whose fields all moved by the same
factor are labelled `tms29` with that factor, others `restated`. The year-ago
column in the new report's purchasing power is stored as
`comparatives[<new period>]`, so year-on-year growth can be computed in one
purchasing power instead of mixing two.

Fiscal years that do not end in December (football clubs June-May, KAYSE,
MERKO, BALSU…): KAP and İş Yatırım label their terms the same way ("2026/3"
= first quarter of fiscal 2026 for both, checked on GSRAY, KAYSE, MERKO,
MARTI, BALSU), so the period is added under that label and the log entry
says `offCalendar`. Left `pending` with a reason: periods İş Yatırım does not
have yet and columns whose balance sheet does not close.
Every run appends to data/statement-updates.json (what was added or skipped,
when, from which source).
"""
import argparse
import hashlib
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
LOG = DATA / 'statement-updates.json'
ISTANBUL = timezone(timedelta(hours=3))

import statement_store  # noqa: E402
from statement_store import append_period, classify, compare, history_envelope, sort_key, year_before  # noqa: E402,F401

import contract
from netread import GZIP, read_all

_spec = importlib.util.spec_from_file_location('history', Path(__file__).with_name('history.py'))
history = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(history)


def fetch_batch(code, group, periods):
    """{period: (values, labels)} for up to four periods; columns whose balance sheet does not close are left out."""
    batch = (list(dict.fromkeys(periods)) + [periods[0]] * 4)[:4]
    request = Request(history.url_for(code, group, batch), headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', **GZIP})
    with urlopen(request, timeout=30) as response:
        raw = read_all(response, 60)
    items = json.loads(raw).get('value') or []
    out = {}
    for slot, period in enumerate(batch, start=1):
        if period in out:
            continue
        values, labels, total = history.extract(group, items, slot)
        assets = values.get('assets')
        if not assets or assets <= 0 or total is None or abs(total / 1e6 - assets) > max(0.5, abs(assets) * 1e-4):
            continue
        if group != 'XI_29' and 'netIncome' not in values and 'groupNetIncome' in values:
            values['netIncome'] = values['groupNetIncome']
        out[period] = (values, labels)
    return out, hashlib.sha256(raw).hexdigest(), history.url_for(code, group, batch)


def update(hist, registry, fetch, now):
    """Apply pending periods in place; returns the log entries of this run."""
    entries = []
    for code, reg in sorted(registry['companies'].items()):
        if reg['status'] != 'pending':
            continue
        company = hist['companies'].get(code)
        target = reg['kapLatest']
        entry = {'code': code, 'period': target, 'at': now, 'kapPublished': (reg['periods'].get(target) or [None])[0]}
        if company is None:
            entries.append({**entry, 'result': 'skipped', 'reason': 'history.json kaydı yok'})
            continue
        if reg.get('offCalendar'):
            entry['offCalendar'] = True
        try:
            columns, digest, url = fetch(code, company['group'], [target, year_before(target), company['periods'][-1]])
        except (OSError, ValueError) as error:
            entries.append({**entry, 'result': 'failed', 'reason': f'İş Yatırım okunamadı: {type(error).__name__}'})
            continue
        if target not in columns:
            entries.append({**entry, 'result': 'skipped', 'reason': 'İş Yatırım tablosunda dönem yok ya da bilanço tutmuyor'})
            continue
        versions = []
        for period, (values, _) in columns.items():
            if period != target:
                versions += classify(compare(company, period, values, now, url))
        if year_before(target) in columns:
            company.setdefault('comparatives', {})[target] = {
                'period': year_before(target), 'values': columns[year_before(target)][0],
                'note': f'{year_before(target)} as restated in the {target} report (same purchasing power)'}
        if versions:
            company.setdefault('versions', []).extend(versions)
        append_period(company, target, columns[target][0],
                      {'source': url, 'retrieved': now, 'documentHash': digest, 'kapPublished': entry['kapPublished']})
        company['documentHash'] = digest
        entries.append({**entry, 'result': 'added', 'source': url, 'documentHash': digest, 'restated': len(versions)})
    return entries


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true', help='Fetch and report, write nothing')
    args = parser.parse_args()
    hist = json.loads((DATA / 'history.json').read_text())
    registry = json.loads((DATA / 'statement-registry.json').read_text())
    now = datetime.now(ISTANBUL).isoformat(timespec='minutes')
    entries = update(hist, registry, fetch_batch, now)
    for e in entries:
        print(f"{e['code']} {e['period']}: {e['result']}" + (f" ({e['reason']})" if e.get('reason') else '')
              + (f", {e['restated']} değer yeniden düzenlenmiş" if e.get('restated') else ''))
    added = [e for e in entries if e['result'] == 'added']
    print(f"{len(added)} dönem eklendi · {len(entries) - len(added)} atlandı")
    if args.dry_run:
        return
    if added:
        hist['periodOrder'] = sorted({p for c in hist['companies'].values() for p in c['periods']}, key=sort_key)
        hist['updatedAt'] = now
        hist.update(history_envelope(hist))
        (DATA / 'history.json').write_text(json.dumps(hist, ensure_ascii=False, separators=(',', ':')) + '\n')
    log = json.loads(LOG.read_text()) if LOG.exists() else {'entries': []}
    log['entries'] = (log['entries'] + entries)[-5000:]
    log.update(contract.envelope('BIST', as_of=now[:10], sources=['KAP Finansal Rapor kaydı', 'İş Yatırım mali tablolar'], coverage={'entries': len(log['entries'])}, validation='passed', methodology='statement-update@1', limitations=['Son 5000 deneme; eklenemeyen dönemler nedeniyle birlikte kaydedilir.']))
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=0) + '\n')


if __name__ == '__main__':
    main()
