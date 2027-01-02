"""Build the static public site (site/dist) from the committed data snapshots.

site/page.html is the page body; this script wraps it in a document and writes
data.json, ai/index.json and per-company ai/<CODE>.json next to it. Nothing here needs a key or a server.
"""
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import buybacks as buyback_notices
import contract
import data_checks
import event_calendar
import fund_stakes
import insider_rows
import trustees
import point_in_time
import price_checks
import statement_basis

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = ROOT / 'site' / 'dist'
SNAP = ['assets', 'currentAssets', 'noncurrentAssets', 'currentLiabilities', 'noncurrentLiabilities', 'equity', 'parentEquity',
        'deposits', 'revenue', 'operating', 'pretax', 'netIncome', 'groupNetIncome', 'netInterest', 'netFees']
HEAD = ('<!doctype html><html lang="tr"><head><meta charset="utf-8">'
        '<link rel="manifest" href="manifest.webmanifest"><meta name="theme-color" content="#0e131b">'
        '<link rel="icon" href="icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="icon-192.png">'
        '<meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="Mercek">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<meta name="description" content="Borsa İstanbul şirketleri için bilançolar, KAP olayları, aracı kurum görüşleri, takas ve faktör analizi; her gün güncellenir.">'
        '<meta property="og:title" content="Mercek · BIST"><meta property="og:description" content="Borsa İstanbul için bilanço, olay, kurum ve quant masası.">'
        '<style>body{margin:0}[hidden]{display:none!important}img{max-width:100%}</style></head><body>')


def load(name):
    return json.loads((DATA / name).read_text(encoding='utf-8'))


def at_or_before(series, day):
    """Close of the last bar on or before day, or None."""
    best = None
    for d, c in zip(series['d'], series['c']):
        if d > day:
            break
        best = c
    return best


def wilson(k, n, z=1.96):
    """95% Wilson interval of a hit rate k/n in percent ({} when n is 0): small samples get wide intervals, so
    ranking by the lower bound does not put a 3-for-3 record above a long, steady one."""
    if not n:
        return {}
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return {'hitLo': round((centre - half) * 100, 1), 'hitHi': round((centre + half) * 100, 1), 'resolved': n}


def year_return(bars, sessions, brk=None):
    """One-year return in TL, in dollars, against BIST 100 and against gold, from the close a year before to the newest
    official close, or None.
    bars: the daily bars of smc/<CODE>.json; sessions: market-latest.json 'marks', the index, the dollar and gold on both days.
    Both closes are the bars', on one scale. None unless they hold that newest session (after the short evening run they are
    a session ahead of the table) and a close within a week before the first day, or when the year spans a break. Dividends are not in it."""
    if len(sessions or []) != 2 or not bars.get('d'):
        return None
    start, end = ((date.fromisoformat(d) - date(1970, 1, 1)).days for d in (sessions[0][0], sessions[1][0]))
    past = [(d, c) for d, c in zip(bars['d'], bars['c']) if start - 7 <= d <= start and c]
    last = dict(zip(bars['d'], bars['c'])).get(end)
    if not last or not past or (brk and start < brk['d']):
        return None
    (first, x0, u0, g0), (newest, x1, u1, g1) = sessions
    grew = last / past[-1][1]
    out = {'tl': round(grew - 1, 4), 'usd': round(grew / (u1 / u0) - 1, 4), 'rel': round(grew / (x1 / x0) - 1, 4), 'from': first, 'to': newest}
    if g0 and g1:       # gold in TL
        out['gold'] = round(grew / (g1 * u1 / (g0 * u0)) - 1, 4)
    return out


def performance(series, marks, brk=None):
    """The same from weekly closes, ending on the last full week: for a share without daily bars of the newest session. None
    when the year spans a break in the series (an unadjusted corporate action, price_checks.weekly_break)."""
    end, start = series['d'][-1], series['d'][-1] - 364
    if series['d'][0] > start + 7 or (brk and start < brk['d']):
        return None
    p0, p1 = at_or_before(series, start), series['c'][-1]
    u0, u1 = at_or_before(marks['USDTRY'], start), at_or_before(marks['USDTRY'], end)
    x0, x1 = at_or_before(marks['XU100'], start), at_or_before(marks['XU100'], end)
    if not all((p0, u0, u1, x0, x1)):
        return None
    return {'tl': round(p1 / p0 - 1, 4), 'usd': round((p1 / u1) / (p0 / u0) - 1, 4), 'rel': round((p1 / p0) / (x1 / x0) - 1, 4)}


def first_filings(reports, n=3):
    """First KAP publication of the n latest statement periods: [[Istanbul 'YYYY-MM-DDTHH:MM', year, period], ...],
    newest first. A correction or re-filing of the same period is not a new statement; a notice without a year or
    period is left out."""
    first = {}
    for x in reports:
        key = (x.get('year'), x.get('period'))
        if None not in key and isinstance(x.get('date'), str) and (key not in first or x['date'] < first[key]):
            first[key] = x['date']
    return [[d, y, q] for (y, q), d in sorted(first.items(), key=lambda kv: kv[1], reverse=True)[:n]]


def last_split(splits):
    """ISO day of the latest recorded split or bonus [[day, ratio]] (ratio not 1), or None. A price
    quoted in a notice before that day is on the old share basis and cannot be set against today's
    price, whether or not the weekly series is adjusted for it (an unadjusted one also has a break)."""
    days = [day for day, ratio in splits or [] if ratio and ratio > 0 and ratio != 1]
    return (datetime(1970, 1, 1) + timedelta(days=max(days))).date().isoformat() if days else None


def daily_metrics(bars):
    """Relative volume from the daily bars of smc/<CODE>.json: the last session's volume over the mean of the 20
    sessions before it. Left out when the last bar has no volume (it may still be being written) or one of the 20
    is missing; never counted as zero."""
    c, v = bars.get('c') or [], bars.get('v') or []
    if len(v) < 21 or len(v) != len(c) or not all(isinstance(x, (int, float)) and x > 0 for x in v[-21:]):
        return {}
    return {'rv20': round(v[-1] / (sum(v[-21:-1]) / 20), 3)}


