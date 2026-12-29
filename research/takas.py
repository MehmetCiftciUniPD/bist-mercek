"""Institutional custody (takas) changes per share, read from QNB Invest's daily images.

QNB Invest's "Kurumsal Takas Değişimleri" is relayed on Foreks every morning as
images (no text or PDF). For the 20 BIST-100 shares with the largest daily
change it gives the change in institutional custody share (%) and amount
(million TL) over 1, 5, 10 and 20 trading days, split into foreign investors
and funds. The images are read with Tesseract OCR, which misreads digits and
minus signs often enough that a raw read is not publishable, so every value is
checked before it is kept:
- each image is read with several preprocessing settings and readings vote;
- the total appears twice (period summary table and period block) and both
  reads must agree;
- foreign + funds must equal the total (the source's own identity), and that
  identity fixes the signs of the parts;
- the sign of the total needs a clear majority of reads (or, for the day, the
  ARTAN/AZALAN section it is listed in).
A value that fails any check is left out. Output: data/takas.json, 60 days.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from itertools import product
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'takas.json'
CONTENT = 'https://news-content.foreks.com/{}'
# 2026-12-02 the same report came as "Kurumsal Takas Oranları Değişimi"
TITLE = re.compile(r'Kurumsal Takas (?:Oranları )?Değişim', re.I)
ISTANBUL = timezone(timedelta(hours=3))
UA = {'User-Agent': 'Mozilla/5.0 (mercek research)'}
CONFIGS = [(4, 'L', 150), (4, 'max', 170), (3, 'L', 150), (3, 'max', 170), (5, 'L', 150), (4, 'L', 165), (5, 'max', 175)]
WHITELIST = ['-c', 'tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,%- ']
PERIODS = ['d', 'w5', 'w10', 'w20']
# Stored days read with an older method are read again while their report is still listed (takas@2,
# 2026-12-07: three-image layout, minus signs only from whole rows, rounded parts, share-change identity;
# takas@3, 2026-12-08: the new side-by-side design).
# takas@4, 2026-12-29: in the new design the share of reads with a minus settles the sign.
METHOD = 'takas@4'
CURRENT = {'takas@2', METHOD}   # takas@3 and @4 changed only the new layout; takas@2 readings stay
# Where each table sits: (image, nth appearance of a code in that image). 'sum' is the period summary
# table (ARTAN first, then AZALAN), each period block lists foreign, funds and total.
# Four images until 2026-12-03: written summary (skipped), summary + daily, 5 + 10 days, 20 days.
# Three from 2026-12-04: written summary + summary table (cut at the table's banner), daily + 5 days, 10 + 20 days.
# Six from 2026-12-08 (new design): ARTAN and AZALAN side by side in every image (read as two halves), Turkish
# numbers ("-%1,04", "-1.032,4"), the summary split over two images (daily + 5 days, 10 + 20 days; its two
# halves of a row are joined), then one block per period. A tiny spacer image comes first and is skipped.
LAYOUTS = {
    4: {'sum': (0, 0), 'd': (0, 1), 'w5': (1, 0), 'w10': (1, 1), 'w20': (2, 0)},
    3: {'sum': (0, 0), 'd': (1, 0), 'w5': (1, 1), 'w10': (2, 0), 'w20': (2, 1)},
    6: {'sum': [(0, 0), (1, 0)], 'd': (2, 0), 'w5': (3, 0), 'w10': (4, 0), 'w20': (5, 0), 'halves': True, 'tr': True},
}
SPACER = 10_000   # bytes; the 2026-12-08 report starts with a 1 KB blank image


def get(url, binary=False):
    # Image links can contain Turkish letters; HTTP needs them percent-encoded.
    url = quote(url, safe=":/?&=%#+,;@!$'()*[]~")
    with urlopen(Request(url, headers=UA), timeout=60) as r:
        body = r.read()
    return body if binary else body.decode('utf-8', 'replace')


def ocr(image_bytes, scale, mode, cut):
    from PIL import Image, ImageChops
    import io
    im = Image.open(io.BytesIO(image_bytes)).convert('RGB')
    im = im.resize((im.width * scale, im.height * scale), Image.LANCZOS)
    if mode == 'max':
        r, g, b = im.split()
        gray = ImageChops.lighter(ImageChops.lighter(r, g), b)
    else:
        gray = im.convert('L')
    with tempfile.NamedTemporaryFile(suffix='.png') as f:
        gray.point(lambda p: 255 if p > cut else 0).save(f.name)
        return subprocess.run(['tesseract', f.name, '-', '--psm', '6', *WHITELIST], capture_output=True, text=True,
                              env={**os.environ, 'OMP_THREAD_LIMIT': '1'}).stdout   # its own threads slow it down twentyfold here


def table_part(image_bytes):
    """The image from the first table banner (dark blue bar across the page) down, as PNG bytes; None
    when there is none. Used on the three-image layout, whose first image starts with the written summary:
    its lines start with share codes too and would be read as table rows."""
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(image_bytes)).convert('RGB')
    xs = range(im.width // 10, im.width * 9 // 10)
    content = False
    for y in range(im.height):
        row = [im.getpixel((x, y)) for x in xs]
        if not content:
            content = sum(min(p) > 200 for p in row) > len(row) / 2   # skip the frame above the white page
        elif sum(b > 70 and r < 40 and g < 60 for r, g, b in row) > len(row) / 2:
            out = io.BytesIO()
            im.crop((0, y, im.width, im.height)).save(out, format='PNG')
            return out.getvalue()
    return None


def halves(image_bytes):
    """Left (ARTAN) and right (AZALAN) half of a side-by-side image, as PNG bytes."""
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(image_bytes)).convert('RGB')
    out = []
    for box in ((0, 0, im.width // 2, im.height), (im.width // 2, 0, im.width, im.height)):
        buf = io.BytesIO()
        im.crop(box).save(buf, format='PNG')
        out.append(buf.getvalue())
    return out


def turkish(rest):
    """Tokens of the 2026-12-08 design ('-%1,04', '-1.032,4'). The OCR often drops the thin decimal comma
    ('%051', '3309'), but the source always prints two decimals for a percentage and one for an amount, so the
    separators are ignored and the decimal point is placed by that format. 'O' next to a digit is a zero."""
    rest = re.sub(r'(?<=[%\d,.])O|O(?=[\d,.])', '0', rest)
    out = []
    for minus, sign, num in re.findall(r'(-?)\s*(%?)\s*(\d[\d.,]*)', rest):
        digits = re.sub(r'\D', '', num)
        out.append(('pct', bool(minus), int(digits) / 100) if sign else ('tl', bool(minus), int(digits) / 10))
    return out


def tokens(rest, tr=False):
    rest = rest.replace('--', '-').replace('—', '-')
    if tr:
        return turkish(rest)
    rest = re.sub(r'(-?\d{1,3})[.,](\d{3})\s+(\d)\b', r'\1\2.\3', rest)      # "2.275 4" -> "2275.4"
    rest = re.sub(r'(-?\d{1,3}),(\d{3}\.\d)', r'\1\2', rest)                 # "2,323.0" -> "2323.0"
    out = []
    for t in re.findall(r'-?\d+(?:\.\d+)?%?', rest):
        out.append(('pct' if t.endswith('%') else 'tl', t.startswith('-'), abs(float(t.rstrip('%')))))
    return out


def appearances(text, known=None, tr=False, out=None):
    """code -> list of token lists, one per table row the code appears in.
    Only listed share codes count, so headings like ARTAN do not shift rows."""
    out = {} if out is None else out
    for line in text.splitlines():
        if (m := re.match(r'\s*([A-Z]{4,6})\b(.*)', line)) and (known is None or m[1] in known):
            out.setdefault(m[1], []).append(tokens(m[2], tr))
    return out


def read(img, config, known, layout):
    """One OCR reading of one image; a side-by-side image is read as two halves, left (ARTAN) first."""
    if not layout.get('halves'):
        return appearances(ocr(img, *config), known, layout.get('tr', False))
    out = {}
    for part in halves(img):
        appearances(ocr(part, *config), known, layout.get('tr', False), out)
    return out


def joined(first, second, k):
    """A summary split over two images: row k of each code, the second image's columns after the first's."""
    return {code: [rows[k] + second[code][k]] for code, rows in first.items()
            if len(rows) > k and len(second.get(code, [])) > k}


def tl(row):
    return [t for t in row if t[0] == 'tl']


def pct(row):
    return [t for t in row if t[0] == 'pct']


def best(counter, n):
    return [v for v, _ in counter.most_common(n)]


def shown_signs(minus):
    """cell -> -1 or +1 where the reads settle it. In the 2026-12-08 design a real minus is read in at least half of a cell's
    reads and a stray one in at most a fifth (2,300 cells of 14 days), so few minuses mean a plus; in between, no sign."""
    share = {cell: neg / n for cell, (neg, n) in minus.items() if n >= 6}
    return {cell: -1 if x >= 0.4 else 1 for cell, x in share.items() if x >= 0.4 or x <= 0.2}


def solve(t_sum, t_blk, y_c, f_c, minus, section=None, clear=False):
    """Pick (total, foreign, funds) that satisfy every check, or None.

    minus: cell -> [reads showing a minus sign, reads of that cell] for cells
    't', 'y', 'f' (amounts and percentages). OCR often drops a minus sign and
    rarely invents one, so a minus seen in a cell is the stronger evidence.
    section: +n / -n votes from the daily ARTAN/AZALAN sections.
    clear: the layout prints its minus signs so that the reads settle them (shown_signs): a candidate against one of
    them, or against the section, is out. Until takas@4 one stray minus in 14 reads turned an all-positive row
    around (2026-12-28: THYAO +5,865.9 over ten days came out as -5,865.9) and one without any was dropped."""
    found, shown = [], shown_signs(minus) if clear else {}
    for t1, t2, y, f in product(best(t_sum, 3), best(t_blk, 3), best(y_c, 3), best(f_c, 3)):
        if abs(t1 - t2) > (0.55 if t1 == int(t1) or t2 == int(t2) else 0.05):
            continue
        t = t2 if t2 != int(t2) or t1 == int(t1) else t1   # the block value carries the decimal
        # a part shown rounded to a whole million ("-431" next to a total of "-377.6") is off by up to 0.5
        tol = 0.15 + 0.5 * (y == int(y)) + 0.5 * (f == int(f))
        for sign in (1, -1):
            fits = [(sy * y, sf * f) for sy in (1, -1) for sf in (1, -1) if abs(sy * y + sf * f - t * sign) <= tol]
            if len(fits) != 1:
                continue
            yv, fv = fits[0]
            expected = {'t': sign, 'y': 1 if yv >= 0 else -1, 'f': 1 if fv >= 0 else -1}
            size = {'t': t, 'y': y, 'f': f}
            if clear and (section and section * sign < 0 or any(expected[c] != s for c, s in shown.items() if size[c] >= 0.05)):
                continue
            evidence = 3 * sum(size[c] >= 0.05 for c in shown)
            for cell, (neg, n) in ({} if clear else minus).items():
                if abs({'t': t, 'y': y, 'f': f}[cell]) < 0.05:
                    continue
                evidence += neg if expected[cell] < 0 else -2 * neg
            evidence += 3 * section * sign if section and not clear else 0
            score = t_sum[t1] + t_blk[t2] + y_c[y] + f_c[f]
            found.append((score, evidence, round(t * sign, 1), round(yv, 1), round(fv, 1)))
    if not found:
        return None
    top = max(x[0] for x in found)
    best_reads = [x for x in found if x[0] == top]
    values = {x[2:] for x in best_reads}
    if len(values) > 2:
        return None
    best_reads.sort(key=lambda x: -x[1])
    if len(best_reads) > 1 and best_reads[0][2:] != best_reads[1][2:] and best_reads[0][1] - best_reads[1][1] < 2:
        return None   # the sign is not settled
    if best_reads[0][1] < 0 or top < 2 * len(CONFIGS):
        return None
    _, _, t, y, f = best_reads[0]
    return {'t': t, 'y': y, 'f': f}


def share_change(value, tp_sum, tp_blk, yp_c, fp_c):
    """Change in the institutional custody share (percentage points), or None.
    Both tables' most common reads must agree, and foreign + funds must give the total, as for the amounts
    (each shown to two decimals, so they may differ by 0.015). OCR misreads a digit on a coloured cell the
    same way in every read and in both tables (2026-12-04: TRALT 0.65% read as 0.85% everywhere); only the
    identity catches that."""
    if not (tp_sum and tp_blk and yp_c and fp_c) or best(tp_sum, 1) != best(tp_blk, 1):
        return None
    sign = lambda v: 1 if v >= 0 else -1
    tp = best(tp_sum, 1)[0] * sign(value['t'])
    yp = best(yp_c, 1)[0] * sign(value['y'])
    fp = best(fp_c, 1)[0] * sign(value['f'])
    if abs(tp) > 25 or abs(yp + fp - tp) > 0.015 + 1e-9:   # "1.41%" read as "141%" is dropped
        return None
    return round(tp, 2)


def parse(images, known=None, layout=LAYOUTS[4]):
    """images: the three table images as bytes, placed as `layout` says."""
    if known is None:
        known = {c for i in json.loads((DATA / 'kap-universe.json').read_text())['companies'] for c in i['codes']}
    reads = [[read(img, c, known, layout) for c in CONFIGS] for img in images]
    if isinstance(layout['sum'], list):
        (a, ka), (b, kb) = layout['sum']
        assert ka == kb
        reads.append([joined(ra, rb, ka) for ra, rb in zip(reads[a], reads[b])])
        s_img, s_k = len(reads) - 1, 0
    else:
        s_img, s_k = layout['sum']
    codes = Counter(code for r in reads[s_img] for code in r)
    # ARTAN (first ten rows) or AZALAN (next ten) in the summary table, voted over reads
    section = Counter()
    for r in reads[s_img]:
        ordered = list(r)
        if len(ordered) >= 20:
            for i, code in enumerate(ordered[:20]):
                section[code] += 1 if i < 10 else -1
    result = {}
    for code, n in codes.items():
        if n < len(CONFIGS) // 2 or not re.fullmatch(r'[A-Z]{4,6}', code):
            continue
        out = {}
        for p, period in enumerate(PERIODS):
            t_sum, t_blk, y_c, f_c, tp_sum, tp_blk = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
            yp_c, fp_c = Counter(), Counter()
            minus = {'t': [0, 0], 'y': [0, 0], 'f': [0, 0]}

            def seen(cell, token):
                minus[cell][0] += token[1]
                minus[cell][1] += 1
            img, k = layout[period]
            for r0, ri in zip(reads[s_img], reads[img]):
                summary = r0.get(code, [])
                block = ri.get(code, [])
                if len(summary) <= s_k or len(block) <= k:
                    continue
                s_tl, s_pct, b_tl, b_pct = tl(summary[s_k]), pct(summary[s_k]), tl(block[k]), pct(block[k])
                # Values are taken by position. A row that lost or gained a token still votes on values (a
                # shifted value loses the vote), but its minus signs count only when the row is whole: one "-1.11%"
                # read without its % sign shifted the 20-day slot onto the 10-day amount, and that minus decided
                # the sign (2026-12-02: TRALT +329.9 came out as -329.9).
                s_whole = (len(s_tl), len(s_pct)) == (len(PERIODS), len(PERIODS))
                b_whole = (len(b_tl), len(b_pct)) == (3, 3)
                if len(s_tl) > p:
                    t_sum[s_tl[p][2]] += 1
                    if s_whole:
                        seen('t', s_tl[p])
                if len(s_pct) > p:
                    tp_sum[s_pct[p][2]] += 1
                    if s_whole:
                        seen('t', s_pct[p])
                if len(b_tl) >= 3:
                    y_c[b_tl[0][2]] += 1
                    f_c[b_tl[1][2]] += 1
                    t_blk[b_tl[2][2]] += 1
                    if b_whole:
                        for cell, token in zip('yft', b_tl[:3]):
                            seen(cell, token)
                if len(b_pct) >= 3:
                    tp_blk[b_pct[2][2]] += 1
                    yp_c[b_pct[0][2]] += 1
                    fp_c[b_pct[1][2]] += 1
                    if b_whole:
                        for cell, token in zip('yft', b_pct[:3]):
                            seen(cell, token)
            if not (t_sum and t_blk and y_c and f_c):
                continue
            value = solve(t_sum, t_blk, y_c, f_c, minus, section[code] if period == 'd' else None, clear=bool(layout.get('tr')))
            if value:
                tp = share_change(value, tp_sum, tp_blk, yp_c, fp_c)
                if tp is not None:
                    value['tp'] = tp
                out[period] = value
        if out:
            result[code] = out
    return result


def main():
    if not shutil.which('tesseract'):
        raise SystemExit('tesseract gerekli.')
    reports = json.loads((DATA / 'foreks-reports.json').read_text())['items']
    old = json.loads(OUT.read_text()) if OUT.exists() else {'days': {}}
    days = old['days']
    work = {(item.get('date') or '')[:10]: (doc_id, item['url']) for doc_id, item in reports.items()
            if TITLE.search(item['title']) and item.get('date')}
    for day, stored in days.items():   # an older reading whose report has left the listing: its link has the id
        if day not in work and (m := re.search(r'/detay/([0-9a-f]{16,})/', stored.get('url') or '')):
            work[day] = (m[1], stored['url'])
    for day, (doc_id, url) in sorted(work.items()):
        stored = days.get(day, {})
        if stored.get('method') == METHOD or (stored.get('method') in CURRENT and stored.get('rows')):   # an empty older reading is read once more
            continue
        try:   # one unreachable report keeps the others (and the stored reading of its day)
            page = get(CONTENT.format(doc_id))
            urls = list(dict.fromkeys(re.findall(r'https://news-files\.foreks\.com/content-images/[0-9a-f]+\.(?:jpe?g|png)', page)))
            if len(urls) > 4:   # 2026-12-08 design: a spacer, then six tables
                tables = [f for f in (get(u, binary=True) for u in urls) if len(f) > SPACER]
                layout, images = LAYOUTS[6], (tables if len(tables) == 6 else None)
            elif len(urls) == 4:
                layout, images = LAYOUTS[4], [get(u, binary=True) for u in urls[1:4]]   # the first image is the written summary
            elif len(urls) == 3:
                layout, images = LAYOUTS[3], [get(u, binary=True) for u in urls]
                images[0] = table_part(images[0])
            else:
                images = None
        except OSError as error:
            print(f'{day}: okunamadı ({error})')
            continue
        if not images or images[0] is None:
            print(f'{day}: beklenen görseller yok ({len(urls)})')
            continue
        rows = parse(images, layout=layout)
        days[day] = {'url': url, 'rows': rows, 'method': METHOD}
        checked = sum(len(v) for v in rows.values())
        print(f'{day}: {len(rows)} hisse, {checked} dönem değeri doğrulandı')
    cutoff = (datetime.now(ISTANBUL) - timedelta(days=60)).strftime('%Y-%m-%d')
    days = {k: v for k, v in sorted(days.items()) if k >= cutoff}
    meta = contract.envelope('BIST', as_of=max(days) if days else datetime.now(ISTANBUL).date(), sources=['QNB Invest kurumsal takas değişimleri (Foreks)'], coverage={'days': len(days)}, validation='passed', methodology=METHOD, limitations=['Görüntüden okunur (OCR); okunamayan satır boş kalır.'])
    OUT.write_text(json.dumps({**meta, 'source': 'QNB Invest, Kurumsal Takas Değişimleri (Foreks)', 'days': days},
                              ensure_ascii=False, indent=1) + '\n')


if __name__ == '__main__':
    main()
