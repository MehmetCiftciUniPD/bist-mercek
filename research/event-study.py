"""Event study: share price behaviour around financial statement announcements and insider buys.

Events
- Statement announcements: the first KAP publication of each company's statement for
  each period (data/statement-registry.json, timestamps since September 2021).
- Insider buys: open-market purchases by insiders reported on KAP (data/insider-trades.json;
  collection started in September 2026, so this sample is short and marked exploratory).

Method (market-adjusted model)
- Daily closes from the cache written by daily-prices.py (/tmp/mercek-daily.json.gz).
- Market return = equal-weighted mean of all listed shares' daily returns that day.
  Daily moves beyond +-25% (the exchange's limit is 10%) are treated as data errors (missing).
- Abnormal return AR = share return - market return; CAR sums AR over a window of trading days.
- Day 0 is the announcement's trading day when it is published before 18:00 on a trading day,
  otherwise the next trading day. An event enters a window only when every day of the window
  has a return; missing days are never filled with zero.
- Windows: [-20,-1] run-up, [0,+1] announcement reaction (EAR), [+2,+21] and [+2,+61] drift.
- Drift by reaction: announcements are sorted into quintiles by their [0,+1] reaction
  (Brandt et al. 2008, "earnings announcement return") using the previous reporting period's
  breakpoints, so the group is known at day +1; the later drift of the top and bottom quintile
  is compared. This uses prices and dates only, so it does
  not depend on inflation-adjusted (TMS 29) earnings comparisons.

Inference
- Announcements cluster on the same days, so events are not independent. Each test is run on
  monthly cohorts (mean CAR of the events whose day 0 falls in the month) with a Newey-West t over
  cohorts; the quintile spread is a per-period series. CARs are winsorised at the 1st/99th
  percentile before averaging; the median is reported alongside.
- Benjamini-Hochberg q-values over every test in the file; results are also shown for
  before 2025 and from 2025 separately. Returns are gross: no trading costs.
"""
import gzip
import json
import math
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import stats
import contract
import price_checks

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
CACHE = Path('/tmp/mercek-daily.json.gz')
OUT = DATA / 'event-study.json'
ISTANBUL = timezone(timedelta(hours=3))
CLOSE_HOUR = 18
MAX_MOVE = 0.25
WINDOWS = {'pre': (-20, -1), 'ear': (0, 1), 'h21': (2, 21), 'h61': (2, 61)}
PATH = (-20, 61)
MIN_COHORTS = 8
SPLIT_DAY = (datetime(2025, 1, 1) - datetime(1970, 1, 1)).days


def load_prices(path=CACHE):
    with gzip.open(path, 'rt') as f:
        return json.load(f)


def returns_matrix(series, min_names=100):
    """Calendar (trading days), codes and a returns matrix [code x day] with NaN where missing."""
    count = {}
    for s in series.values():
        for d in s['d']:
            count[d] = count.get(d, 0) + 1
    days = sorted(d for d, n in count.items() if n >= min_names)
    pos = {d: i for i, d in enumerate(days)}
    codes = sorted(series)
    close = np.full((len(codes), len(days)), np.nan)
    for r, code in enumerate(codes):
        s = series[code]
        for d, c in zip(s['d'], s['c']):
            i = pos.get(d)
            if i is not None and c and c > 0:
                close[r, i] = c
    ret = close[:, 1:] / close[:, :-1] - 1
    ret = np.concatenate([np.full((len(codes), 1), np.nan), ret], axis=1)
    ret[np.abs(ret) > MAX_MOVE] = np.nan
    return days, codes, ret


def abnormal(ret):
    """Market-adjusted abnormal returns against the equal-weighted market of the same day."""
    with np.errstate(invalid='ignore'), warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)       # the first day has no returns
        market = np.nanmean(ret, axis=0)
    return ret - market[None, :], market