def daily_range(bars, sessions, price, brk=None):
    """(high, low) of the daily closes of the year up to the newest official close, or None: also when the bars do not hold that
    session, end on another price (a split the bars do not know yet), start later than the year, or the year spans a break.
    Weekly closes missed the turns inside a week: SEKUR's low 1.45 for 1.32."""
    if len(sessions or []) != 2 or not bars.get('d') or not isinstance(price, (int, float)) or price <= 0:
        return None
    start, end = ((date.fromisoformat(d) - date(1970, 1, 1)).days for d in (sessions[0][0], sessions[1][0]))
    year = [(d, c) for d, c in zip(bars['d'], bars['c']) if start < d <= end and c]
    if not year or year[-1][0] != end or abs(year[-1][1] / price - 1) > 0.005 or bars['d'][0] > start + 7 or (brk and start < brk['d']):
        return None
    closes = [c for _, c in year] + [price]
    return max(closes), min(closes)


def year_range(series, price, day, split, brk):
    """(high, low) of the last 52 weeks' weekly closes and the latest official close, or None. The weekly series ends on
    the last full week: without the latest close a new low during the week stood below its own range. It is left out
    when a split falls after the last weekly bar (another price scale). None across an unadjusted break."""
    last = series['d'][-1]
    year = [(d, c) for d, c in zip(series['d'], series['c']) if d > last - 365]
    if len(year) < 40 or (brk and year[0][0] < brk['d']):
        return None
    closes = [c for _, c in year]
    week_end = (datetime(1970, 1, 1) + timedelta(days=last)).date().isoformat()
    if isinstance(price, (int, float)) and price > 0 and day and day >= week_end and not (split and split > week_end):
        closes.append(price)
    return max(closes), min(closes)


def price_breaks(weekly):
    """{code: break} for weekly series that contain a flagged, unadjusted jump (price_checks.py)."""
    path = DATA / 'price-anomalies.json'
    if not path.exists():
        return {}
    flags = load('price-anomalies.json').get('companies', {})
    out = {}
    for code, series in weekly.items():
        b = price_checks.weekly_break(series, (flags.get(code) or {}).get('moves', []))
        if b:
            out[code] = b
    return out


SUMMARY_PERIOD = '2026/9'      # kap-summary.py and broker-summary.py were read for this period only
LIST_FIELDS = ('revenue', 'netIncome', 'assets', 'equity', 'cash', 'shortInvestments', 'shortDebt', 'longDebt')


