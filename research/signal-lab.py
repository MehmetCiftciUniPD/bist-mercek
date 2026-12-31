"""Indicator lab: which technical indicators' buy signals worked on BIST?

Runs the 130 indicators vendored from the QuantDinger library
(research/vendor/quantdinger, Apache-2.0, unchanged) on five years of daily
OHLCV for every share (cache from daily-prices.py) and reads each indicator's
buy and sell marks (all visible series of a kind; hidden series only when a
kind has no visible one, as for alert-only indicators). The
indicator runs with its default parameters; only if that gives no buy mark on
the reference share are its on/off display switches (signals, labels…) on.

1. Look-ahead test. Many chart indicators place a mark on a bar only after
   later bars confirmed it (pivots, zig-zag, order blocks), or draw it one bar
   early. For 6 liquid shares and 16 bars each (half of them mark bars) the
   indicator is re-run on data that ends at that bar, then at 1, 2… 5 bars
   later. `delay` is the number of extra bars after which 90% of marks have
   appeared; `causal` is the share of tested bars that agree within that
   delay. With causal >= 0.9 and delay <= 3 the indicator is tradeable and is
   measured from the bar where its mark could first be seen; otherwise it is
   reported as looking ahead and kept out of rankings and "today" lists.
2. Event study. For every buy mark on a liquid share (60-day traded value above
   the 30th percentile that day), the return over the next 10 and 21 trading
   days minus the equal-weighted return of all liquid shares over the same
   days, clipped to +-50 points (the same clip applied to every liquid share
   that day sets the zero point, so clipping a right-skewed distribution does
   not bias the result); averaged per calendar month, then a
   t-statistic across months (marks on the same day are correlated, so months
   are the unit of evidence). The same for sell marks.
3. Inference: the monthly series is ordered in time; t is shown plain and
   with Newey-West errors (1 lag: a 21-day hold overlaps the next month),
   p two-sided, q = Benjamini-Hochberg across all tested indicators. The raw
   (unclipped) 21-day excess is reported next to the clipped one, and a net
   figure after a 0.4% round trip (0.2% a side, base cost scenario).
3b. Chronological holdout for the contrarian reading: indicators are selected
   on months before SPLIT only (21-day excess significantly negative, BH q
   <= 0.05 within that period), then their buy marks are evaluated on the
   untouched months from SPLIT on. Nothing from the holdout is used to choose.
   Returns start at the close of the session after the mark is seen
   (execution.ENTRY_LAG), not at the close that produced it.
3c. Today's buy marks (seen within the last 3 sessions) on liquid shares.

4. Coverage: every vendored file gets a status (evaluated, insufficient
   history, failed execution, invalid output, no signals, look-ahead,
   duplicate of another file) with the reason, so none disappears silently.

`--mode full` (weekly) does everything; `--mode today` (daily) refreshes only
the "today" lists of the tradeable indicators of the last full run (`m21`, the monthly 21-day excess series, comes from the full run); `--mode study` redoes only the event study
from the marks cached by the last full run; `--mode coverage` only re-derives
the coverage statuses. Output: data/signal-lab.json. Costs are not
deducted; today's listed companies only. Not investment advice.
"""
import argparse
import gzip
import pickle
import json
import math
import re
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import execution
import stats
import contract
import price_checks
import dividends

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
LIB = ROOT / 'research' / 'vendor' / 'quantdinger' / 'indicators'
OUT = DATA / 'signal-lab.json'
DAILY = Path('/tmp/mercek-daily.json.gz')
MARKS = Path('/tmp/mercek-signal-marks.pkl')
ISTANBUL = timezone(timedelta(hours=3))
EPOCH = date(1970, 1, 1)
HORIZONS = (10, 21)
LIQ_CUT = 0.30
WARMUP = 120
RECENT = 3
CLIP = 0.5
ROUND_TRIP = execution.round_trip('base')
SPLIT = (2025, 1)    # holdout starts January 2025
CAUSAL_STOCKS = 6
CAUSAL_BARS = 16
CAUSAL_MIN = 0.9
MAX_DELAY = 3
SEARCH_DELAY = 5
FULL_STOCKS = 8      # full prefix test of the classified indicators
FULL_BARS = 700
MAX_VANISHED = 0.10
SOURCES = {}


