"""The few computed findings an AI text is written from, and the check of the text's figures against them.

Until 2026-12-29 the model got every statement line of eight periods (about 10,000 characters) and answered with a list of
some 100 figures. It now gets about ten finished sentences: the amount in the unit a reader uses, and the change already
worked out in one purchasing power (statement_basis.py). It has nothing to calculate, so every figure it writes must be here.
Prices and multiples are left out: they move daily and stand at the top of the page.
"""
import re

import statement_basis

UNITS = ((1e6, 'trilyon', 2), (1e3, 'milyar', 1), (1, 'milyon', 1))   # stored amounts are in million TL
SCALE = {name: size for size, name, _ in UNITS}


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def tr(v, digits):
    return f'{abs(v):,.{digits}f}'.replace(',', '_').replace('.', ',').replace('_', '.')


def amount(v):
    """2583379.0 -> '2,58 trilyon TL'. The sign is said in words by the sentence around it."""
    if abs(v) < 0.05:
        return 'yok denecek kadar az'
    size, name, digits = next((u for u in UNITS if round(abs(v) / u[0], u[2]) >= 1), UNITS[-1])
    return f'{tr(v / size, digits)} {name} TL'


def period(p):
    year, month = p.split('/')
    return f'{year} yılı' if month == '12' else f'{year} ilk {month} ay'


def change(new, old):
    """How a positive figure moved, in words; None when either is missing or not above zero (no percentage there)."""
    if not num(new) or not num(old) or old <= 0 or new <= 0:
        return None
    ratio = new / old
    if abs(ratio - 1) < 0.01:
        return 'yaklaşık aynı kaldı'
    if ratio < 0.005:
        return 'neredeyse sıfıra indi'
    if ratio >= 20:                      # a tiny base: the multiple says nothing
        return 'çok düşük bir düzeyden yükseldi'
    if ratio >= 2:
        return f'{tr(ratio, 1)} katına çıktı'
    return f'%{tr((ratio - 1) * 100, 1)} {"arttı" if ratio > 1 else "azaldı"}'


