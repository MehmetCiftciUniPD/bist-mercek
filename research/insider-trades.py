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
    ins.explanation(index)  # downloads into the cache when one is set
    cached = ins.CACHE / f'{index}.html' if ins.CACHE else None
    if cached and cached.exists():
        raw = cached.read_text()
    else:
        from urllib.request import Request, urlopen
        with urlopen(Request(ins.NOTICE.format(index), headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
            raw = r.read().decode('utf-8', 'replace')
    text = raw.replace('\\u003c', '<').replace('\\u003e', '>').replace('\\u0026', '&').replace('\\"', '"').replace('\\n', ' ')
    text = ' '.join(html.unescape(html.unescape(re.sub(r'<[^>]+>', ' ', text))).replace('\xa0', ' ').split())
    head = text.find('Gönderim Tarihi')
    return text[head:] if head >= 0 else text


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
        nums = re.findall(rf'-?{NUM}', m[2])
        if len(nums) < 7:
            continue
        # Some filers write percentages with a decimal point ("36.680" = 36.68%).
        pcts = [float(x) if re.fullmatch(r'\d{1,3}\.\d{1,3}', x) and ins.number(x) > 100 else ins.number(x) for x in nums[-4:]]
        if not all(0 <= x <= 100 for x in pcts):
            continue
        d, mth, y = m[1].split('/')
        row = {'date': f'{y}-{mth}-{d}', 'buy': ins.number(nums[0]), 'sell': ins.number(nums[1]),
               'start': None, 'end': None, 'startPct': pcts[0], 'endPct': pcts[2]}
        if len(nums) >= 9:
            row['start'], row['end'] = ins.number(nums[3]), ins.number(nums[4])
        rows.append(row)
    return rows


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
            except OSError:
                if attempt == 2:
                    return None
                time.sleep(2)
    try:
        text = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    field = lambda label: (re.search(label + r'\s*:\s*(.*)', text) or [None, ''])[1].strip()
    rows = pdf_rows(text)
    explanation = re.search(r'Açıklama\s*:\s*([\s\S]*?)\n\s*Ad Soyad', text)
    note = ' '.join(explanation[1].split()) if explanation else ''
    out = {'rows': rows, 'who': field('Ad Soyad / Ticaret Ünvanı'), 'role': field('Görevi'), 'text': note[:600]}
    if m := re.search(rf'({NUM})\s*TL\s*(?:fiyat|ortalama)|ortalama\w*\s+({NUM})\s*TL', note, re.I):
        out['price'] = ins.number(m.group(1) or m.group(2))
    out['offExchange'] = bool(re.search(r'borsa\s*dışı', note, re.I))
    return out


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
    if m := re.search(rf'ağırlıklı\s+ortalama\w*\s+(?:fiyat\w*\s+)?({NUM})\s*TL', explanation, re.I) or \
            re.search(rf'({NUM})\s*TL\s*(?:fiyat|ortalama)', explanation, re.I) or \
            re.search(rf'pay\s+başına\s+({NUM})\s*TL', explanation, re.I):
        out['price'] = ins.number(m.group(1))
    if m := re.search(rf'({NUM})\s*TL\s*(?:işlem\s+)?bedel', explanation, re.I):
        out['amount'] = ins.number(m.group(1))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=35)
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--reparse', action='store_true', help="Re-read the stored insiders' own (PDF) notices")
    args = parser.parse_args()
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)
        ins.CACHE = args.cache
    known = {c for i in json.loads((DATA / 'kap-universe.json').read_text())['companies'] for c in i['codes']}
    old = json.loads(OUT.read_text()) if OUT.exists() else {'items': {}}
    items = old['items']
    todo = {}
    for start, end in ins.windows(args.days):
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
    indexes = list(todo)

    def read(index):
        if todo[index]['filer'] == 'insider':
            return pdf_notice(index)
        return parse(page_text(index))

    with ThreadPoolExecutor(max_workers=4) as pool:
        for index, parsed in zip(indexes, pool.map(read, indexes)):
            if not parsed or not parsed['rows']:
                continue
            item = {**todo[index], **parsed}
            # A parent reporting trades in another listed company's shares.
            folded = ins.fold(parsed.get('text', ''))
            targets = sorted({c for key, codes in ins.NAMES.items() if len(key) > 12
                              and re.search(re.escape(key) + r'(?:AS)?.{0,25}?PAY', folded) for c in codes} - set(item['codes']))
            if targets:
                item['targets'] = targets
            items[index] = item
    cutoff = (datetime.now(timezone(timedelta(hours=3))) - timedelta(days=365)).strftime('%Y-%m-%d')
    items = {k: v for k, v in items.items() if (v.get('published') or '') >= cutoff}
    OUT.write_text(json.dumps({**contract.store_envelope('BIST', items.values(), 'published', sources=['KAP pay alım-satım bildirimleri'], methodology='insider-trades@1', limitations=['Son 365 günün bildirimleri; kayıtlar Eylül 2026\'da başladı.', 'Adet, fiyat ve oran bildirim tablosundan okunur; okunamayan alan boş kalır.']), 'source': ins.SEARCH, 'items': dict(sorted(items.items()))}, ensure_ascii=False, indent=1) + '\n')
    print(f'{len(indexes)} bildirim okundu · toplam {len(items)} işlem bildirimi')


if __name__ == '__main__':
    main()