def day_zero(days, published):
    """Index of the event's trading day: same day if published before the close on a trading day."""
    t = datetime.fromisoformat(published)
    day = (t.date() - datetime(1970, 1, 1).date()).days
    if t.hour >= CLOSE_HOUR:
        day += 1
    lo, hi = 0, len(days)
    while lo < hi:                       # first trading day >= day
        mid = (lo + hi) // 2
        if days[mid] < day:
            lo = mid + 1
        else:
            hi = mid
    return lo if lo < len(days) else None


def car(ar_row, i0, a, b):
    """Sum of AR over [i0+a, i0+b]; None when the window leaves the sample or a day is missing."""
    lo, hi = i0 + a, i0 + b
    if lo < 0 or hi >= len(ar_row):
        return None
    w = ar_row[lo:hi + 1]
    return float(w.sum()) if np.all(np.isfinite(w)) else None


EST = (-250, -31)        # market-model estimation window (trading days before day 0)
EST_MIN = 120            # valid days needed in it


def mm_car(ret_row, mkt, i0, a, b):
    """CAR under a market model fitted on EST before the event; None without enough clean data."""
    lo, hi = i0 + EST[0], i0 + EST[1]
    if lo < 0 or i0 + b >= len(ret_row):
        return None
    y, x = ret_row[lo:hi + 1], mkt[lo:hi + 1]
    ok = np.isfinite(y) & np.isfinite(x)
    if ok.sum() < EST_MIN:
        return None
    beta, alpha = np.polyfit(x[ok], y[ok], 1)
    w = ret_row[i0 + a:i0 + b + 1] - alpha - beta * mkt[i0 + a:i0 + b + 1]
    return float(w.sum()) if np.all(np.isfinite(w)) else None


def winsor(x, p=0.01):
    v = np.asarray(x, dtype=float)
    if len(v) < 20:
        return v
    lo, hi = np.quantile(v, [p, 1 - p])
    return np.clip(v, lo, hi)


def cohort_test(events, key, days, window):
    """CAR averaged per calendar cohort, with a Newey-West t over cohorts.

    Cohorts are ISO weeks for windows of five days or less and calendar months otherwise; the
    headline mean is the mean over cohorts (the tested quantity). eventMean and median are over
    events. Fewer than MIN_COHORTS cohorts give no t-statistic.
    """
    xs = [(e['i0'], e[key]) for e in events if e.get(key) is not None]
    empty = {'n': len(xs), 'mean': None, 'eventMean': None, 'median': None, 't': None, 'p': None, 'cohorts': 0, 'cohort': None}
    if len(xs) < 10:
        return empty
    vals = winsor([v for _, v in xs])
    length = window[1] - window[0] + 1
    weekly = length <= 5
    groups = {}
    for (i0, _), v in zip(xs, vals):
        d = datetime(1970, 1, 1) + timedelta(days=days[i0])
        groups.setdefault(d.isocalendar()[:2] if weekly else (d.year, d.month), []).append(v)
    series = [float(np.mean(groups[k])) for k in sorted(groups)]
    lags = max(1, math.ceil(length / (5 if weekly else 21)))
    t = stats.newey_west_t(series, lags=lags) if len(series) >= MIN_COHORTS else None
    return {'n': len(xs), 'mean': float(np.mean(series)), 'eventMean': float(np.mean(vals)), 'median': float(np.median(vals)),
            't': t, 'p': stats.p_two_sided(t), 'cohorts': len(series), 'cohort': 'hafta' if weekly else 'ay'}


def halves(events, key, days, window):
    early = [e for e in events if days[e['i0']] < SPLIT_DAY]
    late = [e for e in events if days[e['i0']] >= SPLIT_DAY]
    pick = lambda r: {k: r[k] for k in ('n', 'mean', 't')}
    return {'before2025': pick(cohort_test(early, key, days, window)), 'from2025': pick(cohort_test(late, key, days, window))}


def period_key(p):
    return tuple(int(x) for x in p.split('/'))


