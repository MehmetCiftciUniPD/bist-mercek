"""Shares held by the funds SPK put into liquidation, from fonoloji.com.

Fonoloji's public "SPK tasfiye" page (its /api/ is disallowed by robots.txt
and is not used) aggregates the liquidating funds' portfolio
reports (August to early October 2026) per share: estimated lots, number of
funds, share of the company's capital and size relative to the free float.
Only the largest positions by value (about 40) are on the page. This keeps
those figures, with the source and its update time, in
data/fund-holdings.json. Values are the source's estimates; nothing is
recomputed except unit conversion.
"""
import html
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import contract

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'fund-holdings.json'
SOURCE = 'https://fonoloji.com/spk-tasfiye'
UNITS = {'bin': 1e3, 'mn': 1e6, 'mlr': 1e9}
NUM = r'[0-9][0-9.]*(?:,[0-9]+)?'


def num(text, unit=None):
    value = float(text.replace('.', '').replace(',', '.').replace('−', '-'))
    return value * UNITS.get(unit or '', 1)


def parse(raw):
    """{code: row} from the page's list. Until 2026-12-24 it was a table (units B, Mn, Mr); since then each share is one
    link with ten cells: name, price, day, since 16 September, value, lots, funds, share of capital, free float, ratio."""
    rows = {}
    for code, body in re.findall(r'<a class="ls ls-t" href="/hisse/([A-Z0-9]{4,6})">([\s\S]*?)</a>', raw):
        clean = lambda part: ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', '<span' + part)).split())
        name = re.search(r'<i><span>([^<]+)</span></i>', body)
        cells = [clean(part) for part in re.split(r'<span(?= class="ls-(?:h|tel)[ "])', body)][1:]
        if len(cells) < 10 or not name:
            continue
        value, lots, cap, ratio = (re.match(rf'%?({NUM}) ?(bin|mn|mlr)?', cells[i]) for i in (3, 4, 6, 8))
        if not (lots and cap and ratio and cells[5].isdigit() and cells[6][0] == cells[8][0] == '%'):
            continue
        rows[code] = {'name': html.unescape(name[1]), 'lots': round(num(lots[1], lots[2])), 'funds': int(cells[5]), 'capital': num(cap[1]),
                      'floatRatio': num(ratio[1]), 'value': round(num(value[1], value[2])) if value else None}
    return rows


def main():
    with urlopen(Request(SOURCE, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r:
        raw = r.read().decode('utf-8', 'replace')
    text = re.sub(r'<script[\s\S]*?</script>|<style[\s\S]*?</style>', ' ', raw)
    flat = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', text)).split())
    updated = re.search(r'Son güncelleme: (\d{1,2} \w+ \d{4} \d{2}:\d{2})', flat)
    period = re.search(r'KAP portföy raporlarına göre \((.{0,40}?)\)', flat)
    rows = parse(raw)
    if len(rows) < 30:
        sys.exit(f'Yalnızca {len(rows)} satır okundu; eski dosya korundu.')
    meta = contract.envelope('BIST', as_of=datetime.now(timezone(timedelta(hours=3))).date(), sources=['fonoloji.com SPK tasfiye listesi (fon portföy raporları)'], coverage={'companies': len(rows)}, validation='passed', methodology='fund-holdings@1', limitations=['Fonların portföy raporlarına dayanan tahmini lotlar; rapor dönemi reports alanındadır.'])
    OUT.write_text(json.dumps({**meta,
        'source': SOURCE, 'sourceUpdated': updated.group(1) if updated else None,
        'reports': period.group(1) if period else None,
        'fetchedAt': datetime.now(timezone(timedelta(hours=3))).isoformat(timespec='minutes'),
        'note': "Fonların portföy raporlarına dayanan tahmini lotlar. 'capital' şirket sermayesindeki pay (%), "
                "'floatRatio' fonların lotunun fiili dolaşımdaki paylara oranı (%, 100'ü geçebilir).",
        'companies': dict(sorted(rows.items(), key=lambda kv: -kv[1]['capital']))}, ensure_ascii=False, indent=1) + '\n')
    print(f'{len(rows)} hisse · kaynak güncelleme {updated.group(1) if updated else "?"}')


if __name__ == '__main__':
    main()
