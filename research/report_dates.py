"""When each listed company must file its next financial reports, in data/report-dates.json.

KAP publishes the filing windows itself ("Beklenen Bildirim Sorgu"): for every company, report and period the first and the
last day. Companies do not announce the exact day in advance, so the site shows the last day and, beside it, the day the
same report was filed a year earlier (statement-registry.json). Nothing is estimated.

  python3 research/report_dates.py    one request; writes nothing when KAP's answer covers too few companies
"""
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'report-dates.json'
URL = 'https://www.kap.org.tr/tr/api/expected-disclosure-inquiry/company'
PAGE = 'https://www.kap.org.tr/tr/beklenen-bildirim-sorgu'
REPORT = '4028328c594bfdca01594c0af9aa0057'   # Finansal Rapor
AHEAD = 160        # days asked for: this season and the next
CAP = 2000         # KAP cuts an answer here without saying so
MIN_SHARE = 0.8    # of the listed companies; below it the answer is not used
ISTANBUL = timezone(timedelta(hours=3))


def key(name):
    return re.sub(r'[^A-ZÇĞİÖŞÜ0-9]', '', str(name or '').upper())


def iso(text):
    return '-'.join(reversed(text.split('.'))) if re.fullmatch(r'\d{2}\.\d{2}\.\d{4}', str(text or '')) else None


def fetch(start, end):
    body = {'startDate': start, 'endDate': end, 'memberTypes': ['IGS'], 'mkkMemberOidList': [], 'disclosureClass': '',
            'subjects': [REPORT], 'mainSector': '', 'sector': '', 'subSector': '', 'market': '', 'index': '', 'year': '',
            'term': '', 'ruleType': ''}
    request = Request(URL, json.dumps(body).encode(), {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json',
                                                       'Content-Type': 'application/json', 'Referer': PAGE})
    with urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def windows(rows, universe):
    """{code: [{term, year, from, until}]}, the nearest last day first. Consolidated and separate reports of one period
    are two rows: the later last day stands when they differ (the consolidated one, which the site reads)."""
    codes = {key(i['name']): i['codes'] for i in universe}
    out = {}
    for row in rows:
        first, last = iso(row.get('startDate')), iso(row.get('endDate'))
        if row.get('subject') != 'Finansal Rapor' or not first or not last:
            continue
        for code in codes.get(key(row.get('kapTitle')), []):
            seen = out.setdefault(code, {})
            k = (row.get('ruleTypeTerm'), row.get('year'), first)
            if k not in seen or last > seen[k]['until']:
                seen[k] = {'term': k[0], 'year': k[1], 'from': first, 'until': last}
    return {c: sorted(v.values(), key=lambda x: (x['until'], x['from'])) for c, v in sorted(out.items())}


def next_report(rows, filed, today):
    """The next report still to come, with `last`: the day the same report was filed a year before.

    filed: publication days of the company's known periods. A window in which a report has been filed is done."""
    days = sorted(d[:10] for d in filed if d)
    year = lambda d: (date.fromisoformat(d) - timedelta(days=365)).isoformat()
    for row in rows:
        if row['until'] < today or any(d >= row['from'] for d in days):
            continue
        before = [d for d in days if year(row['from']) <= d <= (date.fromisoformat(year(row['until'])) + timedelta(days=20)).isoformat()]
        return {**row, 'last': before[-1] if before else None}
    return None


def main():
    today = datetime.now(ISTANBUL).date()
    universe = json.loads((DATA / 'kap-universe.json').read_text())['companies']
    rows = fetch(today.isoformat(), (today + timedelta(days=AHEAD)).isoformat())
    if len(rows) >= CAP:
        raise SystemExit(f'KAP yanıtı {len(rows)} satırda kesilmiş; dosya yazılmadı')
    companies, listed = windows(rows, universe), {c for i in universe for c in i['codes']}
    if len(companies) < MIN_SHARE * len(listed):
        raise SystemExit(f'yalnızca {len(companies)}/{len(listed)} şirketin tarihi geldi; dosya yazılmadı')
    now = datetime.now(ISTANBUL).isoformat(timespec='seconds')
    OUT.write_text(json.dumps({
        **contract.store_envelope('BIST', [{'date': now[:10]}], 'date', sources=['KAP beklenen bildirimler'], methodology='report-dates@1',
                                  limitations=['Son bildirim günüdür; şirket daha önce açıklayabilir. Ek süre alınırsa KAP listesi değişir.']),
        'generatedAt': now, 'source': PAGE, 'missing': sorted(listed - set(companies)), 'companies': companies},
        ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{len(companies)}/{len(listed)} şirket')


if __name__ == '__main__':
    main()
