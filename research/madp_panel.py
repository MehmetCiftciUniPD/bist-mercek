"""Pooled MADP direction model over the liquid BIST universe (research, not a trading system).

One multinomial logistic model per horizon is fitted on every liquid stock at once, so a rare state
pattern borrows evidence from other stocks instead of from one series' few hundred outcomes. Inputs
for row (stock, t) are known at the close of t: the technical features of madp_engine, the five-state
one-hot, and the stock's own trailing base rates and first-order Markov rates (log). Labels are the
same volatility-band classes. Liquidity is causal: on each session the TOP stocks by their trailing
60-session median traded value (raw close x volume) are kept. Refits run on the market calendar
every STEP sessions from FIRST, on rows whose label matured before the refit session.

The daily cache only holds currently listed stocks, so delisted names are missing (survivorship).
Run after daily-prices.py and price_checks.py:  python research/madp_panel.py
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import dividends
import madp_ledger
from madp import cached, clean
from madp_engine import FIRST, HORIZONS, SPLIT, START, STEP, conditional, states, targets
from stats import benjamini_hochberg, newey_west_t, p_two_sided

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'madp-panel@1'
TOP = 150
WARM = START + 60
MIN_BARS = 400
SOURCES = ('madp_panel.py', 'madp_engine.py', 'madp_patterns.py', 'madp.py', 'dividends.py', 'price_checks.py')


def stock(bar):
    """Features of one cleaned, total-return adjusted series. Returns None when too short."""
    frame = pd.DataFrame({k: bar[k] for k in 'ohlcv'}, index=pd.to_datetime(bar['d'], unit='D'))
    frame['craw'] = bar['craw']
    frame = frame[frame.v > 0]
    df = clean(frame)
    if len(df) < MIN_BARS:
        return None
    craw = frame.craw.loc[df.index]
    c = df.c
    r = np.log(c).diff()
    vol = r.rolling(60).std().clip(lower=1e-6)
    z = ((r - r.rolling(60).mean().shift()) / vol.shift()).to_numpy()
    tech = np.column_stack([*(np.log(c/c.shift(k))/vol/k**.5 for k in (1, 3, 5, 10, 20, 60)),
                            r.rolling(10).std()/vol, (c/c.rolling(60).max()-1)/vol,
                            np.log(df.v / df.v.rolling(20).mean()), (df.h-df.l)/c/vol])
    liq = (craw * df.v).rolling(60).median().to_numpy()
    return dict(day=(df.index.to_numpy(dtype='datetime64[D]').astype(int)), c=c.to_numpy(), s=states(z),
                tech=np.clip(np.nan_to_num(tech, nan=0.0), -8, 8), vol=vol.to_numpy(), liq=liq,
                dates=df.index.strftime('%Y-%m-%d').tolist())


def horizon_rows(x, h):
    """Per-row label, outcome, next-session outcome, base and Markov rates for horizon h."""
    c, s = x['c'], x['s']
    f, y, band = targets(c, x['vol'], h)
    base, _ = conditional(s*0, y, h, np.ones((len(s), 3))/3, 3)
    markov, _ = conditional(s, y, h, base, 35)
    nxt = np.full(len(c), np.nan)
    nxt[:-h-1] = np.log(c[h+1:] / c[1:-h])           # enter at the next traded close, hold h bars
    matured = np.full(len(c), np.iinfo(np.int64).max)
    matured[:-h] = x['day'][h:]
    return y, f, nxt, band, base, markov, matured


def universe(data, calendar):
    """Boolean (stock, session) mask: the TOP stocks by trailing traded value among warm series."""
    codes = list(data)
    liq = np.full((len(codes), len(calendar)), np.nan)
    for i, code in enumerate(codes):
        x = data[code]
        pos = np.searchsorted(calendar, x['day'])
        ok = np.arange(len(x['day'])) >= WARM
        liq[i, pos[ok]] = x['liq'][ok]
    rank = (-np.nan_to_num(liq, nan=-np.inf)).argsort(0).argsort(0)
    return codes, np.isfinite(liq) & (rank < TOP)


def fit(X, y):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    scale = StandardScaler().fit(X)
    model = LogisticRegression(C=.05, max_iter=500).fit(scale.transform(X), y)
    return lambda Z: model.predict_proba(scale.transform(Z))


def evaluate(rows, mask, h):
    """Brier (base, Markov, panel), hit rates and a NW t of the date-averaged base minus panel loss."""
    if not mask.any():
        return None
    y = rows['y'][mask]
    target = np.eye(3)[y]
    probs = [rows[k][mask] for k in ('base', 'markov', 'panel')]
    brier = [((p - target)**2).sum(1) for p in probs]
    gap = pd.Series(brier[0] - brier[2]).groupby(rows['day'][mask]).mean()
    t = newey_west_t(gap.to_list(), max(5, 2*h)) if len(gap) >= 60 else None
    return dict(n=int(mask.sum()), days=len(gap), brier=[float(b.mean()) for b in brier],
                hit=[float((p.argmax(1) == y).mean()) for p in probs], t=t, p=p_two_sided(t))


def spread(rows, mask, h):
    """Gross ranking diagnostic, not a trade simulation: per session, mean next-session h-bar log
    return of the top fifth by panel score (up minus down) minus the bottom fifth."""
    m = mask & np.isfinite(rows['next'])
    frame = pd.DataFrame(dict(day=rows['day'][m], score=rows['panel'][m, 2]-rows['panel'][m, 0], g=rows['next'][m]))
    out = []
    for _, g in frame.groupby('day'):
        if len(g) >= 25:
            k = len(g) // 5
            g = g.sort_values('score')
            out.append(g.g.iloc[-k:].mean() - g.g.iloc[:k].mean())
    if not out:
        return None
    t = newey_west_t(out, max(5, 2*h)) if len(out) >= 60 else None
    return dict(days=len(out), mean=float(np.mean(out)), t=t)


def predictions(data, calendar, codes, keep, h):
    """Rows of the liquid universe for horizon h with prequential panel probabilities. Rows before
    the first refit, or in a window whose refit lacked all three classes, keep the base rates and
    are marked as not predicted."""
    refits = calendar[FIRST::STEP] if len(calendar) > FIRST else calendar[:0]
    parts = []
    for i, code in enumerate(codes):
        x = data[code]
        y, f, nxt, band, base, markov, matured = horizon_rows(x, h)
        pos = np.searchsorted(calendar, x['day'])
        rows = np.flatnonzero(keep[i, pos])
        X = np.column_stack([x['tech'], np.eye(5)[x['s']], np.log(base.clip(1e-6)), np.log(markov.clip(1e-6))])
        parts.append(dict(code=np.full(len(rows), i), day=x['day'][rows], X=X[rows], y=y[rows], next=nxt[rows],
                          band=band[rows], base=base[rows], markov=markov[rows], matured=matured[rows]))
    rows = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    rows['panel'] = rows['base'].copy()
    predicted = np.zeros(len(rows['y']), bool)
    for j, start in enumerate(refits):
        end = refits[j+1] if j+1 < len(refits) else calendar[-1] + 1
        train = (rows['matured'] < start) & (rows['y'] >= 0)
        if len(np.unique(rows['y'][train])) < 3:
            continue
        model = fit(rows['X'][train], rows['y'][train])
        target = (rows['day'] >= start) & (rows['day'] < end)
        if target.any():
            rows['panel'][target] = model(rows['X'][target])
            predicted |= target
    return rows, predicted, refits


def run(data):
    calendar = np.unique(np.concatenate([x['day'] for x in data.values()]))
    codes, keep = universe(data, calendar)
    last = calendar[-1]
    horizons, latest = [], {}
    for h in HORIZONS:
        rows, predicted, refits = predictions(data, calendar, codes, keep, h)
        if not np.allclose(rows['panel'].sum(1), 1):
            raise ValueError('invalid probabilities')
        split = (np.datetime64(SPLIT, 'D') - np.datetime64('1970-01-01', 'D')).astype(int)
        valid = predicted & (rows['y'] >= 0)
        test, pre = valid & (rows['day'] >= split), valid & (rows['matured'] < split)
        up = rows['panel'][test, 2]
        bins = []
        for k in range(10):
            ids = np.minimum((10*up).astype(int), 9) == k
            if ids.any():
                bins.append([k, int(ids.sum()), float(up[ids].mean()), float((rows['y'][test][ids] == 2).mean())])
        horizons.append(dict(h=h, test=evaluate(rows, test, h), pre=evaluate(rows, pre, h),
                             spread=spread(rows, test, h), bins=bins,
                             first=str(np.datetime64(int(rows['day'][test].min()), 'D')) if test.any() else None))
        today = predicted & (rows['day'] == last)
        for r in np.flatnonzero(today):
            item = latest.setdefault(codes[rows['code'][r]], dict(p=[], b=[], band=[]))
            item['p'].append(rows['panel'][r].tolist())
            item['b'].append(rows['base'][r].tolist())
            item['band'].append(float(rows['band'][r]))
    latest = {k: v for k, v in latest.items() if len(v['p']) == len(HORIZONS)}
    for row, q in zip([h['test'] for h in horizons if h['test']],
                      benjamini_hochberg([h['test']['p'] for h in horizons if h['test']])):
        row['q'] = q
    date = str(np.datetime64(int(last), 'D'))
    return dict(version=VERSION, date=date, top=TOP, stocks=len(codes), split=SPLIT,
                refits=[str(np.datetime64(int(d), 'D')) for d in refits],
                horizons=horizons, latest=latest)


def update_ledger(root, prior, doc, data, now=None):
    now = now or datetime.now(timezone.utc)
    db = madp_ledger.open_db(root, 'panel', prior)
    madp_ledger.settle(db, lambda code: (data[code]['dates'], data[code]['c']) if code in data else None, HORIZONS,
                       now.date().isoformat())
    if madp_ledger.window_open(doc['date'], 'BIST', now):
        engine = madp_ledger.fingerprint(*(ROOT/'research'/f for f in SOURCES))
        at = now.isoformat(timespec='seconds')
        for code, item in doc['latest'].items():
            madp_ledger.record(db, doc['date'], code, madp_ledger.entry('BIST', VERSION, engine, at, item['band'], item['p'], item['b']))
    madp_ledger.save(root, 'panel', db)
    return madp_ledger.summary(db, HORIZONS)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache', type=Path, default=Path('/tmp/mercek-daily.json.gz'))
    parser.add_argument('--out', type=Path, default=ROOT/'data/madp-panel.json')
    parser.add_argument('--ledger', type=Path, default=ROOT/'data/madp-ledger')
    parser.add_argument('--no-ledger', action='store_true', help='research runs: do not touch the ledger')
    args = parser.parse_args()
    if args.no_ledger and args.out.resolve() == (ROOT/'data/madp-panel.json').resolve():
        parser.error('--no-ledger needs --out outside data/ (the snapshot guards the ledger)')
    series = cached(args.cache)
    data, skipped = {}, 0
    for code, raw in series.items():
        try:
            bar, _, _ = dividends.adjust(raw)
            x = stock(bar)
        except (ValueError, KeyError):
            x = None
        if x is None:
            skipped += 1
        else:
            data[code] = x
    if len(data) < 2*TOP:
        raise SystemExit(f'Only {len(data)} usable series, snapshot unchanged')
    from threadpoolctl import threadpool_limits
    with threadpool_limits(limits=2):
        doc = run(data)
    prior = json.loads(args.out.read_text()) if args.out.exists() else {}
    if doc['date'] < prior.get('date', ''):
        raise SystemExit('Data regression, snapshot unchanged')
    doc['skipped'] = skipped
    doc['fetchedAt'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
    doc['ledger'] = None if args.no_ledger else update_ledger(args.ledger, prior, doc, data)

    def rounded(x):
        if isinstance(x, dict):
            return {k: rounded(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [rounded(v) for v in x]
        return round(float(x), 5) if isinstance(x, (float, np.floating)) else x
    tmp = args.out.with_suffix('.tmp')
    tmp.write_text(json.dumps(rounded(doc), ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n')
    tmp.replace(args.out)
    print(doc['date'], len(data), 'series', len(doc['latest']), 'in the latest universe', args.out)


if __name__ == '__main__':
    main()
