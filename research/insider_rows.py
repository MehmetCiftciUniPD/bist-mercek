"""One row per insider trade, for the site, the screens and the daily summary (from data/insider-trades.json).

The same trade is often filed more than once: by the insider and by the company, whose "share after" may differ
slightly, or again in a later notice that repeats the earlier rows. Until 2026-12-29 equal amounts by different people
counted once as well, read as a group reporting one trade. KAP's shareholder tables say otherwise: the three Kiler
brothers hold 29% of KLRHO each, both Akınal brothers 35.57% of KOPOL and both Özbıyık brothers 8.79% of ERBOS, so each
had bought. Only filers who say they act together ("birlikte hareket eden", TKFEN) give one table for the group.
"""
import re

JOINT = re.compile(r'birlikte\s+hareket', re.I)
INNER = ('by', 'pub', 'start', 'acct', 'joint')   # needed only here


def filer_of(item):
    """Who traded: the insider, or the company a company notice comes from or names; '' when the text does not say."""
    if item.get('who'):
        return item['who']
    if item.get('targets'):
        return item['codes'][0]
    named = re.match(r'(.{4,80}?(?:A\.\s?Ş\.|Fonu)) olarak\b', item.get('text') or '')
    return named[1] if named else ''


def clean(rows):
    """The rows of one notice without repeats and without the previous notice's row left in the form (IZMDC 2026-12-08:
    127,303 shares and, with the same shares after, the 700,000 of the day before): of two rows of a day that end at the
    same number of shares, the one that does not add up goes. A row that adds up is never dropped."""
    unique = [r for i, r in enumerate(rows) if r not in rows[:i]]

    def fits(r):
        return None not in (r.get('start'), r.get('end')) and abs(r['start'] + (r['buy'] or 0) - (r['sell'] or 0) - r['end']) <= 1
    return [r for r in unique if fits(r) or r.get('end') is None or
            not any(q is not r and q['date'] == r['date'] and q.get('end') == r['end'] and fits(q) for q in unique)]


def entries(item):
    """The trades of one notice, with what dedupe() needs."""
    who = item.get('who') or ''
    return [{'date': r['date'], 'by': filer_of(item), 'pub': item.get('published'), 'start': r.get('start'), 'buy': r['buy'], 'sell': r['sell'],
             'startPct': r.get('startPct'), 'endPct': r.get('endPct'), 'who': who, 'role': item.get('role') or '', 'price': item.get('price'),
             'range': item.get('priceRange'), 'url': item['url'], 'off': item.get('offExchange', False), 'text': (item.get('text') or '')[:300],
             # whose holding the row is: '' for a company's notice about a trade in its own shares (it names no filer)
             'acct': ' '.join(who.casefold().split()) or (item['codes'][0] if item.get('targets') else ''),
             'joint': bool(item.get('joint') or JOINT.search(item.get('text') or ''))} for r in clean(item['rows'])]


def dedupe(trades):
    """One row per trade.

    Insider filings are keyed by filer, day, amounts and shares before/after; a company filing is dropped when an insider
    filed the same day and amounts. A row covers a filer's whole day, so of two notices by one filer about one day, from
    the same holding or of the same amounts, the later one is the correction (AZTEK 2026-11-30: "168.053 TL eksik
    bildirilmiştir"; both counted before 2026-12-29).
    """
    newest = {}
    trades = list(trades)
    for x in trades:
        if x.get('by'):
            newest[(x['by'], x['date'])] = max(newest.get((x['by'], x['date'])) or ('',), (x.get('pub') or '', x['url']))

    def replaced(x):
        last = newest.get((x.get('by'), x['date']))
        if not x.get('by') or (x.get('pub') or '', x['url']) >= last:
            return False
        return any(y['url'] == last[1] and y['date'] == x['date'] and ((x.get('start') if x.get('start') is not None else x.get('startPct')) ==
                   (y.get('start') if y.get('start') is not None else y.get('startPct')) or (x['buy'], x['sell']) == (y['buy'], y['sell'])) for y in trades)
    trades = [x for x in trades if not replaced(x)]
    unique, seen = {}, set()
    for x in sorted(trades, key=lambda x: not x['who']):
        acct = '' if x.get('joint') else x.get('acct', '')
        if x['who']:
            unique.setdefault((acct, x['date'], x['buy'], x['sell'], x.get('startPct'), x.get('endPct')), x)
            seen.add((x['date'], x['buy'], x['sell']))
        elif (x['date'], x['buy'], x['sell']) not in seen:
            unique.setdefault((acct, x['date'], x['buy'], x['sell'], None, x.get('endPct')), x)
    # a company that traded another company's shares is shown by its code
    return [{**{k: v for k, v in x.items() if k not in INNER}, 'who': x['who'] or x.get('acct', '')} for x in unique.values()]


def by_code(items):
    """{code: trades}, each trade once. Notices of an issuer with several share codes go under the first."""
    out = {}
    for item in items:
        for code in item.get('targets') or item['codes'][:1]:
            out.setdefault(code, []).extend(entries(item))
    return {code: dedupe(rows) for code, rows in out.items()}
