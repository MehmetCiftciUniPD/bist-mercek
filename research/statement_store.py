"""Statement columns that keep what was published (shared by history.py and statement-update.py).

A stored value is never overwritten: when a source later shows a different
figure for a stored period, the difference becomes a version entry labelled
`tms29` (every field moved by one factor: TMS 29 restatement into a later
purchasing power) or `restated`.

Provenance per period: a period added after the first collection records where and when it was
read (`provenance[period]` = source URL, retrieved time, document hash and, for KAP-registered
periods, the first KAP publication). A period without an entry comes from the company-level
`source` at the file's `collectedAt`.
"""
CORE = ('assets', 'equity', 'revenue', 'netIncome')
TOLERANCE = 0.005


def sort_key(period):
    y, m = period.split('/')
    return int(y), int(m)


def year_before(period):
    y, m = period.split('/')
    return f'{int(y) - 1}/{m}'


def append_period(company, period, values, provenance=None):
    """Add one period column to a history.json company record (in period order), with where and
    when it was read when known."""
    if provenance:
        company.setdefault('provenance', {})[period] = {k: v for k, v in provenance.items() if v is not None}
    periods = company['periods']
    order = sorted(periods + [period], key=sort_key)
    at = order.index(period)
    for field in set(company['values']) | set(values):
        column = company['values'].get(field) or [None] * len(periods)
        column = column + [None] * (len(periods) - len(column))
        column.insert(at, values.get(field))
        company['values'][field] = column
    company['periods'] = order


def compare(company, period, values, seen, source):
    """Version entries for stored core values that the source now reports differently."""
    if period not in company['periods']:
        return []
    i = company['periods'].index(period)
    out = []
    for field in CORE:
        column = company['values'].get(field) or []
        stored = column[i] if i < len(column) else None
        new = values.get(field)
        if stored is None or new is None:
            continue
        if abs(new - stored) > max(0.5, abs(stored) * TOLERANCE):
            out.append({'period': period, 'field': field, 'stored': stored, 'new': new, 'seen': seen, 'source': source})
    return out


def fill(company, period, values, fields):
    """Store `fields` of one stored period that have no value yet, when the period's core figures still agree with the
    source. Nothing stored is overwritten. Returns the fields added."""
    if period not in company['periods'] or compare(company, period, values, None, None):
        return []
    i, added = company['periods'].index(period), []
    for field in fields:
        column = company['values'].get(field) or []
        column = column + [None] * (len(company['periods']) - len(column))
        if column[i] is None and values.get(field) is not None:
            column[i] = values[field]
            company['values'][field] = column
            added.append(field)
    return added


def classify(entries):
    """Label version entries of one period: one common factor across fields means a TMS 29 restatement."""
    ratios = [e['new'] / e['stored'] for e in entries if e['stored']]
    common = len(ratios) >= 2 and max(ratios) - min(ratios) <= 0.002 * max(abs(r) for r in ratios)
    for e in entries:
        e['reason'] = 'tms29' if common else 'restated'
        if common:
            e['factor'] = round(sum(ratios) / len(ratios), 4)
    return entries




def merge_record(old, new, seen, source):
    """Merge a freshly collected company record into the stored one, in place on `old`.

    Periods only in `new` are added; stored values of other periods are kept and
    differences recorded as versions. Returns the number of version entries added.
    """
    added = 0
    for i, period in enumerate(new['periods']):
        values = {f: col[i] for f, col in new['values'].items() if i < len(col) and col[i] is not None}
        if period in old['periods']:
            entries = classify(compare(old, period, values, seen, source))
            if entries:
                old.setdefault('versions', []).extend(entries)
                added += len(entries)
        else:
            append_period(old, period, values, {'source': new.get('source') or source, 'retrieved': seen, 'documentHash': new.get('documentHash')})
    for key in ('name', 'group', 'basis', 'source', 'documentHash', 'rejected', 'warnings'):
        if key in new:
            old[key] = new[key]
    return added


def history_envelope(history):
    """Data-contract keys for data/history.json (both writers: history.py and statement-update.py)."""
    import contract
    companies = history.get('companies', {})
    periods = [p for c in companies.values() for p in c.get('periods', [])]
    newest = max(periods, key=sort_key) if periods else None
    year, month = (newest.split('/') if newest else ('1970', '1'))
    end = {'3': '03-31', '6': '06-30', '9': '09-30', '12': '12-31'}.get(month, '12-31')
    return contract.envelope('BIST', as_of=f'{year}-{end}', sources=['İş Yatırım mali tablolar (TRY)', 'KAP (yeni dönemler ve sürümler)'],
                             coverage={'companies': len(companies), 'periods': len(periods),
                                       'versions': sum(len(c.get('versions', [])) for c in companies.values())},
                             validation='not_validated', methodology='history@2',
                             limitations=['KAP ile karşılaştırma validation-report.json\'dadır (validate-sources.py); bu dosya kaynaktaki tutarları taşır.',
                                          'Yıllar ortak satın alma gücüne (TMS 29) getirilmemiştir; ara dönem gelir ve nakit akışı kümülatiftir.',
                                          'Saklanan değerler ezilmez; yeniden düzenlemeler sürüm olarak eklenir.'])

