"""Corporate and market events from KAP for the site, in data/market-events.json.

Per listed code, over the last DAYS days:
- cb: dates of share-level circuit breakers ("Pay Bazında Devre Kesici");
- spk: SPK measure decisions published on KAP ("Sermaye Piyasası Kurulu Tedbir Kararı");
- capital: capital increases/decreases (type and bonus ratio read from the text) with the days the rights are used;
- dividends: dividend decisions (gross TL per share read from the text) with the form's date table (`days`);
- reports: financial report notices (date and period);
- ipo: first trading day and offer price, when the issuer listed in the window;
- funds3: fund founders' notices of their funds' stake in a company, above or below 3% (fund_stakes.py).
Text-derived numbers stay null when the notice does not state them.
"""
import argparse
import importlib.util
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import contract
import fund_stakes

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'market-events.json'
spec = importlib.util.spec_from_file_location('insiders', ROOT / 'research' / 'insiders.py')
ins = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ins)
spec2 = importlib.util.spec_from_file_location('trades', ROOT / 'research' / 'insider-trades.py')
trades = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(trades)

SUBJECTS = {
    'cb': '4028328c5fc60da7016007ad193a5e2e',        # Pay Bazında Devre Kesici
    'spk': '8aca490d504b7afa01504bbff27602e3',       # SPK Tedbir Kararı
    'capital': '4028328d5988e2630159d5fd68661ff4',   # Sermaye Artırımı/Azaltımı
    'dividends': '4028328d5988e2630159d5fb51c81fe6', # Kar Payı Dağıtımı
    'reports': '4028328c594bfdca01594c0af9aa0057',   # Finansal Rapor
    'ipo': '8aca490d4ff02191014ff03637790093',       # Payların İşlem Görmeye Başlaması
    'ipoResult': '4028328d9c4c12ca019c6bf0a40c0518', # Halka Arz Sonuçları
}
OPEN = {'capital', 'dividends', 'ipoResult'}
FULL = True
NUM = r'[0-9][0-9.]*(?:,[0-9]+)?'
DAY = r'\d{2}\.\d{2}\.\d{4}'
READ = {'capital': 4, 'dividends': 2}   # version of the reader; stored notices read by an older one are read again, AGAIN per run
AGAIN = 40
ISTANBUL = timezone(timedelta(hours=3))


def search_all(oid, days, member=True):
    rows = []
    for start, end in ins.windows(days, step=5):
        rows += ins.search([oid], start, end) if member else ins.search([oid], start, end)
    return rows


def body(index):
    text = trades.page_text(index)
    if FULL:
        return text
    for marker in ('oda_ExplanationTextBlock|', 'Ek Açıklamalar', 'Açıklamalar'):
        at = text.find(marker)
        if at >= 0:
            return text[at + len(marker):at + len(marker) + 1500]
    return text[:1500]


class Opener:
    """Opens notices; one that KAP does not give is None and waits for the next run, which finds it missing from the file.
    2026-12-30: one unreadable notice ended the script and lost everything the evening run had read. After KAP's request limit
    (429), or MOST failures, nothing more is asked in this run."""
    MOST = 25

    def __init__(self, read=None):
        self.read, self.failed, self.full = read or body, [], False

    def __call__(self, index):
        if self.full or len(self.failed) >= self.MOST:
            self.failed.append(index)
            return None
        try:
            return self.read(index)
        except OSError as error:
            self.full = self.full or getattr(error, 'code', None) == 429
            self.failed.append(index)
            print(f'{index} okunamadı: {error}', flush=True)
            return None


def num2(text):
    """Numbers written either 1.234,5 or 1,234.5."""
    if ',' in text and '.' in text and text.rfind('.') > text.rfind(','):
        return float(text.replace(',', ''))
    return ins.number(text)


SECTIONS = (('bedelsiz', r'Bedelsiz Sermaye Artırımı'), ('bedelli', r'Bedelli Sermaye Artırımı \(Rüçhan'),
            ('tahsisli', r'Bedelli Sermaye Artırımı \(Tahsisli\)'), ('halka arz', r'Bedelli Sermaye Artırımı \(Diğer\)'), ('azaltım', r'Sermaye Azaltımı'))


