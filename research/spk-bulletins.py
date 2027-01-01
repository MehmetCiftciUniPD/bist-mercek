"""SPK weekly bulletins: criminal complaints, trading bans and fines per share.

Reads the bulletin PDFs listed on spk.gov.tr (one page per year; from the year of the newest stored bulletin on), takes the section
"SUÇ DUYURUSU, İDARİ PARA CEZASI İLE DİĞER YAPTIRIM VE TEDBİRLER", and for each
paragraph that names a listed share code in parentheses records the action
type (suç duyurusu / işlem yasağı / idari para cezası), the number of persons
listed under it and an excerpt. Output: data/spk-actions.json. Persons are
counted, never named on the site.
"""
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from datetime import datetime

import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'spk-actions.json'
INDEX = 'https://spk.gov.tr/spk-bultenleri/{}-yili-spk-bultenleri'
FIRST_YEAR = 2026
CACHE = Path('/tmp/mercek-spk')
TYPES = [(r'suç\s+duyuru', 'suç duyurusu'), (r'işlem\s+yasağ', 'işlem yasağı'), (r'idari\s+para\s+ceza', 'idari para cezası')]


def get(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r:
                return r.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(3)


def order(name):
    """(year, number) of '2026-94'."""
    year, number = name.split('-')
    return int(year), int(number)


def bulletins(done=(), today=None, read=get):
    """{name: PDF address} of the years still open. SPK makes a year's page with its first bulletin; before that the address shows
    the site's "not found" page (answered as 200), which lists nothing."""
    first = max((order(n)[0] for n in done), default=FIRST_YEAR)
    links = {}
    for year in range(first, (today or datetime.now()).year + 1):
        for page in range(1, 12):
            try:
                html = read(INDEX.format(year) + (f'?s={page}' if page > 1 else '')).decode('utf-8', 'replace')
            except HTTPError as e:
                if e.code == 404 and year > first:
                    break
                raise
            found = [(url, name) for url, name in re.findall(r'href="(https://spk\.gov\.tr/data/[0-9a-f]+/(20\d\d-\d+)\.pdf)"', html)
                     if order(name)[0] == year and name not in links]
            if not found:
                break
            links.update((name, url) for url, name in found)
    return links


def issued(name, text):
    """The bulletin's own date: the first one of its year on the first page."""
    found = re.search(rf'(\d{{2}})[./](\d{{2}})[./]({order(name)[0]})', text[:3000])
    return f'{found[3]}-{found[2]}-{found[1]}' if found else None


def section(text):
    start = re.search(r'SUÇ DUYURUSU, İDARİ PARA CEZASI İLE DİĞER YAPTIRIM VE TEDBİRLER', text)
    if not start:
        return ''
    rest = text[start.end():]
    end = re.search(r'\n\s{4,}[A-Z]\.\s+[A-ZÇĞİÖŞÜ]', rest)
    return rest[:end.start()] if end else rest


def main():
    if not shutil.which('pdftotext'):
        sys.exit('pdftotext gerekli.')
    CACHE.mkdir(exist_ok=True)
    known = {c for i in json.loads((DATA / 'kap-universe.json').read_text())['companies'] for c in i['codes']}
    old = json.loads(OUT.read_text()) if OUT.exists() else {'bulletins': {}, 'actions': []}
    done, actions = old['bulletins'], old['actions']
    for name, url in sorted(bulletins(done).items(), key=lambda kv: order(kv[0])):
        if name in done:
            continue
        pdf = CACHE / f'{name}.pdf'
        if not pdf.exists():
            pdf.write_bytes(get(url))
        text = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True, text=True).stdout
        text = re.sub(r'MERKEZ Eskişehir Yolu[^\n]*\n[^\n]*İSTANBUL TEMSİLCİLİĞİ[^\n]*\n?', '', text)
        day = issued(name, text)
        part = section(text)
        # Paragraphs start with an indented sentence naming the share; tables follow.
        current = 'diğer'
        for block in re.split(r'\n\s*\n', part):
            flat = ' '.join(block.split())
            for pattern, label in TYPES:
                if re.match(r'^\d?\.?\s*' + pattern, flat, re.I) or re.fullmatch(r'\d\.\s*[^.]{0,60}', flat):
                    current = next((lab for pat, lab in TYPES if re.search(pat, flat, re.I)), current)
            codes = [c for c in dict.fromkeys(re.findall(r'\(([A-Z0-9]{3,6})\)', flat)) if c in known]
            if not codes or len(flat) < 80:
                continue
            kind = next((lab for pat, lab in TYPES if re.search(pat, flat, re.I)), current)
            following = part[part.find(block) + len(block):][:6000]
            nxt = re.search(r'\n\s*\n\s{4,}\S[^\n]{60,}\(([A-Z0-9]{3,6})\)', following)
            table = following[:nxt.start()] if nxt else following
            persons = len(re.findall(r'\d{2}\*{5,}\d{2}', table))
            ban = re.search(r'(\d+)\s*(?:yıl|ay)\s*süreyle', flat)
            for code in codes:
                actions.append({'bulletin': name, 'date': day, 'code': code, 'type': kind, 'persons': persons,
                                'ban': ban.group(0) if ban else None, 'text': flat[:400], 'url': url})
        done[name] = day
    meta = contract.envelope('BIST', as_of=datetime.now().date(), sources=['SPK haftalık bültenleri'], coverage={'bulletins': len(done), 'actions': len(actions)}, validation='passed', methodology='spk-actions@1', limitations=['Bülten metninden okunur; şirket kodu eşleşmeyen kayıtlar dışarıda kalır.'])
    OUT.write_text(json.dumps({**meta, 'source': INDEX.format(max((order(n)[0] for n in done), default=FIRST_YEAR)), 'bulletins': done, 'actions': actions}, ensure_ascii=False, indent=1) + '\n')
    print(f'{len(done)} bülten · {len(actions)} kayıt · {len({a["code"] for a in actions})} hisse')


if __name__ == '__main__':
    main()