def quintiles(events):
    """Quintile (1..5) of each announcement's [0,+1] reaction.

    Breakpoints come from the previous reporting period's reactions, so an event's group is
    known at the close of its day +1 (sorting within the same period would use announcements
    published later in the season). The first period with data has no group.
    """
    by = {}
    for e in events:
        if e.get('ear') is not None:
            by.setdefault(e['period'], []).append(e)
    prev = None
    for period in sorted(by, key=period_key):
        group = by[period]
        if prev is not None and len(prev) >= 25:
            cuts = np.quantile([e['ear'] for e in prev], [0.2, 0.4, 0.6, 0.8])
            for e in group:
                e['q'] = 1 + int(np.searchsorted(cuts, e['ear'], side='right'))
        prev = group
    return by


def spread_test(by_period, key):
    """Top minus bottom quintile drift per reporting period, t over periods (lag 1)."""
    rows = []
    for period in sorted(by_period, key=period_key):
        g = by_period[period]
        top = [e[key] for e in g if e.get('q') == 5 and e.get(key) is not None]
        bot = [e[key] for e in g if e.get('q') == 1 and e.get(key) is not None]
        if len(top) >= 5 and len(bot) >= 5:
            rows.append((period, float(np.mean(winsor(top)) - np.mean(winsor(bot)))))

    def summary(sel):
        x = [v for _, v in sel]
        t = stats.newey_west_t(x, lags=1) if len(x) >= MIN_COHORTS else None
        return {'n': len(x), 'mean': float(np.mean(x)) if x else None, 't': t, 'p': stats.p_two_sided(t)}
    # Periods ending before 2024/12 are announced before 2025.
    early = [r for r in rows if tuple(int(x) for x in r[0].split('/')) < (2024, 12)]
    late = [r for r in rows if tuple(int(x) for x in r[0].split('/')) >= (2024, 12)]
    out = summary(rows)
    out['before2025'], out['from2025'] = summary(early), summary(late)
    out['byPeriod'] = [[p, round(v, 5)] for p, v in rows]
    return out


def path(events, ar, rows, days):
    """Average cumulative AR from day -20 to +61 over events with a complete path (winsorised daily)."""
    a, b = PATH
    paths = []
    for e in events:
        lo, hi = e['i0'] + a, e['i0'] + b
        if lo < 0 or hi >= ar.shape[1]:
            continue
        w = ar[rows[e['code']], lo:hi + 1]
        if np.all(np.isfinite(w)):
            paths.append(w)
    if len(paths) < 10:
        return None
    m = np.asarray(paths)
    lo_q, hi_q = np.quantile(m, [0.01, 0.99], axis=0)
    return {'n': len(paths), 'car': [round(float(v), 5) for v in np.cumsum(np.clip(m, lo_q, hi_q).mean(axis=0))]}


def build_events(registry, insiders, days, codes, ar, ret=None, mkt=None):
    rows = {c: i for i, c in enumerate(codes)}
    stmts, buys, skipped = [], [], {'noPrice': 0, 'outside': 0}
    for code, c in registry['companies'].items():
        if code not in rows:
            skipped['noPrice'] += len(c.get('periods', {}))
            continue
        for period, rec in c.get('periods', {}).items():
            i0 = day_zero(days, rec[0])
            if i0 is None or i0 == 0:
                skipped['outside'] += 1
                continue
            e = {'code': code, 'period': period, 'i0': i0, 'published': rec[0]}
            for k, (a, b) in WINDOWS.items():
                e[k] = car(ar[rows[code]], i0, a, b)
                if ret is not None:
                    e[k + '_mm'] = mm_car(ret[rows[code]], mkt, i0, a, b)
            stmts.append(e)
    for item in insiders.get('items', {}).values():
        if item.get('filer') != 'insider':
            continue
        buy = sum(r.get('buy') or 0 for r in item.get('rows', []))
        sell = sum(r.get('sell') or 0 for r in item.get('rows', []))
        if buy <= 0 or sell > 0:
            continue
        for code in item.get('codes', [])[:1]:
            if code not in rows:
                continue
            i0 = day_zero(days, item['published'])
            if i0 is None or i0 == 0:
                continue
            e = {'code': code, 'i0': i0}
            for k, (a, b) in WINDOWS.items():
                e[k] = car(ar[rows[code]], i0, a, b)
            buys.append(e)
    # One event per company and day: several insider filings on one day are one piece of news.
    seen, unique = set(), []
    for e in sorted(buys, key=lambda e: (e['code'], e['i0'])):
        if (e['code'], e['i0']) not in seen:
            seen.add((e['code'], e['i0']))
            unique.append(e)
    return stmts, unique, skipped, rows