def load_sources():
    out = {}
    for path in sorted(LIB.glob('*.py')):
        src = path.read_text()
        switches = {}
        for m in re.finditer(r'#\s*@param\s+(\w+)\s+bool\s+(\w+)', src):
            if re.search(r'signal|show|label|alert|arrow|buy|sell', m[1], re.I):
                switches[m[1]] = True
        name = re.search(r'my_indicator_name\s*=\s*"([^"]+)"', src)
        desc = re.search(r'my_indicator_description\s*=\s*\(?\s*"([^"]+)"', src)
        key = path.stem.split('_')[0]
        out[key] = {'code': compile(src, str(path), 'exec'), 'switches': switches, 'file': path.name,
                    'name': re.sub(r'^QuantDinger\s+', '', name[1]) if name else path.stem,
                    'desc': desc[1] if desc else ''}
    return out


def _init():
    global SOURCES
    SOURCES = load_sources()


def frame(s, end=None):
    """OHLCV frame as the QuantDinger runtime passes it, with `time` in seconds (session day, UTC midnight).

    Without `time` six indicators fail and some (CDC ActionZone) invent an
    hourly clock, which changes their higher-timeframe logic.
    """
    df = pd.DataFrame({k: s[c][:end] for k, c in (('open', 'o'), ('high', 'h'), ('low', 'l'), ('close', 'c'), ('volume', 'v'))},
                      dtype=float)
    df.insert(0, 'time', np.asarray(s['d'][:end], dtype=float) * 86400.0)
    return df


def marks(key, df, switches):
    """Bar indices of buy and sell marks.

    Visible series are the indicator's marks; hidden ones are secondary
    (retests, fakeouts) unless a kind has no visible series at all, in which
    case the hidden series are its alert conditions (Hull Suite) and count.
    """
    ind = SOURCES[key]
    g = {'df': df.copy(), 'params': dict(ind['switches']) if switches else {}, 'pd': pd, 'np': np, 'math': math}
    exec(ind['code'], g)
    series = {'buy': {False: [], True: []}, 'sell': {False: [], True: []}}
    for sg in (g.get('output') or {}).get('signals') or []:
        kind = sg.get('type')
        if kind in series:
            series[kind][sg.get('renderMode') == 'hidden'].append(sg.get('data') or [])
    out = {}
    for kind, by in series.items():
        use = by[False] or by[True]
        out[kind] = sorted({i for data in use for i, v in enumerate(data)
                            if v is not None and not (isinstance(v, float) and math.isnan(v))})
    return out['buy'], out['sell']


def probe(key, df, switches):
    """(status, reason) of one indicator run on the reference share."""
    ind = SOURCES[key]
    g = {'df': df.copy(), 'params': dict(ind['switches']) if switches else {}, 'pd': pd, 'np': np, 'math': math}
    try:
        exec(ind['code'], g)
    except Exception as error:   # third-party code: any failure is recorded, not raised
        return 'failed', f'{type(error).__name__}: {str(error)[:120]}'
    sigs = (g.get('output') or {}).get('signals') if isinstance(g.get('output'), dict) else None
    if not isinstance(sigs, list):
        return 'invalid_output', 'output["signals"] yok'
    buys, _ = marks(key, df, switches)
    return ('ok', None) if buys else ('no_signals', 'referans hissede görünür al işareti yok')


STATUS_TR = {'evaluated': 'Değerlendirildi', 'insufficient_history': 'Geçmiş yetersiz (12 aydan az işaretli ay)',
             'failed': 'Çalışma hatası', 'invalid_output': 'Geçersiz çıktı', 'no_signals': 'İşaret yok',
             'look_ahead': 'Geleceği görüyor', 'duplicate': 'Başka dosyanın kopyası'}


def coverage(records, sources, plan, ref_df):
    """Status of every vendored file; records are the published indicator rows."""
    by_id = {x['id']: x for x in records}
    items = []
    for key in sorted(sources):
        x = by_id.get(key)
        reason = None
        if x is None:
            twin = next((y['id'] for y in records if y['name'] == sources[key]['name']), None)
            status, reason = 'duplicate', f'aynı sonuçlar: {twin}' if twin else 'aynı sonuçları veren başka dosya'
        elif x.get('causal') is None:
            # No marks anywhere in the look-ahead sample: diagnose on the reference share.
            status, reason = probe(key, ref_df, plan.get(key, False))
            if status == 'ok':
                status, reason = 'no_signals', 'örneklemde işaret yok'
        elif not x.get('ok'):
            status = 'look_ahead'
            reason = f"tutarlılık %{round(x['causal'] * 100)}, gecikme {x.get('delay')} gün"
        elif not x.get('n'):
            status, reason = 'no_signals', 'likit hisselerde hiç al işareti yok'
        elif x.get('t21') is None:
            status, reason = 'insufficient_history', f"{x.get('n') or 0} işaret, 21 günlük ölçüde 12 aydan az"
        else:
            status = 'evaluated'
        items.append({'id': key, 'file': sources[key]['file'], 'name': sources[key]['name'], 'status': status, 'reason': reason})
        if x is not None:
            x['status'] = status
    counts = {k: sum(1 for i in items if i['status'] == k) for k in STATUS_TR}
    return {'files': len(items), 'records': len(records), 'byStatus': counts, 'items': items}


