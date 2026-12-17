"""Generate the Mercek directional research (MADP) for every BIST stock and the US universe.

Run from the repository root. Outputs:
- data/madp.json (committed): compact index, pooled cross-stock tests, ledger summaries;
- data/madp/<CODE>.json (not committed, like data/smc): per-stock detail for the page; publish-site.sh
  keeps the published file when a build lacks it or holds an older date;
- data/madp-panel.json (committed): pooled model per market;
- data/madp-ledger/<kind>-YYYY-MM.json (committed): append-only forecast ledger (madp_ledger.py).

--live: BIST from the daily cache (every stock with 750 traded bars), US from Yahoo for the S&P 500
and the Nasdaq universe published by ABD Mercek. A market whose input fails keeps its previous
entries (their own dates show the age) and records nothing in the ledger.
"""
import argparse
import atexit
import gzip
import json
import os
import re
import shutil
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

import dividends
import madp_ledger
import price_checks
from madp_engine import HORIZONS, NAMES, SPLIT, adjust_pooled, analyze, clean, pooled

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'madp@4'
SOURCES = ('madp.py', 'madp_engine.py', 'madp_patterns.py', 'madp_panel.py', 'madp_market.py',
           'dividends.py', 'price_checks.py')
BIST = 'THYAO GARAN AKBNK KCHOL BIMAS PGSUS TCELL ASELS TUPRS EREGL'.split()
US = 'NVDA AAPL MSFT AMD AMZN META GOOGL TSLA PLTR AVGO'.split()
MARKETS = ('BIST', 'ABD')
MIN_MARKET = 8
COVERAGE = .9          # a live market with fewer stocks than this share of its last run keeps that run
ARCHIVE = 'https://github.com/elfakb/Historical-Stock-Data-Analysis/blob/9df9aadadadb89aaa9cbaf9ea8a6f31eee79a9ee/data/'
PEGASUS = 'https://github.com/megecr/bist-pairs-trading/blob/f4a353bf9cf1ac3621c294fb397b812c5691e099/data/PGSUS.csv'
CODE = re.compile('[A-Z0-9.-]{1,14}')


def read_csv(path, cutoff=None):
    raw = pd.read_csv(path, index_col=0)
    # Archived yfinance exports may include a second header with no date.
    raw = raw.loc[raw.index.notna()]
    raw.index = pd.to_datetime(raw.index, format='%Y-%m-%d')
    raw = raw.rename(columns={'Open': 'o', 'High': 'h', 'Low': 'l', 'Close': 'c', 'Volume': 'v'})
    return clean(raw.loc[:cutoff] if cutoff else raw)


def cached(cache):
    with gzip.open(cache, 'rt') as f:
        series = json.load(f)
    flags = price_checks.load_flags()
    return price_checks.trim(price_checks.on_market_days(series), flags)


def frame(bar, cutoff=None):
    df = pd.DataFrame({k: bar[k] for k in 'ohlcv'}, index=pd.to_datetime(bar['d'], unit='D'))
    return clean(df.loc[:cutoff] if cutoff else df)


def rounded(x, k):
    if isinstance(x, dict):
        return {key: rounded(v, k) for key, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rounded(v, k) for v in x]
    return round(float(x), k) if isinstance(x, (float, np.floating)) else x