def companies():
    # The dated snapshot belongs to the Mercek app; the public site prefers the refreshed one.
    latest = 'market-latest.json' if (DATA / 'market-latest.json').exists() else 'market-2026-11-09.json'
    uni, hist, market = load('kap-universe.json'), {**load('history.json'), 'companies': statement_basis.load()}, load(latest)
    sources = (('KAP tam rapor', load('research-2026-09.json')), ('KAP özeti', load('kap-summary-2026-09.json')),
               ('İş Yatırım şirket kartı', load('broker-summary-2026-09.json')))
    quotes = {q['code']: q for q in market['companies']}
    scorecard = load('scorecard.json') if (DATA / 'scorecard.json').exists() else {'companies': {}}
    smc = load('smc-summary.json')['companies'] if (DATA / 'smc-summary.json').exists() else {}
    smc_dir = DATA / 'smc'
    weekly = load('price-history.json')['companies'] if (DATA / 'price-history.json').exists() else {}
    breaks = price_breaks(weekly)
    flagged = load('price-anomalies.json').get('companies', {}) if (DATA / 'price-anomalies.json').exists() else {}
    # Why a priced issuer has no weekly series (a failed check, not missing data): shown in its price box.
    gaps = load('price-history-gaps.json') if (DATA / 'price-history-gaps.json').exists() else {}
    splits = load('splits.json').get('companies', {}) if (DATA / 'splits.json').exists() else {}
    marks = load('benchmarks.json')['series'] if (DATA / 'benchmarks.json').exists() else None
    buybacks = load('buybacks.json') if (DATA / 'buybacks.json').exists() else {'items': {}, 'since': None}
    by_code = {}
    for index, item in buybacks['items'].items():
        for c in item['codes']:
            by_code.setdefault(c, []).append({'k': item['kind'], 'd': item['date'], 's': item['summary'], 'u': item['url'], 'r': item.get('ratio'), 'cap': item.get('cap'), **({'b': item['bought'], 't': 1} if 'bought' in item else {}), **({'end': 1} if item.get('done') else {}), **({'p': 1} if buyback_notices.programme_only(item) else {})})
    transfers = load('fund-transfers.json')['items'] if (DATA / 'fund-transfers.json').exists() else {}
    ft_by_code = {}
    for index, item in transfers.items():
        entry = {k: item.get(k) for k in ('kind', 'buyer', 'date', 'price', 'amount', 'amountCalc', 'shares', 'ratio', 'url', 'offExchange', 'targets')}
        entry['text'] = item.get('text', '')[:900]
        # other: the notice is about another company's shares (IZMDC bought IZENR); its price is not on this share
        ft_by_code.setdefault(item['codes'][0], []).append({**entry, 'other': 1} if item.get('targets') else entry)
        for target in item.get('targets', []):
            ft_by_code.setdefault(target, []).append({**entry, 'via': item['codes'][0]})
    trades = load('insider-trades.json')['items'] if (DATA / 'insider-trades.json').exists() else {}
    ins_by_code = insider_rows.by_code(trades.values())
    summary = load('daily-summary.json') if (DATA / 'daily-summary.json').exists() else None
    holdings = load('fund-holdings.json') if (DATA / 'fund-holdings.json').exists() else {'companies': {}}
    events = load('market-events.json')['events'] if (DATA / 'market-events.json').exists() else {}
    fund_state = fund_stakes.mark(events.values())     # the founders whose funds hold 3% or more, by their last notice
    ev_by_code = {}
    for index, item in events.items():
        if item.get('kind') == 'funds3' and item.get('above') is None:      # no level could be read from it
            continue
        for code in item.get('codes', []):
            ev_by_code.setdefault(code, []).append(item)
    spk = load('spk-actions.json') if (DATA / 'spk-actions.json').exists() else {'actions': []}
    spk_by_code = {}
    for a in spk['actions']:
        spk_by_code.setdefault(a['code'], []).append({k: a.get(k) for k in ('bulletin', 'date', 'type', 'persons', 'ban', 'text', 'url')})
    latest_day = max((v.get('date') or '') for v in events.values())[:10] if events else ''
    trustee_of = trustees.current(load('trustees.json')['items']) if (DATA / 'trustees.json').exists() else {}
    risk = load('risk-flags.json') if (DATA / 'risk-flags.json').exists() else {'flags': {}}
    brokers = load('broker-reports.json') if (DATA / 'broker-reports.json').exists() else {}
    calls = load('broker-calls.json') if (DATA / 'broker-calls.json').exists() else {'ideas': {}}
    idea_by_code = {}
    for url, art in calls['ideas'].items():
        for x in art['rows']:
            idea_by_code.setdefault(x['code'], []).append({'b': x['broker'], 'd': art['date'], 'e': x['entry'], 's': x['stop'], 't': x['targets'], 'sp': x['supports'], 'u': url, 'via': 'Paratic'})
    foreks = load('foreks-reports.json') if (DATA / 'foreks-reports.json').exists() else {'items': {}, 'ideas': {}}
    for rep in foreks['ideas'].values():
        for x in rep['rows']:
            idea = {'b': rep['broker'], 'd': x.get('since') or rep['date'], 'e': x['entry'], 's': x['stop'], 't': x['targets'], 'sp': x['supports'],
                    'u': rep['url'], 'via': 'Foreks'}
            for k_in, k_out in (('status', 'st'), ('result', 'res'), ('exit', 'x'), ('exitDate', 'xd'), ('horizon', 'h')):
                if x.get(k_in) is not None:
                    idea[k_out] = x[k_in]
            idea_by_code.setdefault(x['code'], []).append(idea)
    # The same idea is repeated in daily reports: keep the newest copy (latest status).
    for code, lst in idea_by_code.items():
        seen = {}
        for x in sorted(lst, key=lambda x: (x['d'] or '', x.get('st') == 'kapalı')):
            seen[((x['b'] or '').lower(), x['d'], x['e'], x['s'])] = x
        idea_by_code[code] = list(seen.values())
    karne = load('broker-scorecard.json') if (DATA / 'broker-scorecard.json').exists() else {'ideas': {}, 'brokers': {}}
    registry = load('statement-registry.json') if (DATA / 'statement-registry.json').exists() else {'companies': {}}
    confidence = load('data-confidence.json')['companies'] if (DATA / 'data-confidence.json').exists() else {}
    judged = {(x['broker'], x['code'], x['date'], x['entry']): x for x in karne['ideas'].values()}
    for code, lst in idea_by_code.items():
        for x in lst:
            j = judged.get((x['b'], code, x['d'], x['e']))
            if j and j.get('waiting') and j.get('outcome') == 'açık':
                x['w'] = 1                       # the price has not come back to the reference yet
            if j and j.get('outcome') not in (None, 'açık', 'geçersiz'):
                x['o'] = j['outcome']
                if j.get('result') is not None:
                    x['or'] = j['result']
                if j.get('end'):
                    x['oe'] = j['end']
    foreign = load('foreign-ratios.json') if (DATA / 'foreign-ratios.json').exists() else {'days': {}, 'movers': {}}
    fdays = sorted(foreign['days'])
    streak_of = {x['c']: (d, x) for d in ('up', 'down') for x in foreign.get('movers', {}).get('streaks', {}).get(d, [])}
    week_of = {x['c']: x for side in ('up', 'down') for x in foreign.get('movers', {}).get('week', {}).get(side, [])}

    def foreign_row(code):
        if not fdays or code not in foreign['days'][fdays[-1]]:
            return None
        now = foreign['days'][fdays[-1]][code]
        out = {'now': now}
        back = [d for d in fdays if d <= (datetime.fromisoformat(fdays[-1]) - timedelta(days=7)).strftime('%Y-%m-%d')]
        if len(fdays) > 1 and code in foreign['days'][fdays[-2]]:
            out['d1'] = round(now - foreign['days'][fdays[-2]][code], 2)
        if back and code in foreign['days'][back[-1]]:
            out['w'] = round(now - foreign['days'][back[-1]][code], 2)
        elif code in week_of:
            out['w'] = week_of[code]['chg']
        if code in streak_of:
            direction, x = streak_of[code]
            out['streak'] = x['days'] * (1 if direction == 'up' else -1)
            if 'd1' not in out and len(x['hist']) > 1:
                out['d1'] = round(x['hist'][0] - x['hist'][1], 2)
            if 'w' not in out and len(x['hist']) > 5:
                out['w'] = round(x['hist'][0] - x['hist'][5], 2)
        return out

    takas = load('takas.json') if (DATA / 'takas.json').exists() else {'days': {}}
    tk_day = max(takas['days'], default=None)
    flows = load('foreign-flows.json') if (DATA / 'foreign-flows.json').exists() else {'weeks': {}}
    quant = load('quant.json') if (DATA / 'quant.json').exists() else {'risk': {}, 'scores': {}, 'backtest': None}
    liquidity = load('liquidity.json')['companies'] if (DATA / 'liquidity.json').exists() else {}
    reports_by_code = {}
    for doc in foreks['items'].values():
        for c in doc.get('codes', []):
            reports_by_code.setdefault(c, []).append({'t': doc['title'], 'b': doc['broker'], 'd': doc['date'], 'u': doc['url']})
    week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
    report_feed = sorted(({'t': d['title'], 'b': d['broker'], 'd': d['date'], 'u': d['url'], 'c': d.get('codes', [])}
                          for d in foreks['items'].values() if d['title'].upper().startswith('ANAL') and (d.get('date') or '') >= week_ago),
                         key=lambda x: x['d'] or '', reverse=True)
    rows = []
    ins_from = (datetime.now(timezone.utc) + timedelta(hours=3) - timedelta(days=45)).strftime('%Y-%m-%d')
    for issuer in uni['companies']:
        codes = issuer['codes']
        statement = registry['companies'].get(codes[0])
        code = max(codes, key=lambda c: quotes.get(c, {}).get('marketCap') or -1)
        q = quotes.get(code, {})
        row = {'c': code, 'n': issuer['name'], 'sn': q.get('name'), 's': q.get('sector'), 'seg': issuer['segments'],
               'kap': issuer['kapProfile'], 'kid': contract.kap_id(issuer['kapProfile']), 'px': q.get('price'), 'mc': q.get('marketCap'), 'pe': q.get('pe'),
               'pb': q.get('pb'), 'ytd': q.get('ytdReturn'), 'wk': q.get('weekReturn'), 'mo': q.get('monthReturn'), 'rt': q.get('return')}
        if len(codes) > 1:
            row['alt'] = [c for c in codes if c != code]
        for label, src in sources:
            rec = next((src[f'{c}:{SUMMARY_PERIOD}'] for c in codes if f'{c}:{SUMMARY_PERIOD}' in src), None)
            if rec:
                row['snap'] = {'prov': label, 'basis': rec.get('basis'), 'src': rec.get('source'),
                               'v': {k: rec[k] for k in SNAP if isinstance(rec.get(k), (int, float))},
                               'prev': {k: v for k, v in (rec.get('previous') or {}).items() if k in SNAP and isinstance(v, (int, float))}}
                break
        h = next((hist['companies'][c] for c in codes if c in hist['companies']), None)
        if h and statement_basis.key(h['periods'][-1]) > statement_basis.key(SUMMARY_PERIOD):
            row.pop('snap', None)      # a newer report stands in the table above it; the summary is of one fixed period
        if h:
            arm = any((v or 0) > 0 for v in h['values'].get('financeRevenue') or [])
            if not arm:
                h = {**h, 'values': {f: v for f, v in h['values'].items() if f != 'financeRevenue'}}
            elif row.get('snap', {}).get('prov') == 'KAP özeti':   # the commercial line only; the full reports (collect.py) hold the total
                for part in (row['snap']['v'], row['snap']['prev']):
                    if 'revenue' in part:
                        part['commercialRevenue'] = part.pop('revenue')
            # Figures as filed; `k` carries a period to the newest period's money (null: not comparable).
            full = {'g': h['group'], 'basis': h['basis'], 'src': h['source'], 'p': h['periods'], 'v': h['values'],
                    'k': h['k'], 'm': h['mode'], 'pw': h['power'], 'kap': h['filed']}
            if h.get('unitFixed'):
                full['uf'] = h['unitFixed']   # periods whose notice names a wrong currency unit
            if h.get('incomeFixed'):
                full['if'] = h['incomeFixed']   # year-ends whose notice carries the nine-month income statement
            if h.get('fiscalShift'):
                full['fm'] = h['fiscalShift']   # months from a period label to the real end of the period
                full['ci'] = fiscal_inflation(h, load('tr-macro.json').get('cpi'))
            if h.get('rebased'):
                full['b'] = h['rebased']        # last year as the newest year-end report gives it, where the company changed it
            if h.get('yearMoved'):
                full['ym'] = h['yearMoved']     # the year before the company moved its year-end: the next report's comparative
            if h.get('revised'):
                # Year-ends taken from a later notice than the first: [period, notice, day, the standalone report of a company that now files that alone].
                full['rv'] = [[p, n['notice'], n['published'][:10], n['since'] != n['published']] for p, n in h['revised'].items()]
            if h.get('yearLifted'):
                full['yl'] = h['yearLifted']    # 2025/12 income of a new listing, brought to its balance sheet's money
            source = statement_basis.profit_source(h)
            if source:
                row['ps'] = source
            if statement_basis.profit_turn(h):
                row['pt'] = statement_basis.profit_turn(h)
            if h.get('origin'):
                full['o'] = h['origin']
            cap, shares = statement_basis.issuer_cap(codes, quotes, h)
            if h.get('classShare'):
                row['mc'] = cap                    # every listed class; the source gives each class its own part
                row['sh'] = round(shares, 3) if shares else None
            row.update(statement_basis.multiples(h, q, cap))
            if h.get('warnings'):
                full['w'] = h['warnings']
            if h.get('provenance'):
                full['prov'] = h['provenance']   # where and when each later-added period was read
            row['_detail'] = {'h': full}
            # The list needs only these fields and periods (page.html derive/spark/compare);
            # the stock file loads the full history from co/<CODE>.json.
            keep = [i for i, per in enumerate(h['periods']) if per.endswith('/12') or i == len(h['periods']) - 1]
            row['h'] = {'g': h['group'], 'p': [h['periods'][i] for i in keep], 'k': [h['k'][i] for i in keep], 'm': h['mode'],
                        'v': {f: [h['values'][f][i] if i < len(h['values'][f]) else None for i in keep]
                              for f in LIST_FIELDS if f in h['values']}}
            # Revenue and the parent's profit of the last twelve months, as the P/E counts them: one length for every company, whatever its newest report.
            row['y12'] = [round(x, 1) if x is not None else None for x in (statement_basis.trailing(h, f) for f in ('revenue', 'netIncome'))]
            if h.get('rebased'):
                row['h']['b'] = h['rebased']
            if h.get('fiscalShift'):
                row['h']['fm'] = h['fiscalShift']
            if h.get('warnings'):
                row['h']['w'] = h['warnings']
        elif not row.get('pe'):
            row['peWhy'] = 'tablo'
        card = next((scorecard['companies'][c] for c in codes if c in scorecard['companies']), None)
        if card:
            row['sc'] = card
        if code in smc:
            row['smc'] = smc[code]
        # Relative volume for the list (smc/<CODE>.json); absent file or measure: the field stays out.
        smc_path, bars = smc_dir / f'{code}.json', {}
        if smc_path.exists():
            try:
                bars = json.loads(smc_path.read_text(encoding='utf-8')).get('bars') or {}
            except (OSError, ValueError):
                bars = {}
            for key, value in daily_metrics(bars).items():
                row[key] = value
        if statement:
            # Statement period of the data shown vs the latest on KAP, with first publication times.
            per = statement['periods']
            if statement['kapLatest'] in ((h or {}).get('early') or []):      # shown from the KAP notice, ahead of İş Yatırım's table
                statement = {**statement, 'normalized': statement['kapLatest'], 'status': 'current'}
            row['fs'] = {'p': statement['normalized'], 'kap': statement['kapLatest'], 'st': statement['status'],
                         'off': statement.get('offCalendar') and not (h or {}).get('calendarYear') or None,
                         'pub': (per.get(statement['normalized']) or [None])[0], 'kapPub': (per.get(statement['kapLatest']) or [None])[0],
                         'url': registry['notice'].format(per[statement['kapLatest']][1]) if statement['kapLatest'] else None}
        trust = next((confidence[c] for c in codes if c in confidence), None)
        if trust:
            row['dc'] = data_checks.checks(trust, (h or {}).get('mode'), row.get('sc'), (flagged.get(code) or {}).get('since'),
                                           code in gaps, (liquidity.get(code) or {}).get('zero60'))
        series = weekly.get(code)
        if not series and isinstance(gaps.get(code), str):
            row['pxg'] = gaps[code]
        brk = breaks.get(code)
        if brk:
            row['pxb'] = (datetime(1970, 1, 1) + timedelta(days=brk['d'])).date().isoformat()
        spl = last_split(splits.get(code))
        if spl:
            row['spl'] = spl
        if series:
            span = daily_range(bars, market.get('marks'), q.get('price'), brk) or year_range(series, q.get('price'), market['date'], spl, brk)
            if span:
                row['hi52'], row['lo52'] = span
            if marks:
                perf = year_return(bars, market.get('marks'), brk) or performance(series, marks, brk)
                if perf:
                    row['perf'] = perf
        bb = sorted((x for c in codes for x in by_code.get(c, [])), key=lambda x: x['d'], reverse=True)
        if bb:
            row['bb'] = bb[:12]
            capped = next((x for x in bb if x.get('cap')), {})     # none after the programme's end
            cap = None if next((x for x in bb if x.get('t')), {}).get('end') or re.search(r'sonland|tamamlan', capped.get('s') or '', re.I) and not re.search(r'yeni|başlat', capped.get('s') or '', re.I) else capped.get('cap')
            shares = q['marketCap'] * 1e6 / q['price'] if q.get('price') and q.get('marketCap') else None
            if cap and shares:
                row['bbCapPct'] = round(cap / shares * 100, 3)
                if capped.get('b'):
                    row['bbUsed'] = round(capped['b'] / cap * 100, 1)       # both from the same notice
            if series:
                first = min(x['d'] for x in bb)[:10]
                day = (datetime.fromisoformat(first) - datetime(1970, 1, 1)).days
                price = at_or_before(series, day) if not (brk and day < brk['d']) else None
                if price:
                    row['bbFrom'] = {'d': first, 'p': price}
            row['bbn'] = len(bb)
            row.update(buyback_total(bb, shares))
        ft = sorted((x for c in codes for x in ft_by_code.get(c, [])), key=lambda x: x['date'], reverse=True)
        if ft:
            row['ft'] = ft[:8]
        trades_here = sorted((x for c in codes for x in ins_by_code.get(c, [])), key=lambda x: x['date'], reverse=True)
        if trades_here:
            # Every trade of the last 45 days (the 30-day net needs all of them), at least 10.
            recent = [x for x in trades_here if x['date'] >= ins_from]
            row['ins'] = recent if len(recent) > 10 else trades_here[:10]
            row['insN'] = len(trades_here)
        held = next((holdings['companies'][c] for c in codes if c in holdings['companies']), None)
        if held:
            row['fh'] = {k: held.get(k) for k in ('capital', 'floatRatio', 'funds', 'lots', 'value', 'floatShareBefore')}
        evs = [x for c in codes for x in ev_by_code.get(c, [])]
        if evs and latest_day:
            d30 = (datetime.fromisoformat(latest_day) - timedelta(days=30)).strftime('%Y-%m-%d')
            cb = sorted(x['date'][:10] for x in evs if x['kind'] == 'cb')
            if cb:
                row['cb'] = {'n30': sum(1 for d in cb if d >= d30), 'n': len(cb), 'last': cb[-1]}
            pick = lambda kind, n, keys: [{k: x.get(k) for k in keys} for x in sorted((x for x in evs if x['kind'] == kind), key=lambda x: x['date'], reverse=True)[:n]]
            for kind, keys in (('capital', ('date', 'type', 'parts', 'bonusPct', 'rightsPct', 'privatePct', 'publicPct', 'ended', 'summary', 'url')),
                               ('dividends', ('date', 'decision', 'grossPerShare', 'grossPct', 'summary', 'url')),
                               ('spk', ('date', 'summary', 'url')), ('funds3', ('date', 'holder', 'pct', 'above', 'dir', 'base', 'cross', 'url'))):
                got = pick(kind, 5, keys)
                if got:
                    row['ev_' + kind] = got
            held3 = [x for c in codes for x in fund_state.get(c, [])]
            if held3:
                row['f3'] = held3
            reports = sorted((x for x in evs if x['kind'] == 'reports'), key=lambda x: x['date'], reverse=True)
            if reports:
                row['rep'] = {'date': reports[0]['date'][:10], 'year': reports[0].get('year'), 'period': reports[0].get('period'),
                              'rule': reports[0].get('rule'), 'url': reports[0]['url'], 'recent': [x['date'][:10] for x in reports[:3]]}
                first = first_filings(reports)
                if first:
                    row['rep']['first'] = first
            # "Payların İşlem Görmeye Başlaması" is filed by the listed company itself.
            # ("Halka Arz Sonuçları" is filed by the underwriting broker under the
            # broker's own code, so it cannot tell which company listed.)
            listed = sorted((x for x in evs if x['kind'] == 'ipo'), key=lambda x: x['date'])
            if listed:
                row['ipo'] = {'date': listed[0]['date'][:10], 'url': listed[0]['url']}
                liq = next((liquidity[c] for c in codes if c in liquidity), None)
                if liq and liq.get('firstDay') and 0 <= (datetime.fromisoformat(liq['firstDay']) - datetime.fromisoformat(row['ipo']['date'])).days <= 10:
                    row['ipo'].update(firstDay=liq['firstDay'], firstClose=liq['firstClose'])
        if spk_by_code.get(code) or any(spk_by_code.get(c) for c in codes):
            row['spk'] = sorted((x for c in codes for x in spk_by_code.get(c, [])), key=lambda x: x['date'] or '', reverse=True)[:8]
        br = {k: v for k, v in (('isy', next((brokers.get('isy', {})[c] for c in codes if c in brokers.get('isy', {})), None)),
                                ('model', next((brokers.get('model', {})[c] for c in codes if c in brokers.get('model', {})), None)),
                                ('cons', next((brokers.get('consensus', {})[c] for c in codes if c in brokers.get('consensus', {})), None))) if v}
        if br:
            row['br'] = br
        ti = sorted((x for c in codes for x in idea_by_code.get(c, [])), key=lambda x: x['d'] or '', reverse=True)
        if ti:
            row['ti'] = ti[:10]
        fr = next((foreign_row(c) for c in codes if foreign_row(c)), None)
        if fr:
            row['fr'] = fr
        tk = next((takas['days'][d]['rows'][c] for d in sorted(takas['days'], reverse=True)[:5] for c in codes if c in takas['days'][d]['rows']), None)
        if tk:
            row['tk'] = {**tk, 'date': next(d for d in sorted(takas['days'], reverse=True) if any(c in takas['days'][d]['rows'] for c in codes))}
        qr = next((quant['risk'][c] for c in codes if c in quant['risk']), None)
        qs = next((quant['scores'][c] for c in codes if c in quant['scores']), None)
        ql = next((liquidity[c] for c in codes if c in liquidity), None)
        if qr or qs or ql:
            row['q'] = {**({'r': qr} if qr else {}), **({'s': qs} if qs else {}), **({'l': ql} if ql else {})}
        rp = sorted((x for c in codes for x in reports_by_code.get(c, [])), key=lambda x: x['d'] or '', reverse=True)
        if rp:
            row['rp'] = rp[:8]
        flags = [TRUSTEE_FLAG[t['status']] | {'date': t['since'], 'url': t['url']} for t in (trustee_of.get(c) for c in codes) if t][:1]
        flags += [f for c in codes for f in risk['flags'].get(c, [])]
        if flags:
            row['risk'] = flags
        rows.append(row)
    meta = {'quantDate': quant.get('asOf'), 'priceDate': market['date'], 'priceFetchedAt': market.get('fetchedAt'), 'priceSource': market['source'], 'historySource': hist['source'],
            'collectedAt': hist['collectedAt'], 'note': hist['note'],
            'risk': {k: risk.get(k) for k in ('asOf', 'topic', 'note', 'levels', 'sources')},
            'buybackSince': buybacks.get('since'),
            'summary': summary,
            'eventsDay': latest_day,
            'broker': {k: brokers.get(k) for k in ('fetchedAt', 'sources', 'changes')} if brokers else None,
            'reports': report_feed,
            'karne': {'brokers': {k: {**b, **wilson(b.get('hedef', 0), b.get('hedef', 0) + b.get('stop', 0) + b.get('süre', 0))}
                                  for k, b in karne.get('brokers', {}).items()}, 'generatedAt': karne.get('generatedAt')},
            'foreign': {'date': foreign.get('date'), 'movers': {k: v for k, v in foreign.get('movers', {}).items() if k != 'streaks'},
                        'streakUp': len(foreign.get('movers', {}).get('streaks', {}).get('up', [])),
                        'streakDown': len(foreign.get('movers', {}).get('streaks', {}).get('down', []))},
            'takas': {'date': tk_day, 'url': takas['days'][tk_day]['url'] if tk_day else None,
                      'rows': takas['days'][tk_day]['rows'] if tk_day else {}},
            'flows': [{'week': w, **v['values']} for w, v in sorted(flows['weeks'].items())[-12:]],
            'lit': [{'id': x['id'], 'name': x['name'], 'group': x['group'], 'm': [y['c'] for y in x['members']]}
                    for x in (load('screens.json') or {'screens': []})['screens']] if (DATA / 'screens.json').exists() else [],
            # Tradeable indicators with t >= 2 over 21 days that fired in the last 3 sessions: left-column filters.
            'sig': [{'id': x['id'], 'name': x['name'], 'm': x['today']}
                    for x in (load('signal-lab.json') or {'indicators': []})['indicators']
                    if x.get('ok') and (x.get('t21') or 0) >= 2 and x['today']][:6] if (DATA / 'signal-lab.json').exists() else [],
            'health': load('health.json') if (DATA / 'health.json').exists() else None,
            'holdings': {k: holdings.get(k) for k in ('source', 'sourceUpdated', 'reports', 'note')}, 'universeDate': uni['date'], 'universeSource': uni['source']}
    return {'meta': meta, 'companies': rows}


