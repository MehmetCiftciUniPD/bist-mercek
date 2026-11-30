"""Statement columns that keep what was published (shared by history.py and statement-update.py).

A stored value is never overwritten: when a source later shows a different
figure for a stored period, the difference becomes a version entry labelled
`tms29` (every field moved by one factor: TMS 29 restatement into a later
purchasing power) or `restated`.
"""
CORE = ('assets', 'equity', 'revenue', 'netIncome')
TOLERANCE = 0.005


def sort_key(period):
    y, m = period.split('/')
    return int(y), int(m)


def year_before(period):
    y, m = period.split('/')
    return f'{int(y) - 1}/{m}'


def append_period(company, period, values):
    """Add one period column to a history.json company record (in period order)."""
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
            append_period(old, period, values)
    for key in ('name', 'group', 'basis', 'source', 'documentHash', 'rejected', 'warnings'):
        if key in new:
            old[key] = new[key]
    return added