def capital(text):
    """What a capital notice is, from the headings of KAP's form: a notice can hold several (bonus and rights issue together).
    Until 2026-12-31 the words decided: every private placement ("Bedelli Sermaye Artırımı (Tahsisli)", 76 notices) was called a
    rights issue, in which every shareholder pays."""
    parts = [kind for kind, head in SECTIONS if re.search(head + r'[^)]{0,30}\)?\s*Pay Grup Bilgileri', text)]
    if not parts:      # no form: the words
        parts = [kind for kind, word in (('bedelsiz', r'bedelsiz'), ('tahsisli', r'tahsisli'), ('bedelli', r'bedelli'), ('azaltım', r'azalt')) if re.search(word, text, re.I)][:1]
    out = {'type': parts[0] if parts else None}
    if len(parts) > 1:
        out['parts'] = parts
    if 'bedelsiz' in parts:
        if rate := form_rate(text, 'Toplam Bedelsiz Pay Alma Oranı (%)', slice(-2, None)):
            out['bonusPct'] = rate
        elif m := re.search(r'%\s*([0-9][0-9.,]*)\s*(?:oranında\s+)?bedelsiz|bedelsiz[^.%]{0,60}%\s*([0-9][0-9.,]*)|iç\s+kaynaklardan[^%]{0,80}%\s*([0-9][0-9.,]*)\s*oranında', text, re.I):
            out['bonusPct'] = num2((m.group(1) or m.group(2) or m.group(3)).rstrip('.,'))
    if 'bedelli' in parts:
        if rate := form_rate(text, 'Rüçhan Hakkı Kullanım Oranı (%)', slice(1, 3)):
            out['rightsPct'] = rate
        elif m := re.search(rf'%\s*({NUM})\s*(?:oranında\s+)?bedelli|bedelli[^.%]{{0,60}}%\s*({NUM})', text, re.I):
            out['rightsPct'] = ins.number(m.group(1) or m.group(2))
    if 'tahsisli' in parts and (rate := form_rate(text, 'Rüçhan Hakkı Kullandırılmadan Tahsisli Artırılacak Sermaye (%)', slice(1, 3))):
        out['privatePct'] = rate
    if 'halka arz' in parts and (rate := form_rate(text, 'Rüçhan Hakkı Kullandırılmadan Borsa‘da Halka Arz Yöntemiyle Artırılacak Sermaye (%)', slice(1, 3))):
        out['publicPct'] = rate      # HALKB's secondary offering: new shares sold to the public
    # The form's own date fields: bonus shares from this day, rights between these two days.
    if m := re.search(rf'Bedelsiz Pay Alma Hakkı Kullanım Başlangıç Tarihi\s+({DAY})', text):
        out['bonusFrom'] = iso(m[1])
    a, b = (re.search(rf'Rüçhan Hakkı Kullanımı {k} Tarihi\s+({DAY})', text) for k in ('Başlangıç', 'Bitiş'))
    if a and b and iso(a[1]) <= iso(b[1]):
        out['rightsFrom'], out['rightsTo'] = iso(a[1]), iso(b[1])
        if rate := form_rate(text, 'Rüçhan Hakkı Kullanım Oranı (%)', slice(1, 3)):
            out['rightsRate'] = rate
    if out.get('bonusFrom') and (rate := form_rate(text, 'Toplam Bedelsiz Pay Alma Oranı (%)', slice(-2, None))):
        out['bonusRate'] = rate
    out['read'] = READ['capital']
    return out


WITHDRAWN = re.compile(r'geri\s+çek|vazgeç|(?:yürürlükten|işlemden)\s+kald', re.I)
REFUSED = re.compile(r'(?:taleb|talep|başvuru|tarafından)[^.;]{0,90}?olumsuz\s+(?:karşılan|sonuçlan)', re.I)
STRUCK = re.compile(r'başvuru[^;]{0,160}?işlemden\s+kaldırıldığı[^.;]{0,20}tebliğ', re.I)