# The list views read these record lists only over a recent window (longest: 31 days for buybacks,
# 30 for insider trades; page.html recentBuyback / insiderNet) or without their texts. The first load keeps
# that part; the stock file (co/<CODE>.json) keeps every record and the page swaps it in on open.
# The page's clock is never earlier than the build, so a window that starts WINDOW_DAYS before the build
# covers every window the page computes later.
WINDOW_DAYS = 35
# A court-appointed trustee, from the company's KAP notices (trustees.py). 'tek' is a watch note, not the high-risk mark.
TRUSTEE_FLAG = {
    'yonetim': {'level': 'kayyim', 'text': 'Mahkeme kararıyla şirkete kayyım atandı; yönetim kurulunu kayyım oluşturuyor.'},
    'denetim': {'level': 'kayyim', 'text': 'Mahkeme kararıyla şirkete denetim kayyımı atandı; yönetimin kararları kayyımın onayına bağlı.'},
    'ortak': {'level': 'tek', 'text': 'Şirketin büyük ortağına kayyım atandı (şirketin kendisine değil).'},
}
TEXT_ONLY = ('ins', 'ft', 'spk')     # records the list views need in full, but without the notice text


def list_card(card):
    """The score-card figures page.html reads outside the stock file: the F-Skor column and screens (f.n, f.score),
    the Altman screen and compare view (z.zone, z.z), and the compare view's net debt/EBITDA, ROE and balance-sheet
    ratios (equityAssets, netDebtEquity; holding cards have no DuPont when a period is missing)."""
    keep = {'f': ('n', 'score'), 'z': ('z', 'zone'), 'lev': ('ratio',), 'dupont': ('roe',), 'bank': ('roe', 'roeReal'), 'fin': ('roe', 'roeReal')}
    out = {}
    for key, fields in keep.items():
        part = card.get(key)
        if isinstance(part, dict):
            sub = {k: part[k] for k in fields if k in part}
            if sub:
                out[key] = sub
    for key in ('equityAssets', 'netDebtEquity', 'roic', 'fcfYield'):
        if isinstance(card.get(key), (int, float)) and not isinstance(card.get(key), bool):
            out[key] = card[key]
    return out


