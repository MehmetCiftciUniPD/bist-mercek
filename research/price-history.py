"""Collect five years of weekly closing prices from Yahoo Finance.

Writes data/price-history.json and data/price-history-gaps.json. Nothing else
is touched. Safeguards against bad series:

- a series is kept only if its dates rise strictly, every close is positive
  and it has at least 20 points;
- bars after the market snapshot's date are dropped, and the last close must
  agree with the İş Yatırım price in that snapshot (within 3%), which catches
  wrong tickers and unadjusted splits;
- Yahoo stamps a weekly bar with the first day of its week (Istanbul
  midnight) but its close is the week's last close; each point is dated with
  the last weekday of its week (at most the reference day), so a
  lookup "close on or before day X" never reads a later close;
- a bonus issue announced on KAP is applied only where Yahoo's daily closes
  show the unadjusted cliff (a one-day drop beyond BIST's 10% limit that
  matches the ratio); Yahoo has usually adjusted it already;
- a weekly move above x2.5 or below x0.4 usually means a split or bonus issue
  Yahoo did not adjust for; the series is cut so that it starts after the last
  such move, and the cut date is stored; a jump that İş Yatırım's official
  closes do not show (price_checks.py, source_error) is bridged first with the
  official return of that day ('brg') when the result agrees with İş Yatırım's
  adjusted closes around it; nothing else is rescaled;
- if fewer than 80% of the priced issuers pass, the previous file is kept.

Closes are split-adjusted, in nominal TL, not adjusted for dividends.
Yahoo's endpoint is unofficial; treat it as a convenience source.
"""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import contract
import isyatirim
import price_checks

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
API = 'https://query1.finance.yahoo.com/v8/finance/chart/{}.IS?range=5y&interval=1wk'
RAW = 'https://query1.finance.yahoo.com/v8/finance/chart/{}?range=5y&interval=1wk'
BENCHMARKS = {'XU100': ('XU100.IS', 'TRY', 'BIST 100 endeksi'), 'USDTRY': ('USDTRY=X', 'TRY', 'Dolar/TL'), 'GOLD': ('GC=F', 'USD', 'Altın (ons, dolar)'),
              'EURTRY': ('EURTRY=X', 'TRY', 'Euro/TL'),
              # Market strip (site top bar); weekly closes like the others.
              'XU030': ('XU030.IS', 'TRY', 'BIST 30 endeksi'), 'XBANK': ('XBANK.IS', 'TRY', 'BIST Banka endeksi'),
              'XUSIN': ('XUSIN.IS', 'TRY', 'BIST Sınai endeksi'), 'BRENT': ('BZ=F', 'USD', 'Brent petrol (vadeli, dolar/varil)'),
              'VIX': ('^VIX', 'USD', 'VIX oynaklık endeksi'), 'US10Y': ('^TNX', 'USD', 'ABD 10 yıllık tahvil getirisi (%)')}
# Only XU100, dollar and gold are required; a missing optional series does not hold back the others.
OPTIONAL = {'EURTRY', 'XU030', 'XBANK', 'XUSIN', 'BRENT', 'VIX', 'US10Y'}
# A week-on-week move outside (1/x, x) rejects the series as broken; VIX can double in a week (Feb 2018, Mar 2020).
JUMP = {'VIX': 4.0}
EPOCH = date(1970, 1, 1)
OUT, GAPS = DATA / 'price-history.json', DATA / 'price-history-gaps.json'
DAILY = 'https://query1.finance.yahoo.com/v8/finance/chart/{}.IS?period1={}&period2={}&interval=1d'
TOLERANCE = 0.03
IST = 3 * 3600


def week_end(stamp, reference_day):
    """Day number of the last weekday (Mon-Fri) of the week a Yahoo weekly bar starts in."""
    day = (stamp + IST) // 86400 + 6
    while (day + 3) % 7 > 4:   # day 0 (1970-01-01) was a Thursday; 5, 6 = Saturday, Sunday
        day -= 1
    return min(day, int(reference_day))


