"""Broker scorecard: how brokers' stop-loss trade ideas actually played out.

Takes every idea with an entry/reference price, a target and a stop from
data/broker-calls.json (Paratic) and data/foreks-reports.json (Foreks), keeps
them in data/broker-scorecard.json so the record outlives the 60-day source
windows, and checks each one against Yahoo Finance daily highs and lows from
its publication day:
- 'hedef'  the first target was reached before the stop;
- 'stop'   the stop was reached first;
- 'belirsiz' a day touched both and daily bars cannot tell which came first
           (left out of the hit rate);
- 'süre'   neither within the horizon (10 trading days for short-term ideas,
           30 for medium-term ones); result is the close on the last day;
- 'açık'   the horizon has not passed yet;
- 'alınamadı' the price never came back to the reference within the horizon, so nobody could deal
           at it (TKNSA 2026-11-30: reference 10.53, locked limit-up at 11.58 all day). Until
           2026-12-29 such ideas counted as targets reached. Left out of the hit rate.
The watch starts on the day the reference is dealt. When that day opens beyond the reference and also
touches the target, the order of the two is unknown: 'belirsiz', unless the stop was not touched and the day closed at
or above the target, which can only be after the purchase: 'hedef'. An idea whose reference is the closing
price of its own publication day was written after that session and is watched from the next one.
Results are in % from the reference price, without costs. An idea whose
reference price is more than 15% from that day's close is skipped as a likely
misread or unadjusted price. When the broker's own report closes an idea
(İş Yatırım's ledger, Şeker Yatırım's list), that record is kept beside it as `own`:
until 2026-12-29 it replaced the check, and İş Yatırım, which counts closing prices
and holds past its stop, stood in one table with brokers whose stops were taken at
the day's low (average -3.14% against -0.8% by the same rule).
"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'broker-scorecard.json'
CHART = 'https://query1.finance.yahoo.com/v8/finance/chart/{}.IS?range=6mo&interval=1d'
METHOD = 'broker-scorecard@3'
ISTANBUL = timezone(timedelta(hours=3))
HORIZON = {'kısa': 10, 'orta': 30, 'uzun': 60}


def load(name, default):
    path = DATA / name
    return json.loads(path.read_text()) if path.exists() else default


def daily(code):
    request = Request(CHART.format(code), headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as r:
                result = json.load(r)['chart']['result'][0]
            q = result['indicators']['quote'][0]
            rows = []
            # Yahoo often gives the newest session a high and a low but no close until the next one: the same reply holds the
            # last price and its time, which is that session's close once the closing auction is over.
            meta = result.get('meta') or {}
            last = datetime.fromtimestamp(meta['regularMarketTime'], ISTANBUL) if meta.get('regularMarketTime') else None
            if last and q['close'][-1] is None and last.strftime('%H:%M') >= '18:05' \
                    and last.date() == datetime.fromtimestamp(result['timestamp'][-1], ISTANBUL).date():
                q['close'][-1] = meta.get('regularMarketPrice')
            for t, o, h, l, c in zip(result['timestamp'], q['open'], q['high'], q['low'], q['close']):
                if None not in (h, l, c):
                    rows.append((datetime.fromtimestamp(t, ISTANBUL).strftime('%Y-%m-%d'), *(round(v, 4) if v is not None else None for v in (h, l, c, o))))   # float32: a low of 73.80000305 is 73.8
            time.sleep(0.3)
            return rows
        except (OSError, KeyError, IndexError, TypeError, ValueError):
            time.sleep(2 * (attempt + 1))
    return None


def collect():
    ideas = {}
    calls = load('broker-calls.json', {'ideas': {}})
    for url, art in calls['ideas'].items():
        for x in art['rows']:
            if x.get('broker') and x.get('stop') is not None and x.get('targets') and x.get('entry'):
                ideas[f"{x['broker']}|{x['code']}|{art['date']}|{x['entry']}"] = {
                    'broker': x['broker'], 'code': x['code'], 'date': art['date'], 'entry': x['entry'], 'target': x['targets'][0],
                    'stop': x['stop'], 'side': 'AL', 'horizon': 'kısa', 'url': url, 'via': 'Paratic'}
    foreks = load('foreks-reports.json', {'ideas': {}})
    for rep in foreks['ideas'].values():
        for x in rep['rows']:
            day = x.get('since') or rep['date']
            if x.get('stop') is not None and x.get('targets') and x.get('entry') and day and rep.get('broker'):
                ideas[f"{rep['broker']}|{x['code']}|{day}|{x['entry']}"] = {
                    'broker': rep['broker'], 'code': x['code'], 'date': day, 'entry': x['entry'], 'target': x['targets'][0],
                    'stop': x['stop'], 'side': x.get('side', 'AL'), 'horizon': x.get('horizon') or 'kısa', 'url': rep['url'], 'via': 'Foreks',
                    'record': {k: x[k] for k in ('status', 'exit', 'result', 'exitDate') if x.get(k) is not None} or None}
    return ideas


def judge(idea, bars, today):
    up = idea['side'] != 'SAT'
    if (idea['target'] > idea['entry']) != up or (idea['stop'] < idea['entry']) != up:
        return {'outcome': 'geçersiz'}
    days = [b for b in bars if b[0] >= idea['date']]
    if not days:
        return {'outcome': 'açık', 'days': 0}
    if abs(days[0][3] / idea['entry'] - 1) > 0.15:
        return {'outcome': 'geçersiz'}
    before = [b for b in bars if b[0] < idea['date']]
    if days[0][0] == idea['date'] and abs(days[0][3] - idea['entry']) < 0.005 and before and abs(before[-1][3] - idea['entry']) >= 0.005:
        days = days[1:]
        if not days:
            return {'outcome': 'açık', 'days': 0}
    limit = HORIZON.get(idea['horizon'], 10)
    sign = 1 if up else -1
    pct = lambda price: round((price / idea['entry'] - 1) * 100 * sign, 2)
    held = False
    for n, (d, high, low, close, *more) in enumerate(days[:limit], start=1):
        first = more[0] if more and more[0] else None
        if not held:
            if low > idea['entry'] if up else high < idea['entry']:
                continue                       # the reference was not dealt today
            held = True
            beyond = first and (first > idea['entry'] if up else first < idea['entry'])
            if beyond and (high >= idea['target'] if up else low <= idea['target']):
                sure = (close >= idea['target'] and low > idea['stop']) if up else (close <= idea['target'] and high < idea['stop'])
                return {'outcome': 'hedef', 'days': n, 'end': d, 'result': pct(idea['target'])} if sure else {'outcome': 'belirsiz', 'days': n, 'end': d}
            first = None
        # A later day that opens beyond a level is dealt at the open: a stop at 10 with an opening at 9 loses to 9.
        if first and (first <= idea['stop'] if up else first >= idea['stop']):
            return {'outcome': 'stop', 'days': n, 'end': d, 'result': pct(first)}
        if first and (first >= idea['target'] if up else first <= idea['target']):
            return {'outcome': 'hedef', 'days': n, 'end': d, 'result': pct(first)}
        hit_stop = low <= idea['stop'] if up else high >= idea['stop']
        hit_target = high >= idea['target'] if up else low <= idea['target']
        if hit_stop and hit_target:
            return {'outcome': 'belirsiz', 'days': n, 'end': d}
        if hit_stop:
            return {'outcome': 'stop', 'days': n, 'end': d, 'result': pct(idea['stop'])}
        if hit_target:
            return {'outcome': 'hedef', 'days': n, 'end': d, 'result': pct(idea['target'])}
    if not held:
        return {'outcome': 'alınamadı', 'days': limit, 'end': days[limit - 1][0]} if len(days) >= limit else {'outcome': 'açık', 'days': len(days), 'waiting': True}
    if len(days) >= limit:
        d, close = days[limit - 1][0], days[limit - 1][3]
        return {'outcome': 'süre', 'days': limit, 'end': d, 'result': pct(close)}
    return {'outcome': 'açık', 'days': len(days), 'result': pct(days[-1][3])}


def main():
    old = load('broker-scorecard.json', {'ideas': {}})
    ideas = {k: x for k, x in old['ideas'].items() if x.get('broker')}   # a record needs its broker; read again below once named
    def repeat_of(idea):
        # Running lists repeat an open idea daily ("devam eden"): keep the first publication.
        for k, x in ideas.items():
            if (x['broker'], x['code'], x['entry'], x['target'], x['stop']) == (idea['broker'], idea['code'], idea['entry'], idea['target'], idea['stop']) \
                    and x['date'] < idea['date'] <= (datetime.fromisoformat(x['date']) + timedelta(days=21)).strftime('%Y-%m-%d'):
                return k
        return None

    for key, idea in sorted(collect().items(), key=lambda kv: kv[1]['date']):
        record = idea.pop('record', None)
        key = repeat_of(idea) or key
        ideas.setdefault(key, idea)
        if record and record.get('status') == 'kapalı' and record.get('result') is not None:
            x = ideas[key]
            up = x['side'] != 'SAT'
            exit_ = record.get('exit')
            outcome = 'hedef' if exit_ is not None and (exit_ >= x['target'] if up else exit_ <= x['target']) else \
                'stop' if exit_ is not None and (exit_ <= x['stop'] if up else exit_ >= x['stop']) else 'süre'
            x['own'] = {'outcome': outcome, 'result': record['result'], 'end': record.get('exitDate')}
    for x in ideas.values():
        if x.get('by') == 'kurum':      # stored before the rule above: its own record moves aside, the idea is checked like the others
            x.setdefault('own', {k: x.get(k) for k in ('outcome', 'result', 'end')})
            for k in ('by', 'outcome', 'result', 'end', 'days'):
                x.pop(k, None)
    if old.get('methodologyVersion') != METHOD:      # a new rule: every idea is judged again
        for x in ideas.values():
            for k in ('outcome', 'result', 'end', 'days', 'waiting'):
                x.pop(k, None)
    today = datetime.now(ISTANBUL).strftime('%Y-%m-%d')
    todo = sorted({x['code'] for x in ideas.values() if x.get('outcome') in (None, 'açık')})
    bars = {}
    for code in todo:
        rows = daily(code)
        if rows:
            bars[code] = rows
    for idea in ideas.values():
        if idea.get('outcome') in (None, 'açık') and idea['code'] in bars:
            idea.pop('waiting', None)
            idea.pop('result', None)
            idea.update(judge(idea, bars[idea['code']], today))
    cutoff = (datetime.now(ISTANBUL) - timedelta(days=365)).strftime('%Y-%m-%d')
    ideas = {k: v for k, v in ideas.items() if v['date'] >= cutoff}
    brokers = {}
    for x in ideas.values():
        if x.get('outcome') in (None, 'geçersiz'):
            continue
        b = brokers.setdefault(x['broker'], {'n': 0, 'hedef': 0, 'stop': 0, 'süre': 0, 'açık': 0, 'belirsiz': 0, 'alınamadı': 0, 'results': [], 'days': []})
        b['n'] += 1
        b[x['outcome']] += 1
        if x['outcome'] in ('hedef', 'stop', 'süre') and x.get('result') is not None:
            b['results'].append(x['result'])
            if x.get('days'):
                b['days'].append(x['days'])
    for b in brokers.values():
        closed = b['hedef'] + b['stop'] + b['süre']
        b['hit'] = round(b['hedef'] / closed * 100, 1) if closed else None
        b['avg'] = round(sum(b['results']) / len(b['results']), 2) if b['results'] else None
        b['avgDays'] = round(sum(b['days']) / len(b['days']), 1) if b['days'] else None
        del b['results'], b['days']
    meta = contract.envelope('BIST', as_of=datetime.now(ISTANBUL).date(), sources=['Aracı kurum fikirleri (Paratic, Foreks)', 'Yahoo Finance günlük fiyat'], coverage={'brokers': len(brokers), 'ideas': len(ideas)}, validation='passed', methodology=METHOD, limitations=['Yalnızca giriş, hedef ve stop seviyesi verilen fikirler; sonuç günün en yüksek ve en düşük fiyatıyla ölçülür; referans fiyatından hiç işlem görmeyen fikir sayılmaz; kurumun kendi kapanış kaydı karneye girmez.'])
    OUT.write_text(json.dumps({**meta, 'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'), 'source': 'Yahoo Finance günlük fiyatlar',
                               'brokers': dict(sorted(brokers.items(), key=lambda kv: -kv[1]['n'])), 'ideas': ideas},
                              ensure_ascii=False, indent=1) + '\n')
    counts = {}
    for x in ideas.values():
        counts[x.get('outcome')] = counts.get(x.get('outcome'), 0) + 1
    print(f'{len(ideas)} öneri · {len(brokers)} kurum · {counts}')


if __name__ == '__main__':
    main()