LABELS = {
    'pre': 'Açıklama öncesi 20 gün [-20,-1]',
    'ear': 'Açıklama tepkisi [0,+1]',
    'h21': 'Sonraki 1 ay [+2,+21]',
    'h61': 'Sonraki 3 ay [+2,+61]',
}


EXPORT_CSV = DATA / 'event-study-events.csv'
# Stable issuer ids: every listed code of an issuer maps to its KAP member id.
KAP_IDS = {c: contract.kap_id(i['kapProfile']) for i in json.loads((DATA / 'kap-universe.json').read_text())['companies']
           for c in i['codes']} if (DATA / 'kap-universe.json').exists() else {}
EXPORT_BOOK = DATA / 'event-study-codebook.json'
VARIABLES = {
    'code': 'Borsa İstanbul işlem kodu (hisse); kod değişebilir, kalıcı anahtar için kap_id',
    'kap_id': 'KAP üye numarası: şirketin kalıcı kimliği (kod değişse de aynı kalır)',
    'period': 'Mali tablo dönemi (YYYY/A, A = çeyrek sonu ayı)',
    'published': 'KAP ilk yayım zamanı (Europe/Istanbul, ISO 8601)',
    'day0': 'Olay günü: 18:00 öncesi yayımlandıysa o işlem günü, değilse sonraki işlem günü (YYYY-MM-DD)',
    'car_pre': 'Birikimli fazla getiri [-20,-1], piyasaya göre düzeltilmiş (ondalık)',
    'car_ear': 'Birikimli fazla getiri [0,+1] (açıklama tepkisi)',
    'car_h21': 'Birikimli fazla getiri [+2,+21]',
    'car_h61': 'Birikimli fazla getiri [+2,+61]',
    'car_ear_mm': 'car_ear, piyasa modeliyle (alfa, beta [-250,-31] işlem gününde)',
    'car_h21_mm': 'car_h21, piyasa modeliyle',
    'car_h61_mm': 'car_h61, piyasa modeliyle',
    'ear_quintile': 'car_ear beşliği (1 en kötü, 5 en iyi), bir önceki dönemin eşikleriyle; ilk dönemde boş',
}


def export(stmts, days):
    """Event-level CSV and a codebook for research use (Python, R, Stata). Empty cell = not computable."""
    import csv
    cols = list(VARIABLES)
    with EXPORT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(cols)
        for e in sorted(stmts, key=lambda e: (e['published'], e['code'])):
            d0 = (datetime(1970, 1, 1) + timedelta(days=days[e['i0']])).date().isoformat()
            vals = {'code': e['code'], 'kap_id': KAP_IDS.get(e['code']), 'period': e['period'], 'published': e['published'], 'day0': d0,
                    'car_pre': e.get('pre'), 'car_ear': e.get('ear'), 'car_h21': e.get('h21'), 'car_h61': e.get('h61'),
                    'car_ear_mm': e.get('ear_mm'), 'car_h21_mm': e.get('h21_mm'), 'car_h61_mm': e.get('h61_mm'),
                    'ear_quintile': e.get('q')}
            w.writerow(['' if vals[c] is None else (f'{vals[c]:.6f}' if isinstance(vals[c], float) else vals[c]) for c in cols])
    book = {**contract.envelope('BIST', as_of=(datetime(1970, 1, 1) + timedelta(days=days[-1])).date(),
                                sources=['KAP Finansal Rapor bildirimleri', 'Yahoo Finance günlük kapanış'],
                                coverage={'rows': len(stmts)}, validation='passed', methodology='event-study@2',
                                limitations=['Yalnızca bugün işlem gören şirketler (hayatta kalanlar yanlılığı).',
                                             'Yahoo ölçek hataları resmî düzeltilmiş getiriyle düzeltilir; düzeltilemeyen sıçramada hissenin serisi o günden sonra başlar (price_checks.py).',
                                             'Getiriler brüt; işlem maliyeti, vergi ve temettü yok.']),
            'file': EXPORT_CSV.name, 'encoding': 'UTF-8, virgülle ayrılmış, ondalık nokta', 'variables': VARIABLES,
            'missing': 'Boş hücre: pencerede eksik işlem günü, örneklem dışı ya da piyasa modeli için yetersiz tahmin verisi. Sıfır değildir.',
            'inclusion': 'KAP\'ta ilk yayımlanan her şirket-dönem mali tablosu; fiyatı olmayan ya da olay günü örneklemin ilk günü olanlar dışarıda.',
            'market': 'Eşit ağırlıklı piyasa getirisi: o gün getirisi olan tüm hisselerin ortalaması; ±%25 üstü günlük hareketler veri hatası sayılır.',
            'read': {'python': "pandas.read_csv('event-study-events.csv')", 'r': "read.csv('event-study-events.csv')",
                     'stata': 'import delimited event-study-events.csv, clear'}}
    EXPORT_BOOK.write_text(json.dumps(book, ensure_ascii=False, indent=1) + '\n')


