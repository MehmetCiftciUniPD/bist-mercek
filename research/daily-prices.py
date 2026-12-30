"""Daily prices and traded value for every listed share, from Yahoo Finance.

Downloads five years of daily open, high, low, close and volume per code, with Yahoo's split and cash
dividend events (`splits`, `divs`: [day, amount per share]). The full series are
written to a cache outside the repository (default /tmp/mercek-daily.json.gz,
used by quant.py in the same run); only a liquidity summary is committed:
data/liquidity.json with, per code, average daily traded value over 20 and 60
sessions (million TL, close x volume), the Amihud illiquidity measure (mean
|daily return| per million TL traded, x1000), and how many of the last 60
sessions had no trade. A series whose last close is more than 3% away from
İş Yatırım's close for the same day is discarded.
"""
import argparse
import gzip
import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen
import contract
from smc import settled_close

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'liquidity.json'
CACHE = Path('/tmp/mercek-daily.json.gz')
CHART = 'https://query1.finance.yahoo.com/v8/finance/chart/{}.IS?range=5y&interval=1d&events=split%7Cdiv'
SPLITS = DATA / 'splits.json'
SHARE_COUNTS = DATA / 'share-history.json'
# Ratios Yahoo records wrongly although its closes are divided by the right one: measured on 2026-12-24 as İş Yatırım's
# traded close / Yahoo's close before the day over the same after it, equal to the change of the share count.
RATIO_FIX = {('ESEN', '2023-11-29'): 4.0625, ('YEOTK', '2024-11-28'): 3.697917, ('TNZTP', '2025-03-06'): 1.707024, ('KTLEV', '2025-06-04'): 11.5}
ISTANBUL = timezone(timedelta(hours=3))


SESSION_DONE = (18, 30)   # Istanbul time after the closing auction: a bar from earlier today is not a close yet


def checked_splits(code, splits, steps):
    """Yahoo's split list with wrong ratios replaced: the measured ones (RATIO_FIX), and any ratio more than twice or less
    than half the change of the share count within five days (TNZTP: 763,587 against 1.707). A smaller difference
    stays as recorded, because a rights issue on the same day also changes the count."""
    out = []
    for d, ratio in splits:
        day = str((datetime(1970, 1, 1) + timedelta(days=d)).date())
        change = [b[1] / a[1] for a, b in zip(steps, steps[1:]) if abs(b[0] - d) <= 5 and a[1]]
        if (code, day) in RATIO_FIX:
            ratio = RATIO_FIX[code, day]
        elif change and not 0.5 <= ratio / change[0] <= 2:
            print(f'::warning::{code} {day}: Yahoo bölünme oranı {ratio}, pay sayısı değişimi {change[0]:.4f}; pay sayısı kullanıldı.')
            ratio = round(change[0], 6)
        out.append([d, ratio])
    return out


def drop_unfinished(series, now=None):
    """Remove today's bar while the session is still running. A run that falls into market hours (a
    delayed nightly run) would otherwise store an intraday price as the day's close."""
    now = now or datetime.now(ISTANBUL)
    today = (now.date() - datetime(1970, 1, 1).date()).days
    if (now.hour, now.minute) >= SESSION_DONE or not series['d'] or series['d'][-1] < today:
        return series
    k = next(i for i, d in enumerate(series['d']) if d >= today)
    return {key: (v[:k] if isinstance(v, list) and key not in ('splits', 'divs') else v) for key, v in series.items()}


