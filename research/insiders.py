"""Off-exchange share purchases by controlling shareholders and companies.

After SPK closed 131 investment funds in September 2026, liquidating funds
have been selling their holdings, and controlling shareholders or the
companies themselves have been buying those shares outside the exchange
("borsa dışında"). This collects such notices from KAP into
data/fund-transfers.json.

Sources (KAP disclosure search, the endpoint behind KAP's "Bildirim Sorgu"):
- "Pay Alım Satım Bildirimi" (insider trades): every notice is opened, since
  the off-exchange detail is only in the text;
- "Payların Geri Alınmasına İlişkin Bildirim": every notice is opened too,
  because daily buyback notices sometimes report a fund purchase in the text;
- "Özel Durum Açıklaması (Genel)": every notice is opened as well; many name
  only "pay devri" or "hakim ortak" in the summary.
- "Fon Kurucusu Tarafından Yapılan Pay Alım Satım Bildirimi": the fund side.

A notice is kept when its Turkish explanation mentions an off-exchange trade
or a liquidating fund. Amounts, prices and shares are read from the text with
conservative patterns and stay null when absent; the excerpt is always kept so
readers can check.
"""
import argparse
import html
import json
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import contract
import trustees
from netread import read_all

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'fund-transfers.json'
SEARCH = 'https://www.kap.org.tr/tr/api/disclosure/members/byCriteria'
NOTICE = 'https://www.kap.org.tr/tr/Bildirim/{}'
HEADERS = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'Referer': 'https://www.kap.org.tr/tr/bildirim-sorgu'}
ISTANBUL = timezone(timedelta(hours=3))
INSIDER = '8aca490d50286f620150287614ae005c'      # Pay Alım Satım Bildirimi
FOUNDER = '4028328ca0b8418601a16798b5613c29'      # Fon Kurucusu Tarafından Yapılan Pay Alım Satım Bildirimi
GENERAL = 'srp2205201501'                         # Özel Durum Açıklaması
BUYBACK = '4028328d6233239a01629b43e4694fae'      # Payların Geri Alınmasına İlişkin Bildirim
SUMMARY = re.compile(r'tasfiye|borsa\s*dış|yatırım\s*fon|fon(?:lar)?(?:ın|ı)?(?:dan|ndan)\b|portföy', re.I)
RELEVANT = re.compile(r'borsa\s*dışı|borsa\s+istanbul\s*\'?(?:da)?\s*dışında|tasfiye|virman|7596\s*sayılı|özel\s+işlem\s+bildirimi|özel\s+emir|toptan\s+satış|TMSF|tasarruf\s+mevduatı\s+sigorta\s+fonu', re.I)


