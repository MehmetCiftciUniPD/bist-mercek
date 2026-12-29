"""Share trades by controlling shareholders and executives, from KAP.

Reads every "Pay Alım Satım Bildirimi" filed by a listed company about its
insiders, and those that insiders file themselves through MKK (their details
are in a PDF attachment, read with pdftotext). Notices filed by fund managers
for their funds are left out. Keeps the form's transaction table: trade date, nominal bought, nominal sold,
holding at the start and end of the day and as a share of capital. Price and
amount are read from the explanation text when given. Output:
data/insider-trades.json. BIST shares have a 1 TL nominal value, so nominal
TL equals the number of shares.
"""
import argparse
import html
import importlib.util
import json
import re
import shutil
import subprocess
import time
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import contract
import insider_rows

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'insider-trades.json'
spec = importlib.util.spec_from_file_location('insiders', ROOT / 'research' / 'insiders.py')
ins = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ins)
NUM = r'-?[0-9][0-9.]*(?:,[0-9]+)?'
ROW = re.compile(rf'(\d{{2}}/\d{{2}}/\d{{4}}) ({NUM}) ({NUM}) ({NUM}) ({NUM}) ({NUM}) % ?({NUM}) % ?({NUM}) % ?({NUM}) % ?({NUM})')


def page_text(index):
    """Full text of a notice after its header (uses the insiders.py cache)."""
    text = ins.page(index)
    if text is None:
        raise OSError(f'KAP bildirimi okunamadı: {index}')
    return text


PLATFORM = 'KAMUYU AYDINLATMA PLATFORMU'
DOWNLOAD = 'https://www.kap.org.tr/tr/api/file/download/{}'
PDF_ROW = re.compile(rf'(\d{{2}}/\d{{2}}/\d{{4}})\s+({NUM})\s+({NUM})\s+({NUM})\s+({NUM})\s+({NUM})\s+({NUM})\s+({NUM})\s+({NUM})\s+({NUM})')


def pdf_rows(text):
    """Rows of the MKK table: date, buy, sell, net, [start, end nominal], 4 percentages.

    pdftotext often wraps the long start/end nominal amounts onto the lines
    above and below the date line ("438.888.758," / "15"), so the columns are
    read by position on the date line: the first two numbers are buy and sell,
    the last four are: share of capital at the start of the day, share of
    votes at the start, share of capital at the end, share of votes at the end. Start/end nominals are kept only when they are on the line.
    """
    rows = []
    for line in text.splitlines():
        m = re.match(r'\s*(\d{2}/\d{2}/\d{4})\s+(.*)', line)
        if not m:
            continue
        # A lone dash is an empty amount: left out, it moved the columns (ASTOR 2026-10-28: the net read as a sale).
        nums = re.findall(r'-?[0-9](?:[0-9.,]*[0-9])?', re.sub(r'(?<!\S)-(?!\S)', '0', m[2]))
        if len(nums) < 7:
            continue
        # Some filers write percentages with a decimal point ("36.680" = 36.68%).
        pcts = [float(x) if re.fullmatch(r'\d{1,3}\.\d{1,3}', x) and ins.number(x) > 100 else ins.number(x) for x in nums[-4:]]
        if None in pcts or not all(0 <= x <= 100 for x in pcts):
            continue
        d, mth, y = m[1].split('/')
        # Some write amounts the English way ("403,454" and "58,115,745" shares): read as 403.454 before 2026-12-29.
        english = any(re.fullmatch(r'-?\d{1,3}(?:,\d{3})+(?:\.\d+)?', x) for x in nums[:-4]) and not any(re.search(r'\.\d{3}(?:\.|,|$)', x) for x in nums[:-4])
        amount = (lambda x: float(x.replace(',', ''))) if english else ins.number
        row = {'date': f'{y}-{mth}-{d}', 'buy': amount(nums[0]), 'sell': amount(nums[1]),
               'start': None, 'end': None, 'startPct': pcts[0], 'endPct': pcts[2]}
        if len(nums) >= 9:
            row['start'], row['end'] = amount(nums[3]), amount(nums[4])
        if row['buy'] is None or row['sell'] is None:
            continue
        rows.append(row)
    return rows


FORM = 'Ad Soyad / Ticaret Ünvanı'   # the standard form of insiders and shareholders