def ended(summary, text):
    """'withdrawn', 'refused' (by SPK) or 'struck' (off SPK's list) when the notice ends the capital process it is about; else None.

    A withdrawal is taken from the subject line only: a new decision names the older one it replaces in its text (ALKA, YKSLN),
    and unsold shares are cancelled after every rights issue (KRTEK)."""
    if REFUSED.search(text):
        return 'refused'
    if STRUCK.search(text):
        return 'struck'
    return 'withdrawn' if WITHDRAWN.search(summary or '') else None


def form_rate(text, header, columns):
    """% of the present capital from the TOTAL row of the form's table: present capital, ..., amount, rate. None unless the
    rate is the amount over the capital."""
    for head in re.finditer(re.escape(header), text):
        if m := re.search(rf'TOPLAM((?:\s+{NUM}){{3,7}})(?=\s|$)', text[head.end():head.end() + 700]):
            row = [ins.number(x) for x in m[1].split()]
            amount, rate = row[columns]
            if row[0] and rate and abs(amount / row[0] * 100 - rate) <= 0.01 * rate:
                return rate
    return None


def iso(text):
    return '-'.join(reversed(text.split('.')))


def dividend_days(text):
    """The form's payment table: [{part, ex, pay, record, gross, firm}] per instalment.

    Columns: proposed ex-date, confirmed ex-date, payment, record date; an empty cell leaves no trace in the page's
    text. Four dates hold a confirmed one; with three the ex-date is firm when the general assembly has decided. A row
    whose dates are not in order (ex <= record <= payment) is not read."""
    at = text.find('Kayıt Tarihi (4)')
    if at < 0:
        return []
    table = text[at + 16:text.find('(1)', at) if text.find('(1)', at) > 0 else at + 900]
    decided = bool(re.search(r'Görüşüldü mü\?\s*Görüşüldü', text))
    start = text.find('Net(%)')
    amounts = {}
    for off, part, gross in re.findall(rf'(İşlem\s+Görmüyor,\s*)?TR[A-Z0-9]{{10}}\s+(Peşin|\d+\.\s*Taksit)\s+({NUM})', text[start:at] if start >= 0 else ''):
        if not off:
            amounts[' '.join(part.split())] = ins.number(gross)   # the traded group's
    out = []
    for part, days in re.findall(rf'(Peşin|\d+\.\s*Taksit)((?:\s+{DAY}){{3,4}})', table):
        days, part = [iso(d) for d in days.split()], ' '.join(part.split())
        ex, pay, record = days[-3:]
        if ex <= record <= pay:
            out.append({'part': part, 'ex': ex, 'pay': pay, 'record': record, 'gross': amounts.get(part), 'firm': len(days) == 4 or decided})
    return out


def dividend(text):
    out = {}
    # Form table: header ends with "... Nakit Kar Payı - Net(%)", then per group: gross TL, gross %, tax %, net TL, net %.
    start = text.find('Net(%)')
    if start >= 0:
        table = text[start:text.find('Pay Olarak Kar Payı', start) if text.find('Pay Olarak Kar Payı', start) > 0 else start + 800]
        # Rows: "[B Grubu,] CODE|İşlem Görmüyor, ISIN <Peşin|1. Taksit|TOPLAM> gross TL, gross % ...".
        found = re.findall(rf'(İşlem\s+Görmüyor,\s*)?TR[A-Z0-9]{{10}}\s+(?:Peşin|TOPLAM|\d+\.\s*Taksit)?\s*({NUM})\s+({NUM})', table)
        traded = [(ins.number(g), ins.number(p)) for off, g, p in found if not off]
        rows = traded or [(ins.number(g), ins.number(p)) for _, g, p in found]
        if rows:
            # The traded group's cash dividend (an instalment plan's TOTAL row is the largest).
            out['grossPerShare'], out['grossPct'] = max(rows)
    if m := re.search(rf'(?:pay\s+başına|1\s*TL\s*nominal[^.]{{0,40}}için)[^.]{{0,40}}?brüt\s*({NUM})\s*TL|brüt\s*({NUM})\s*TL[^.]{{0,40}}pay\s+başına', text, re.I):
        out['grossPerShare'] = ins.number(m.group(1) or m.group(2))
    if days := dividend_days(text):
        out['days'] = days
    out['read'] = READ['dividends']
    out['decision'] = 'dağıtmama' if re.search(r'dağıtılmamas|dağıtım\s+yapılmamas', text, re.I) else 'dağıtım'
    if out.get('grossPerShare') == 0:
        out['decision'] = 'nakit yok'
    return out