def buyback_total(notices, shares):
    """The bought-back share of capital from the newest notice that gives it (newest first): what the company says it holds
    (bbr), else what the programme's own table adds up to (bbTable marks it). Notices read before buybacks@2 have no `t`:
    their ratio may be one day's purchase, so it is not used."""
    for x in notices:
        if not x.get('t') or re.search(r'elden\s+çık', x.get('s') or '', re.I):
            continue
        out = {'bbN': x['b'], 'bbAsOf': x['d'][:10]} if x.get('b') else {}
        if x.get('r') is not None:
            return {**out, 'bbr': x['r']}
        if x.get('b') and shares:
            return {**out, 'bbr': round(x['b'] / shares * 100, 3), 'bbTable': 1}
    return {}


def calendar_doc(codes, today):
    """Days ahead named by KAP (event_calendar.py): the calendar view's own file, loaded when it opens."""
    read = lambda name: json.loads((DATA / name).read_text(encoding='utf-8')) if (DATA / name).exists() else {}
    windows, events = read('report-dates.json'), read('market-events.json')
    return {'built': today, 'reportsAt': windows.get('generatedAt'), 'eventsAt': events.get('generatedAt'),
            **event_calendar.build(list((events.get('events') or {}).values()), windows.get('companies') or {},
                                   read('statement-registry.json').get('companies') or {}, codes, today)}