def main():
    registry = json.loads((DATA / 'statement-registry.json').read_text())
    insiders = json.loads((DATA / 'insider-trades.json').read_text())
    series = price_checks.clean(load_prices())   # flagged jumps put right or cut off (price_checks.clean)
    days, codes, ret = returns_matrix(series)
    ar, mkt = abnormal(ret)
    stmts, buys, skipped, rows = build_events(registry, insiders, days, codes, ar, ret, mkt)
    by_period = quintiles(stmts)

    tests = []
    for k, w in WINDOWS.items():
        r = cohort_test(stmts, k, days, w)
        tests.append({'key': f'stmt-{k}', 'event': 'Mali tablo açıklaması', 'group': 'Tümü', 'window': LABELS[k], **r, **halves(stmts, k, days, w)})
    for q, name in ((5, 'En iyi tepki (üst %20)'), (1, 'En kötü tepki (alt %20)')):
        sub = [e for e in stmts if e.get('q') == q]
        for k in ('h21', 'h61'):
            r = cohort_test(sub, k, days, WINDOWS[k])
            tests.append({'key': f'stmt-q{q}-{k}', 'event': 'Mali tablo açıklaması', 'group': name, 'window': LABELS[k], **r, **halves(sub, k, days, WINDOWS[k])})
    spreads = {}
    for k in ('h21', 'h61'):
        s = spread_test(by_period, k)
        spreads[k] = s
        tests.append({'key': f'stmt-spread-{k}', 'event': 'Mali tablo açıklaması', 'group': 'Üst − alt %20 farkı (dönem başına)', 'window': LABELS[k],
                      'n': s['n'], 'mean': s['mean'], 'eventMean': None, 'median': None, 't': s['t'], 'p': s['p'], 'cohorts': s['n'], 'cohort': 'dönem',
                      'before2025': {k2: s['before2025'][k2] for k2 in ('n', 'mean', 't')}, 'from2025': {k2: s['from2025'][k2] for k2 in ('n', 'mean', 't')}})
    for k in ('ear', 'h21'):
        r = cohort_test(buys, k, days, WINDOWS[k])
        tests.append({'key': f'insider-{k}', 'event': 'İçeriden alım (keşif amaçlı, kısa örneklem)', 'group': 'Tümü', 'window': LABELS[k], **r, 'exploratory': True})
    q = stats.benjamini_hochberg([t['p'] for t in tests])
    for t, v in zip(tests, q):
        t['q'] = v

    # Robustness: the same tests with a market model (alpha, beta on EST before each event); its own BH family.
    robust = []
    for k in ('ear', 'h21', 'h61'):
        r = cohort_test(stmts, k + '_mm', days, WINDOWS[k])
        robust.append({'key': f'mm-{k}', 'group': 'Tümü', 'window': LABELS[k], **r})
    for k in ('h21', 'h61'):
        s_mm = spread_test(by_period, k + '_mm')
        robust.append({'key': f'mm-spread-{k}', 'group': 'Üst − alt %20 farkı (dönem başına)', 'window': LABELS[k],
                       'n': s_mm['n'], 'mean': s_mm['mean'], 't': s_mm['t'], 'p': s_mm['p'], 'cohort': 'dönem'})
    for t, v in zip(robust, stats.benjamini_hochberg([t['p'] for t in robust])):
        t['q'] = v
    export(stmts, days)

    curves = {
        'all': path(stmts, ar, rows, days),
        'q5': path([e for e in stmts if e.get('q') == 5], ar, rows, days),
        'q1': path([e for e in stmts if e.get('q') == 1], ar, rows, days),
        'insider': path(buys, ar, rows, days),
    }
    first = datetime(1970, 1, 1) + timedelta(days=days[min(e['i0'] for e in stmts)])
    ok = len(stmts) >= 5000 and all(curves[k] for k in ('all', 'q5', 'q1'))
    out = {
        **contract.envelope('BIST', as_of=(datetime(1970, 1, 1) + timedelta(days=days[-1])).date(),
                            sources=['KAP Finansal Rapor bildirimleri', 'KAP pay alım-satım bildirimleri', 'Yahoo Finance günlük kapanış'],
                            coverage={'statements': len(stmts), 'insiderBuys': len(buys), 'stocks': len(codes)},
                            validation='passed' if ok else 'partial', methodology='event-study@2',
                            limitations=['Yalnızca bugün işlem gören şirketler (hayatta kalanlar yanlılığı).',
                                         'Getiriler brüt; işlem maliyeti, vergi ve temettü yok.',
                                         'İçeriden alım verisi Eylül 2026\'da başladı; kısa örneklem, keşif amaçlı.']),
        'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'),
        'method': {
            'model': 'Piyasaya göre düzeltilmiş getiri: hisse günlük getirisi eksi tüm hisselerin eşit ağırlıklı ortalaması',
            'dayZero': f'Bildirim {CLOSE_HOUR}:00 öncesi işlem gününde yayımlandıysa o gün, değilse sonraki işlem günü',
            'missing': 'Penceresinde eksik gün olan olay o pencereye alınmaz; eksik gün sıfır sayılmaz',
            'inference': 'Aylık kohort ortalamaları üzerinde Newey-West t; fark testi dönem başına; %1/%99 kırpılmış ortalama',
            'fdr': 'Tüm testler üzerinde Benjamini-Hochberg q',
            'costs': 'Brüt getiri, işlem maliyeti yok',
            'sources': ['KAP Finansal Rapor bildirimleri (ilk yayım zamanı)', 'KAP pay alım-satım bildirimleri', 'Yahoo Finance günlük kapanış'],
        },
        'sample': {'statements': len(stmts), 'insiderBuys': len(buys), 'from': first.date().isoformat(),
                   'to': (datetime(1970, 1, 1) + timedelta(days=days[-1])).date().isoformat(), 'skipped': skipped},
        'tests': [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in t.items()} for t in tests],
        'spreadByPeriod': {k: v['byPeriod'] for k, v in spreads.items()},
        'curves': curves,
        'robustness': {'model': f'Piyasa modeli: alfa ve beta olaydan önceki [{EST[0]},{EST[1]}] işlem gününde (en az {EST_MIN} gün)',
                       'tests': [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in t.items()} for t in robust]},
        'export': {'csv': 'event-study-events.csv', 'codebook': 'event-study-codebook.json'},
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n')
    for t in tests:
        m = t['mean']
        print(f"{t['key']:<20} n={t['n']:<6} ort={'' if m is None else f'{m*100:+.2f}%':<8} t={'' if t['t'] is None else f'{t[chr(116)]:.2f}':<6} q={t['q']}")


if __name__ == '__main__':
    main()
