"""Founders of the coins on the Kripto page and what else they founded (data/crypto-founders.json).

Facts with a source, no judgement and no score. Two sources:
- Wikidata (CC0; one SPARQL query to query.wikidata.org): coins with a CoinMarketCap id (P5777) and their founders
  (P112 founded by, P170 creator, P61 inventor) or the founders of the organisation that develops or owns them
  (P178, P127 -> P112); for each founder, the other items they founded (P112) - the track record.
- research/crypto-founders-seed.json (hand-made): founders as an English Wikipedia article names them, for coins
  Wikidata has no founder for. Each name is checked against the article text (Wikipedia API extract): it must appear
  in the same sentence as a founding verb (found, create, launch, invent, establish, start, conceive).
  Developing, designing or owning a project is not founding it. A name that fails is not published (listed under
  `unverified`); a check is reused for VERIFY_DAYS while the rule (RULE) is unchanged.
A founder is matched across coins by name, so a person who founded two coins on the page shows both. A coin with no
record has no founder entry: no record is not the same as an anonymous team.
Usage: python research/crypto-founders.py [--out data]
"""
import argparse
import json
import re
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'crypto-founders@1'
SEED = Path(__file__).with_name('crypto-founders-seed.json')
WIKIDATA = 'https://query.wikidata.org/sparql'
WIKIPEDIA = 'https://en.wikipedia.org/w/api.php'
# Wikimedia asks automated clients for a descriptive User-Agent with a way to reach the operator (the site's URL).
AGENT = 'MercekResearch/1.0 (https://mehmetciftciunipd.github.io/bist-mercek/; static research site)'
VERIFY_DAYS = 30
RULE = 2       # 1: within 250 characters of a broad verb list (passed backers, owners and developers); 2: same sentence
VERB = re.compile(r'\b(?:co-?)?found|\bcreat|\blaunch|\binvent|\bestablish|\bstart|\bconceiv', re.I)
SENTENCE = re.compile(r'(?<=[.!?])\s+(?=[A-Z"“(])|\n+')
# CoinMarketCap slug (Wikidata P5777) -> CoinGecko id where neither the id nor the coin's name gives it (checked 2026-12-19)
ALIASES = {'polkadot-new': 'polkadot'}

QUERY = """
SELECT ?coin ?cmc ?person ?personLabel ?human ?via ?viaLabel ?article WHERE {
  ?coin wdt:P5777 ?cmc .
  { ?coin wdt:P112|wdt:P170|wdt:P61 ?person . }
  UNION
  { ?coin wdt:P178 ?via . ?via wdt:P112 ?person . }
  BIND(EXISTS { ?person wdt:P31 wd:Q5 } AS ?human)
  OPTIONAL { ?article schema:about ?person ; schema:isPartOf <https://en.wikipedia.org/> . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}"""
OTHERS = """
SELECT ?person ?other ?otherLabel ?cmc WHERE {
  VALUES ?person { %s }
  ?other wdt:P112 ?person .
  OPTIONAL { ?other wdt:P5777 ?cmc . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}"""


# Wikidata statements left out: PancakeSwap was started by anonymous developers; Binance only invested in it later.
WRONG = {('pancakeswap-token', 'Q51403327')}
# "Solana Labs" and "Solana Foundation" beside Solana: the coin's own developer, not another project
OWN = r'(?:labs?|foundation|inc|ltd|network|protocol|project)*'


def fetch(url, data=None, tries=4):
    """JSON from a Wikimedia endpoint, retried on errors with a growing wait (Retry-After on 429)."""
    for attempt in range(tries):
        try:
            req = Request(url, data=data, headers={'User-Agent': AGENT, 'Accept': 'application/sparql-results+json, application/json'})
            with urlopen(req, timeout=60) as r:
                return json.load(r)
        except (OSError, ValueError) as e:
            if attempt == tries - 1:
                raise RuntimeError(f'{url.split("?")[0]}: {e}') from e
            wait = 10.0 * (attempt + 1)
            if getattr(e, 'code', None) == 429:
                try:
                    wait = min(120.0, max(5.0, float(e.headers.get('Retry-After'))))
                except (TypeError, ValueError, AttributeError):
                    pass
            time.sleep(wait)


def sparql(query, get=fetch):
    return get(WIKIDATA, data=urlencode({'query': query, 'format': 'json'}).encode())['results']['bindings']