def cliff(code, event_day, factor):
    """Day of an unadjusted bonus cliff in Yahoo's daily closes near the KAP date, or None."""
    try:
        payload = fetch(code, DAILY.format(code, (event_day - 15) * 86400, (event_day + 70) * 86400))
    except (OSError, ValueError, HTTPException):
        return None
    result = (((payload or {}).get('chart') or {}).get('result') or [None])[0]
    if not result:
        return None
    rows = [((t + IST) // 86400, c) for t, c in zip(result.get('timestamp') or [], result['indicators']['quote'][0].get('close') or []) if c]
    for (_, a), (day, b) in zip(rows, rows[1:]):
        if b / a < 0.88 and abs(b / a / factor - 1) < 0.12:
            return day
    return None


def divide_cliffs(points, bonuses, find):
    """(points, adjusted): the closes before each bonus cliff divided by its ratio, once per cliff. One bonus issue has several
    notices (decision, approval, registration), and each finds the same cliff."""
    adjusted = []
    for event_day, pct, url in bonuses:
        factor = 1 / (1 + pct / 100)
        if factor > 0.88:
            continue   # within the daily price limit: cannot be told apart from trading
        day = find(event_day, factor)
        if day is None or any(x['day'] == day for x in adjusted):
            continue
        points = [(d, round(c * factor, 4)) if d < day else (d, c) for d, c in points]
        adjusted.append({'day': day, 'factor': round(factor, 6), 'url': url})
    return points, adjusted


def fetch(code, url=API):
    request = Request(url.format(code), headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
    for attempt in range(4):
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 404:
                return None
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))
        except (OSError, ValueError, HTTPException):
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))


# A weekly move from this size on is tried as a bridge. Below weekly_breaks' 20%, because every bridge must agree with the
# official adjusted closes anyway (CANTE 2026-01-30: -15% here, +1% on the exchange).
CONFIRM = 0.08


def checked_bridge(code, weekly, moves):
    """price_checks.bridge() with only the bridges that agree with İş Yatırım's adjusted closes; the rest stay breaks."""
    fixed = price_checks.bridge(weekly, moves, confirm=CONFIRM)
    d, bad = fixed['d'], set()
    for week, _ in fixed.get('brg') or []:
        i = d.index(week)
        try:
            official = isyatirim.history(code, EPOCH + timedelta(days=d[max(0, i - 3)] - 9), EPOCH + timedelta(days=d[min(len(d) - 1, i + 4)] + 1), cache={})
        except Exception as error:      # no second opinion: the break stays
            print(f'{code}: köprü denetlenemedi ({error})')
            official = None
        if not price_checks.bridge_agrees(fixed, week, official):
            bad.add(i)
    if not bad:
        return fixed
    inside = lambda m: any(d[i - 1] < m['d'] <= d[i] for i in bad)
    fewer = [m for m in moves if not (m.get('scale') and inside(m))]
    if len(fewer) < len(moves):    # a smaller scale error in the same week can be undone days later (AKYHO 2024-08-22)
        return checked_bridge(code, weekly, fewer)
    print(f'{code}: resmî fiyatla tutmayan köprü yok sayıldı ({len(bad)})')
    return price_checks.bridge(weekly, [m for m in moves if not inside(m)], confirm=CONFIRM)


