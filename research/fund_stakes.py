"""What a fund founder's KAP notice says about its funds' stake in a company: the level, its direction, above 3% or not.

Since 2026-09-11 (SPK decision 54/1614) a founder tells KAP when its funds together reach 3% of a company or fall below it,
counted on the free float for funds traded on TEFAS and on the capital for the others. Until 2027-01-02 only the one template
of the first weeks was read: every later notice, the falls below 3% among them, was passed over, and the site's list
stayed as it was on 1 October. The wording is each founder's own. A notice that gives no clear level (the figures of some are
only in an attached file) is kept as unread: `above` is None, and the founder's older level no longer counts.
"""
import re

LIMIT = 3.0
SINCE = '2026-09-11'   # the 3% line; before it the lowest line was 5%
READER = 2           # notices read by an older one are read again
NUM = r'(\d{1,2}(?:[.,]\d+)?)'
PCT = rf'(?:%\s?{NUM}|{NUM}\s?%)'
# The regulation's own list of thresholds and its conditional clauses are not results.
THRESHOLDS = re.compile(r'(?:%\s?\d+\s*(?:,|veya|ve|ya\s+da)?\s*){3,}(?:[\'’‘]\s?\w+)?|%\s?\d+\s?[\'’‘]?\w*\s+ulaşması[^.]{0,80}?(?:düşmesi|çıkması)')
UP, DOWN = r'yüksel|çık|aşarak|aşmış|ulaş|arttı|artmış', r'düş|gerile|altına\s+in|azal|inmiş|inerek'
MOVE = re.compile(rf'(?:{PCT})\s?[\'’‘*]?\s?(?:den|dan|ten|tan)\s+(?:{PCT})')
LEVEL = re.compile(rf'(?:{PCT})\s?[\'’‘]?\s?(?:s[ıi]\)?)?\s?(?:n?[eaüi]|y[eaü]|üne|ına|ine)?\s*(?:\(\*\))?\s*(?:\([^)]{{0,40}}\)\s*)?(?:seviyesine|seviyesin\w*|sınırına|oranına|düzeyine)?\s*(?:\([^)]{{0,40}}\)\s*)?,?\s*'
                   rf'(?P<verb>{UP}|{DOWN}|olmuş|olduğu|d[ıiuü]r\b)', re.I)
ABOVE = re.compile(r'%\s?(?:3|5|10|15|20|25)\s?[\'’‘]?\s?\w{0,3}\s+(?:sınırın\w*\s+)?(?:üzerinde|üstünde|üzerine\s+çık|üstüne\s+çık)', re.I)
BELOW = re.compile(r'%\s?3\s?[\'’‘]?\s?\w{0,3}\s+(?:\w+\s+)?(?:sınırın\w*\s+|eşiğin\w*\s+)?altın(?:a\s+(?:in|düş)|da\s+olduğu)', re.I)
VOTES = re.compile(r'oy\s+hak\w*\s+(?:oranı\s+)?(?:ise\s+)?$', re.I)        # the share of the votes beside that of the capital (PARDUS, A1YEN)
RENEWED = re.compile(r'önceki\s+bildirimler\s+yeniden\s+değerlendirilmiş', re.I)
STATED = re.compile(rf'Oranı\s*\(%\)\s*:\s*%?\s?{NUM}')
TABLE = re.compile(rf'(?:Alış|Satış|Alım|Satım)\s+[\d.,]+\s+[\d.,]+\s+[\d.,]+\s+[\d.,]+\s+%?\s?{NUM}\s+[\d.,]+\s+%?\s?{NUM}(?![\d.,]*\d)', re.I)
ENGLISH = re.compile(rf'has\s+(exceeded|fallen\s+below)\s+the\s+\d+%\s+threshold,\s+reaching\s+{NUM}\s?%', re.I)


def value(*groups):
    return next((float(g.replace(',', '.')) for g in groups if g), None)


def tidy(text):
    """The explanation alone: without the form's table, the thresholds of the law, and the blanks some founders leave inside numbers."""
    at = text.find('oda_ExplanationTextBlock|')
    text = text[at + 25:] if at >= 0 else text
    text = re.split(r'Pay Alım Satım Bilgileri|\d+:\["\$"', text)[0]
    text = ' '.join(text.replace('\\t', ' ').split())
    text = re.sub(r'%\s+(\d)', r'%\1', re.sub(r'(\d) ([.,]) (\d)', r'\1\2\3', text))
    return THRESHOLDS.sub(' ', text)


def basis(text, at):
    """'float' or 'capital': which the figure at `at` is a share of, the nearer one named before it; None when neither is."""
    before = text[max(0, at - 260):at].lower()
    places = {'float': max(before.rfind('fiili dola'), before.rfind('fiili̇ dola')), 'capital': max(before.rfind('sermaye'), before.rfind('capital'))}
    best = max(places, key=places.get)
    return best if places[best] >= 0 else None


def turn(text, m):
    """The direction the verb gives; 'the 5% line passed downwards, reaching 3.09%' is a fall."""
    before = text[max(0, m.start() - 45):m.start()]
    if re.search(r'altına\s+(?:in|düş)', before, re.I):
        return -1
    if re.search(r'aşarak|(?:üstüne|üzerine)\s+çık', before, re.I):
        return 1
    return 1 if re.match(UP, m['verb'], re.I) else -1 if re.match(DOWN, m['verb'], re.I) else None


