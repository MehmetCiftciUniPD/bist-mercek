"""Turkish CPI and the CBRT funding rate from TCMB EVDS (needs the free EVDS_API_KEY).

The key is read only from the EVDS_API_KEY environment variable (a GitHub secret) and is sent only in
the request header that EVDS asks for; it is never written anywhere. Without a key the script
prints a note and leaves data/tr-macro.json as it is (no data is invented).

Series (checked in the EVDS catalogue on 2026-12-03):
  TP.TUKFIY2025.GENEL  CPI, general index, 2025=100 (TÜİK), monthly
  TP.GENENDEKS.T1      CPI, general index, 2003=100 (TÜİK), monthly: the longer history
  TP.APIFON4           CBRT weighted average cost of funding, %, business days
The two CPI indices are chained at their first common month (ratio and switch on the same month);
without an overlap only the 2025-based index is kept and the limitation says so.
Writes data/tr-macro.json (data contract): monthly CPI and weekly (last business day) funding cost.
"""
import json
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import contract

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'tr-macro.json'
# EVDS 3 serves the series under /igmevdsms-dis/ (checked 2026-12-17: the old /service/evds/ paths answer with an
# empty body on evds2 and the web page on evds3); the older hosts stay as a fallback.
HOSTS = ['https://evds3.tcmb.gov.tr/igmevdsms-dis/', 'https://evds2.tcmb.gov.tr/service/evds/', 'https://evds3.tcmb.gov.tr/service/evds/']
CPI_NEW, CPI_OLD, FUNDING = 'TP.TUKFIY2025.GENEL', 'TP.GENENDEKS.T1', 'TP.APIFON4'
EPOCH = date(1970, 1, 1)
FIRST = date(2020, 1, 1)   # the first month kept: 2020/12 is the oldest statement. A start of 'this year - 6' would have dropped 2020 on 1 January 2027


def fetch(code, start, end, key, opener=urllib.request.urlopen):
    """[(date string as EVDS gives it, float)] for one series; [] when no host answers."""
    query = f"series={code}&startDate={start:%d-%m-%Y}&endDate={end:%d-%m-%Y}&type=json"
    for host in HOSTS:
        try:
            req = urllib.request.Request(host + query, headers={'key': key, 'User-Agent': 'Mozilla/5.0 (research script)'})
            items = json.loads(opener(req, timeout=40).read().decode()).get('items') or []
        except Exception:
            continue
        field = code.replace('.', '_')
        out = []
        for it in items:
            v = it.get(field)
            try:
                out.append((it.get('Tarih'), float(v)))
            except (TypeError, ValueError):
                continue                      # empty cells stay missing
        if out:
            return out
    return []


def month(tarih):
    """EVDS monthly dates look like '2025-1' or '2025-01'; returns 'YYYY-MM'."""
    y, m = str(tarih).split('-')[:2]
    return f'{int(y):04d}-{int(m):02d}'


def chain(new, old):
    """Monthly CPI {YYYY-MM: index} on the 2025=100 scale. The ratio and the switch use the same month, the first
    common one: the older index (rescaled) before it, the new index from it on (also later, where the old one
    continues). Using different months would distort the inflation of the months in between."""
    new = {month(d): v for d, v in new}
    old = {month(d): v for d, v in old}
    common = sorted(set(new) & set(old))
    if not common:
        return dict(sorted(new.items())), False
    k = common[0]
    scale = new[k] / old[k]
    merged = {m: round(v * scale, 4) for m, v in old.items() if m < k}
    merged.update({m: v for m, v in new.items() if m >= k})
    return dict(sorted(merged.items())), True


def weekly_last(points):
    """[(day number, value)] -> {calendar week key: last value} (Monday-based weeks, as in lab_data)."""
    out = {}
    for d, v in sorted(points):
        out[(d + 3) // 7] = v
    return out


def day_number(tarih):
    """EVDS daily dates look like '03-12-2026'."""
    return (datetime.strptime(tarih, '%d-%m-%Y').date() - EPOCH).days


def main():
    key = os.environ.get('EVDS_API_KEY', '').strip()
    if not key:
        print('EVDS_API_KEY tanımlı değil; TÜFE ve TCMB fonlama maliyeti alınmadı (tr-macro.json değişmedi).')
        return
    today = datetime.now(timezone(timedelta(hours=3))).date()
    start = FIRST
    cpi, chained = chain(fetch(CPI_NEW, date(2025, 1, 1), today, key), fetch(CPI_OLD, start, today, key))
    funding = [(day_number(d), v) for d, v in fetch(FUNDING, start, today, key) if d]
    if not cpi and not funding:
        print('EVDS yanıt vermedi ya da seri boş; tr-macro.json değişmedi.')
        return
    weeks = weekly_last(funding)
    doc = {**contract.envelope(
        'BIST', as_of=max([f'{m}-01' for m in cpi] + [(EPOCH + timedelta(days=d)).isoformat() for d, _ in funding[-1:]]),
        sources=[f'TCMB EVDS {CPI_NEW}', f'TCMB EVDS {CPI_OLD}', f'TCMB EVDS {FUNDING}'],
        coverage={'cpiMonths': len(cpi), 'fundingWeeks': len(weeks)}, validation='passed' if cpi and funding else 'partial',
        methodology='evds@1',
        limitations=['TÜFE aylıktır ve bir ay gecikmeyle yayımlanır; ay içi haftalara bölünmez.'] +
                    ([] if chained else ['2003=100 endeksiyle örtüşen ay yok: yalnızca 2025=100 endeksi (2025 başından) kullanıldı.'])),
        'cpi': {'base': '2025=100', 'chained': chained, 'm': list(cpi), 'v': list(cpi.values())},
        'funding': {'unit': '%', 'w': list(weeks), 'v': list(weeks.values())}}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'TÜFE {len(cpi)} ay (zincir: {chained}), fonlama maliyeti {len(weeks)} hafta')


if __name__ == '__main__':
    main()