def subjects_named(pattern, page=None):
    """Subject identifiers whose title matches the pattern, read from KAP's query page."""
    if page is None:
        with urlopen(Request('https://www.kap.org.tr/tr/bildirim-sorgu', headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r:
            page = r.read().decode('utf-8', 'replace')
    found = re.findall(r'\\"subject\\":\\"([^"\\]+)\\",\\"subjectOid\\":\\"([0-9A-Za-z]+)\\"', page)
    return list(dict.fromkeys(oid for name, oid in found if re.fullmatch(pattern, name.strip())))


def general_subjects():
    """The general material-event subject, and the answers to press reports. KAP renamed it on 2026-12-22 ("Özel Durum Açıklaması (Genel)" before), and
    looking the old title up skipped every such notice without a word: hence both titles, and the known id."""
    return subjects_named(r'Özel Durum Açıklaması(?:\s*\(Genel\))?|Haber ve Söylentilere İlişkin Açıklama') or [GENERAL]


def search(subjects, start, end):
    body = {'fromDate': start, 'toDate': end, 'memberType': 'IGS', 'mkkMemberOidList': [], 'inactiveMkkMemberOidList': [],
            'disclosureClass': '', 'subjectList': subjects, 'isLate': '', 'mainSector': '', 'sector': '', 'subSector': '',
            'marketOid': '', 'index': '', 'bdkReview': '', 'bdkMemberOidList': [], 'year': '', 'term': '', 'ruleType': '',
            'period': '', 'fromSrc': False, 'srcCategory': '', 'disclosureIndexList': []}
    request = Request(SEARCH, data=json.dumps(body).encode(), headers={**HEADERS, 'Content-Type': 'application/json'})
    with urlopen(request, timeout=120) as response:
        rows = json.load(response)
    # KAP returns at most 2,000 notices: a full answer is a cut one, so ask for each half of the period.
    first, last = datetime.fromisoformat(start), datetime.fromisoformat(end)
    if len(rows) >= LIMIT and first < last:
        middle = first + (last - first) // 2
        middle = datetime(middle.year, middle.month, middle.day)
        return search(subjects, start, middle.date().isoformat()) + search(subjects, (middle + timedelta(days=1)).date().isoformat(), end)
    return rows


def windows(days, step=5):
    today = datetime.now(ISTANBUL).date()
    start = today - timedelta(days=days)
    while start <= today:
        end = min(start + timedelta(days=step - 1), today)
        yield start.isoformat(), end.isoformat()
        start = end + timedelta(days=1)


LIMIT = 2000
CACHE = None


def page(index):
    """The notice page as plain text from its header on, or None if it cannot be read."""
    try:
        return page_text(index)
    except OSError:
        return None


def page_text(index):
    """As page(), but the last error is raised (an HTTPError carries KAP's answer in `code`)."""
    cached = CACHE / f'{index}.html' if CACHE else None
    if cached and cached.exists():
        raw = cached.read_text()
    else:
        for attempt in range(3):
            try:
                with urlopen(Request(NOTICE.format(index), headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
                    raw = read_all(r, 60).decode('utf-8', 'replace')
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))
        if cached:
            cached.write_text(raw)
    text = raw.replace('\\u003c', '<').replace('\\u003e', '>').replace('\\u0026', '&').replace('\\"', '"').replace('\\n', ' ')
    text = ' '.join(html.unescape(html.unescape(re.sub(r'<[^>]+>', ' ', text))).replace('\xa0', ' ').split())
    # Skip the site menu (it contains "Tasfiye Olmuş Fonlar") and the notice header.
    head = text.find('Gönderim Tarihi')
    return (text[head:] if head >= 0 else text).replace('Tasfiye Olmuş Fonlar', '')


ENGLISH = re.compile(r'\b(?:Pursuant|As (?:publicly )?(?:announced|disclosed)|With reference to|In accordance|Within the scope|This statement|We hereby|Hereby|Our Company|Shares Transaction|Additional Explanations)\b')
BLOCK = 'oda_ExplanationTextBlock|'


def section(text, marker=BLOCK):
    """The Turkish text of a form's explanation section, or None when the form has no such section."""
    at = text.find(marker)
    if at < 0:
        return None
    body = trustees.prose(text[at + len(marker):at + len(marker) + 6000])
    cut = ENGLISH.search(body)
    return (body[:cut.start()] if cut else body).strip()


def explained(index):
    return section(page(index) or '') or ''


def relevant(text):
    """The explanation when it is about an off-exchange trade or a liquidation, else ''."""
    # Prefer the form's explanation section; a form without one: the sentence around the first mention. A general
    # notice has the section, so its company header ("... Toptan Satış Mağazaları A.Ş.") is never read as the text.
    for marker in (BLOCK, 'Ek Açıklamalar'):
        body = section(text, marker)
        if body and RELEVANT.search(body[:2000]):
            return body[:3000]
    if BLOCK in text:
        return ''
    text = trustees.prose(text)
    hit = RELEVANT.search(text)
    if not hit:
        return ''
    start = text.rfind('. ', max(0, hit.start() - 500), hit.start())
    body = text[start + 2 if start >= 0 else hit.start():][:1500]
    cut = ENGLISH.search(body)
    return (body[:cut.start()] if cut else body).strip()


def read(index):
    """(explanation or None if unreadable, trustee status) of a notice; one download."""
    text = page(index)
    return (None, None) if text is None else (relevant(text), trustees.status(section(text) or ''))


def number(text):
    text = text.strip()
    if ',' in text:
        text = text.replace('.', '').replace(',', '.')
    elif text.count('.') >= 1 and re.fullmatch(r'\d{1,3}(?:\.\d{3})+', text):
        text = text.replace('.', '')
    try:
        return float(text)
    except ValueError:
        return None


PURCHASE = re.compile(r'virman|borsa\s*dışı\w*\s+(?:yoluyla|olarak|işlem)|borsa\s+İstanbul\s+dışında|geri\s+alın\w*|geri\s+alım\w*\s+gerçekleş|satın\s+alın\w*|devral\w*|özel\s+işlem\s+bildirimi|(?:tarafımızdan|şirketimizce|şirketimiz\s+tarafından)[\s\S]{0,120}?(?:pay|hisse|lot)\w*[\s\S]{0,80}?alın\w*|(?:pay|hisse|lot)\w*[\s\S]{0,120}?(?:tarafımızdan|şirketimizce)[\s\S]{0,80}?alın\w*', re.I)


# The funds SPK closed, or TMSF. The winding up of a subsidiary ("tasfiye" alone; Koza Ltd., Vesit) is another matter.
FUNDISH = re.compile(r'\bfon(?!ksiyon)|TMSF|tasarruf\s+mevduatı|7596|tedrici\s+tasfiye', re.I)
# A finished trade. A board's decision to buy ("alınmasına karar verilmiştir") or a programme's ceiling is not one.
DONE = re.compile(r'(?:satın|geri)\s+al(?:ın)?mış(?:tır|\s+olup)|devral(?:ın)?mış(?:tır|\s+olup)|hesab\w+\s+aktarılmıştır'
                  r'|(?:alım|alış|işlem|devir)\w*[\s\S]{0,160}?gerçekleş(?:tir(?:il)?)?miş(?:tir|\s+olup)', re.I)
TAKEN = re.compile(r'([0-9]{1,3}(?:\.[0-9]{3})+(?:,[0-9]+)?)\s*TL\s+nominal\s+değerli\s+pay\s+devral', re.I)
ROSE = re.compile(r'\(%\s*([0-9]+(?:,[0-9]+)?)\)[^()%]{0,80}?\(%\s*([0-9]+(?:,[0-9]+)?)\)')     # "... TL'den (%47,64) ... TL'ye (%50,37)"
TENDER = re.compile(r'zorunlu\s+pay\s+alım\s+teklif', re.I)


def details(text):
    purchase = PURCHASE.search(text) and FUNDISH.search(text) and DONE.search(text) and not TENDER.search(text)
    out = {'kind': 'purchase' if purchase else 'statement'}
    if m := re.search(r'pay\s+başına\s+([0-9][0-9.]*(?:,[0-9]+)?)\s*TL', text, re.I):
        out['price'] = number(m.group(1))
    if 'price' in out:
        pass
    elif m := re.search(r'([0-9][0-9.]*(?:,[0-9]+)?)\s*TL[^.]{0,60}?(?:fiyat|kapanış)', text, re.I) or \
            re.search(r'(?:fiyat|kapanış)\w*[^0-9.]{0,50}([0-9][0-9.]*(?:,[0-9]+)?)\s*TL', text, re.I):
        out['price'] = number(m.group(1))
    if m := re.search(r'bedel\w*\s+([0-9][0-9.]*(?:,[0-9]+)?)\s*(?:,-)?\s*-?\s*TL', text, re.I) or \
            re.search(r'toplam\s+([0-9][0-9.]*(?:,[0-9]+)?)\s*TL\s*(?:bedel|tutar|karşılığ)', text, re.I) or \
            re.search(r'([0-9][0-9.]*(?:,[0-9]+)?)\s*TL\s*(?:bedelle|bedel karşılığında|tutarında)', text, re.I):
        out['amount'] = number(m.group(1))
    if m := re.search(r'([0-9]{1,3}(?:\.[0-9]{3})+(?:,[0-9]+)?|[0-9]{4,}(?:,[0-9]+)?)\s*(?:adet|lot)', text, re.I):
        out['shares'] = number(m.group(1))
    elif m := re.search(r'([0-9]{1,3}(?:\.[0-9]{3})+(?:,[0-9]+)?)\s*TL\s*nominal|nominal\s+(?:değeri\s+)?([0-9]{1,3}(?:\.[0-9]{3})+(?:,[0-9]+)?)\s*TL', text, re.I):
        # Nominal value in TL; BIST shares have a 1 TL nominal value.
        out['shares'] = number(m.group(1) or m.group(2))
    if len(taken := TAKEN.findall(text)) > 1:      # several buyers in one notice: all of what the fund handed over
        out['shares'] = round(sum(map(number, taken)), 2)
    if rose := ROSE.findall(text):
        if len(rose) == 1:                        # the share after the trade; with several holders there is no single one
            out['ratio'] = number(rose[0][1])
    elif m := re.search(r'sermaye\w*[^%]{0,60}?%\s*([0-9]+(?:,[0-9]+)?)', text, re.I):
        value = number(m.group(1))
        if value is not None and 0 < value <= 100:
            out['ratio'] = value
    if 'amount' not in out and out.get('price') and out.get('shares'):
        # Price x shares, both read from the same notice; marked as calculated.
        out['amount'], out['amountCalc'] = round(out['price'] * out['shares'], 2), True
    out['buyer'] = 'company' if re.search(r'Şirketimiz tarafından geri alın|geri al(ın|ım)', text, re.I) else 'holder'
    out['side'] = 'sell' if re.search(r'sat(ış|ılmış|tı)\b', text, re.I) and not re.search(r'satın al|alın|alım', text, re.I) else 'buy'
    out['fund'] = bool(re.search(r'tasfiye|fon', text, re.I))
    out['offExchange'] = bool(re.search(r'borsa\s*dışı', text, re.I))
    return out


def fold(name):
    name = unicodedata.normalize('NFKD', name.replace('İ', 'I').replace('ı', 'i').upper())
    return re.sub(r'[^A-Z0-9]', '', ''.join(ch for ch in name if not unicodedata.combining(ch)))


NAMES = {}


def stamp(text):
    m = re.fullmatch(r'(\d{2})\.(\d{2})\.(\d{4}) (\d{2}:\d{2}):\d{2}', str(text or ''))
    return f'{m[3]}-{m[2]}-{m[1]}T{m[4]}' if m else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=35)
    parser.add_argument('--cache', type=Path, help='Keep downloaded notice pages here')
    args = parser.parse_args()
    global CACHE
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)
        CACHE = args.cache
    universe = json.loads((DATA / 'kap-universe.json').read_text())['companies']
    known = {c for i in universe for c in i['codes']}
    for issuer in universe:
        NAMES[re.sub(r'AS$', '', fold(issuer['name']))] = issuer['codes']
    # Listed codes priced by İş Yatırım but missing from the KAP segment list (e.g. new listings).
    latest = DATA / 'market-latest.json'
    if latest.exists():
        known |= {c['code'] for c in json.loads(latest.read_text())['companies']}
    old = json.loads(OUT.read_text()) if OUT.exists() else {'items': {}, 'checked': []}
    items, checked = old['items'], set(old.get('checked', []))
    # A stored text that is page script, not prose, came from an older reader: read the notice again.
    for index in [i for i, x in items.items() if trustees.prose(x.get('text') or '') != (x.get('text') or '').strip()]:
        del items[index]
        checked.discard(index)
    general = general_subjects()
    candidates, seen = {}, 0
    for start, end in windows(args.days):
        for subjects, filtered in (([INSIDER], False), ([BUYBACK], False), ([FOUNDER], False), (general, False)):
            answer = search(subjects, start, end)
            seen += len(answer) if subjects is general else 0
            for row in answer:
                index = str(row.get('disclosureIndex') or '')
                # Notices filed by a person or fund carry the company in relatedStocks.
                listed = str(row.get('stockCodes') or '') or str(row.get('relatedStocks') or '')
                codes = [c.strip() for c in listed.split(',') if c.strip() in known]
                if not index.isdigit() or not codes or index in checked:
                    continue
                if filtered and not SUMMARY.search(str(row.get('summary') or '')):
                    continue
                candidates[index] = {'codes': codes, 'date': stamp(row.get('publishDate')), 'subject': row.get('subject'),
                                     'summary': ' '.join(str(row.get('summary') or '').split())[:200]}
            time.sleep(0.5)
    if args.days >= 7 and not seen:
        raise SystemExit('KAP bir haftada hiç genel açıklama vermedi: bildirim konusu değişmiş olabilir')
    todo = [i for i in candidates if candidates[i]['date']]
    with ThreadPoolExecutor(max_workers=4) as pool:
        texts = dict(zip(todo, pool.map(read, todo)))
    kept, named = 0, {}
    for index in todo:
        text, state = texts[index]
        if state:
            named[index] = {**{k: candidates[index][k] for k in ('codes', 'date', 'summary')}, 'status': state, 'url': NOTICE.format(index)}
        if text is None:
            continue
        checked.add(index)
        if not RELEVANT.search(text) or not FUNDISH.search(text):
            continue
        item = {**candidates[index], **details(text), 'text': text[:1200], 'url': NOTICE.format(index)}
        # A notice filed by a parent about another listed company's shares.
        # Only a company whose shares ("... paylarında / paylarının") the notice is about.
        folded = fold(text)
        others = sorted({c for key, codes in NAMES.items() if len(key) > 12
                         and re.search(re.escape(key) + r'(?:AS)?.{0,25}?PAY(?:LAR)?(?:IN|I)', folded)
                         for c in codes} - set(item['codes']))
        if others:
            item['targets'] = others
        items[index] = item
        kept += 1
    trustees.save(named)
    cutoff = (datetime.now(ISTANBUL) - timedelta(days=365)).strftime('%Y-%m-%d')
    items = {k: v for k, v in items.items() if v['date'] >= cutoff}
    meta = contract.store_envelope('BIST', items.values(), 'date', sources=['KAP bildirimleri (borsa dışı alımlar)'], methodology='fund-transfers@2', coverage={'checked': len(checked)}, limitations=['Fiyat, adet ve oran bildirim metninden okunur; metinde yoksa boştur.'])
    OUT.write_text(json.dumps({**meta, 'source': SEARCH, 'since': (datetime.now(ISTANBUL) - timedelta(days=args.days)).strftime('%Y-%m-%d')
                               if not old.get('since') else old['since'],
                               'items': dict(sorted(items.items())), 'checked': sorted(checked, key=int)[-5000:]},
                              ensure_ascii=False, indent=1) + '\n')
    print(f'{len(todo)} bildirim açıldı · {kept} yeni borsa dışı / fon işlemi · toplam {len(items)} · {len(named)} kayyım bildirimi')


if __name__ == '__main__':
    main()