def fund_notices(events, known, opened, days):
    """The founders' notices about their funds' stakes (fund_stakes.py), one record per company."""
    read = 0
    for start, end in ins.windows(days):
        try:
            rows = ins.search([ins.INSIDER], start, end)
        except OSError as error:
            print(f'::warning::KAP araması yapılamadı (funds3): {error}', flush=True)
            continue
        for row in rows:
            title = str(row.get('kapTitle') or '')
            index = str(row.get('disclosureIndex') or '')
            if not re.search(r'PORTFÖY|EMEKLİLİK|HAYAT|SİGORTA|FON', title) or not index.isdigit() or events.get(index, {}).get('read') == fund_stakes.READER:
                continue
            text = opened(index)
            if text is None:
                continue
            named = [c.strip() for c in str(row.get('relatedStocks') or '').split(',')]
            codes = [c for c in named if c in known] or list(dict.fromkeys(c for c in re.findall(r'\(([A-Z0-9]{4,6})\)', text) if c in known))
            for key in [k for k in events if k.startswith(f'{index}-')]:     # what an older reader took from it
                del events[key]
            date = ins.stamp(row.get('publishDate'))
            for code, found in fund_stakes.read(text, codes).items():
                events[f'{index}-{code}'] = {'kind': 'funds3', 'codes': [code], 'date': date, 'holder': title, **found, 'url': ins.NOTICE.format(index)}
            events[index] = {'kind': 'checked', 'codes': [], 'date': date, 'read': fund_stakes.READER}
            read += 1
            time.sleep(.5)
    print(f'funds3: {read} bildirim okundu', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=120)
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--reparse', action='store_true', help='Re-read capital and dividend notices already stored')
    parser.add_argument('--again', type=int, default=AGAIN, help='Stored notices of an older reader to read again in this run')
    parser.add_argument('--kinds', help='Only these subjects, comma separated (e.g. ipo,ipoResult for a long backfill)')
    args = parser.parse_args()
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)
        ins.CACHE = args.cache
        trades.ins.CACHE = args.cache   # insider-trades loads its own copy of insiders.py
    known = {c for i in json.loads((DATA / 'kap-universe.json').read_text())['companies'] for c in i['codes']}
    old = json.loads(OUT.read_text()) if OUT.exists() else {'events': {}}
    events = old['events']   # disclosure index -> event, kept across runs
    for event in events.values():
        if event.get('text'):
            event['text'] = ins.trustees.prose(event['text'])   # an older reader kept the page's script after some
    if args.reparse:
        for index, event in events.items():
            if event['kind'] in ('capital', 'dividends') and '-' not in index:
                text = body(index)
                event.update(capital(text) if event['kind'] == 'capital' else dividend(text))
        OUT.write_text(json.dumps({**contract.store_envelope('BIST', events.values(), 'date', sources=['KAP bildirim sorgusu'], methodology='market-events@3', limitations=['Son 400 günün olayları; metinden okunan oranlar bildirim metninde yoksa boştur.']), 'source': ins.SEARCH, 'events': dict(sorted(events.items()))}, ensure_ascii=False, separators=(',', ':')) + '\n')
        return
    # Notices stored before the date tables were read: the newest first, a few per run (their dates may lie ahead).
    stale = [k for k, v in sorted(events.items(), key=lambda x: x[1].get('date') or '', reverse=True)
             if v['kind'] in READ and '-' not in k and v.get('read', 1) < READ[v['kind']]][:args.again]
    opened = Opener()
    for index in stale:
        text = opened(index)
        if text is None:
            continue
        event = events[index]
        for old_field in ('payDate', 'parts', 'bonusPct', 'rightsPct', 'privatePct', 'publicPct'):   # what the older reader took from the words
            event.pop(old_field, None)
        event.pop('ended', None)
        # payDate: the first date before "tarihinde başlan..." in the text; often an ex-date, or a past one
        event.update(capital(text) if event['kind'] == 'capital' else dividend(text))
        if event['kind'] == 'capital' and (end := ended(event.get('summary'), text)):
            event['ended'] = end
        time.sleep(1)
    if stale:
        print(f'eski okuyucuyla kalan {len(stale)} bildirimden {len(stale) - len(opened.failed)} tanesi yeniden okundu', flush=True)
    only = set(args.kinds.split(',')) if args.kinds else None
    for kind, oid in SUBJECTS.items():
        if only and kind not in only:
            continue
        try:
            rows = search_all(oid, args.days)
        except OSError as error:      # the other kinds are still read; the next run asks for the same days again
            print(f'::warning::KAP araması yapılamadı ({kind}): {error}', flush=True)
            continue
        todo = []
        for row in rows:
            index = str(row.get('disclosureIndex') or '')
            listed = str(row.get('stockCodes') or '') or str(row.get('relatedStocks') or '')
            codes = [c.strip().removesuffix('.E') for c in listed.split(',') if c.strip().removesuffix('.E') in known]
            if not index.isdigit() or not codes or index in events:
                continue
            event = {'kind': kind, 'codes': codes, 'date': ins.stamp(row.get('publishDate')), 'summary': ' '.join(str(row.get('summary') or '').split())[:160],
                     'url': ins.NOTICE.format(index)}
            if kind == 'reports':
                event.update(year=row.get('year'), period=row.get('period'), rule=row.get('ruleType'))
            events[index] = event
            if kind in OPEN:
                todo.append(index)
        with ThreadPoolExecutor(max_workers=2) as pool:
            for index, text in zip(todo, pool.map(opened, todo)):
                if text is None:      # not stored, so that the next run opens it
                    del events[index]
                    continue
                kind = events[index]['kind']
                if kind == 'capital':
                    events[index].update(capital(text))
                    if end := ended(events[index]['summary'], text):
                        events[index]['ended'] = end
                elif kind == 'dividends':
                    events[index].update(dividend(text))
                elif kind == 'ipoResult':
                    if m := re.search(rf'(?:halka\s+arz\s+fiyatı|satış\s+fiyatı|pay\s+başına)[^.]{{0,40}}?({NUM})\s*TL', text, re.I):
                        events[index]['price'] = ins.number(m.group(1))
                events[index]['text'] = ins.trustees.prose(text)[:400]
        print(f'{kind}: {len(rows)} bildirim, {len(todo)} açıldı', flush=True)
    if not only or 'funds3' in only:
        fund_notices(events, known, opened, args.days)
    if opened.failed:
        print(f'::warning::KAP {len(opened.failed)} bildirimi vermedi; sonraki çalışmada yeniden okunur.', flush=True)
    cutoff = (datetime.now(ISTANBUL) - timedelta(days=400)).strftime('%Y-%m-%d')
    # IPO records are kept for 400 days; the rest of the file holds 400 days too.
    # A founder's level holds until its next notice, so those records stay.
    events = {k: v for k, v in events.items() if (v.get('date') or '') >= cutoff or v.get('kind') == 'funds3'}
    OUT.write_text(json.dumps({**contract.store_envelope('BIST', events.values(), 'date', sources=['KAP bildirim sorgusu'], methodology='market-events@3', limitations=['Son 400 günün olayları; metinden okunan oranlar bildirim metninde yoksa boştur.']), 'source': ins.SEARCH, 'events': dict(sorted(events.items()))}, ensure_ascii=False, separators=(',', ':')) + '\n')
    counts = {}
    for v in events.values():
        counts[v['kind']] = counts.get(v['kind'], 0) + 1
    print('toplam', counts)


if __name__ == '__main__':
    main()
