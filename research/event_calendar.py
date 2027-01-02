"""Dated events that lie ahead, for the site's calendar (calendar.json): report deadlines, dividend and rights days.

Only days a KAP notice or KAP's own filing list states. Called by site.py; writes nothing itself.
  rep: the last day of the next report's filing window and the day the same report was filed a year before
  div: the day the share trades without the dividend, with the payment day and the gross amount per share
  cap: bonus shares from a day; the days in which rights are used
"""
import report_dates


def newest_first(events, kind, codes):
    """(code, event) pairs of one kind, the latest notice first."""
    for event in sorted((e for e in events if e.get('kind') == kind), key=lambda e: e.get('date') or '', reverse=True):
        for code in event.get('codes') or []:
            if code in codes:
                yield code, event


def dividends(events, codes, today):
    """The newest notice of a dividend stands: an earlier one may name days that were moved since. A company's earlier
    notice counts beside it only for another amount (two dividends under way at once)."""
    out, seen = [], {}
    for code, e in newest_first(events, 'dividends', codes):
        amounts = seen.setdefault(code, set())
        if e.get('grossPerShare') in amounts or (amounts and e.get('grossPerShare') is None):
            continue
        amounts.add(e.get('grossPerShare'))
        if e.get('decision') != 'dağıtım':
            continue
        rows = e.get('days') or []
        for x in rows:
            if x['ex'] >= today:
                out.append({'c': code, 'd': x['ex'], 'pay': x['pay'], 'g': x.get('gross') or (e.get('grossPerShare') if len(rows) == 1 else None),
                            'part': x['part'] if len(rows) > 1 else None, 'firm': x['firm'], 'u': e['url']})
    return out


def capital(events, codes, today):
    out, seen = [], set()
    for code, e in newest_first(events, 'capital', codes):
        if e.get('ended'):      # withdrawn or refused: the days of the older notices will not come
            seen |= {(code, k) for part, k in (('bedelsiz', 'bonus'), ('bedelli', 'rights')) if part in (e.get('parts') or [e.get('type')])}
            continue
        for kind, first, last, pct in (('bonus', 'bonusFrom', 'bonusFrom', 'bonusRate'), ('rights', 'rightsFrom', 'rightsTo', 'rightsRate')):
            if not e.get(first) or (code, kind) in seen:
                continue
            seen.add((code, kind))
            if e[last] >= today:
                out.append({'c': code, 'k': kind, 'd': e[first], 'to': e[last] if kind == 'rights' else None, 'pct': e.get(pct), 'u': e['url']})
    return out


def reports(windows, registry, codes, today):
    out = []
    for code, rows in windows.items():
        periods = (registry.get(code) or {}).get('periods') or {}
        if code in codes and (x := report_dates.next_report(rows, [p[0] for p in periods.values()], today)):
            out.append({'c': code, 'd': x['until'], 'from': x['from'], 'term': f"{x['year']} {x['term'].lower()}", 'last': x['last']})
    return out


def build(events, windows, registry, codes, today):
    order = lambda rows: sorted(rows, key=lambda x: (x['d'], x['c']))
    return {'rep': order(reports(windows, registry, codes, today)), 'div': order(dividends(events, codes, today)),
            'cap': order(capital(events, codes, today))}