def series(code, reference, reference_day, bonuses=(), moves=None, wrong=()):
    """Return ({'d': day numbers, 'c': closes}, None) or (None, reason)."""
    try:
        payload = fetch(code)
    except (OSError, ValueError, HTTPException) as error:
        return None, f'Yahoo yanıt vermedi: {error}'
    result = ((payload or {}).get('chart') or {}).get('result') or []
    if not result:
        return None, 'Yahoo bu kod için veri döndürmedi'
    result = result[0]
    if (result.get('meta') or {}).get('currency') != 'TRY':
        return None, 'Para birimi TL değil'
    stamps = result.get('timestamp') or []
    closes = (result.get('indicators', {}).get('quote') or [{}])[0].get('close') or []
    points, last_day, bridged = [], None, None
    for stamp, close in zip(stamps, closes):
        if close is None:
            continue
        start = (stamp + IST) // 86400
        if start > reference_day:
            # A bar after the reference close holds a session still in progress.
            break
        if close <= 0 or (last_day is not None and start < last_day):   # the same day twice: the later point replaces it below
            return None, 'Seri bozuk (tarih sırası veya sıfır/negatif fiyat)'
        day = week_end(stamp, reference_day)
        if points and start - last_day < 6:
            # Yahoo adds the latest session as an extra point inside the current
            # week's bar; keep one point per week (the later one).
            points.pop()
        points.append((day, round(close, 2 if close >= 10 else 4)))
        last_day = start
    points = price_checks.right_weeks(points, wrong)      # Fridays whose Yahoo close is not the exchange's (2022-12-16)
    # Bonus issues announced on KAP: only where Yahoo's daily closes still show
    # the cliff are earlier prices divided by the ratio.
    points, adjusted = divide_cliffs(points, bonuses, lambda day, factor: cliff(code, day, factor))
    if moves:   # a jump the official series does not show is Yahoo's scale error, not a break
        fixed = checked_bridge(code, {'d': [d for d, _ in points], 'c': [c for _, c in points]}, moves)
        bridged, points = fixed.get('brg'), list(zip(fixed['d'], fixed['c']))
    cut = None
    for i in range(len(points) - 1, 0, -1):
        move = points[i][1] / points[i - 1][1]
        if move > 2.5 or move < 0.4:
            cut = points[i][0]
            points = points[i:]
            break
    if len(points) < 8:   # recent IPOs have only a few months of weeks
        return None, 'Yeterli fiyat noktası yok' + (' (düzeltilmemiş bölünme sonrası kısa seri)' if cut else '')
    if not reference:
        return None, 'Karşılaştırılacak İş Yatırım fiyatı yok'
    gap = abs(points[-1][1] - reference) / reference
    if gap > TOLERANCE:
        return None, f'Son fiyat İş Yatırım ile tutmuyor (Yahoo {points[-1][1]}, İş Yatırım {reference})'
    out = {'d': [d for d, _ in points], 'c': [c for _, c in points]}
    if bridged:
        out['brg'] = [b for b in bridged if b[0] > out['d'][0]]
    if cut:
        out['cut'] = cut
    if adjusted:
        out['adj'] = adjusted
    return out, None


def benchmark(symbol, currency, reference_day, jump=2.0):
    payload = fetch(symbol, RAW)
    result = (((payload or {}).get('chart') or {}).get('result') or [None])[0]
    if not result or (result.get('meta') or {}).get('currency') != currency:
        return None
    points, last = [], None
    for stamp, close in zip(result.get('timestamp') or [], (result['indicators']['quote'][0].get('close') or [])):
        start = (stamp + IST) // 86400
        if close is None or start > reference_day or (last is not None and start <= last):
            continue
        day = week_end(stamp, reference_day)
        if close <= 0 or (points and not 1 / jump < close / points[-1][1] < jump):
            return None
        if points and start - last < 6:
            points.pop()   # one point per week, as in series()
        points.append((day, round(close, 4)))
        last = start
    return {'d': [d for d, _ in points], 'c': [c for _, c in points]} if len(points) >= 100 else None