def write_json(path, doc, digits):
    tmp = path.with_name('.' + path.name + '.tmp')
    tmp.write_text(json.dumps(rounded(doc, digits), ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n')
    tmp.replace(path)


def work(item):
    code, df, market, source, calendar = item
    try:
        with threadpool_limits(limits=1):
            return code, analyze(df, market, source, calendar)
    except (ValueError, ArithmeticError, IndexError, KeyError, np.linalg.LinAlgError) as e:
        return code, 'model error ' + type(e).__name__ + ' ' + str(e)[:60]


def index_row(c):
    """The compact index entry: per horizon final and base probabilities (per thousand: down, flat,
    up), test skill (base minus final Brier since 2025) and its p (replaced by BH q)."""
    rows = []
    for h in c['horizons']:
        t = h['test']
        rows.append([*(int(round(1000 * v)) for v in h['forecasts'][-1] + h['forecasts'][0]),
                     None if not t else round(t['brier'][0] - t['brier'][-1], 5), None if not t else t['p']])
    return dict(m=c['market'], d=c['date'], n=c['rows'], q=c.get('quote'), h=rows)


def adjust_pairs(index, carried=()):
    """BH over every stock and horizon of this run (exploratory: thousands of overlapping tests).
    Carried entries already hold their q and are left out."""
    from stats import benjamini_hochberg
    cells = [r for k, c in index.items() if k not in carried for r in c['h']]
    for r, q in zip(cells, benjamini_hochberg([r[7] for r in cells])):
        r[7] = q


def inputs(args, parser, prior):
    """(queue items, skipped, quotes, fresh markets, universe note)."""
    series, quotes, note = {}, {}, ''
    plan = []                                  # (code, market)
    if args.csv:
        plan = [(c, 'ABD' if c in US else 'BIST') for c in (args.symbols or BIST + US)]
    else:
        if args.cache.exists():
            series = cached(args.cache)
            plan += [(c, 'BIST') for c in (args.symbols or sorted(series))]
        if args.live:
            from madp_market import collect, us_universe
            symbols, note = us_universe()
            if not symbols:
                symbols = [k for k, v in (prior.get('companies') or {}).items() if v.get('m') == 'ABD'] or US
                note += f'; previous list used ({len(symbols)})'
            symbols = [s for s in symbols if CODE.fullmatch(s)]
            # Codes key the index and the detail files, so a US ticker that is also a BIST code is left out.
            bist = {c for c, _ in plan} | {k for k, v in (prior.get('companies') or {}).items() if v.get('m') == 'BIST'}
            clash = sorted(set(symbols) & bist)
            symbols = [s for s in symbols if s not in clash]
            us, quotes, _ = collect([], symbols, workers=args.workers)
            series.update(us)
            plan += [(c, 'ABD') for c in symbols]
    queue, skipped = [], {}
    if not args.csv and args.live:
        skipped.update({c + '.US': 'same code as a BIST stock' for c in clash})
    for code, market in dict.fromkeys(plan):
        if not CODE.fullmatch(code):
            parser.error('invalid ticker')
        try:
            if args.csv:
                data = read_csv(args.csv/(code+'.csv'), args.cutoff)
                source = 'CSV'
                if args.archive:
                    source = PEGASUS if code == 'PGSUS' else ARCHIVE+code+('.IS' if code in BIST else '')+'.csv'
            else:
                bar, _, _ = dividends.adjust(series[code])
                data = frame(bar, args.cutoff)
                source = 'Mercek günlük önbelleği' if market == 'BIST' else 'Yahoo Finance'
            if len(data) < 750:
                raise ValueError('fewer than 750 traded bars')
            queue.append((code, data, market, source))
        except (ValueError, KeyError, FileNotFoundError) as e:
            skipped[code] = (type(e).__name__ + ' ' + str(e)[:60]) if isinstance(e, ValueError) else 'missing series'
    fresh = {m for m in MARKETS if sum(q[2] == m for q in queue) >= (1 if args.symbols else MIN_MARKET)}
    if args.live and prior.get('version') == VERSION:
        # A partial download must not shrink the published set (the publish guard would refuse the site).
        for m in sorted(fresh):
            last = ((prior.get('markets') or {}).get(m) or {}).get('stocks') or 0
            have = sum(q[2] == m for q in queue)
            if have < COVERAGE * last:
                print(f'{m}: {have} stocks against {last} in the last run, previous results kept', flush=True)
                fresh.discard(m)
    return queue, skipped, quotes, fresh, note, series


def update_ledgers(root, prior, frames, details, panels, fresh, now):
    """Settle and extend the stock and panel ledgers of the fresh markets; summaries of all kinds."""
    known = {k: v for k, v in (prior.get('ledger') or {}).items() if isinstance(v, dict) and 'count' in v}
    engine = madp_ledger.fingerprint(*(ROOT/'research'/f for f in SOURCES))
    at = now.isoformat(timespec='seconds')
    today = now.date().isoformat()
    out = {}
    for market in MARKETS:
        for kind, source in (('stock', None), ('panel', panels.get(market))):
            name = f'{kind}-{market}'
            if market not in fresh or (kind == 'panel' and source is None):
                if name in known:
                    out[name] = known[name]
                continue
            led = madp_ledger.open_ledger(root, name, (known.get(name) or {}).get('count'))
            if kind == 'stock':
                def lookup(code):
                    df = frames.get(code)
                    return None if df is None else (df.index.strftime('%Y-%m-%d').tolist(), df.c.to_numpy())
            else:
                data = (source or {}).get('_data', {})
                def lookup(code, data=data):
                    x = data.get(code)
                    return None if x is None else (x['dates'], x['c'])
            led.settle(lookup, today)
            led.start(VERSION if kind == 'stock' else 'madp-panel@2', engine, at)
            if kind == 'stock':
                for code, (m, day, band, final, base) in details.items():
                    if m == market and madp_ledger.window_open(day, market, now):
                        led.record(day, code, band, final, base)
            elif source and madp_ledger.window_open(source['date'], market, now):
                for code, item in source['latest'].items():
                    led.record(source['date'], code, item['band'], item['p'], item['b'])
            if not any(row[0] == led.run for rows in led.days.values() for row in rows.values()):
                led.runs.pop()                 # this run froze nothing: the runs table stays as it was
            if led.days:
                madp_ledger.save(root, led)
            out[name] = madp_ledger.summary(led)
    return madp_ledger.adjust(out)


def panels_for(series, fresh):
    """Pooled model per fresh market from the same total-return series."""
    import madp_panel
    out = {}
    for market in fresh:
        data = {}
        for code, (m, raw) in series.items():
            if m != market:
                continue
            try:
                x = madp_panel.stock(dividends.adjust(raw)[0])
            except (ValueError, KeyError):
                x = None
            if x is not None:
                data[code] = x
        top = madp_panel.TOP[market]
        if len(data) < top:
            print(f'panel {market}: only {len(data)} series, skipped', flush=True)
            continue
        try:
            with threadpool_limits(limits=4):
                doc = madp_panel.run(data, top)
        except (ValueError, ArithmeticError, IndexError, KeyError, np.linalg.LinAlgError) as e:
            print(f'panel {market} failed, previous block kept:', type(e).__name__, e, flush=True)
            continue
        doc['_data'] = data
        out[market] = doc
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', type=Path, default=Path('/tmp/mercek-daily.json.gz'))
    parser.add_argument('--csv', type=Path, help='directory of split/dividend adjusted OHLCV files')
    parser.add_argument('--archive', action='store_true', help='pinned study files only')
    parser.add_argument('--cutoff')
    parser.add_argument('--live', action='store_true', help='BIST from the cache, the US universe from Yahoo, ledger')
    parser.add_argument('--symbols', nargs='+')
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--workers', type=int, default=6, help='parallel Yahoo requests (--live)')
    parser.add_argument('--out', type=Path, default=ROOT/'data/madp.json')
    parser.add_argument('--ledger', type=Path, default=ROOT/'data/madp-ledger', help='append-only forecast ledger (--live only)')
    args = parser.parse_args()
    if args.archive and not args.csv:
        parser.error('--archive requires --csv')
    if args.live and (args.csv or args.cutoff or args.symbols):
        parser.error('--live uses every stock and the latest completed sessions')
    prior = json.loads(args.out.read_text()) if args.out.exists() else {}
    if prior.get('version') != VERSION:
        prior_index = {}
    else:
        prior_index = prior.get('companies') or {}
    now = datetime.now(timezone.utc)
    t0 = time.monotonic()
    stamp = lambda what: print(f'[{time.monotonic() - t0:6.0f}s] {what}', flush=True)
    queue, skipped, quotes, fresh, note, series = inputs(args, parser, prior)
    stamp(f'inputs: {len(queue)} series, {os.cpu_count()} cores, {args.jobs} jobs')
    if not fresh:
        raise SystemExit('Insufficient coverage, output unchanged: ' + str(dict(list(skipped.items())[:20])))
    queue = [q for q in queue if q[2] in fresh]
    calendars = {m: np.unique(np.concatenate([d.index.to_numpy(dtype='datetime64[D]').astype(int)
                 for _, d, k, _ in queue if k == m])) for m in fresh}
    queue = [(*q, calendars[q[2]]) for q in queue]
    folder = args.out.with_name('madp')
    # Detail files are staged and moved in only after the index is written, so a failed run never
    # leaves new detail next to the old index.
    staging = Path(tempfile.mkdtemp(prefix='.madp-', dir=args.out.parent))
    atexit.register(shutil.rmtree, staging, True)
    index, details, acc = {}, {}, {(m, h): {} for m in fresh for h in HORIZONS}
    carried = set()
    frames = {q[0]: q[1] for q in queue}
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for done, (code, c) in enumerate(pool.map(work, queue, chunksize=4), 1):
            if done % 200 == 0:
                stamp(f'{done} stocks analysed')
            if isinstance(c, str):
                print(code, c, flush=True)
                skipped[code] = c
                frames.pop(code, None)
                continue
            previous = prior_index.get(code, {})
            if args.live and c['date'] < previous.get('d', ''):
                print('data regression, previous entry kept:', code, c['date'], previous.get('d'), flush=True)
                index[code] = previous
                carried.add(code)
                frames.pop(code, None)
                continue
            c['quote'] = quotes.get(code)
            for hz in c['horizons']:
                days, brier = hz.pop('_pool')
                cell = acc[(c['market'], hz['h'])]
                for d, row in zip(days, brier):
                    if d in cell:
                        cell[d][0] += row
                        cell[d][1] += 1
                    else:
                        cell[d] = [row.astype(np.float64), 1]
            index[code] = index_row(c)
            details[code] = (c['market'], c['date'], [h['band'] for h in c['horizons']],
                             [h['forecasts'][-1] for h in c['horizons']], [h['forecasts'][0] for h in c['horizons']])
            write_json(staging/(code+'.json'), dict(version=VERSION, code=code, **c), 5)
    adjust_pairs(index, carried)
    markets = {}
    for m in MARKETS:
        if m in fresh:
            rows = [pooled(acc[(m, h)], h) for h in HORIZONS]
            markets[m] = dict(fresh=True, stocks=sum(1 for c in index.values() if c['m'] == m),
                              date=max(c['d'] for c in index.values() if c['m'] == m), pooled=rows,
                              source='Mercek günlük önbelleği' if m == 'BIST' else 'Yahoo Finance', universe=note if m == 'ABD' else None)
        elif m in (prior.get('markets') or {}):
            markets[m] = dict(prior['markets'][m], fresh=False)
            index.update({k: v for k, v in prior_index.items() if v.get('m') == m and k not in index})
    # The primary family is every market's horizons, carried ones included (their p is from their run).
    adjust_pooled({m: v['pooled'] for m, v in markets.items() if v.get('pooled')})
    panel_doc = None
    if args.live:
        tagged = {code: (m, series[code]) for code, _, m, _, _ in queue if code in series}
        stamp('per-stock analysis written')
        panels = panels_for(tagged, fresh)
        stamp('pooled models: ' + ', '.join(panels))
        ledger = update_ledgers(args.ledger, prior, frames, details, panels, fresh, now)
        stamp('ledgers')
        old_panel = args.out.with_name('madp-panel.json')
        previous_panel = json.loads(old_panel.read_text()) if old_panel.exists() else {}
        blocks = {}
        for m in MARKETS:
            if m in panels:
                blocks[m] = {k: v for k, v in panels[m].items() if k != '_data'}
            elif m in (previous_panel.get('markets') or {}):
                blocks[m] = previous_panel['markets'][m]
        panel_doc = dict(version='madp-panel@2', fetchedAt=now.isoformat(timespec='seconds'), markets=blocks)
    else:
        # A research run must not erase the counts that guard the ledger against a silent restart.
        ledger = prior.get('ledger')
    doc = dict(version=VERSION, fetchedAt=now.isoformat(timespec='seconds') if args.live else None,
               models=NAMES, split=SPLIT, archive=bool(args.csv), markets=markets, ledger=ledger,
               skipped=skipped, companies=dict(sorted(index.items())))
    if panel_doc:
        write_json(args.out.with_name('madp-panel.json'), panel_doc, 5)
    write_json(args.out, doc, 4)
    folder.mkdir(exist_ok=True)
    for f in staging.glob('*.json'):
        os.replace(f, folder/f.name)
    staging.rmdir()
    print(len(index), 'stocks', {m: v['stocks'] for m, v in markets.items()}, 'skipped', len(skipped), args.out, flush=True)


if __name__ == '__main__':
    main()