def facts(h):
    """Sentences about the newest period of a company's full statement history (site.py `_detail`.h)."""
    P, last, mode = h['p'], h['p'][-1], h.get('m')
    ks = h.get('k') or [None] * len(P)
    year_ago = statement_basis.year_before(last)
    ends = [p for p in P if p.endswith('/12') and p < last]

    def get(field, p=last):
        if p not in P:
            return None
        i = P.index(p)
        v = (h['v'].get(field) or [None] * len(P))[i]
        if not num(v) or p != last and not ks[i]:        # an earlier period of unknown purchasing power is not compared
            return None
        return v * ks[i] if ks[i] else v

    def net_debt(p):
        a, b, cash = (get(f, p) for f in ('shortDebt', 'longDebt', 'cash'))
        return None if None in (a, b, cash) else a + b - cash - (get('shortInvestments', p) or 0)

    out = [f'Dönem: {period(last)}. Kıyas: {period(year_ago)}.' if get('assets', year_ago) is not None or get('netIncome', year_ago) is not None else f'Dönem: {period(last)}.',
           {'tms29': 'Tutarlar bugünkü parayla; artış ve azalışlar enflasyondan arındırılmıştır (reel).',
            'nominal': 'Tutarlar nominaldir; artışların bir bölümü yalnızca enflasyondur.'}.get(mode, 'Dönemlerin parası kıyaslanamıyor; büyüme oranı yok.')]

    def flow(field, name, minus=None):
        now, before = get(field), get(field, year_ago)
        if now is None:
            return
        moved = change(now, before)
        said = lambda v: f'{minus if minus and v < 0 else name} {amount(v)}'
        text = said(now)
        if moved:
            text += f'; geçen yılın aynı dönemine göre {moved}'
        elif before is not None and minus:                 # a loss on either side: both amounts, no percentage
            text += f'; geçen yılın aynı döneminde {said(before)[0].lower()}{said(before)[1:]}'
        out.append(text + '.')

    operating = 'coreOperating' if get('coreOperating') is not None else 'operating'
    for field, name, minus in (('revenue', 'Hasılat', None), ('netInterest', 'Net faiz geliri', 'Net faiz gideri'), ('netFees', 'Net ücret ve komisyon geliri', None),
                               *(((operating, 'Ana işin faaliyet kârı', 'Ana işin faaliyet zararı'),) if h['g'] == 'XI_29' else ()),
                               *((('pretax', 'Vergi öncesi kâr', 'Vergi öncesi zarar'),) if h['g'] == 'XI_29' else ()),
                               ('netIncome', 'Net kâr', 'Net zarar')):
        if field == 'revenue' and get(field) == 0:
            out.append('Bu dönemde hasılat yok.')
            continue
        flow(field, name, minus)
    if h['g'] == 'XI_29':
        def margin(p):
            sales, profit = get('revenue', p), get(operating, p)
            return None if None in (sales, profit) or sales <= 0 or abs(profit) > sales else profit / sales * 100
        now, before = margin(last), margin(year_ago)
        if now is not None:
            say = lambda m: f'%{tr(m, 1)}' if m >= 0 else f'eksi %{tr(m, 1)}'
            out.append(f'Faaliyet kâr marjı {say(now)}' + (f'; geçen yılın aynı döneminde {say(before)}.' if before is not None else '.'))
    if len(ends) > 1 and not last.endswith('/12') and int(ends[-1][:4]) - 1 == int(ends[-2][:4]):
        new, old = (get('netIncome', p) for p in (ends[-1], ends[-2]))
        parts = [f'{name} {moved}' for f, name in (('revenue', 'hasılat'), ('netIncome', 'net kâr')) if (moved := change(get(f, ends[-1]), get(f, ends[-2])))]
        if None not in (new, old) and new * old < 0:
            parts.append('zarardan kâra geçildi' if new > 0 else 'kârdan zarara geçildi')
        if parts:
            out.append(f'{period(ends[-1])}nın tamamında önceki yıla göre {", ".join(parts)}.')
    if h['g'] == 'XI_29':
        debt = net_debt(last)
        if debt is not None:
            side = lambda d: 'net borç' if d > 0 else 'net nakit'
            text = f'{side(debt).capitalize()} {amount(debt)}' + (' (borçtan fazla nakit ve finansal yatırım var)' if debt <= 0 else '')
            before = net_debt(ends[-1]) if ends else None
            moved = change(abs(debt), abs(before)) if before is not None and debt * before > 0 else None    # given ready: a model that wants it works it out itself
            out.append(text + (f'; {period(ends[-1])} sonunda {side(before)} {amount(before)}{f" ({moved})" if moved else ""}.' if before is not None else '.')
                       + ('' if num(get('shortInvestments')) else ' Kısa vadeli finansal yatırımlar bilinmiyor.'))
        cash_in, cash_before = get('fcf'), get('fcf', year_ago)
        if cash_in is not None:
            moved = change(cash_in, cash_before) if cash_before is not None and min(cash_in, cash_before) > 0 else None
            say = lambda v: amount(v) if abs(v) < 0.05 else f'{"artı" if v >= 0 else "eksi"} {amount(v)}'
            out.append(f'Serbest nakit akışı {say(cash_in)}' + (f'; geçen yılın aynı döneminde {say(cash_before)}{f" ({moved})" if moved else ""}.' if cash_before is not None else '.'))
        now, due = get('currentAssets'), get('currentLiabilities')
        if now is not None and due and due > 0:
            out.append(f'Dönen varlıklar, bir yıl içinde ödenecek yükümlülüklerin {tr(now / due, 2 if now < 10 * due else 0)} katı' + ('; tamamını karşılamıyor.' if now / due < 0.995 else '.'))
    else:
        for field, name in (('loans', 'Krediler'), ('deposits', 'Mevduat')):
            now, before = get(field), get(field, ends[-1]) if ends else None
            moved = change(now, before)
            if now is not None:
                out.append(f'{name} {amount(now)}' + (f'; {period(ends[-1])} sonuna göre {moved}.' if moved else '.'))
    equity, assets = get('equity'), get('assets')
    if equity is not None and equity <= 0:
        out.append('Özkaynak eksi: yükümlülükler varlıkları aşıyor.')
    elif equity is not None and assets:
        share = equity / assets * 100
        out.append('Varlıkların neredeyse tamamı özkaynakla karşılanıyor.' if share >= 99.5 else f'Varlıkların %{tr(share, 0)} kadarı özkaynakla karşılanıyor.')
    record = {'group': h['g'], 'periods': P, 'values': h['v'], 'k': ks}
    if statement_basis.profit_source(record) == 'other':
        out.append('Son 12 ayın kârı büyük ölçüde ana işten gelmiyor; yatırım, iştirak, parasal kazanç ya da vergi geliri payı büyük ve tekrarlanmayabilir.')
    year, month = map(int, last.split('/'))
    ahead = f'{year}/{month + 3}' if month < 12 else f'{year + 1}/3'
    out.append(f'Sıradaki mali tablo: {period(ahead).replace(' yılı', ' yıl sonu')}.')
    return out + [f'Uyarı: {w}' for w in h.get('w') or []]


FIGURE = re.compile(r'(%\s?|yüzde\s)?(?<![\d.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)(?!\d)(?:\s*(trilyon|milyar|milyon|kat(?!k)))?(\s*(?:ay|yıl|çeyre|dönem|gün)\w*)?', re.I)


