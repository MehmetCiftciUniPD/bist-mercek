"""Generate the Mercek directional research pilot. Run from repository root."""
import argparse
import gzip
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

import dividends
import madp_ledger
import price_checks
from madp_engine import HORIZONS, NAMES, SPLIT, analyze, adjust_tests

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'madp@3'
SOURCES = ('madp.py','madp_engine.py','madp_patterns.py','madp_market.py','dividends.py','price_checks.py')
BIST = 'THYAO GARAN AKBNK KCHOL BIMAS PGSUS TCELL ASELS TUPRS EREGL'.split()
US = 'NVDA AAPL MSFT AMD AMZN META GOOGL TSLA PLTR AVGO'.split()
ARCHIVE = 'https://github.com/elfakb/Historical-Stock-Data-Analysis/blob/9df9aadadadb89aaa9cbaf9ea8a6f31eee79a9ee/data/'
PEGASUS = 'https://github.com/megecr/bist-pairs-trading/blob/f4a353bf9cf1ac3621c294fb397b812c5691e099/data/PGSUS.csv'


def clean(df):
    df = df[['o','h','l','c','v']].astype(float)
    if df.index.has_duplicates or not df.index.is_monotonic_increasing or df.index.hasnans:
        raise ValueError('invalid session dates')
    if not np.isfinite(df.values).all() or (df.v<0).any():
        raise ValueError('invalid data')
    df = df[df.v>0]
    if (df<=0).any().any() or (df.h < df.l).any():
        raise ValueError('invalid bars')
    if (df.c.pct_change().abs()>.65).any():
        raise ValueError('review possible unadjusted split')
    return df


def read_csv(path, cutoff=None):
    raw = pd.read_csv(path, index_col=0)
    # Archived yfinance exports may include a second header with no date.
    raw = raw.loc[raw.index.notna()]
    raw.index = pd.to_datetime(raw.index, format='%Y-%m-%d')
    raw = raw.rename(columns={'Open':'o','High':'h','Low':'l','Close':'c','Volume':'v'})
    return clean(raw.loc[:cutoff] if cutoff else raw)


def cached(cache):
    with gzip.open(cache, 'rt') as f:
        series = json.load(f)
    flags = price_checks.load_flags()
    return price_checks.trim(price_checks.on_market_days(series),flags)


def work(item):
    code, df, market, source, calendar = item
    with threadpool_limits(limits=1):
        return code, analyze(df,market,source,calendar)


