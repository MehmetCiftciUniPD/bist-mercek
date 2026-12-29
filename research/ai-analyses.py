"""Pre-generate Turkish company analyses with a free OpenRouter model.

The key is read from the OPENROUTER_API_KEY environment variable and is never
written anywhere. Results go to data/ai-analyses.json and ship with the static
site, so visitors need no key and spend no quota. The free tier allows a small
number of requests per day; the script resumes where it stopped.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
import contract
import statement_basis

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'ai-analyses.json'
API = 'https://openrouter.ai/api/v1/chat/completions'
MODELS = ['nvidia/nemotron-3-ultra-550b-a55b:free', 'nvidia/nemotron-3.5-super-vl:free',
          'google/gemma-4-31b-it:free', 'z-ai/glm-5.3:free', 'nvidia/nemotron-3.5-lightning:free']   # free fallbacks (checked 2026-12-27)
# Paid fallback on the same OpenRouter key: used only when the free models gave nothing for a company and
# OPENROUTER_ALLOW_PAID is set (a company analysis costs a fraction of a cent on DeepSeek).
DEEPSEEK = ['deepseek/deepseek-v4.1-flash-1214']
FIELDS = [
    ('assets', 'Toplam varlıklar'), ('currentAssets', 'Dönen varlıklar'), ('noncurrentAssets', 'Duran varlıklar'),
    ('cash', 'Nakit ve benzerleri'), ('shortInvestments', 'Kısa vadeli finansal yatırımlar'), ('loans', 'Krediler'), ('deposits', 'Mevduat'),
    ('currentLiabilities', 'Kısa vadeli yükümlülükler'), ('noncurrentLiabilities', 'Uzun vadeli yükümlülükler'),
    ('shortDebt', 'Kısa vadeli finansal borç'), ('longDebt', 'Uzun vadeli finansal borç'),
    ('equity', 'Özkaynaklar'), ('parentEquity', 'Ana ortaklığa ait özkaynaklar'),
    ('revenue', 'Hasılat'), ('financeRevenue', 'Hasılatın finans sektörü kısmı'), ('grossProfit', 'Brüt kâr'), ('netInterest', 'Net faiz geliri'), ('netFees', 'Net ücret ve komisyon'),
    ('coreOperating', 'Faaliyet kârı (brüt kâr − faaliyet giderleri)'), ('operating', 'Esas faaliyet kârı (diğer faaliyet gelir/gideri dahil)'), ('pretax', 'Vergi öncesi kâr'), ('netIncome', 'Net kâr (ana ortaklık)'),
    ('groupNetIncome', 'Net kâr (toplam)'), ('depreciation', 'Amortisman'), ('ocf', 'İşletme nakit akışı'),
    ('capex', 'Yatırım harcaması (varlık satışları düşülmüş)'), ('fcf', 'Serbest nakit akışı (işletme nakdi − yatırım harcaması)'),
]
# Which figures a text was written from (statement_basis.py); older texts are rewritten. @3 (2026-12-29): net debt less
# short-term investments. The page folds a text of an older basis (site/static/aitext.js).
BASIS = 'kap-power@3'
RULES = [
    'Titiz bir hisse senedi araştırma asistanısın. Türkçe yaz.',
    'YALNIZCA aşağıdaki sayıları kullan; dışarıdan rakam veya haber ekleme; tutarlardan yeni tutar (fark, toplam) hesaplama. "eksik" kalemleri eksik olarak an, tahmin etme.',
    'Her dönem başlığında tutarların hangi parayla olduğu yazar. "Bugünkü parayla" yazan dönemler birbiriyle doğrudan kıyaslanabilir (reel büyüme). "Nominal" ya da "kıyaslanamaz" yazan dönemler için büyüme oranı verme ya da nominal olduğunu açıkça söyle.',
    'Ara dönem (6A, 9A) gelir ve nakit akışı kümülatiftir; tam yılla büyüme olarak kıyaslama.',
    'Veri uyarısı varsa ilgili rakamı yorumlarken çekince olarak belirt.',
    'Biçim: "## Başlık" satırları ve "- " ile maddeler. Başlıklar: Özet, Büyüme, Kârlılık, Borç ve likidite, Nakit üretimi, Riskler, Sırada neye bakmalı. 250-400 kelime. Tablo kullanma.',
    'Bir rakamı yazarken hangi döneme ait olduğunu köşeli parantezli dönem başlığından al; dönemleri karıştırma. Gelecek dönem tahmini yapma.',
    '"Son 12 ay" satırı F/K\'nın dayandığı kârı gösterir. Yanında kârın ana iş dışından geldiği yazıyorsa bunu Özet ve Riskler bölümlerinde belirt; F/K\'yı tek başına ucuzluk işareti sayma.',
    'Al, sat, tut önerisi ve hedef fiyat verme.',
    'Sayıları verildiği Türkçe biçimde yaz: binlik ayırıcı nokta, ondalık virgül (ör. 975.710,7 mn TL).',
]


def num(v):
    return isinstance(v, (int, float))


def fmt(v):
    """Turkish number format (thousands '.', decimal ','), as the site shows figures, so the model copies them so."""
    return f'{v:,.1f}'.replace(',', '_').replace('.', ',').replace('_', '.') if num(v) else 'eksik'


def label(period):
    if period.endswith('/12'):
        return f'{period[:4]} yıl sonu, 12 ay'
    return f"{period} ara dönem, ilk {period.split('/')[1]} ay kümülatif"


def history(row):
    """The full statement history of a site.companies() row. The list row's `h` keeps only year-ends, the latest
    period and seven fields (site.py, lazy loading); the full one is in `_detail` until site.py writes co/<CODE>.json."""
    return (row.get('_detail') or {}).get('h') or row['h']


def last_year(h):
    """The twelve months behind the P/E in one line, and a note when the profit is mostly not the main business's
    (statement_basis.profit_source, the site's own test). Empty when they cannot be built."""
    record = {'group': h['g'], 'periods': h['p'], 'values': h['v'], 'k': h.get('k') or [None] * len(h['p'])}
    names = dict(FIELDS)
    sums = {f: statement_basis.trailing(record, f) for f in ('revenue', 'coreOperating', 'pretax', 'netIncome', 'fcf')}
    parts = [f'{names[f]}={fmt(v)}' for f, v in sums.items() if v is not None]
    if sums['netIncome'] is None:
        return []
    out = ['', f"[Son 12 ay, {h['p'][-1]} itibarıyla · {'nominal TL' if h.get('m') == 'nominal' else 'bugünkü parayla'}]", '; '.join(parts)]
    if statement_basis.profit_source(record) == 'other':
        out.append('Not: bu kârın çoğu ana işten değil; yatırım, iştirak, parasal kazanç ya da vergi gelirinden geliyor ve tekrarlanmayabilir.')
    return out


def prompt(row, meta):
    """One block per period: weaker models misread wide tables but not labelled lists."""
    h = history(row)
    lines = [f"Şirket: {row['c']} · {row['n']}", f"Sektör: {row.get('s') or 'eksik'}",
             f"Piyasa ({meta['priceDate']}): fiyat {row.get('px') or 'eksik'} TL, piyasa değeri {fmt(row.get('mc'))} milyon TL, "
             f"F/K {row.get('pe') or 'eksik'}, PD/DD {row.get('pb') or 'eksik'}", '',
             f"Mali tablolar (tüm tutarlar milyon TL; {h['basis']}; şablon: {'sanayi/ticaret' if h['g'] == 'XI_29' else 'finansal kuruluş'})"]
    last = h['p'][-1]
    for i, period in enumerate(h['p']):
        k = (h.get('k') or [None] * len(h['p']))[i]
        restated = h.get('m') == 'tms29' and k
        money = lambda v: v * k if restated and num(v) else v
        get = lambda f: money(h['v'].get(f, [None] * len(h['p']))[i])
        parts = [f'{name}={fmt(get(key))}' for key, name in FIELDS if any(num(v) for v in h['v'].get(key, []))]
        cash, sd, ld, ni, rev, eq, assets = (get(f) for f in ('cash', 'shortDebt', 'longDebt', 'netIncome', 'revenue', 'equity', 'assets'))
        if all(num(x) for x in (cash, sd, ld)):
            aside = get('shortInvestments')
            parts.append(f'Net borç [hesaplanan{"" if num(aside) else "; kısa vadeli finansal yatırımlar bilinmiyor, düşülmedi"}]={fmt(sd + ld - cash - (aside or 0))}')
        if num(ni) and num(rev) and rev > 0:
            parts.append(f'Net kâr marjı [hesaplanan]=%{ni / rev * 100:.1f}')
        if num(eq) and num(assets) and assets > 0:
            parts.append(f'Özkaynak/varlık [hesaplanan]=%{eq / assets * 100:.1f}')
        unit = f'bugünkü parayla ({last} satın alma gücü)' if restated else 'nominal TL' if h.get('m') == 'nominal' else 'o dönemin parası, diğer dönemlerle kıyaslanamaz'
        lines += ['', f'[{label(period)}] · {unit}', '; '.join(parts)]
    lines += last_year(h)
    if h.get('w'):
        lines += ['', 'Veri uyarıları:'] + ['- ' + w for w in h['w']]
    if row.get('snap'):
        snap = row['snap']
        lines += ['', f"2026/9 resmî özet ({snap['prov']}, {snap.get('basis') or 'kapsam belirtilmemiş'}): "
                  + ', '.join(f'{k}={fmt(v)}' for k, v in snap['v'].items())]
    return '\n'.join(RULES + ['', '--- VERİ ---'] + lines)


DATE = re.compile(r'\b\d{1,2}\.\d{1,2}\.(?:19|20)\d\d\b')
NUMBER = re.compile(r'(?<![\d.,])(%\s?)?(\d{1,3}(?:[.,  \u202f]\d{3})+(?:[.,]\d+)?|\d+[.,]\d+|\d{4,})(?!\d)')


def amounts(text):
    """(as written, digits) of every figure of four digits or more; percentages and years are left out."""
    found = [(n, re.sub(r'\D', '', n).lstrip('0')) for percent, n in NUMBER.findall(DATE.sub(' ', text)) if not percent]
    return [(n, d) for n, d in found if len(d) >= 4 and not re.fullmatch(r'(19|20)\d\d', n)]


def strange_numbers(answer, text):
    """Figures of the answer that the prompt does not hold (the last digit may be rounded), and how many were compared.
    Texts written from the same day's data have 0 to 2 of 25 to 50; one is refused above max(2, a tenth)."""
    known = {d for _, d in amounts(text)}
    shown = {d: n for n, d in amounts(answer)}   # a figure said twice counts once
    return [n for d, n in shown.items() if not any(k.startswith(d[:-1]) for k in known)], len(shown)


def usable(answer, finish, text=''):
    """Reject short, cut-off or invented replies."""
    strange, compared = strange_numbers(answer, text) if text else ([], 0)
    return finish == 'stop' and len(answer) > 900 and 'Sırada' in answer and len(strange) <= max(2, compared // 10)


def thinking(model):
    """Off where the model lets us: "low" switched it on in the Nemotron models and they spent all 8,000 tokens on it
    (2026-12-23 to 27: 1 to 3 texts a night, the rest empty with finish "length")."""
    return {'effort': 'low', 'exclude': True} if model.startswith(('z-ai/', 'deepseek/')) else {'enabled': False}


def ask(key, model, text):
    body = {'model': model, 'temperature': 0.2, 'max_tokens': 8000, 'reasoning': thinking(model), 'messages': [{'role': 'user', 'content': text}]}
    request = urllib.request.Request(API, json.dumps(body).encode(), {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=120) as response:
        reply = json.load(response)
    if reply.get('usage', {}).get('cost') and model not in DEEPSEEK:
        raise SystemExit('Ücretli yanıt döndü; durduruldu.')     # a free model billed: stop; the DeepSeek fallback is paid on purpose
    choice = reply['choices'][0]
    return (choice['message'].get('content') or '').strip(), reply.get('model') or model, choice.get('finish_reason')


PERIOD = re.compile(r'\d{4}(?:/\d{1,2}(?!\d))?')


def plain_tags(answer):
    """The prompt's bracketed column tags in reader's words: "[2025 yıl sonu, 12 ay]" -> "(2025 yıl sonu)", nothing where that
    period is the last one the line has named. A tag the model changed keeps its words. Until 2026-12-28 the tags were deleted,
    which left figures without their period."""
    def known(tag):
        t = re.fullmatch(r'(\d{4}) yıl sonu, 12 ay|(\d{4}/\d) ara dönem, ilk (\d) ay kümülatif', tag)
        return t and (f'{t[1]} yıl sonu' if t[1] else f'{t[2]}, ilk {t[3]} ay')

    def short(m):
        exact = known(m[2])
        name, before = exact or m[2], answer[:m.start()].rsplit('\n', 1)[-1]
        if exact and PERIOD.findall(before[-60:])[-1:] == PERIOD.findall(exact)[:1]:
            return ''
        return m[1] + name if re.fullmatch(r'\s*(?:[-*]\s*)?', before) else f' ({name})'
    answer = re.sub(r'( ?)\[([^\[\]\n]*(?:yıl sonu, 12 ay|kümülatif)[^\[\]\n]*)\]', short, answer)
    answer = re.sub(r' ?\[Piyasa[^\]\n]*\]', '', answer)
    return re.sub(r'[ \t]*\(\s*[,;.]*\s*\)', '', answer)      # brackets the removed label leaves empty


PRICE = re.compile(r'\bfiyat[ıi]?[^.\d\n]{0,25}?(\d+(?:[.,]\d+)*)\s*TL', re.I)


def contradicts(row, entry):
    """True when a stored text disagrees with the page beside it: it gives the latest net debt without the short-term
    investments (before kap-power@3), or a share price more than a fifth away from today's."""
    v, text = history(row).get('v') or {}, entry.get('text') or ''
    sd, ld, cash, aside = ((v.get(k) or [None])[-1] for k in ('shortDebt', 'longDebt', 'cash', 'shortInvestments'))
    if entry.get('basis') != BASIS and all(num(x) for x in (sd, ld, cash, aside)) and aside and fmt(abs(sd + ld - cash)) in text:
        return True
    m = PRICE.search(text)
    then = entry.get('px') or (price_in(m[1]) if m else None)
    return bool(num(row.get('px')) and then and abs(row['px'] / then - 1) > 0.2)


def price_in(text):
    """'116,0', '39.24' and '1.234,5' -> number; '1.234' is a thousand, as the prompt writes it."""
    if ',' in text or re.fullmatch(r'\d{1,3}(\.\d{3})+', text):
        text = text.replace('.', '').replace(',', '.')
    try:
        return float(text)
    except ValueError:
        return None


def refresh_order(companies, done):
    """Companies to (re)write: first those without an analysis, then those whose analysis rests on an older
    latest period than the company now has (a new statement came out), then those that contradict the page (contradicts), then those written before the figures
    were put in one purchasing power (`basis` missing, 2026-12-22), last those whose period tags were deleted (no
    `tags`, plain_tags), each group by market value."""
    def stale(r):
        old = (done.get(r['c']) or {}).get('periods') or []
        partial = 'financeRevenue' in (history(r).get('v') or {}) and not done[r['c']].get('tags')   # written with the commercial part as revenue (before 2026-12-28)
        return bool(old) and (old[-1] != history(r)['p'][-1] or partial)
    rows = [r for r in companies if r.get('h')]
    missing = [r for r in rows if r['c'] not in done]
    outdated = [r for r in rows if r['c'] in done and stale(r)]
    key = lambda r: -(r.get('mc') or 0)
    wrong = [r for r in rows if r['c'] in done and not stale(r) and contradicts(r, done[r['c']])]
    seen = {r['c'] for r in wrong}
    early = [r for r in rows if r['c'] in done and r['c'] not in seen and not stale(r) and done[r['c']].get('basis') != BASIS]
    untagged = [r for r in rows if r['c'] in done and r['c'] not in seen and not stale(r) and done[r['c']].get('basis') == BASIS and not done[r['c']].get('tags')]
    return [r for group in (missing, outdated, wrong, early, untagged) for r in sorted(group, key=key)]


def save(done):
    """The analyses (a map keyed by code) and their contract sidecar, ai-analyses.meta.json."""
    OUT.write_text(json.dumps(dict(sorted(done.items())), ensure_ascii=False, indent=1) + '\n')
    contract.write_sidecar(OUT, contract.envelope(
        'BIST', as_of=max(a['generatedAt'] for a in done.values())[:10],
        sources=['OpenRouter ücretsiz modeller', 'KAP ve İş Yatırım mali tabloları (statement_basis.py)'],
        coverage={'companies': len(done), 'models': len({a['model'] for a in done.values()})},
        validation='not_validated', methodology='ai-analyses@1',
        limitations=['Yapay zekâ metnidir; sayılar girdideki tablolardan alınır; 27.12.2026\'dan sonra yazılan metinlerde girdide olmayan rakam çoksa metin reddedilir. Yorumlar denetlenmez.',
                     'Her şirketin metni kendi üretim tarihindeki dönemlere dayanır (periods); yatırım tavsiyesi değildir.']))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=40, help='Bu çalıştırmada en çok kaç yeni analiz üretilecek')
    parser.add_argument('--pause', type=float, default=4)
    parser.add_argument('--minutes', type=float, default=25,
                        help='25 dakikadan sonra yeni şirkete başlanmaz (ABD 2026-12-17: yavaş ücretsiz modeller adımı '
                             '1 sa 45 dk tuttu, iş süresi doldu ve çalışma veri kaydı ile yayından önce iptal edildi)')
    args = parser.parse_args()
    key = os.environ.get('OPENROUTER_API_KEY', '').strip()
    if not key:
        sys.exit('OPENROUTER_API_KEY tanımlı değil.')
    spec = importlib.util.spec_from_file_location('site', ROOT / 'research' / 'site.py')
    site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(site)
    data = site.companies()
    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    todo = refresh_order(data['companies'], done)
    made, start, gone = 0, time.monotonic(), set()   # gone: models the provider no longer serves in this run
    for row in todo:
        if made >= args.limit:
            break
        if time.monotonic() - start > args.minutes * 60:
            print(f'{args.minutes:g} dakikalık süre doldu; {made} analiz yazıldı, kalanlar sonraki çalışmada.', flush=True)
            break
        text, answer, used, finish = prompt(row, data['meta']), '', None, None
        paid = bool(os.environ.get('OPENROUTER_ALLOW_PAID', '').strip())
        chain = MODELS + (DEEPSEEK if paid else [])
        if len(gone) == len(chain):
            print('Hiçbir model yanıt vermiyor (404); durduruldu.', flush=True)
            break
        for model in [m for m in chain if m not in gone]:
            try:
                answer, used, finish = ask(key, model, text)
            except urllib.error.HTTPError as error:
                detail = error.read().decode('utf-8', 'replace')[:160]
                print(f"{row['c']} · {model} · HTTP {error.code} {detail}", flush=True)
                if error.code == 404:
                    gone.add(model)
                if error.code == 429 and 'free-models-per-day' in detail and model in MODELS:
                    print('Günlük ücretsiz istek sınırı doldu.', flush=True)
                    if not paid:
                        return          # the paid fallback is off: stop, as before
                    continue
                continue
            except (OSError, ValueError, KeyError) as error:   # also a 200 reply without choices
                print(f"{row['c']} · {model} · {error}", flush=True)
                continue
            if usable(answer, finish, text):
                break
            print(f"{row['c']} · {model} · reddedildi (bitiş: {finish}, {len(answer)} karakter, girdide olmayan sayı: {strange_numbers(answer, text)[0][:6]})", flush=True)
        if not usable(answer, finish, text):
            print(f"{row['c']} · kullanılabilir yanıt yok, atlandı", flush=True)
            continue
        answer = plain_tags(answer)
        done[row['c']] = {'text': answer, 'model': used, 'generatedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                          'periods': history(row)['p'], 'basis': BASIS, 'tags': True,
                          **({'px': row['px'], 'priceDate': data['meta'].get('priceDate')} if num(row.get('px')) else {})}
        save(done)
        made += 1
        print(f"{made}/{args.limit} · {row['c']} · {len(answer)} karakter · {used}", flush=True)
        time.sleep(args.pause)


if __name__ == '__main__':
    main()