def figures(text):
    """[(as written, kind, value, decimals)] of a text; years, dates and "9 ay" are no figures. Amounts are in million TL."""
    found = []
    text = re.sub(r'\b\d{1,2}\.\d{1,2}\.(?:19|20)\d\d\b|\b(?:19|20)\d\d(?:/\d{1,2})?(?![\d.,]*\d)(?!\s*(?:milyar|milyon|trilyon))', ' ', text)
    for m in FIGURE.finditer(text):
        percent, raw, unit, span = m.groups()
        if span and not percent and not unit:
            continue
        dotted = re.fullmatch(r'\d{1,3}(\.\d{3})+', raw)
        clean = raw.replace('.', '').replace(',', '.') if ',' in raw or dotted else raw
        decimals = len(clean.split('.')[1]) if '.' in clean else 0
        unit = (unit or '').lower()
        kind = '%' if percent else 'kat' if unit == 'kat' else 'TL' if unit else ''
        found.append((m[0].strip(), kind, float(clean) * SCALE.get(unit, 1), 10 ** -decimals * SCALE.get(unit, 1)))
    return found


def strange(answer, given):
    """Figures of the answer that the findings do not hold. A finding may be rounded (%51,3 -> %51), not changed."""
    known = figures(given)
    fits = lambda kind, v, step: any((not kind or kind == k) and abs(v - x) <= max(step, s) * 0.5 + 1e-9 for _, k, x, s in known)
    return [w for w, kind, v, step in figures(answer) if not fits(kind, v, step)]


UP, DOWN = r'(?:art|yüksel|büyü|çoğal)', r'(?:azal|düş|geril|küçül|daral)'


def reversed_moves(answer, given):
    """Percentages said to have moved the other way than the finding ("%21,7 azaldı" written as a rise)."""
    said = {}
    for value, word in re.findall(r'%(\d+(?:,\d+)?) (arttı|azaldı)', given):
        for v in (value, str(round(float(value.replace(',', '.'))))):
            said.setdefault(v, set()).add(word)
    wrong = []
    for value, rest in re.findall(r'%\s?(\d+(?:,\d+)?)([^%.;\n]{0,30})', answer):
        move = re.search(rf'\b({UP}|{DOWN})', rest, re.I)
        if move and len(said.get(value, ())) == 1:
            up = bool(re.match(UP, move[1], re.I))
            if up != (said[value] == {'arttı'}):
                wrong.append(f'%{value}{rest[:move.end()]}')
    return wrong


def unfounded(answer, given):
    """Statements the findings do not support, as sentences for the reader. Found in the texts of 2026-12-30: real figures called
    nominal (SAHOL), a financing cost named as the cause while the profit before tax had grown (AEFES), "12,9 kat artırdı" for
    "12,9 katına çıktı" (KCHOL), a level given without its past said to have risen (BIMAS)."""
    out, lines = [], [s for s in re.split(r'(?<=[.!?;])\s+|\n+', answer) if s]
    real, nominal = 'enflasyondan arındırılmıştır' in given, 'Tutarlar nominaldir' in given
    if real and any(re.search(r'nominal|enflasyon', s, re.I) and not re.search(r'arındır|reel|düzelt', s, re.I) for s in lines):
        out.append('Rakamlar enflasyondan arındırılmış olduğu hâlde metin büyümeyi enflasyona bağlıyor ya da nominal diyor.')
    if nominal and any(re.search(r'\breel|arındırıl(?!ma)', s, re.I) and not re.search(r'değil', s, re.I) for s in lines):
        out.append('Rakamlar nominal olduğu hâlde metin reel diyor.')
    if any(re.search(r'finansman (?:gider|maliyet)|faiz gider', s, re.I) and not re.search(r'[ae]bil', s, re.I) for s in lines) and not re.search(r'finansman gider|faiz gider', given, re.I):
        out.append('Metin finansman giderini neden gösteriyor; hesaplanan bulgularda bu bilgi yok.')
    if re.search(r'EBITDA|FAVÖK', answer) and not re.search(r'EBITDA|FAVÖK', given):
        out.append('Metin FAVÖK oranından söz ediyor; hesaplanan bulgularda bu oran yok.')
    if re.search(r'\d kat (?:art|büyü|yüksel|fazla)', answer, re.I):
        out.append('Metin "katına çıktı" yerine "kat arttı" diyor; bu, artışı bir kat fazla gösterir.')
    share = re.search(r'Varlıkların (%\d+) kadarı özkaynakla', given)
    if share and re.search(share[1] + r"['’]\w+ (?:kadar )?(?:çık|yüksel|düş|geril|in[ed]|art|azal)", answer, re.I):
        out.append('Metin özkaynak payının değiştiğini söylüyor; bulgularda yalnızca bugünkü pay var.')
    if odd := sorted(set(re.findall(r'[^\W\d_a-zA-ZçğıöşüâîûÇĞİÖŞÜÂÎÛ]', answer))):
        out.append(f'Türkçede olmayan harf: {" ".join(odd)}.')
    return out
