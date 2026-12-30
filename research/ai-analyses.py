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
import ai_facts
import contract

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'ai-analyses.json'
API = 'https://openrouter.ai/api/v1/chat/completions'
MODELS = ['nvidia/nemotron-3-ultra-550b-a55b:free', 'nvidia/nemotron-3.5-super-vl:free',
          'google/gemma-4-31b-it:free', 'z-ai/glm-5.3:free', 'nvidia/nemotron-3.5-lightning:free']   # free fallbacks (checked 2026-12-27)
# Paid fallback on the same OpenRouter key: used only when the free models gave nothing for a company and
# OPENROUTER_ALLOW_PAID is set (a company analysis costs a fraction of a cent on DeepSeek).
DEEPSEEK = ['deepseek/deepseek-v4.1-flash-1214']
# Which figures a text was written from (statement_basis.py); older texts are rewritten. @3 (2026-12-29): net debt less
# short-term investments. The page folds a text of an older basis (site/static/aitext.js).
BASIS = 'kap-power@3'
HEADINGS = ('Özet', 'Güçlü ve zayıf yanlar', 'Neye bakmalı')
MAX_FIGURES = 14   # ten are asked for; a text above this is a list of figures again and is refused
RULES = [
    'Bir şirketin son bilançosunu yatırım bilgisi az olan bir okura anlatıyorsun. Sade ve akıcı Türkçe yaz.',
    'Aşağıdaki bulgular önceden hesaplandı. YALNIZCA bunları kullan: yeni rakam hesaplama, dışarıdan rakam ya da haber ekleme.',
    'Bir değişimin nedeni bulgularda yazmıyorsa neden gösterme (ör. "finansman gideri arttı" deme). Yalnızca bugünkü değeri verilen bir oran için arttı ya da azaldı deme. "3,0 katına çıktı" bulgusunu "3 kat arttı" diye yazma.',
    'Bütün bulguları sayma. En önemli olanları seç ve birbirine bağla: ne değişti, bu şirket için iyi mi kötü mü, hangi bulgu ötekiyle çelişiyor.',
    f'Biçim: tam olarak üç bölüm, başlıkları sırayla "## {HEADINGS[0]}", "## {HEADINGS[1]}", "## {HEADINGS[2]}". Her başlığın altında 2-3 cümlelik tek bir paragraf. Madde işareti ve tablo kullanma.',
    'Bütün metin 90-150 kelime olsun ve en çok 10 rakam içersin. Rakamı bulguda yazdığı biçimde yaz (ör. "2,58 trilyon TL", "%21,7 azaldı").',
    'Bulgularda "Tutarlar nominaldir" yazıyorsa büyümenin bir bölümünün enflasyon olduğunu bir kez söyle. "Enflasyondan arındırılmıştır" yazıyorsa büyümeyi enflasyona bağlama ve nominal deme. Bulgularda olmayan bir bilgiyi "eksik" diye sayma.',
    'Al, sat, tut önerisi, hedef fiyat ve gelecek tahmini yazma.',
]


def num(v):
    return isinstance(v, (int, float))


def fmt(v):
    """Turkish number format (thousands '.', decimal ','), as the site shows figures, so the model copies them so."""
    return f'{v:,.1f}'.replace(',', '_').replace('.', ',').replace('_', '.') if num(v) else 'eksik'


def history(row):
    """The full statement history of a site.companies() row. The list row's `h` keeps only year-ends, the latest
    period and seven fields (site.py, lazy loading); the full one is in `_detail` until site.py writes co/<CODE>.json."""
    return (row.get('_detail') or {}).get('h') or row['h']


def prompt(row):
    """The rules and the findings (ai_facts.py); no table, so the text cannot become one."""
    return '\n'.join(RULES + ['', '--- BULGULAR ---', f"Şirket: {row['c']} · {row['n']}", f"Sektör: {row.get('s') or 'bilinmiyor'}"] + ai_facts.facts(history(row)))


def problems(answer, finish, text):
    """Why a reply is not used, [] when it is: cut off, not in the asked form, too long, or with a figure the findings do not hold."""
    out = []
    if finish != 'stop':
        out.append(f'bitiş: {finish}')
    if [h.strip(' *:') for h in re.findall(r'^#+\s*(.+)$', answer, re.M)] != list(HEADINGS):
        out.append('başlıklar farklı')
    if not 350 <= len(answer) <= 1800:
        out.append(f'{len(answer)} karakter')
    count = len(ai_facts.figures(answer))
    if count > MAX_FIGURES:
        out.append(f'{count} rakam')
    findings = text.split('--- BULGULAR ---')[-1]
    if invented := ai_facts.strange(answer, findings):
        out.append(f'bulgularda olmayan rakam: {invented[:6]}')
    if turned := ai_facts.reversed_moves(answer, findings):
        out.append(f'yönü ters: {turned[:3]}')
    return out + ai_facts.unfounded(answer, findings)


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


PRICE = re.compile(r'\bfiyat[ıi]?[^.\d\n]{0,25}?(\d+(?:[.,]\d+)*)\s*TL', re.I)


def contradicts(row, entry):
    """True when a stored text disagrees with the page beside it: it gives the latest net debt without the short-term
    investments (before kap-power@3), or a share price more than a fifth away from today's."""
    v, text = history(row).get('v') or {}, entry.get('text') or ''
    if 'financeRevenue' in v and entry.get('basis') != BASIS and not entry.get('tags'):   # the commercial part was given as the revenue (before 2026-12-28)
        return True
    if history(row).get('rv') and entry.get('basis') != BASIS:   # written from a year-end the company has corrected since
        return True
    sd, ld, cash, aside = ((v.get(k) or [None])[-1] for k in ('shortDebt', 'longDebt', 'cash', 'shortInvestments'))
    if entry.get('basis') != BASIS and all(num(x) for x in (sd, ld, cash, aside)) and aside and fmt(abs(sd + ld - cash)) in text:
        return True
    m = PRICE.search(text)
    then = price_in(m[1]) if m else None
    return bool(num(row.get('px')) and then and abs(row['px'] / then - 1) > 0.2)