def collect_benchmarks(reference_day):
    """Checked weekly series by name; a failing optional series is left out, a failing required one raises."""
    marks = {}
    for name, (symbol, currency, label) in BENCHMARKS.items():
        try:
            found = benchmark(symbol, currency, reference_day, JUMP.get(name, 2.0))
        except (OSError, ValueError, HTTPException, KeyError, IndexError, TypeError) as error:
            if name not in OPTIONAL:
                raise
            print(f'{name} ({symbol}) alınamadı, atlandı: {error}')   # an optional series never holds back the others
            found = None
        if found:
            marks[name] = {'label': label, 'symbol': symbol, **found}
        elif name in OPTIONAL:
            print(f'{name} ({symbol}) doğrulanamadı; dosyaya yazılmadı.')
    return marks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    latest = DATA / 'market-latest.json'
    market = json.loads((latest if latest.exists() else DATA / 'market-2026-11-09.json').read_text())
    prices = {c['code']: c.get('price') for c in market['companies']}
    reference_day = (datetime.fromisoformat(market['date']).replace(tzinfo=timezone.utc).timestamp()) // 86400
    bonuses = {}
    events_file = DATA / 'market-events.json'
    if events_file.exists():
        for event in json.loads(events_file.read_text())['events'].values():
            if event.get('kind') == 'capital' and not event.get('ended') and event.get('type') == 'bedelsiz' and event.get('bonusPct') and 1 <= event['bonusPct'] <= 5000:
                if 'bedelli' in (event.get('parts') or ()):
                    continue      # with a rights issue on the same day the price falls by another ratio
                day = int(datetime.fromisoformat(event['date'][:10]).replace(tzinfo=timezone.utc).timestamp() // 86400)
                for c in event['codes']:
                    bonuses.setdefault(c, set()).add((day, event['bonusPct'], event['url']))
    universe = json.loads((DATA / 'kap-universe.json').read_text())['companies']
    quotes = {c['code']: c for c in market['companies']}
    codes = [max(i['codes'], key=lambda c: quotes.get(c, {}).get('marketCap') or -1) for i in universe]
    if args.limit:
        codes = codes[:args.limit]
    kept, gaps, moves, wrong = {}, {}, price_checks.load_moves(), price_checks.load_wrong()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(series, code, prices.get(code), reference_day, sorted(bonuses.get(code, ())), moves.get(code), wrong.get(code, ())): code for code in codes}
        for count, future in enumerate(as_completed(futures), start=1):
            code = futures[future]
            data, reason = future.result()
            if data:
                kept[code] = data
            else:
                gaps[code] = reason
            if count % 100 == 0 or count == len(codes):
                print(f'{count}/{len(codes)} · seri: {len(kept)} · açık: {len(gaps)}', flush=True)
    priced = sum(1 for code in codes if prices.get(code))
    if not args.limit and len(kept) < priced * 0.8:
        sys.exit(f'Yalnızca {len(kept)}/{priced} seri doğrulandı; eski dosya korundu.')
    meta = contract.envelope('BIST', as_of=market['date'], sources=['Yahoo Finance haftalık kapanış'],
                             coverage={'series': len(kept), 'gaps': len(gaps), 'priced': priced},
                             validation='partial' if args.limit or len(gaps) > 0.05 * max(priced, 1) else 'passed',
                             methodology='price-history@1',
                             limitations=['Bölünmelere göre düzeltilmiş, temettüye göre düzeltilmemiş haftalık kapanış.',
                                          'Fiyat sınırı dışı sıçramalar backtest\'lerde price_checks.py ile ayıklanır; yalnızca Yahoo\'nun hatalı kaydından gelen sıçrama haftalık seride o günün resmî İş Yatırım getirisiyle köprülenir (brg).'])
    out = {**meta, 'source': 'https://finance.yahoo.com', 'fetchedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
           'interval': '1wk', 'reference': market['date'],
           'note': 'Haftalık kapanış, bölünmelere göre düzeltilmiş, nominal TL; temettüye göre düzeltilmemiştir. Tarihler 1970-01-01 gününden itibaren gün sayısıdır.',
           'companies': dict(sorted(kept.items()))}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n')
    marks = collect_benchmarks(reference_day)
    if set(BENCHMARKS) - OPTIONAL <= set(marks):
        bmeta = contract.envelope('BIST', as_of=market['date'], sources=['Yahoo Finance haftalık kapanış (' + ', '.join(v[0] for k, v in BENCHMARKS.items() if k in marks) + ')'],
                                  coverage={'series': len(marks)}, validation='passed', methodology='benchmarks@1',
                                  limitations=['Haftalık kapanış, Yahoo kotasyonu: ' + ', '.join(m['label'] for m in marks.values()) + '.']
                                  + (['Brent ve altın en yakın vadeli kontrattır (vade geçişlerinde sıçrama olabilir).'] if {'BRENT', 'GOLD'} & set(marks) else []))
        (DATA / 'benchmarks.json').write_text(json.dumps({**bmeta, 'source': 'https://finance.yahoo.com', 'interval': '1wk', 'series': marks},
                                                         ensure_ascii=False, separators=(',', ':')) + '\n')
    else:
        print('Karşılaştırma serileri eksik geldi; eski dosya korundu.')
    GAPS.write_text(json.dumps(dict(sorted(gaps.items())), ensure_ascii=False, indent=1) + '\n')
    gaps_meta(market['date'], gaps)


def gaps_meta(as_of, gaps):
    """Contract sidecar of the code-keyed map price-history-gaps.json."""
    contract.write_sidecar(GAPS, contract.envelope('BIST', as_of=as_of, sources=['Yahoo Finance haftalık kapanış'],
                                                   coverage={'companies': len(gaps)}, validation='passed', methodology='price-history@1',
                                                   limitations=['Haftalık fiyat serisi alınamayan şirketler ve nedeni.']))


if __name__ == '__main__':
    main()