def run_stock(job):
    code, s, plan = job
    df = frame(s)
    out = {}
    for key, switches in plan.items():
        try:
            out[key] = marks(key, df, switches)
        except Exception:
            continue
    return code, s['d'], out


def causal_stock(job):
    """Per indicator: delays at which sampled mark bars first appear, and whether non-mark bars stay clean."""
    code, s, plan, seed = job
    rng = np.random.default_rng(seed)
    full_df = frame(s)
    out = {}
    for key, switches in plan.items():
        try:
            buys, sells = marks(key, full_df, switches)
        except Exception:
            continue
        full = set(buys) | set(sells)
        last = len(s['d']) - SEARCH_DELAY - 1
        cand = [i for i in sorted(full) if WARMUP <= i <= last]
        pick = [int(i) for i in rng.choice(cand, min(len(cand), CAUSAL_BARS // 2), replace=False)] if cand else []
        others = [i for i in range(WARMUP, last) if i not in full]
        clean = [int(i) for i in rng.choice(others, CAUSAL_BARS - len(pick), replace=False)]
        delays, spurious = [], 0
        for i in pick:
            found = None
            for d in range(SEARCH_DELAY + 1):
                try:
                    b, sl = marks(key, frame(s, i + d + 1), switches)
                except Exception:
                    break
                if i in b or i in sl:
                    found = d
                    break
            delays.append(found)
        for i in clean:
            try:
                b, sl = marks(key, frame(s, i + 1), switches)
            except Exception:
                continue
            spurious += (i in b) or (i in sl)
        out[key] = (delays, spurious, len(clean))
    return out


def full_causal_stock(job):
    """Full prefix test on one share: the indicator is re-run on every prefix of the series (bar WARMUP onward).
    Returns the delay after which each mark of the full run first appears (None: never within the data), the
    number of marks seen on the last bar of their prefix (real time) and how many of those the full run no
    longer has (repainted away)."""
    code, s, key, switches = job
    n = len(s['d'])
    try:
        b, sl = marks(key, frame(s), switches)
    except Exception:
        return key, [], 0, 0
    full = set(b) | set(sl)
    seen, realtime = {}, set()
    for e in range(WARMUP + 1, n + 1):
        try:
            b, sl = marks(key, frame(s, e), switches)
        except Exception:
            continue
        m = set(b) | set(sl)
        if e - 1 in m:
            realtime.add(e - 1)
        for i in m:
            if i >= WARMUP and i not in seen:
                seen[i] = e
    last = n - SEARCH_DELAY - 1
    delays = [seen[i] - (i + 1) if i in seen else None for i in sorted(full) if WARMUP <= i <= last]
    rt = [i for i in realtime if i <= last]
    return key, delays, len(rt), sum(1 for i in rt if i not in full)


def full_summary(delays, realtime, vanished, lag):
    """Pass when at least CAUSAL_MIN of the marks appear within the delay the event study uses and at most
    MAX_VANISHED of the real-time marks disappear later."""
    within = sum(1 for d in delays if d is not None and d <= lag)
    share = within / len(delays) if delays else None
    gone = vanished / realtime if realtime else 0.0
    return {'marks': len(delays), 'within': round(share, 3) if share is not None else None,
            'maxDelay': max((d for d in delays if d is not None), default=None), 'realtime': realtime, 'vanished': vanished,
            'ok': share is not None and share >= CAUSAL_MIN and gone <= MAX_VANISHED}


def outdated(doc):
    """True when the stored full study lacks what the current full run writes: the fill rules (`execution`,
    2026-12-03: next-session fill, no buy at a limit-up close or on a session without a trade) and the full
    prefix test (`fullCausality`, also null when no indicator earned a class, so only the key is required),
    and the study's last data day (`studyAsOf`, 2026-12-12: --mode today moves asOf, which the page showed as
    the end of the tested period).
    The 2026-12-05 study had neither and stayed on the site for a week, the Saturday run of 12-12 having failed."""
    return not doc.get('execution') or 'fullCausality' not in doc or not doc.get('studyAsOf')


def tail(s, n):
    """The last n bars of a daily series: per-day lists are cut, other fields (event lists such as splits and
    divs, the divYield map) are kept whole. A dict field (divYield, 2026-12-08) broke the weekly run on 12-12."""
    days = len(s['d'])
    return {k: (v[-n:] if isinstance(v, list) and len(v) == days and k not in ('splits', 'divs') else v) for k, v in s.items()}


def full_causality(daily, items, workers, liquid_codes):
    """{id: summary} of the full prefix test for the given indicator rows, pooled over FULL_STOCKS liquid shares."""
    jobs = [(c, tail(daily[c], FULL_BARS), x['id'], x.get('switches', False))
            for x in items for c in liquid_codes[:FULL_STOCKS]]
    acc = {x['id']: ([], 0, 0) for x in items}
    with ProcessPoolExecutor(max_workers=workers, initializer=_init) as pool:
        for key, d, rt, gone in pool.map(full_causal_stock, jobs):
            a = acc[key]
            acc[key] = (a[0] + d, a[1] + rt, a[2] + gone)
    lag = {x['id']: x.get('delay') or 0 for x in items}
    return {k: {**full_summary(d, rt, gone, lag[k]), 'stocks': min(FULL_STOCKS, len(liquid_codes)), 'bars': FULL_BARS}
            for k, (d, rt, gone) in acc.items()}


def causality(daily, plan, workers, liquid_codes):
    jobs = [(c, tail(daily[c], 700), plan, n) for n, c in enumerate(liquid_codes[:CAUSAL_STOCKS])]
    acc = {k: ([], 0, 0) for k in plan}
    with ProcessPoolExecutor(max_workers=workers, initializer=_init) as pool:
        for out in pool.map(causal_stock, jobs):
            for k, (d, sp, nc) in out.items():
                acc[k] = (acc[k][0] + d, acc[k][1] + sp, acc[k][2] + nc)
    res = {}
    for k, (delays, spurious, n_clean) in acc.items():
        if not delays and not n_clean:
            res[k] = (None, None)
            continue
        seen = sorted(d for d in delays if d is not None)
        need = math.ceil(0.9 * len(delays)) if delays else 0
        delay = seen[need - 1] if need and len(seen) >= need else (0 if not delays else None)
        if delay is None:
            delay = SEARCH_DELAY + 1
        within = sum(1 for d in delays if d is not None and d <= delay)
        res[k] = (round((within + n_clean - spurious) / (len(delays) + n_clean), 2), delay)
    return res


def rank(items):
    """Tradeable indicators first, by t over 21 days; look-ahead ones after."""
    for x in items:
        x['ok'] = x.get('causal') is not None and x['causal'] >= CAUSAL_MIN and (x.get('delay') or 0) <= MAX_DELAY
    return sorted(items, key=lambda x: (not x['ok'], -(x.get('t21') if x.get('t21') is not None else -99)))


def monthly_series(per_month):
    """The monthly series for the site's chart: {year*12+month: [excess, ...]} -> the mean excess of each
    calendar month's marks in percentage points, from the first month with a mark to the last; a month
    without one is null (not zero)."""
    keys = sorted(per_month)
    return {'from': f'{(keys[0] - 1) // 12}-{(keys[0] - 1) % 12 + 1:02d}',
            'v': [round(float(np.mean(per_month[k])) * 100, 2) if k in per_month else None
                  for k in range(keys[0], keys[-1] + 1)]}


def research_class(x, q_max=0.05, min_months=24):
    """Research classification of an indicator (master prompt §14). Look-ahead marks make it invalid. The
    holdout is chronological: chosen on the earlier months (BH q over all indicators), confirmed when the
    later months show the same sign with a BH q <= 0.05 among the chosen ones (`test21.q`, see
    holdout_q); robust when the high-cost net result keeps the sign."""
    if x.get('status') == 'look_ahead' or (x.get('fullCausal') or {}).get('ok') is False:
        return 'Methodologically invalid'
    if x.get('status') != 'evaluated' or (x.get('months21') or 0) < min_months:
        return 'Insufficient data'
    train, test = x.get('train21') or {}, x.get('test21') or {}
    if train.get('q') is None or train['q'] > q_max or not train.get('ex'):
        return 'Exploratory'
    sign = 1 if train['ex'] > 0 else -1
    if test.get('t') is None or sign * test['t'] <= 0 or test.get('q') is None or test['q'] > q_max:
        return 'In-sample tested'
    return 'Robustness tested' if stats.survives_cost(sign, x.get('ex21'), x.get('ex21NetHigh')) else 'Out-of-sample tested'


def holdout_q(items, q_max=0.05):
    """BH q of the later-months test for the indicators chosen on the earlier months (two-sided NW p)."""
    chosen = [x for x in items if (x.get('train21') or {}).get('q') is not None and x['train21']['q'] <= q_max
              and (x.get('test21') or {}).get('t') is not None]
    for x, q in zip(chosen, stats.benjamini_hochberg([stats.p_two_sided(x['test21']['t']) for x in chosen])):
        x['test21']['q'] = round(q, 4)


def lab_meta(cover, as_of, indicators, tested, stocks):
    """Data-contract keys (contract.py); every write path refreshes them."""
    failed = (cover or {}).get('byStatus', {}).get('failed', 0)
    return contract.envelope('BIST', as_of=as_of, sources=['QuantDinger indikatör kütüphanesi (Apache-2.0)', 'Yahoo Finance günlük kapanış'],
                             # the file-status coverage the site reads (files, byStatus, items) plus the contract counts
                             coverage={**(cover or {}), 'indicators': indicators, 'tested': tested, 'stocks': stocks},
                             validation='partial' if failed else 'passed', methodology='signal-lab@7',
                             limitations=['Yalnızca bugün işlem gören şirketler (hayatta kalanlar yanlılığı).',
                                          'Geleceği gören indikatörler sıralamaya girmez; ileriye bakma testi örneklemdir (6 hisse x 16 çubuk).',
                                          'Getiriler brüt nakit temettü dahildir (Yahoo temettü kayıtları; stopaj düşülmez).'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('full', 'today', 'study', 'coverage'), default='full')
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    if not DAILY.exists():
        raise SystemExit('Önce research/daily-prices.py çalıştırılmalı.')
    with gzip.open(DAILY, 'rt') as f:
        daily, div_info = dividends.adjust_all(price_checks.repaired(price_checks.on_market_days(json.load(f))))   # total-return prices (dividends.py)
        daily = {c: s for c, s in price_checks.cut(daily).items()   # a flagged jump that could not be put right: from there on
                 if 'h' in s and len(s['d']) > WARMUP + 30}
    _init()
    sources = SOURCES
    old = json.loads(OUT.read_text()) if OUT.exists() else None
    by_value = sorted(daily, key=lambda c: -float(np.mean(np.array(daily[c]['craw'][-250:]) * np.array(daily[c]['v'][-250:]))))
    if args.mode == 'coverage':
        ref = frame(daily[by_value[0]])
        plan = {}
        for key in sorted(sources):
            prev = next((x for x in old['indicators'] if x['id'] == key), None)
            plan[key] = prev.get('switches', False) if prev else bool(sources[key]['switches'])
        old['coverage'] = coverage(old['indicators'], sources, plan, ref)
        old.update(lab_meta(old['coverage'], old.get('asOf') or datetime.now(ISTANBUL).date(), len(old['indicators']),
                            (old.get('inference') or {}).get('hypotheses') or 0, old.get('stocks') or 0))
        OUT.write_text(json.dumps(old, ensure_ascii=False, separators=(',', ':')) + '\n')
        print(old['coverage']['byStatus'])
        return
    if args.mode == 'today' and old and 'maxDelay' in old and outdated(old):
        # The stored study predates the current method; the daily run redoes it instead of waiting for Saturday.
        print('Kayıtlı çalışma eski yöntemle üretilmiş; tam çalışma yapılıyor.')
        args.mode = 'full'
    if args.mode == 'today':
        if not old or 'maxDelay' not in old:
            raise SystemExit('Önce --mode full çalıştırılmalı.')
        # Full history: many indicators carry a trend state, so a shorter window gives other marks.
        ranked = [x for x in old['indicators'] if x.get('ok')]
        plan = {x['id']: x.get('switches', False) for x in ranked}
        delay = {x['id']: x.get('delay') or 0 for x in ranked}
    elif args.mode == 'study':
        with MARKS.open('rb') as f:
            plan, causal, signals = pickle.load(f)
        delay = {k: v[1] or 0 for k, v in causal.items()}
    else:
        # Defaults first; display switches on only if the defaults give no buy mark on the reference share.
        ref = frame(daily[by_value[0]])
        plan = {}
        for key in sorted(sources):
            try:
                plan[key] = False if marks(key, ref, False)[0] else bool(sources[key]['switches'])
            except Exception:
                plan[key] = bool(sources[key]['switches'])
        causal = causality(daily, plan, args.workers, by_value)
        delay = {k: v[1] or 0 for k, v in causal.items()}

    # Calendar and liquidity per day
    cal = np.array(sorted({d for s in daily.values() for d in s['d']}))
    pos = {int(d): i for i, d in enumerate(cal)}
    codes = sorted(daily)
    n, T = len(codes), len(cal)
    close = np.full((n, T), np.nan)
    tv = np.full((n, T), np.nan)
    up, down = np.zeros((n, T), bool), np.zeros((n, T), bool)
    for r, c in enumerate(codes):
        s = daily[c]
        idx = [pos[d] for d in s['d']]
        close[r, idx] = s['c']
        tv[r, idx] = np.array(s.get('craw', s['c'])) * np.array(s['v']) / 1e6   # raw close: traded value
        if 'h' in s and 'l' in s:
            up[r, idx], down[r, idx] = execution.limit_locks(s['c'], s['h'], s['l'])
    tv60 = pd.DataFrame(tv.T).rolling(60, min_periods=40).mean().to_numpy().T
    cut = np.nanpercentile(np.where(np.isfinite(tv60), tv60, np.nan), LIQ_CUT * 100, axis=0)
    liquid = (tv60 >= cut) & np.isfinite(tv60)
    fwd, bench, null = {}, {}, {}
    lag = execution.ENTRY_LAG   # a mark seen at a close is bought at the next session's close
    # A buy fills only on a session the share traded off its upper limit (no bar or a limit-up close: rejected);
    # a sell at a lower-limit close waits for the first close off it (execution.py). Same rules for the benchmark.
    buyable = np.where(np.isfinite(close) & ~up, close, np.nan)
    sell_px, waited, unsold = execution.sell_prices(close, down)
    entry = np.full_like(close, np.nan)
    entry[:, :-lag] = buyable[:, lag:]
    fills = {'rejectedBuys': None, 'delayedSells': None}
    for h in HORIZONS:
        ahead = np.full_like(close, np.nan)
        ahead[:, :-(h + lag)] = sell_px[:, h + lag:]
        fwd[h] = ahead / entry - 1
        if h == 21:
            # shares of liquid share-days (a buy tried at the next session) whose buy is rejected / sell waits
            k = slice(0, T - (h + lag))
            liq_try = (liquid & np.isfinite(close))[:, k]
            bought = liq_try & np.isfinite(fwd[h][:, k])
            n_try, n_buy = int(liq_try.sum()), int(bought.sum())
            fills = {'rejectedBuys': round(float((liq_try & np.isnan(entry[:, k])).sum()) / n_try, 4) if n_try else None,
                     'delayedSells': round(float((bought & (waited[:, h + lag:] > 0)).sum()) / n_buy, 4) if n_buy else None,
                     'unsold': int((bought & unsold[:, h + lag:]).sum())}
        masked = np.where(liquid & np.isfinite(fwd[h]) & (np.abs(fwd[h]) < 3), fwd[h], np.nan)
        bench[h] = np.nanmean(masked, axis=0)
        null[h] = np.nanmean(np.clip(masked - bench[h], -CLIP, CLIP), axis=0)

    if args.mode != 'study':
        jobs = [(c, daily[c], plan) for c in codes]
        signals = {}
        with ProcessPoolExecutor(max_workers=args.workers, initializer=_init) as pool:
            for code, days, out in pool.map(run_stock, jobs, chunksize=4):
                signals[code] = (days, out)
    if args.mode == 'full':
        with MARKS.open('wb') as f:
            pickle.dump((plan, causal, signals), f)

    def month(t):
        d = EPOCH + timedelta(days=int(cal[t]))
        return d.year * 12 + d.month

    def excess(h, r, t):
        x = fwd[h][r, t]
        if not (np.isfinite(x) and np.isfinite(bench[h][t]) and abs(x) < 3):
            return None
        return float(np.clip(x - bench[h][t], -CLIP, CLIP) - null[h][t])

    results = []
    last_t = T - 1
    for key in plan:
        lag = delay.get(key, 0)
        per_month = {h: {} for h in HORIZONS}
        raw_month = {}
        sell_month = {}
        n_buy = n_sell = 0
        hits, today = [], []
        for r, c in enumerate(codes):
            days, out = signals.get(c, ([], {}))
            if key not in out:
                continue
            buys, sells = out[key]
            for i in buys:
                j = i + lag  # the bar on which the mark could first be seen
                if i < WARMUP or j >= len(days):
                    continue
                t = pos[days[j]]
                if not liquid[r, t]:
                    continue
                if t >= last_t - (RECENT - 1):
                    today.append(c)
                if args.mode == 'today':
                    continue
                ok = False
                for h in HORIZONS:
                    x = excess(h, r, t)
                    if x is not None:
                        per_month[h].setdefault(month(t), []).append(x)
                        ok = True
                        if h == 21:
                            hits.append(x > 0)
                            y = fwd[21][r, t] - bench[21][t]
                            raw_month.setdefault(month(t), []).append(float(y))
                n_buy += ok
            if args.mode == 'today':
                continue
            for i in sells:
                j = i + lag
                if i < WARMUP or j >= len(days):
                    continue
                t = pos[days[j]]
                x = excess(21, r, t) if liquid[r, t] else None
                if x is not None:
                    sell_month.setdefault(month(t), []).append(x)
                    n_sell += 1
        item = {'id': key, 'name': sources[key]['name'], 'desc': sources[key]['desc'][:220], 'file': sources[key]['file'],
                'today': sorted(set(today))}
        if args.mode != 'today':
            item['causal'], item['delay'], item['switches'] = causal[key][0], causal[key][1], plan[key]
            for h in HORIZONS:
                months = [float(np.mean(per_month[h][k])) for k in sorted(per_month[h])]   # chronological
                if len(months) >= 12:
                    m, sd = float(np.mean(months)), float(np.std(months, ddof=1))
                    item[f'ex{h}'] = round(m * 100, 2)
                    item[f't{h}'] = round(m / (sd / math.sqrt(len(months))), 2) if sd > 0 else None
                    item[f'months{h}'] = len(months)
                    if h == 21:
                        item['m21'] = monthly_series(per_month[h])
                        split = SPLIT[0] * 12 + SPLIT[1]
                        # Embargo: the last month before the split is left out of the training part, because its
                        # 21-day returns run into the test period.
                        train = [float(np.mean(per_month[h][k])) for k in sorted(per_month[h]) if k < split - 1]
                        test_keys = [k for k in sorted(per_month[h]) if k >= split]
                        test = [float(np.mean(per_month[h][k])) for k in test_keys]
                        tt = stats.newey_west_t(train, lags=1) if len(train) >= 12 else None
                        item['train21'] = {'months': len(train), 'ex': round(float(np.mean(train)) * 100, 2) if train else None,
                                           't': round(tt, 2) if tt is not None else None, 'p': stats.p_two_sided(tt)}
                        te = stats.newey_west_t(test, lags=1) if len(test) >= 6 else None
                        item['test21'] = {'months': len(test), 'ex': round(float(np.mean(test)) * 100, 2) if test else None,
                                          't': round(te, 2) if te is not None else None, '_series': dict(zip(test_keys, test))}
                        nw = stats.newey_west_t(months, lags=1)
                        item['tNW21'] = round(nw, 2) if nw is not None else None
                        item['p21'] = stats.p_two_sided(nw)
                        item['ex21Net'] = round((m - ROUND_TRIP) * 100, 2)
                        item['ex21NetHigh'] = round((m - execution.round_trip('high')) * 100, 2)
                        raw = [float(np.mean(raw_month[k])) for k in sorted(raw_month)]
                        item['ex21Raw'] = round(float(np.mean(raw)) * 100, 2) if raw else None
            item['n'] = n_buy
            item['hit21'] = round(100 * sum(hits) / len(hits)) if hits else None
            sm = [np.mean(v) for v in sell_month.values()]
            if len(sm) >= 12:
                item['sellEx21'] = round(float(np.mean(sm)) * 100, 2)
                item['sellN'] = n_sell
        results.append(item)

    now = datetime.now(ISTANBUL).isoformat(timespec='minutes')
    as_of = (EPOCH + timedelta(days=int(cal[-1]))).isoformat()
    if args.mode == 'today':
        fresh = {x['id']: x['today'] for x in results}
        for x in old['indicators']:
            x['today'] = fresh.get(x['id'], []) if x.get('ok') else []
        old['todayAt'], old['asOf'] = now, as_of
        old.update(lab_meta(old.get('coverage'), as_of, len(old['indicators']), (old.get('inference') or {}).get('hypotheses') or 0,
                            old.get('stocks') or 0))
        OUT.write_text(json.dumps(old, ensure_ascii=False, separators=(',', ':')) + '\n')
        print(f'bugünkü işaretler güncellendi: {len(plan)} indikatör, {sum(len(v) for v in fresh.values())} işaret')
        return

    results = rank(results)
    for x in results:
        if not x['ok']:
            x['today'] = []
    # Some files of the library carry the same indicator under another number or name
    # (identical marks give identical results): keep one.
    seen, unique = set(), []
    for x in results:
        sig = (x.get('n'), x.get('ex10'), x.get('ex21'), x.get('sellEx21'), x['ok']) if x.get('n') else (x['name'],)
        if sig not in seen:
            seen.add(sig)
            unique.append(x)
    # Contrarian holdout: choose on training months only, evaluate on the holdout.
    train_set = [x for x in unique if x['ok'] and (x.get('train21') or {}).get('p') is not None]
    for x, q in zip(train_set, stats.benjamini_hochberg([x['train21']['p'] for x in train_set])):
        x['train21']['q'] = round(q, 4)
        x['train21']['p'] = round(x['train21']['p'], 4)
    chosen = [x for x in train_set if x['train21']['q'] <= 0.05 and x['train21']['ex'] < 0]
    pooled = {}
    for x in chosen:                          # pooled by calendar month, not by position in each list
        for k, v in x['test21']['_series'].items():
            pooled.setdefault(k, []).append(v)
    series = [float(np.mean(pooled[k])) for k in sorted(pooled)]
    t_hold = stats.newey_west_t(series, lags=1) if len(series) >= 6 else None
    holdout = {'split': f'{SPLIT[0]}-{SPLIT[1]:02d}', 'selectedOn': 'aylar < split (son ay ambargolu), BH q <= 0,05 ve negatif fark',
               'selected': [x['id'] for x in chosen], 'trainTested': len(train_set),
               'months': len(series), 'ex21': round(float(np.mean(series)) * 100, 2) if series else None,
               't': round(t_hold, 2) if t_hold is not None else None, 'p': round(stats.p_two_sided(t_hold), 4) if t_hold is not None else None,
               'persists': bool(series and t_hold is not None and np.mean(series) < 0 and t_hold <= -2)}
    for x in unique:
        if x.get('test21'):
            x['test21'].pop('_series', None)
    # FDR over the distinct tested indicators (duplicates removed above, so each test counts once).
    tested = [x for x in unique if x['ok'] and x.get('p21') is not None]
    for x, q in zip(tested, stats.benjamini_hochberg([x['p21'] for x in tested])):
        x['q21'] = round(q, 4)
        x['p21'] = round(x['p21'], 4)
    first = next((t for t in range(T) if liquid[:, t].sum() > 50), 0)
    cover = coverage(unique, sources, plan, frame(daily[by_value[0]]))
    holdout_q(unique)
    for x in unique:                       # after coverage(), which sets each indicator's status
        x['class'] = research_class(x)
    # Full prefix test (every bar of FULL_STOCKS shares) for the indicators that earned a class above exploratory.
    # One that fails is methodologically invalid and leaves the rankings; the BH families are not recomputed, which
    # keeps the other indicators' q-values conservative (it stays counted as a test).
    classed = [x for x in unique if x['class'] in ('In-sample tested', 'Out-of-sample tested', 'Robustness tested')]
    full = full_causality(daily, classed, args.workers, by_value) if classed else {}
    for x in classed:
        x['fullCausal'] = full[x['id']]
        if not full[x['id']]['ok']:
            x['ok'], x['today'] = False, []
            x['class'] = research_class(x)
    full_test = {'tested': len(classed), 'passed': sum(1 for x in classed if x['fullCausal']['ok']), 'stocks': FULL_STOCKS, 'bars': FULL_BARS,
                 'rule': 'her çubukta yeniden çalıştırma; işaretlerin en az %90\'ı kullanılan gecikme içinde görünür, gerçek zamanlı işaretlerin en çok %10\'u sonradan kaybolur'}
    meta = lab_meta(cover, as_of, len(unique), len(tested), len(codes))
    OUT.write_text(json.dumps({
        **meta, 'generatedAt': now, 'todayAt': now, 'asOf': as_of,
        # The study's last data day; --mode today moves asOf and todayAt (marks) but keeps this.
        'studyAsOf': as_of,
        'from': (EPOCH + timedelta(days=int(cal[min(first + WARMUP, T - 1)]))).isoformat(),
        'horizons': list(HORIZONS), 'liquidityCut': LIQ_CUT, 'clip': CLIP, 'stocks': len(codes),
        'causalMin': CAUSAL_MIN, 'maxDelay': MAX_DELAY, 'roundTrip': ROUND_TRIP,
        'inference': {'hypotheses': len(tested), 'method': 'Newey-West t (1 gecikme), iki yönlü p, Benjamini-Hochberg q'},
        'source': 'QuantDinger indicator library (Apache-2.0), via github.com/MrRakun35/NovaTrade',
        'execution': {'entryLag': execution.ENTRY_LAG, 'limitLock': execution.LOCK, **fills, 'dividends': div_info},
        'holdout': holdout, 'fullCausality': full_test, 'indicators': unique}, ensure_ascii=False, separators=(',', ':')) + '\n')
    good = [x for x in unique if x['ok'] and (x.get('t21') or 0) >= 2]
    print(f"{len(unique)} indikatör · {len(codes)} hisse · geleceği gören {sum(not x['ok'] for x in unique)} · "
          f"işlem yapılabilir ve t21≥2: {len(good)}")
    for x in unique[:15]:
        print(f"{x['name'][:36]:36s} n={x.get('n')} ex10={x.get('ex10')} ex21={x.get('ex21')} t21={x.get('t21')} "
              f"hit={x.get('hit21')} sell={x.get('sellEx21')} nedensel={x['causal']} gecikme={x['delay']} bugün={len(x['today'])}")


if __name__ == '__main__':
    main()