def stake(text):
    """{'pct', 'above', 'dir', 'base', 'from'} of a notice about one company, or None. text: tidy()."""
    if not re.search(r'fon', text, re.I):          # an insurer's or manager's own holding (QUICK in MHRGY)
        return None
    found = []
    for m in TABLE.finditer(text):
        before, after = value(m[1]), value(m[2])
        found.append((m.start(), after, (after > before) - (after < before) or None, 'float' if re.search('fiili dolaş', text, re.I) else None, before))
    for m in MOVE.finditer(text):
        before, after = value(m[1], m[2]), value(m[3], m[4])
        if not VOTES.search(text[max(0, m.start() - 40):m.start()]):
            found.append((m.start(), after, (after > before) - (after < before) or None, basis(text, m.start()), before))
    if not found:
        for m in LEVEL.finditer(text):
            pct = value(m[1], m[2])
            if pct == LIMIT and re.match(r'\s*sınır', text[m.end(2) if m[2] else m.end(1):], re.I):
                continue
            found.append((m.start(), pct, turn(text, m), basis(text, m.start()), None))
    if m := ENGLISH.search(text):
        found = [(m.start(), value(m[2]), 1 if m[1].lower() == 'exceeded' else -1, None, None)]
    if m := STATED.search(text):
        found = [(m.start(), value(m[1]), None, 'float', None)]
    above, below = ABOVE.search(text), BELOW.search(text)
    if found:
        # Two measures of one stake (MARMARA: 3.79% of the capital, 12.19% of the float): the float's, else the last.
        _, pct, way, base, start = found[-1]
        if base == 'capital' and (floats := [f for f in found if f[3] == 'float' and (f[4] is None) == (start is None)]):
            _, pct, way, base, start = floats[-1]
        base = base or next((f[3] for f in reversed(found) if f[3]), None)
        if below and pct >= LIMIT or above and not below and pct < LIMIT:
            return None                            # the sentence and the figure disagree
        return {'pct': pct, 'above': pct >= LIMIT, 'dir': way, 'base': base, 'from': start}
    if bool(above) != bool(below):
        crossed = re.search(r'çık', above[0], re.I) if above else re.search(r'\bin|düş', below[0], re.I)
        return {'pct': None, 'above': bool(above), 'dir': (1 if above else -1) if crossed else None, 'base': None, 'from': None}
    return None


def read(text, codes):
    """{code: stake} of a founder's notice; codes: the listed companies KAP's form names."""
    text = tidy(text)
    unread = {'pct': None, 'above': None, 'dir': None, 'base': None}
    if len(codes) == 1:
        return {codes[0]: stake(text) or unread}
    if RENEWED.search(text):                       # a founder's whole list anew (KATILIM 2026-11-30, now on the capital)
        return {code: {**unread, 'above': True, 'base': 'capital' if 'sermaye' in text else None, 'renews': True} for code in codes}
    # Several companies: a table of code and share, or the founder's list of everything above 3% on one day.
    out = {}
    for code in codes:
        m = re.search(rf'\b{code}\s+[\d.]+\s+%\s?{NUM}', text)
        if m:
            pct = value(m[1])
            out[code] = {'pct': pct, 'above': pct >= LIMIT, 'dir': None, 'base': basis(text, m.start())}
    if not out and ABOVE.search(text) and re.search(r'tespit\s+edilmiştir', text) and not BELOW.search(text):
        out = {code: {**unread, 'above': True} for code in codes}
    return {code: out.get(code, unread) for code in codes}


def mark(events):
    """Adds 'cross' to the notices that take a founder from below 3% to above it, and returns
    {code: [{'h', 'pct', 'd', 'base', 'u'}]}: the founders whose newest notice leaves them above 3%.

    A founder tells KAP of a fall below 3%, so its last level above it holds until then. A level under
    5% from before the 3% line does not: a fall in those days went untold."""
    state, out = {}, {}
    renewed = set()
    for e in sorted((e for e in events if e.get('kind') == 'funds3'), key=lambda e: (e.get('date') or '', e.get('url') or '')):
        above = e.get('above')
        if e.get('renews') and e.get('url') not in renewed:
            renewed.add(e.get('url'))
            state = {k: v for k, v in state.items() if k[0] != e.get('holder')}
        for code in e['codes']:
            old = state.get((e.get('holder'), code))
            was_below = e['from'] < LIMIT if e.get('from') is not None else not old[0] if old else (e.get('pct') or 0) < 5
            e['cross'] = bool(above and e.get('dir') == 1 and was_below)
            state[e.get('holder'), code] = (above, e)
    for (holder, code), (above, e) in state.items():
        if above and ((e.get('date') or '') >= SINCE or (e.get('pct') or 0) >= 5):
            out.setdefault(code, []).append({'h': holder, 'pct': e.get('pct'), 'd': (e.get('date') or '')[:10], 'base': e.get('base'), 'u': e.get('url')})
    for rows in out.values():
        rows.sort(key=lambda r: -(r['pct'] or 0))
    return out