def fetch(code, reference=None, ref_day=None):
    """reference, ref_day: İş Yatırım's official close and its day. Yahoo's bar for that session often has no
    close for hours after the session (2026-12-07); its own last price then stands in, under smc.settled_close's
    conditions (stamped that day, inside the bar's range, within 0.5% of the official close)."""
    request = Request(CHART.format(code), headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as r:
                res = json.load(r)['chart']['result'][0]
            q = res['indicators']['quote'][0]
            meta = res.get('meta') or {}
            days, close, volume, opens, highs, lows = [], [], [], [], [], []
            for t, o, h, l, c, v in zip(res['timestamp'], q['open'], q['high'], q['low'], q['close'], q['volume']):
                d = (datetime.fromtimestamp(t, ISTANBUL).date() - datetime(1970, 1, 1).date()).days
                if c is None and ref_day is not None and d == ref_day:
                    c = settled_close(meta, t // 86400, h, l, reference)
                if c is None or v is None:
                    continue
                o, h, l = (o if o is not None else c), (h if h is not None else c), (l if l is not None else c)
                if days and d == days[-1]:
                    close[-1], volume[-1], highs[-1], lows[-1] = round(c, 4), v, round(max(h, highs[-1]), 4), round(min(l, lows[-1]), 4)
                    continue
                days.append(d)
                close.append(round(c, 4))
                volume.append(v)
                opens.append(round(o, 4))
                highs.append(round(h, 4))
                lows.append(round(l, 4))
            # Splits and bonus issues (Yahoo reports a 100% bonus as 200:100); closes are adjusted for them.
            splits = []
            for ev in ((res.get('events') or {}).get('splits') or {}).values():
                num, _, den = str(ev.get('splitRatio') or '').partition(':')
                try:
                    ratio = float(num) / float(den)
                except ValueError:
                    continue
                d = (datetime.fromtimestamp(ev['date'], ISTANBUL).date() - datetime(1970, 1, 1).date()).days
                splits.append([d, round(ratio, 6)])
            # Cash dividends per share on their ex-date, on the same (split-adjusted) scale as the closes; the closes
            # are not adjusted for them (dividends.py does that for total-return backtests).
            divs = []
            for ev in ((res.get('events') or {}).get('dividends') or {}).values():
                try:
                    amount = float(ev['amount'])
                except (KeyError, TypeError, ValueError):
                    continue
                if amount > 0:
                    divs.append([(datetime.fromtimestamp(ev['date'], ISTANBUL).date() - datetime(1970, 1, 1).date()).days, round(amount, 6)])
            return code, drop_unfinished({'d': days, 'c': close, 'v': volume, 'o': opens, 'h': highs, 'l': lows,
                                          'splits': sorted(splits), 'divs': sorted(divs)})
        except (OSError, HTTPException, KeyError, IndexError, TypeError, ValueError):   # HTTPException: a cut-off body
            time.sleep(1.5 * (attempt + 1))
    return code, None


def add_official(series, quotes, ref_day):
    """Series that end one session early get İş Yatırım's official close of `ref_day`; -> the codes.

    Yahoo had no close of 2026-12-29 for seven shares ten hours after the session, six of them at the 10% limit: their
    scores and screens rested on the day before under the newer date. Only the close is known: open, high and low
    repeat it, and the volume is unknown (`noVolume`) when the price moved. Not for a series that ended earlier (a
    suspended or renamed share) or one with a split on that day."""
    before = [s['d'][-2] for s in series.values() if len(s['d']) > 1 and s['d'][-1] == ref_day]
    if len(before) < len(series) / 2:
        return []              # Yahoo lacks the session for the market: one source's closes do not make a day of it
    previous, added = statistics.mode(before), []
    for code, s in series.items():
        price = (quotes.get(code) or {}).get('price')
        if s['d'][-1] != previous or not price or any(d >= ref_day for d, _ in s.get('splits') or []):
            continue
        s['noVolume'] = price != s['c'][-1]
        s['d'].append(ref_day)
        s['v'].append(0)
        for k in 'cohl':
            s[k].append(price)
        added.append(code)
    return added


def summary(s):
    """Liquidity of the last sessions. A volume of 0 on a day the price moved is an unknown volume, not a day without a trade
    (SASA: 131 sessions of 2026): it counts neither in the averages nor as a session without a trade."""
    lost = [v == 0 and hi > lo for v, hi, lo in zip(s['v'], s.get('h') or s['c'], s.get('l') or s['c'])]
    if s.get('noVolume'):
        lost[-1] = True
    traded = [None if x else c * v / 1e6 for c, v, x in zip(s['c'], s['v'], lost)]
    last20, last60 = [t for t in traded[-20:] if t is not None], [t for t in traded[-60:] if t is not None]
    rets = [abs(b / a - 1) for a, b in zip(s['c'][-61:], s['c'][-60:]) if a]
    pairs = [(r, t) for r, t in zip(rets, traded[-60:][-len(rets):]) if t]
    return {'adv20': round(statistics.fmean(last20), 2) if last20 else None,
            'adv60': round(statistics.fmean(last60), 2) if last60 else None,
            'amihud': round(statistics.fmean(r / t for r, t in pairs) * 1000, 3) if pairs else None,
            'zero60': sum(1 for v, x in zip(s['v'][-60:], lost[-60:]) if v == 0 and not x),
            # First session in the five-year window: for recent IPOs, the first close after listing.
            'firstDay': (datetime(1970, 1, 1) + timedelta(days=s['d'][0])).strftime('%Y-%m-%d'), 'firstClose': s['c'][0]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    market = json.loads((DATA / 'market-latest.json').read_text())
    quotes = {c['code']: c for c in market['companies']}
    codes = sorted(quotes)
    series, rejected = {}, []
    ref_day = (datetime.fromisoformat(market['date']).date() - datetime(1970, 1, 1).date()).days
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for code, s in pool.map(lambda code: fetch(code, quotes[code].get('price'), ref_day), codes):
            if not s or len(s['d']) < 30:
                continue
            price = quotes[code].get('price')
            if price and ref_day in s['d']:
                close = s['c'][s['d'].index(ref_day)]
                if abs(close / price - 1) > 0.03:
                    rejected.append(code)
                    continue
            series[code] = s
    steps = json.loads(SHARE_COUNTS.read_text()).get('steps', {}) if SHARE_COUNTS.exists() else {}
    for code, s in series.items():
        s['splits'] = checked_splits(code, s.get('splits') or [], steps.get(code, []))
    # Without a bar of that day the check above did not see them (DUNYH: Yahoo stood at 109.1, the official close was 11.20).
    for code in [c for c, s in series.items() if s['d'][-1] < ref_day and quotes[c].get('price') and abs(quotes[c]['price'] / s['c'][-1] - 1) > 0.25]:
        rejected.append(code)
        del series[code]
    official = add_official(series, quotes, ref_day)
    if official:
        print(f"::warning::Yahoo {market['date']} kapanışını vermedi, İş Yatırım'ın resmî kapanışı kullanıldı: {', '.join(official)}")
    with gzip.open(CACHE, 'wt') as f:
        json.dump(series, f, separators=(',', ':'))
    newest = max((max(s['d']) for s in series.values() if s['d']), default=None)
    as_of = (datetime(1970, 1, 1) + timedelta(days=newest)).date() if newest is not None else datetime.now(ISTANBUL).date()
    with_splits = sum(1 for s in series.values() if s.get('splits'))
    SPLITS.write_text(json.dumps({**contract.envelope('BIST', as_of=as_of, sources=['Yahoo Finance (events=split)'],
                                                      coverage={'shares': len(series), 'withSplits': with_splits},
                                                      validation='passed', methodology='splits@2',
                                                      limitations=['Yahoo\'nun kaydettiği bölünme ve bedelsizler; eksik ya da yanlış oran price_checks.py ile yakalanır.']),
                                  'source': 'Yahoo Finance (events=split)', 'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'),
                                  'note': 'gün numarası (1970-01-01 sonrası), oran = sonrası/öncesi pay',
                                  'companies': {c: s['splits'] for c, s in sorted(series.items()) if s.get('splits')}},
                                 ensure_ascii=False, separators=(',', ':')) + chr(10))
    out = {code: summary(s) for code, s in series.items()}
    OUT.write_text(json.dumps({**contract.envelope('BIST', as_of=as_of, sources=['Yahoo Finance günlük fiyat ve hacim'],
                                                   coverage={'shares': len(out), 'rejected': len(rejected), 'officialClose': len(official)},
                                                   validation='partial' if len(rejected) > 0.05 * max(len(codes), 1) else 'passed',
                                                   methodology='liquidity@1',
                                                   limitations=['Son kapanışı İş Yatırım\'dan %3\'ten fazla ayrılan seriler atılır.']),
                               'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'), 'source': 'Yahoo Finance günlük',
                               'unit': 'milyon TL', 'rejected': rejected, 'officialClose': official, 'companies': dict(sorted(out.items()))},
                              ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{len(series)} günlük seri · {len(rejected)} tutarsız seri atıldı · önbellek {CACHE}')


if __name__ == '__main__':
    main()