def form_field(text, label):
    """The value of a field of the standard form. It stands on the label's own line: with an empty field the next label
    was read as the value (180 roles until 2026-12-29). A value of two lines leaves the label alone between them."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    for i, x in enumerate(lines):
        if x.startswith(label):
            rest = x[len(label):].strip()
            if rest.startswith(':'):
                return rest[1:].strip()
            first = lines[i - 1][1:].strip() if i and lines[i - 1].startswith(':') else ''
            return ' '.join(v for v in (first, rest or (lines[i + 1] if i + 1 < len(lines) and first and ':' not in lines[i + 1] else '')) if v)
    return ''


def pdf_notice(index):
    """Name, role, explanation and rows from an insider's own (MKK) notice."""
    if not shutil.which('pdftotext'):
        return None
    page = ins.CACHE / f'{index}.html' if ins.CACHE else None
    raw = page.read_text() if page and page.exists() else None
    if raw is None:
        with urlopen(Request(ins.NOTICE.format(index), headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
            raw = r.read().decode('utf-8', 'replace')
        if page:
            page.write_text(raw)
    obj = re.search(r'\\?"objId\\?":\\?"([0-9a-f]{32})', raw)
    if not obj:
        return None
    pdf = (ins.CACHE / f'{obj[1]}.pdf') if ins.CACHE else Path('/tmp') / f'{obj[1]}.pdf'
    if not pdf.exists():
        for attempt in range(3):
            try:
                with urlopen(Request(DOWNLOAD.format(obj[1]), headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
                    pdf.write_bytes(r.read())
                break
            except OSError as e:
                if getattr(e, 'code', None) == 429:
                    raise
                if attempt == 2:
                    return None
                time.sleep(2)
        if b'%PDF' not in pdf.read_bytes():   # an error page: read again next time
            pdf.unlink()
            return None
    try:
        text = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    if FORM not in text:   # an investment house's own form (Bank of America, Morgan Stanley, Helikon): a threshold notice, no insider
        return {'rows': [], 'who': '', 'role': '', 'text': ''}
    field = lambda label: form_field(text, label)
    rows = pdf_rows(text)
    explanation = re.search(r'Açıklama\s*:\s*([\s\S]*?)\n\s*Ad Soyad', text)
    note = ' '.join(explanation[1].split()) if explanation else ''
    out = {'rows': rows, 'who': field(FORM), 'role': field('Görevi'), 'text': note[:600]}
    out['offExchange'] = bool(re.search(r'borsa\s*dışı', note, re.I))
    if insider_rows.JOINT.search(note):   # one table for a group acting together; the stored text is cut at 600 characters
        out['joint'] = True
    return out


# A price has no sign: the dash of a range ("44,72-45,10 TL") was read as a minus until 2026-12-29 (86 notices), and with
# spaces around it the upper end was given as the price.
PRICE = r'(?<![\d.,/])\d[\d.]*(?:,\d+)?(?![\d/])'
RANGE = re.compile(rf'({PRICE})\s*(?:TL)?\s*(?:[-–—]|ile|ila)\s*({PRICE})\s*(?:TL)?[^.]{{0,25}}?(?:fiyat|TL)', re.I)
SINGLE = [re.compile(p, re.I) for p in (rf'ağırlıklı\s+ortalama\w*\s+(?:fiyat\w*\s+)?({PRICE})\s*TL', rf'({PRICE})\s*TL\s*(?:fiyat|ortalama)',
                                        rf'ortalama\w*\s+({PRICE})\s*TL', rf'pay\s+başına\s+({PRICE})\s*TL')]


def price_of(text):
    """{'price': x}, {'priceRange': [low, high]} when the notice gives a range, or {}."""
    if m := re.search(SINGLE[0], text):
        return {'price': ins.number(m[1])}
    if m := RANGE.search(text):
        low, high = sorted((ins.number(m[1]), ins.number(m[2])))
        return {'price': low} if low == high else {'priceRange': [low, high]}
    m = next((m for p in SINGLE if (m := p.search(text))), None)
    return {'price': ins.number(m[1])} if m else {}


REIT = 'GAYRIMENKULYATIRIMORTAKLIGI'


def targets_of(text, codes):
    """Listed companies whose shares the notice is about, other than the filer: named in full, as "… GYO", or by code."""
    folded, known = ins.fold(text), {c for v in ins.NAMES.values() for c in v}
    names = [(k, v) for k, v in ins.NAMES.items()] + [(k.split(REIT)[0] + 'GYO', v) for k, v in ins.NAMES.items() if REIT in k]
    found = {c for key, own in names if len(key) > (8 if key.endswith('GYO') else 12)
             and re.search(re.escape(key) + r'(?:AS)?.{0,25}?PAY', folded) for c in own}
    found |= {c for c in re.findall(r'\(([A-Z0-9]{4,6})\)\s*pay', text) if c in known}
    return sorted(found - set(codes))


def derive(item):
    """The fields read from the notice's words, again for stored items: a corrected rule reaches them without a download."""
    for k in ('price', 'priceRange', 'targets'):
        item.pop(k, None)
    if re.match(r':|Varsa Birlikte', item.get('role') or ''):   # the form's next field, read as the role until 2026-12-29
        item['role'] = ''
    item['rows'] = insider_rows.clean(item.get('rows') or [])
    item.update(price_of(item.get('text') or ''))
    if targets := targets_of(item.get('text') or '', item['codes']):
        item['targets'] = targets
    return item


def parse(text):
    rows, seen = [], set()
    for m in ROW.finditer(text):
        key = m.group(0)
        if key in seen:
            continue
        seen.add(key)
        d, mth, y = m[1].split('/')
        rows.append({'date': f'{y}-{mth}-{d}', 'buy': ins.number(m[2]), 'sell': ins.number(m[3]),
                     'start': ins.number(m[5]), 'end': ins.number(m[6]),
                     'startPct': ins.number(m[7]), 'endPct': ins.number(m[9])})
    explanation = ''
    at = text.find('oda_ExplanationTextBlock|')
    if at >= 0:
        body = text[at + len('oda_ExplanationTextBlock|'):at + 1500]
        cut = re.search(r'\b(?:Pursuant|Our (?:Company|shareholder)|The (?:Chairman|Board)|Mr\.|Ms\.|We hereby|This statement)\b|Pay Alım Satım Bilgileri', body)
        explanation = (body[:cut.start()] if cut else body).strip()
    out = {'rows': rows, 'text': explanation[:600]}
    if m := re.search(rf'({PRICE})\s*TL\s*(?:işlem\s+)?bedel', explanation, re.I):
        out['amount'] = ins.number(m.group(1))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=35)
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--reparse', action='store_true', help="Re-read the stored insiders' own (PDF) notices and the skipped ones")
    parser.add_argument('--offline', action='store_true', help='No download: only re-derive prices and target companies of the stored notices')
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--wait', type=float, default=0.2, help='Seconds between two notices of a worker')
    args = parser.parse_args()
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)
        ins.CACHE = args.cache
    known = {c for i in json.loads((DATA / 'kap-universe.json').read_text())['companies'] for c in i['codes']}
    old = json.loads(OUT.read_text()) if OUT.exists() else {'items': {}}
    items = old['items']
    todo = {}
    for start, end in ([] if args.offline else ins.windows(args.days)):
        for row in ins.search([ins.INSIDER], start, end):
            index = str(row.get('disclosureIndex') or '')
            own = str(row.get('kapTitle') or '') == PLATFORM
            listed = str(row.get('stockCodes') or '') or (str(row.get('relatedStocks') or '') if own else '')
            codes = [c.strip() for c in listed.split(',') if c.strip() in known]
            if index.isdigit() and codes and index not in items:
                todo[index] = {'codes': codes, 'published': ins.stamp(row.get('publishDate')), 'url': ins.NOTICE.format(index),
                               'filer': 'insider' if own else 'company'}
    for issuer in json.loads((DATA / 'kap-universe.json').read_text())['companies']:
        ins.NAMES[re.sub(r'AS$', '', ins.fold(issuer['name']))] = issuer['codes']
    if args.reparse:
        todo = {k: {f: v[f] for f in ('codes', 'published', 'url', 'filer')} for k, v in items.items() if v.get('filer') == 'insider'}
    # Notices read before that are no insider's trade (an investment house's form, a scan) are not downloaded again.
    noted = {} if args.reparse else dict(old.get('skipped', {}))
    indexes = sorted((k for k in todo if k not in noted), key=lambda k: todo[k]['published'] or '', reverse=True)   # newest first
    got, full = 0, []   # full: KAP's request limit: what has been read is kept, the rest waits for the next run

    def read(index):
        if full:
            return None
        time.sleep(args.wait)
        try:
            return pdf_notice(index) if todo[index]['filer'] == 'insider' else parse(page_text(index))
        except OSError as e:
            if getattr(e, 'code', None) == 429:
                full.append(index)
            return None
        except (TypeError, ValueError, AttributeError) as e:   # one odd notice (KRSTL 1698541) lost the whole run until 2026-12-29
            print(f'{index} okunamadı: {type(e).__name__} {e}')
            return None

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for index, parsed in zip(indexes, pool.map(read, indexes)):
            got += parsed is not None
            if parsed and parsed['rows']:
                items[index] = {**todo[index], **parsed}
            elif parsed and index not in items:
                noted[index] = todo[index]['published']
    if full:
        print('KAP istek sınırı doldu; kalan bildirimler sonraki çalışmada okunur.')
    items = {k: derive(v) for k, v in items.items()}
    cutoff = (datetime.now(timezone(timedelta(hours=3))) - timedelta(days=365)).strftime('%Y-%m-%d')
    items = {k: v for k, v in items.items() if (v.get('published') or '') >= cutoff}
    noted = {k: v for k, v in noted.items() if (v or '') >= cutoff}
    OUT.write_text(json.dumps({**contract.store_envelope('BIST', items.values(), 'published', sources=['KAP pay alım-satım bildirimleri'], methodology='insider-trades@2', limitations=['Son 365 günün bildirimleri; kayıtlar Eylül 2026\'da başladı.', 'Adet, fiyat ve oran bildirim tablosundan okunur; okunamayan alan boş kalır. Taranmış görüntüler, tablosu olmayan bildirimler ve yatırım kuruluşlarının (ör. Bank of America) kendi formuyla verdiği pay eşiği bildirimleri sayılmaz.']), 'source': ins.SEARCH, 'skipped': dict(sorted(noted.items())), 'items': dict(sorted(items.items()))}, ensure_ascii=False, indent=1) + '\n')
    print(f'{got}/{len(indexes)} bildirim okundu · toplam {len(items)} işlem bildirimi')


if __name__ == '__main__':
    main()