def price_in(text):
    """'116,0', '39.24' and '1.234,5' -> number; '1.234' is a thousand, as the prompt writes it."""
    if ',' in text or re.fullmatch(r'\d{1,3}(\.\d{3})+', text):
        text = text.replace('.', '').replace(',', '.')
    try:
        return float(text)
    except ValueError:
        return None


def check(companies, done):
    """Marks (`faults`) the stored texts of today's basis that the current checks refuse, unmarks the others; -> how many are marked.
    The page folds a marked text and refresh_order puts it early. A text of an older period or basis is folded for that already."""
    marked = 0
    for r in companies:
        entry = done.get(r['c'])
        if not entry:
            continue
        entry.pop('faults', None)
        if r.get('h') and entry.get('basis') == BASIS and (entry.get('periods') or [None])[-1] == history(r)['p'][-1]:
            findings = '\n'.join(ai_facts.facts(history(r)))
            faults = ai_facts.unfounded(entry['text'], findings)
            if ai_facts.strange(entry['text'], findings) or ai_facts.reversed_moves(entry['text'], findings):
                faults.append('Metindeki bir rakam bugünkü hesapla uyuşmuyor.')
            if faults:
                entry['faults'] = faults
                marked += 1
    return marked


def refresh_order(companies, done):
    """Companies to (re)write: those without a text, those whose text rests on an older latest period (a new statement came
    out), those that contradict the page (contradicts), then the rest of an older basis; each group by market value."""
    rows = [r for r in companies if r.get('h')]
    groups = ([], [], [], [])
    for r in rows:
        entry = done.get(r['c'])
        old = (entry or {}).get('periods') or []
        if entry is None:
            groups[0].append(r)
        elif old and old[-1] != history(r)['p'][-1]:
            groups[1].append(r)
        elif entry.get('faults') or contradicts(r, entry):
            groups[2].append(r)
        elif entry.get('basis') != BASIS:
            groups[3].append(r)
    return [r for group in groups for r in sorted(group, key=lambda r: -(r.get('mc') or 0))]


def save(done):
    """The analyses (a map keyed by code) and their contract sidecar, ai-analyses.meta.json."""
    OUT.write_text(json.dumps(dict(sorted(done.items())), ensure_ascii=False, indent=1) + '\n')
    contract.write_sidecar(OUT, contract.envelope(
        'BIST', as_of=max(a['generatedAt'] for a in done.values())[:10],
        sources=['OpenRouter ücretsiz modeller', 'KAP ve İş Yatırım mali tabloları (statement_basis.py)'],
        coverage={'companies': len(done), 'models': len({a['model'] for a in done.values()})},
        validation='not_validated', methodology='ai-analyses@2',
        limitations=['Yapay zekâ metnidir; kap-power@3 metinleri hesaplanmış bulgulardan yazılır (ai_facts.py) ve bulgularda olmayan rakam içeren metin reddedilir. Eski metinler tablolardan yazıldı. Yorumlar denetlenmez.',
                     'Her şirketin metni kendi üretim tarihindeki dönemlere dayanır (periods); yatırım tavsiyesi değildir.']))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=40, help='Bu çalıştırmada en çok kaç yeni analiz üretilecek')
    parser.add_argument('--pause', type=float, default=4)
    parser.add_argument('--minutes', type=float, default=25,
                        help='25 dakikadan sonra yeni şirkete başlanmaz (ABD 2026-12-17: yavaş ücretsiz modeller adımı '
                             '1 sa 45 dk tuttu, iş süresi doldu ve çalışma veri kaydı ile yayından önce iptal edildi)')
    parser.add_argument('--check', action='store_true', help='Yazma; saklanan metinleri bugünkü denetimle yeniden sına (ağ ve anahtar gerekmez)')
    args = parser.parse_args()
    key = os.environ.get('OPENROUTER_API_KEY', '').strip()
    if not key and not args.check:
        sys.exit('OPENROUTER_API_KEY tanımlı değil.')
    spec = importlib.util.spec_from_file_location('site', ROOT / 'research' / 'site.py')
    site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(site)
    data = site.companies()
    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    if done:
        print(f"{check(data['companies'], done)} saklanan metin bugünkü denetimden geçmiyor", flush=True)
        save(done)
    if args.check:
        return
    todo = refresh_order(data['companies'], done)
    made, start, gone = 0, time.monotonic(), set()   # gone: models the provider no longer serves in this run
    for row in todo:
        if made >= args.limit:
            break
        if time.monotonic() - start > args.minutes * 60:
            print(f'{args.minutes:g} dakikalık süre doldu; {made} analiz yazıldı, kalanlar sonraki çalışmada.', flush=True)
            break
        text, answer, used, finish = prompt(row), '', None, None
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
            faults = problems(answer, finish, text)
            if not faults:
                break
            print(f"{row['c']} · {model} · reddedildi ({'; '.join(faults)})", flush=True)
        if problems(answer, finish, text):
            print(f"{row['c']} · kullanılabilir yanıt yok, atlandı", flush=True)
            continue
        done[row['c']] = {'text': answer, 'model': used, 'generatedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                          'periods': history(row)['p'], 'basis': BASIS}
        save(done)
        made += 1
        print(f"{made}/{args.limit} · {row['c']} · {len(answer)} karakter · {used}", flush=True)
        time.sleep(args.pause)


if __name__ == '__main__':
    main()