def split_windowed(row, detail, today):
    """Move old buyback / insider records and the notice texts from `row` to `detail`."""
    since = (today - timedelta(days=WINDOW_DAYS)).isoformat()
    for key, date in (('bb', 'd'), ('ins', 'date')):
        recs = row.get(key)
        if recs and any((x.get(date) or '')[:10] < since for x in recs):
            detail[key] = recs
            row[key] = [x for x in recs if (x.get(date) or '')[:10] >= since]
    for key in TEXT_ONLY:
        recs = row.get(key)
        if recs and any('text' in x for x in recs):
            detail[key] = detail.get(key, recs)
            row[key] = [{k: v for k, v in x.items() if k != 'text'} for x in recs]


def fiscal_inflation(record, series):
    """CPI factor from the real end of the newest full year to the newest month (meta.cpi.to assumes a December year-end)."""
    years = [p for p in record['periods'] if p.endswith('/12')]
    if not years or not series:
        return None
    money = statement_basis.Shifted(statement_basis.Cpi(series), record['fiscalShift'])
    start = money.v.get(money.real_month(years[-1]))
    return round(money.v[series['m'][-1]] / start, 5) if start else None


def cpi_meta(series):
    """What the valuation tab needs to carry a year-end figure to today: CPI factors to the newest published month."""
    if not series or len(series.get('v', [])) < 13:
        return None
    v = dict(zip(series['m'], series['v']))
    last = series['m'][-1]
    return {'month': last, 'f12': round(series['v'][-1] / series['v'][-13], 5),
            'to': {f'{m[:4]}/12': round(v[last] / x, 5) for m, x in v.items() if m.endswith('-12') and m >= '2022-12'},
            'source': 'TÜFE (TCMB EVDS, 2025=100)'}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    compact = dict(ensure_ascii=False, separators=(',', ':'))
    data = companies()
    # Per-company detail (full statement history, KAP 2026/9 summary) loads when a stock file opens.
    co_dir = OUT / 'co'
    co_dir.mkdir(exist_ok=True)
    for old in co_dir.glob('*.json'):
        old.unlink()
    today = datetime.now(timezone(timedelta(hours=3))).date()   # Istanbul
    for row in data['companies']:
        detail = row.pop('_detail', {})
        if 'snap' in row:
            detail['snap'] = row.pop('snap')
        if row.get('sc'):
            # The full score card is read only by the stock file's Skor kartı tab; the list, screens and the
            # compare view need the few figures in list_card().
            detail['sc'] = row['sc']
            row['sc'] = list_card(row['sc'])
        if detail:
            # Fields only the stock file reads move to co/<CODE>.json (loaded on open): older buyback and
            # insider records, notice texts and the Piotroski item table. The list keeps everything it filters on.
            split_windowed(row, detail, today)
            # the statement status note and the KAP profile link appear only in the stock file
            for k in ('fs', 'kap'):
                if row.get(k) is not None:
                    detail[k] = row.pop(k)
            (co_dir / f"{row['c']}.json").write_text(json.dumps(detail, **compact), encoding='utf-8')
            row['co'] = 1
    # The brokerage report feed is read only by the weekly view: its own file, loaded there.
    reports = data['meta'].pop('reports', None) or []
    (OUT / 'reports.json').write_text(json.dumps(reports, **compact), encoding='utf-8')
    data['meta']['reportsN'] = len(reports)
    (OUT / 'calendar.json').write_text(json.dumps(calendar_doc({r['c'] for r in data['companies']}, today.isoformat()), **compact), encoding='utf-8')
    data['meta']['version'] = data['meta'].get('collectedAt')
    cpi = cpi_meta(json.loads((DATA / 'tr-macro.json').read_text(encoding='utf-8')).get('cpi') if (DATA / 'tr-macro.json').exists() else None)
    if cpi:
        data['meta']['cpi'] = cpi
    (OUT / 'data.json').write_text(json.dumps(data, **compact), encoding='utf-8')
    # AI analyses: a small index for the first load, the text of each company on demand.
    analyses = json.loads((DATA / 'ai-analyses.json').read_text(encoding='utf-8')) if (DATA / 'ai-analyses.json').exists() else {}
    (OUT / 'analyses.json').unlink(missing_ok=True)
    ai_dir = OUT / 'ai'
    ai_dir.mkdir(exist_ok=True)
    for old in ai_dir.glob('*.json'):
        old.unlink()
    for code, a in analyses.items():
        (ai_dir / f'{code}.json').write_text(json.dumps(a, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (ai_dir / 'index.json').write_text(json.dumps({c: {'model': a.get('model'), 'generatedAt': a.get('generatedAt'), 'basis': a.get('basis')} for c, a in analyses.items()},
                                                  ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    page = (ROOT / 'site' / 'page.html').read_text(encoding='utf-8')
    pilot = DATA / 'madp.json'
    link = ''
    if pilot.exists():
        (OUT / 'madp.json').write_bytes(pilot.read_bytes())
        link = '<p class="note"><a href="madp.html">Markov yön araştırması</a> · 1, 3, 5, 10 ve 20 günlük olasılıklar</p>'
    else:
        (OUT / 'madp.json').unlink(missing_ok=True)
    # Per-stock MADP detail (data/madp, not committed): only the stocks of the index. When a build has
    # no file for a stock, publish-site.sh keeps the published one (research/madp_merge.py).
    detail_out = OUT / 'madp'
    detail_out.mkdir(exist_ok=True)
    for old in detail_out.glob('*.json'):
        old.unlink()
    if pilot.exists():
        codes = json.loads(pilot.read_text(encoding='utf-8')).get('companies') or {}
        for code in codes:
            f = DATA / 'madp' / f'{code}.json'
            if f.exists():
                (detail_out / f.name).write_bytes(f.read_bytes())
    # The pooled model and the append-only forecast ledger are published as they are (auditable).
    panel = DATA / 'madp-panel.json'
    if pilot.exists() and panel.exists():
        (OUT / 'madp-panel.json').write_bytes(panel.read_bytes())
    else:
        (OUT / 'madp-panel.json').unlink(missing_ok=True)
    ledger_out = OUT / 'madp-ledger'
    ledger_out.mkdir(exist_ok=True)
    for old in ledger_out.glob('*.json'):
        old.unlink()
    for f in sorted((DATA / 'madp-ledger').glob('*.json')):
        (ledger_out / f.name).write_bytes(f.read_bytes())
    # Crypto technical analysis (kripto.html): the committed index and the chart files of its coins
    # (data/crypto, not committed; publish-site.sh keeps the published ones, research/crypto_merge.py).
    crypto, crypto_out = DATA / 'crypto.json', OUT / 'crypto'
    crypto_out.mkdir(exist_ok=True)
    for old in crypto_out.glob('*.json'):
        old.unlink()
    if crypto.exists():
        index = json.loads(crypto.read_text(encoding='utf-8'))
        index.pop('excluded', None)                    # the category lists are for crypto.py, not the page (26 KB)
        (OUT / 'crypto.json').write_text(json.dumps(index, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        for coin in index.get('coins') or []:
            f = DATA / 'crypto' / f"{coin['sym']}.json"
            if f.exists():
                (crypto_out / f.name).write_bytes(f.read_bytes())
    else:
        (OUT / 'crypto.json').unlink(missing_ok=True)
    # New coins and founders (kripto.html): committed files without their caches (listing days, CoinGecko ids,
    # Wikipedia checks, raw Wikidata), which are for crypto-new.py and crypto-founders.py only.
    for name, keep_out in (('crypto-new.json', ('listed', 'gecko', 'meta', 'skipped')),
                           ('crypto-founders.json', ('checks', 'wikidata', 'wikidataOthers', 'unverified'))):
        src = DATA / name
        if src.exists():
            doc = {k: v for k, v in json.loads(src.read_text(encoding='utf-8')).items() if k not in keep_out}
            (OUT / name).write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        else:
            (OUT / name).unlink(missing_ok=True)
    page = page.replace('<!-- MADP_NAV -->', '<a class="madp-nav" href="madp.html" title="Markov yön araştırması"><svg class="vi" width="18" height="18" aria-hidden="true"><use href="#i-madp"/></svg><span class="lbl">Markov yön araştırması</span></a>' if link else '')
    (OUT / 'index.html').write_text(HEAD + page.replace('<!-- MADP_LINK -->', link) + '</body></html>', encoding='utf-8')
    (OUT / '.nojekyll').write_text('', encoding='utf-8')
    # One small file per issuer, fetched only when its file is opened.
    prices = load('price-history.json')['companies'] if (DATA / 'price-history.json').exists() else {}
    (OUT / 'prices').mkdir(exist_ok=True)
    for old in (OUT / 'prices').glob('*.json'):
        old.unlink()
    breaks = price_breaks(prices)
    splits = load('splits.json').get('companies', {}) if (DATA / 'splits.json').exists() else {}
    flags = load('price-anomalies.json').get('companies', {}) if (DATA / 'price-anomalies.json').exists() else {}
    scale = point_in_time.Shares(point_in_time.Availability(pubs={}))
    fetched = json.loads((DATA / 'price-history.json').read_text())['fetchedAt'] if prices else None
    fetched = fetched and (datetime.fromisoformat(fetched).astimezone(timezone(timedelta(hours=3))).date() - date(1970, 1, 1)).days
    for code, series in prices.items():
        if code in breaks:
            series = {**series, 'brk': breaks[code]}
        # The portfolio ledger values past weeks at traded prices (trd) and asks for bonus shares not entered (spl).
        trd = price_checks.traded_scale(series, lambda d, code=code: scale.multiplier(code, d), fetched)
        if trd:
            series = {**series, 'trd': trd}
        spl = price_checks.adjusted_splits(series, splits.get(code), price_checks.weekly_breaks(series, (flags.get(code) or {}).get('moves', [])))
        if spl:
            series = {**series, 'spl': spl}
        (OUT / 'prices' / f'{code}.json').write_text(json.dumps(series, separators=(',', ':')), encoding='utf-8')
    # Daily Smart Money files and the (uncommitted) delayed prices.
    # data/smc is not committed: publish-site.sh first brings the published files in; when it is absent, it carries the
    # files over from the previously published site.
    if (DATA / 'smc').is_dir():
        (OUT / 'smc').mkdir(exist_ok=True)
        for old in (OUT / 'smc').glob('*.json'):
            old.unlink()
        for path in (DATA / 'smc').glob('*.json'):
            (OUT / 'smc' / path.name).write_text(path.read_text(encoding='utf-8'))
    # Intraday chart bars (research/intraday.py), not committed either: carried over the same way.
    if (DATA / 'intraday').is_dir():
        (OUT / 'intraday').mkdir(exist_ok=True)
        for old in (OUT / 'intraday').glob('*.json'):
            old.unlink()
        for path in (DATA / 'intraday').glob('*.json'):
            (OUT / 'intraday' / path.name).write_text(path.read_text(encoding='utf-8'))
    for path in (ROOT / 'site' / 'static').glob('*'):
        (OUT / path.name).write_bytes(path.read_bytes())
    if (DATA / 'signal-lab.json').exists():
        lab = json.loads((DATA / 'signal-lab.json').read_text(encoding='utf-8'))
        for x in lab['indicators']:
            x.pop('switches', None)
        (OUT / 'signal-lab.json').write_text(json.dumps(lab, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    if (DATA / 'event-study.json').exists():
        (OUT / 'event-study.json').write_text((DATA / 'event-study.json').read_text(encoding='utf-8'), encoding='utf-8')
    for name in ('event-study-events.csv', 'event-study-codebook.json', 'panel.json', 'panel-observations.csv', 'macro-lp.json'):
        if (DATA / name).exists():
            (OUT / name).write_text((DATA / name).read_text(encoding='utf-8'), encoding='utf-8')
    if (DATA / 'screens.json').exists():
        (OUT / 'screens.json').write_text((DATA / 'screens.json').read_text(encoding='utf-8'), encoding='utf-8')
    if (DATA / 'quant.json').exists():
        q = json.loads((DATA / 'quant.json').read_text(encoding='utf-8'))
        (OUT / 'quant.json').write_text(json.dumps({k: q[k] for k in ('generatedAt', 'asOf', 'method', 'backtest')}, separators=(',', ':')), encoding='utf-8')
    if (DATA / 'benchmarks.json').exists():
        (OUT / 'benchmarks.json').write_text((DATA / 'benchmarks.json').read_text(encoding='utf-8'), encoding='utf-8')
    # Portfolio lab: weekly returns (TL and USD) and risk-free rates.
    import importlib.util
    spec = importlib.util.spec_from_file_location('lab_data', ROOT / 'research' / 'lab_data.py')
    lab = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lab)
    bench = load('benchmarks.json')['series'] if (DATA / 'benchmarks.json').exists() else {}
    n_lab = lab.write(OUT, prices, bench)
    live = DATA / 'live.json'
    (OUT / 'live.json').write_text(live.read_text(encoding='utf-8') if live.exists() else '{}', encoding='utf-8')
    import flip_radar
    flip_radar.build(OUT, cache=None)
    print(f"{len(data['companies'])} şirket · {len(prices)} fiyat serisi · {n_lab} portföy lab serisi · {len(list((OUT / 'smc').glob('*.json')))} SMC · site/dist yazıldı")


if __name__ == '__main__':
    main()