def update_ledger(root, prior, queue, result, now=None):
    """Settle matured entries, freeze today's forecasts once, and summarise the prospective record.
    A ledger with fewer entries than the last snapshot reported is never restarted silently."""
    now = now or datetime.now(timezone.utc)
    db = madp_ledger.open_db(root,'stock',prior)
    frames = {q[0]:q[1] for q in queue}
    def lookup(code):
        df = frames.get(code)
        return None if df is None else (df.index.strftime('%Y-%m-%d').tolist(), df.c.to_numpy())
    madp_ledger.settle(db,lookup,HORIZONS,now.date().isoformat())
    engine = madp_ledger.fingerprint(*(ROOT/'research'/f for f in SOURCES))
    at = now.isoformat(timespec='seconds')
    for code,c in result.items():
        if madp_ledger.window_open(c['date'],c['market'],now):
            hs = c['horizons']
            madp_ledger.record(db,c['date'],code,madp_ledger.entry(c['market'],VERSION,engine,at,[h['band'] for h in hs],
                               [h['forecasts'][-1] for h in hs],[h['forecasts'][0] for h in hs]))
    madp_ledger.save(root,'stock',db)
    return madp_ledger.summary(db,HORIZONS)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache',type=Path,default=Path('/tmp/mercek-daily.json.gz'))
    parser.add_argument('--csv',type=Path,help='directory of split/dividend adjusted OHLCV files')
    parser.add_argument('--archive',action='store_true',help='pinned study files only')
    parser.add_argument('--cutoff')
    parser.add_argument('--live',action='store_true',help='fetch two-market completed sessions and separate quotes')
    parser.add_argument('--symbols',nargs='+')
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--out',type=Path,default=ROOT/'data/madp.json')
    parser.add_argument('--ledger',type=Path,default=ROOT/'data/madp-ledger',help='append-only forecast ledger (--live only)')
    args = parser.parse_args()
    if args.archive and not args.csv:
        parser.error('--archive requires --csv')
    quotes, fetched, prior = {}, None, {}
    if args.live:
        if args.csv or args.cutoff or args.symbols:
            parser.error('--live uses the full pilot and latest completed sessions')
        from madp_market import collect
        series, quotes, fetched = collect(BIST,US)
    else:
        series = {} if args.csv else cached(args.cache)
    queue, skipped = [], {}
    symbols = args.symbols or (BIST+US if args.csv or args.live else BIST)
    for code in dict.fromkeys(symbols):
        if not re.fullmatch('[A-Z0-9.-]{1,14}',code):
            parser.error('invalid ticker')
        try:
            if args.csv:
                data = read_csv(args.csv/(code+'.csv'),args.cutoff)
                source = 'CSV'
                if args.archive:
                    source = PEGASUS if code=='PGSUS' else ARCHIVE+code+('.IS' if code in BIST else '')+'.csv'
            else:
                bar, _, _ = dividends.adjust(series[code])
                frame = pd.DataFrame({k:bar[k] for k in 'ohlcv'},index=pd.to_datetime(bar['d'],unit='D'))
                data = clean(frame.loc[:args.cutoff] if args.cutoff else frame)
                source = 'Yahoo Finance · Mercek'
            if len(data)<750:
                raise ValueError('fewer than 750 traded bars')
            queue.append((code,data,'ABD' if (args.csv or args.live) and code in US else 'BIST',source))
        except (ValueError, KeyError, FileNotFoundError) as e:
            skipped[code] = type(e).__name__ + ' ' + str(e)[:80] if isinstance(e, ValueError) else 'missing series'
    if not queue or (not args.symbols and len(queue)<8):
        raise SystemExit('Insufficient coverage, output unchanged: '+str(skipped))
    if args.live:
        for tickers in (BIST,US):
            if sum(q[0] in tickers for q in queue)<8:
                raise SystemExit('Market incomplete, snapshot unchanged '+str(skipped))
    calendars = {m:np.unique(np.concatenate([d.index.to_numpy(dtype='datetime64[D]').astype(int)
                 for _,d,k,_ in queue if k==m])) for m in {q[2] for q in queue}}
    queue = [(*q,calendars[q[2]]) for q in queue]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        result = dict(pool.map(work,queue))
    if args.live:
        prior = json.loads(args.out.read_text()) if args.out.exists() else {}
        for code,c in result.items():
            previous = prior.get('companies',{}).get(code,{})
            if not prior.get('archive') and c['date'] < previous.get('date',''):
                raise SystemExit('Data regression for '+code)
            c['quote'] = quotes.get(code)
            print(code, c['date'], 'close',round(c['bars'][-1][-1],4),flush=True)
    adjust_tests(result)
    if args.live:
        ledger = update_ledger(args.ledger, prior, queue, result)
    else:
        # A research run must not erase the count that guards the ledger against a silent restart.
        old = json.loads(args.out.read_text()) if args.out.exists() else {}
        ledger = old.get('ledger')
    doc = dict(version=VERSION,fetchedAt=fetched,models=NAMES, split=SPLIT, archive=bool(args.csv),
               skipped=skipped,ledger=ledger,companies=result)
    def rounded(x):
        if isinstance(x,dict):
            return {k:rounded(v) for k,v in x.items()}
        if isinstance(x,(list,tuple)):
            return [rounded(v) for v in x]
        return round(float(x),7) if isinstance(x,(float,np.floating)) else x
    tmp = args.out.with_suffix('.tmp')
    tmp.write_text(json.dumps(rounded(doc),ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
    tmp.replace(args.out)
    print(len(result),'tickers',args.out,skipped)


if __name__ == '__main__':
    main()
