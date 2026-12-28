"""Court-appointed trustees (kayyım) of listed companies, read from the companies' own KAP notices.

data/trustees.json keeps every notice that states one, by disclosure index: `status` is
- yonetim   a trustee runs the company (the board was replaced),
- denetim   a trustee supervises it (the board's decisions need the trustee's approval),
- kalkti    the measure on the company was lifted,
- ortak     a trustee was appointed to the controlling shareholder, not to the company.
`current()` gives each company's state today: its newest notice decides. A trustee whose only task is to call the
general assembly, one appointed to a subsidiary, and a denial are none of these.

insiders.py passes every general notice it opens through here (daily). Seeding or a long look back:
    python3 research/trustees.py --days 420     # searches the notice titles, opens the matching ones
"""
import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import contract

OUT = Path(__file__).resolve().parents[1] / 'data' / 'trustees.json'
ISTANBUL = timezone(timedelta(hours=3))
TITLE = re.compile(r'kayyım')
SCRIPT = re.compile(r'\s*\d*:?\[\s*"\$|self\.__next_f|\$RS\("|"[A-Za-z]\w*":(?:"|\[|\{|null|true|false|\d)')


def lower(text):
    """Turkish lower case; both spellings (kayyım, kayyum) read the same."""
    text = str(text or '').replace('İ', 'i').replace('I', 'ı').lower().replace('â', 'a')
    return ' '.join(re.sub(r'kayy[uüi]m', 'kayyım', text).split())


def prose(text):
    """The text up to the page's own script data, which KAP's pages carry right after an explanation."""
    m = SCRIPT.search(text)
    return (text[:m.start()] if m else text).strip()


SOLE_ASSEMBLY = re.compile(r'genel kurul\w*[^.]{0,60}(?:çağır|toplan)[^.]{0,120}sınırlı yetkili\s+kayyım|sınırlı yetkili\s+kayyım')
# Said of a trustee without one being appointed or lifted: a denial, a request, a lawsuit, a refusal.
DENIAL = re.compile(r'kayyım[^.]{0,160}(?:asılsız|gerçeği yansıtma|gerçek dışı|doğru değil|söz konusu değil|atanmamış|atanacağı|bulunmamakta'
                    r'|talep|talebi|dava aç|açılan dava|reddedil)')
SUPERVISION = re.compile(r'denetim kayyım\w*\s+(?:olarak|atan|görevlendir)')
LIFTED = re.compile(r'kayyım\w*(?:\s+(?:atama|atanma\w*|tedbir\w*|karar\w*|uygulama\w*|görev\w*|ilişkin|mahkeme\w*|istinaf)){0,6}\s+(?:kaldırıl|sona er|sonlandırıl|iptal ed)')
OWN = re.compile(r"şirketimize,?\s+(?:yönetim\s+)?kayyım|şirketimiz yönetiminin[^.]*?kayyım|şirketimize[^.]{0,40}(?:sigorta fonu|tmsf)[^.]{0,60}kayyım\w*\s+(?:olarak\s+)?(?:atan|görevlendir)|\bşirket kayyım olarak atan")
PARENT = re.compile(r"(?:hakim orta|ana hissedar|ana orta|ortaklık payı)[^;]{0,220}?kayyım")


def status(text):
    t = lower(text)
    if 'kayyım' not in t or SOLE_ASSEMBLY.search(t) or DENIAL.search(t):
        return None
    if SUPERVISION.search(t):
        return 'denetim'
    if LIFTED.search(t):
        return 'kalkti' if re.search(r'şirketimiz(?:e|in|de|deki| hakkında(?:ki)?| üzerindeki| ile)\b', t) else None
    if OWN.search(t):
        return 'yonetim'
    return 'ortak' if PARENT.search(t) else None


def current(items):
    """{code: {status, since, date, url}}: the newest notice decides; `since` is the first notice of that state."""
    out = {}
    for item in sorted(items.values(), key=lambda x: x['date']):
        for code in item['codes']:
            now = out.get(code)
            if item['status'] == 'ortak' and now and now['status'] in ('yonetim', 'denetim'):
                continue       # the company's own trustee says more
            same = now and now['status'] == item['status']
            out[code] = {'status': item['status'], 'since': now['since'] if same else item['date'][:10], 'date': item['date'][:10],
                         'url': now['url'] if same else item['url']}
    return {c: v for c, v in out.items() if v['status'] != 'kalkti'}


def load():
    return json.loads(OUT.read_text()) if OUT.exists() else {'items': {}}


def save(found, since=None):
    """Add notices ({index: {codes, date, summary, status, url}}) to the store; earlier ones stay."""
    old = load()
    items = dict(sorted({**old['items'], **found}.items(), key=lambda x: int(x[0])))
    first = min(x for x in (old.get('since'), since) if x) if old.get('since') or since else None
    meta = contract.store_envelope('BIST', items.values(), 'date', sources=['KAP özel durum açıklamaları'], methodology='trustees@1',
                                   limitations=['Yalnızca şirketin KAP bildiriminde yazan kayyım kararları; taranan ilk günden önce atanıp hiç bildirim yapılmayanlar listede olmayabilir.'])
    OUT.write_text(json.dumps({**meta, 'since': first, 'checkedAt': datetime.now(ISTANBUL).isoformat(timespec='seconds'), 'items': items},
                              ensure_ascii=False, indent=1) + '\n')
    return items


def main():
    import insiders
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=420)
    parser.add_argument('--cache', type=Path, help='Keep downloaded notice pages here')
    args = parser.parse_args()
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)
        insiders.CACHE = args.cache
    from concurrent.futures import ThreadPoolExecutor
    general = insiders.general_subjects()
    rows = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for part in pool.map(lambda w: insiders.search(general, *w), insiders.windows(args.days, 7)):
            rows.update({str(r['disclosureIndex']): r for r in part if TITLE.search(lower(r.get('summary')))})
        texts = dict(zip(rows, pool.map(insiders.explained, rows)))
    found = {}
    for index, r in rows.items():
        codes = [c.strip() for c in (r.get('stockCodes') or r.get('relatedStocks') or '').split(',') if c.strip()]
        state = status(texts[index])
        print(index, ','.join(codes), r['publishDate'][:10], state, '·', ' '.join(r['summary'].split())[:80])
        if state and codes:
            found[index] = {'codes': codes, 'date': insiders.stamp(r['publishDate']), 'summary': ' '.join(r['summary'].split())[:200],
                            'status': state, 'url': insiders.NOTICE.format(index)}
    # Notices whose title does not name the trustee; insiders.py has already kept their text.
    for index, x in json.loads(insiders.OUT.read_text())['items'].items():
        state = status(x.get('text'))
        if state and index not in found:
            found[index] = {'codes': x['codes'], 'date': x['date'], 'summary': x['summary'], 'status': state, 'url': x['url']}
    start = (datetime.now(ISTANBUL) - timedelta(days=args.days)).strftime('%Y-%m-%d')
    items = save(found, start)
    for code, v in current(items).items():
        print('  ', code, v['status'], v['since'])


if __name__ == '__main__':
    main()