def norm(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def qid(uri):
    return uri.rsplit('/', 1)[-1] if uri else None


def gecko_id(cmc, coins):
    """CoinGecko id of a CoinMarketCap slug among `coins` ({id: {name, ...}}), or None."""
    if cmc in ALIASES:
        return ALIASES[cmc] if ALIASES[cmc] in coins else None
    if cmc in coins:
        return cmc
    hits = [i for i, c in coins.items() if norm(c['name']) == norm(cmc)]
    return hits[0] if len(hits) == 1 else None


def wikidata(coins, get=fetch):
    """{coin id: [founder]} and {person qid: [other foundings]} from Wikidata."""
    founders, developers = {}, {}
    for b in sparql(QUERY, get):
        cid = gecko_id(b['cmc']['value'], coins)
        if not cid or (cid, qid(b['person']['value'])) in WRONG:
            continue
        if b.get('via'):
            developers.setdefault(cid, set()).add(b['viaLabel']['value'])
        p = dict(name=b['personLabel']['value'], qid=qid(b['person']['value']), human=b['human']['value'] == 'true',
                 source='wikidata', url='https://www.wikidata.org/wiki/' + qid(b['person']['value']))
        if b.get('article'):
            p['wiki'] = b['article']['value']
        if b.get('via'):
            p['via'] = b['viaLabel']['value']
        if re.fullmatch(r'Q\d+', p['name']):                      # no English label
            continue
        lst = founders.setdefault(cid, [])
        same = next((x for x in lst if x['qid'] == p['qid']), None)
        if same is None:
            lst.append(p)
        elif 'via' not in p:                                      # named as the coin's own founder too
            same.pop('via', None)
    for cid, lst in founders.items():
        for p in lst:
            if developers.get(cid):
                p['developers'] = sorted(developers[cid])
    people = sorted({p['qid'] for lst in founders.values() for p in lst if p['human']})
    others = {}
    for i in range(0, len(people), 80):
        for b in sparql(OTHERS % ' '.join('wd:' + q for q in people[i:i + 80]), get):
            name = b['otherLabel']['value']
            if re.fullmatch(r'Q\d+', name):
                continue
            o = dict(name=name, qid=qid(b['other']['value']))
            cid = gecko_id(b['cmc']['value'], coins) if b.get('cmc') else None
            if cid:
                o['coin'] = cid
            lst = others.setdefault(qid(b['person']['value']), [])
            if all(x['qid'] != o['qid'] for x in lst):
                lst.append(o)
    return founders, others


def verified(text, name):
    """True when `name` appears in a sentence of `text` that has a founding verb."""
    return any(name in s and VERB.search(s) for s in SENTENCE.split(text))


def article(title, get=fetch):
    """(plain text, canonical URL) of an English Wikipedia article, following redirects; ('', None) when missing."""
    url = WIKIPEDIA + '?' + urlencode(dict(action='query', prop='extracts|info', explaintext=1, redirects=1, inprop='url',
                                           titles=title, format='json', formatversion=2))
    reply = get(url)
    page = ((reply.get('query') or {}).get('pages') or [{}])[0]
    if page.get('missing') or page.get('invalid'):
        return '', None
    if not page.get('extract'):                                    # throttled or an error object: not an answer
        raise RuntimeError(f'no extract for {title}: {str(reply)[:120]}')
    return page['extract'], page.get('fullurl') or 'https://en.wikipedia.org/wiki/' + quote(page['title'].replace(' ', '_'))


def check_seed(seed, previous, today, get=fetch):
    """{coin id: {at, url, ok: [names], failed: [names]}}: previous checks younger than VERIFY_DAYS (for the same
    article and names, and with an article found) are kept; a failed fetch keeps the previous check when there is one."""
    out = {}
    for cid, entry in seed.items():
        prev = previous.get(cid)
        names = list(entry['founders'])
        # a check that found no article is not reused: the next run asks again
        if prev and prev.get('url') and prev.get('rule') == RULE and prev.get('article') == entry['article'] and sorted(prev['ok'] + prev['failed']) == sorted(names) \
                and (date.fromisoformat(today) - date.fromisoformat(prev['at'])).days < VERIFY_DAYS:
            out[cid] = prev
            continue
        try:
            text, url = article(entry['article'], get)
        except RuntimeError:
            if prev and prev.get('rule') == RULE:                     # a check under an older rule is not kept
                out[cid] = prev
            continue
        ok = [n for n in names if text and verified(text, n)]
        out[cid] = dict(at=today, rule=RULE, article=entry['article'], url=url, ok=ok, failed=[n for n in names if n not in ok])
        time.sleep(2)                                              # Wikimedia's API etiquette (shared runner IPs)
    return out


def merge(coins, wd, seed, checks):
    """{coin id: [founder]}: Wikidata first, then the seed's checked names not already there."""
    out = {}
    for cid in coins:
        lst = [dict(p) for p in wd.get(cid, [])]
        entry, check = seed.get(cid), checks.get(cid)
        if entry and check:
            for n in check['ok']:
                if all(norm(p['name']) != norm(n) for p in lst):
                    lst.append(dict(name=n, human=True, source='wikipedia', url=check['url'],
                                    **({'via': entry['org']} if entry.get('org') else {}),
                                    **({'pseudonym': True} if n in entry.get('pseudonym', []) else {})))
        if lst:
            out[cid] = lst
    return out


def people(founders, others, coins):
    """{normalised name: {name, coins: [ids by rank], others: [...]}} for human founders."""
    out = {}
    for cid, lst in founders.items():
        for p in lst:
            if not p.get('human', True):
                continue
            rec = out.setdefault(norm(p['name']), dict(name=p['name'], coins=[], others=[]))
            if cid not in rec['coins']:
                rec['coins'].append(cid)
            for o in others.get(p.get('qid'), []):
                if o.get('coin') in rec['coins'] or any(x['qid'] == o['qid'] for x in rec['others']):
                    continue
                rec['others'].append(o)
            if p.get('wiki') and 'wiki' not in rec:
                rec['wiki'] = p['wiki']
            if p.get('qid') and 'qid' not in rec:
                rec['qid'] = p['qid']
            for v in [p.get('via'), *p.get('developers', [])]:
                if v:
                    rec.setdefault('via', set()).add(norm(v))
            if p.get('via'):                                       # founder of the company behind the coin, not of the coin
                rec.setdefault('companies', {})[cid] = p['via']
            if p.get('source') == 'wikipedia' and 'src' not in rec:
                rec['src'] = p['url']
    for rec in out.values():
        rec['coins'].sort(key=lambda i: coins[i].get('rank') or 10 ** 6)
        # not a separate project: one of the person's coins (Wikidata "Solana" beside the coin Solana) or the company
        # that develops it (Ripple for XRP)
        same = {norm(coins[i]['name']) for i in rec['coins']} | rec.pop('via', set())
        rec['others'] = [o for o in rec['others'] if o.get('coin') not in rec['coins'] and norm(o['name']) not in same
                         and not any(re.fullmatch(re.escape(s) + OWN, norm(o['name'])) for s in same if s)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=ROOT / 'data')
    args = ap.parse_args()
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    path = args.out / 'crypto-founders.json'
    prior = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    coins = {}
    for name in ('crypto.json', 'crypto-new.json'):
        f = args.out / name
        if f.exists():
            for c in json.loads(f.read_text(encoding='utf-8')).get('coins') or []:
                coins.setdefault(c['id'], dict(sym=c['sym'], name=c['name'], rank=c.get('rank')))
    if not coins:
        sys.exit('no coins in crypto.json or crypto-new.json')
    seed = json.loads(SEED.read_text(encoding='utf-8'))['coins']
    try:
        wd, others = wikidata(coins)
        wd_at = today
    except (RuntimeError, KeyError) as e:                          # keep the previous Wikidata part
        print(f'Wikidata okunamadı ({str(e)[:80]}); önceki kayıt kullanılıyor')
        wd, others, wd_at = prior.get('wikidata') or {}, prior.get('wikidataOthers') or {}, prior.get('wikidataAt')
    checks = check_seed(seed, prior.get('checks') or {}, today)
    founders = merge(coins, wd, seed, checks)
    folks = people(founders, others, coins)
    unverified = {cid: c['failed'] for cid, c in checks.items() if c['failed']}
    doc = dict(version=VERSION, fetchedAt=now.isoformat(timespec='seconds'), wikidataAt=wd_at,
               coins=founders, people=dict(sorted(folks.items())), coverage=dict(coins=len(coins), withFounder=len(founders)),
               unverified=unverified, checks=checks, wikidata=wd, wikidataOthers=others,
               sources=dict(wikidata='Wikidata (CC0): P112 kurucu, P170 yaratıcı, P61 mucit; geliştiren kuruluşun kurucuları',
                            wikipedia='İngilizce Wikipedia makaleleri (CC BY-SA); adlar makale metninde kurma fiiliyle birlikte aranır'))
    tmp = path.with_name('.' + path.name + '.tmp')
    tmp.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    tmp.replace(path)
    print(f'{len(founders)} of {len(coins)} coins with a founder record, {len(folks)} people, '
          f'{sum(len(v) for v in unverified.values())} seed names not verified')


if __name__ == '__main__':
    main()
