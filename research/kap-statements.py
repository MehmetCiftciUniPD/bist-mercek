"""Read full statements from KAP's own notices: the figures as the company filed them.

Why this exists next to history.py (İş Yatırım's tables), found on 2026-12-22:
- İş Yatırım multiplies its 2025/12 and 2024/12 columns by the CPI change to the next report
  (x1.2432 and x1.3089) for every industrial issuer, also those that do not use inflation
  accounting (THYAO files in USD terms: KAP 2024 revenue 745,430, table 975,710 million TL);
- its 2025/9 column has the income statement from the 2026/9 report and the balance sheet from
  the 2025/9 report, two purchasing powers in one column;
- for real estate trusts that file two reports it carries the unconsolidated one;
- for KRDMD it carries only the D class's share of the company.

A notice holds the current column and the comparatives restated by the company. Both are kept:
`v` = the period as filed, `c` = the comparative columns of the same notice (balance sheet: prior
year-end; income and cash flow: the same months a year earlier). statement_basis.py uses them.

Append-only: a stored notice is not read again. When a period has several notices the
consolidated report is used, and among those the first published one (what was known at the time).
A run reads at most --limit notices, most useful first. Output: data/kap-statements.json.
"""
import argparse
import hashlib
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

import contract
from statement_store import sort_key, year_before

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'kap-statements.json'
NOTICE = 'https://www.kap.org.tr/tr/Bildirim/{}'
ISTANBUL = timezone(timedelta(hours=3))

# (statement, element) -> field; a tuple of elements is summed (a missing part counts only when another is present).
BALANCE = {
    'assets': 'ifrs-full_Assets', 'currentAssets': 'ifrs-full_CurrentAssets', 'noncurrentAssets': 'ifrs-full_NoncurrentAssets',
    'cash': 'ifrs-full_CashAndCashEquivalents', 'currentLiabilities': 'ifrs-full_CurrentLiabilities',
    'noncurrentLiabilities': 'ifrs-full_NoncurrentLiabilities', 'longDebt': 'ifrs-full_LongtermBorrowings',
    'shortDebt': ('kap-fr_CurrentBorowings', 'kap-fr_CurrentPortionOfNoncurrentBorrowings'),
    'equity': 'ifrs-full_Equity', 'parentEquity': 'ifrs-full_EquityAttributableToOwnersOfParent',
    'receivables': 'ifrs-full_CurrentTradeReceivables', 'inventories': 'ifrs-full_Inventories',
    'ppe': 'ifrs-full_PropertyPlantAndEquipment', 'restrictedReserves': 'kap-fr_RestrictedReservesAppropriatedFromProfits',
    'priorYearsEarnings': 'kap-fr_PriorYearsProfitsOrLosses',
    'periodEarnings': 'kap-fr_CurrentPeriodNetProfitOrLossClassifiedInEquity',
}
INCOME = {
    'revenue': 'ifrs-full_Revenue', 'grossProfit': 'ifrs-full_GrossProfit',
    'operating': 'ifrs-full_ProfitLossFromOperatingActivities', 'pretax': 'ifrs-full_ProfitLossBeforeTax',
    'groupNetIncome': 'ifrs-full_ProfitLoss', 'netIncome': 'ifrs-full_ProfitLossAttributableToOwnersOfParent',
    'marketingExpense': 'kap-fr_MarketingExpense', 'adminExpense': 'ifrs-full_AdministrativeExpense',
}
CASH = {
    'ocf': 'ifrs-full_CashFlowsFromUsedInOperatingActivities',
    'depreciation': 'ifrs-full_AdjustmentsForDepreciationAndAmortisationExpense',
    'capitalIncrease': 'kap-fr_ProceedsFromIssuingSharesOtherEquityInstruments',
    # Net of disposal proceeds, as in İş Yatırım's table.
    'capex': ('kap-fr_PurchaseOfPropertyPlantEquipmentAndIntangibleAssetsClassifiedAsInvestingActivities',
              'kap-fr_ProceedsFromSalesOfPropertyPlantEquipmentAndIntangibleAssetsClassifiedAsInvestingActivities'),
    'fcf': ('ifrs-full_CashFlowsFromUsedInOperatingActivities', 'ifrs-full_CashFlowsFromUsedInInvestingActivities'),
}
LATER = {'rdExpense': 'ifrs-full_ResearchAndDevelopmentExpense', 'financeRevenue': 'kap-fr_RevenueFromFinanceSectorOperations'}   # income lines read since 2026-12-27; last in FIELDS, older lists are shorter
SINCE_2027 = {'shortInvestments': 'kap-fr_CurrentFinancialInvestments'}   # balance sheet line read since 2027-01-01 (equal to the table's in 14 of 14 notices)
STATEMENTS = {'2': {**BALANCE, **SINCE_2027}, '3': {**INCOME, **LATER}, '5': CASH}   # first digit of the taxonomy role
# Banks, participation banks and insurers file other tables (2027-01-01: each line equals İş Yatırım's for all 17 listed ones). A bank's
# balance sheet has lira, currency and total for this year and the last, so the totals are the third and the sixth cell.
LENDER = {'assets': 'ifrs-full_Assets', 'equity': 'ifrs-full_Equity', 'outside': 'ifrs-full_NoncontrollingInterests',
          'total': 'ifrs-full_EquityAndLiabilities', 'periodEarnings': 'kap-fr_CurrentPeriodNetProfitOrLossClassifiedInEquity'}
PROFIT = {'pretax': 'ifrs-full_ProfitLossBeforeTax', 'groupNetIncome': 'ifrs-full_ProfitLoss', 'netIncome': 'ifrs-full_ProfitLossAttributableToOwnersOfParent'}
BANK = {**PROFIT, 'operating': 'ifrs-full_ProfitLossFromOperatingActivities', 'netFees': 'kap-fr_FeeAndCommissionIncomeOrExpenses'}
LENDERS = {
    'banks': ({**LENDER, 'loans': 'kap-fr_Loans', 'deposits': 'kap-fr_Deposits'}, {**BANK, 'netInterest': 'kap-fr_InterestIncomeOrExpense'}, (2, 5)),
    'par-banks': ({**LENDER, 'loans': 'kap-fr_Loans', 'deposits': 'kap-fr_ParticipationFunds'}, {**BANK, 'netInterest': 'kap-fr_ProfitShareIncomeOrExpense'}, (2, 5)),
    'insurance': ({**LENDER, **{f: BALANCE[f] for f in ('currentAssets', 'noncurrentAssets', 'currentLiabilities', 'noncurrentLiabilities')}},
                  {**PROFIT, 'operating': 'kap-fr_TechnicalPartBalance'}, (0, 1)),
}
FIELDS = [*BALANCE, *INCOME, *CASH, *LATER, *SINCE_2027, 'loans', 'deposits', 'netInterest', 'netFees']
STOCKS = {*BALANCE, *SINCE_2027, 'loans', 'deposits'}
UNITS = {'TL': 1e-6, '1000TL': 1e-3, '1000000TL': 1.0}

# general_role_: the common template; holding_role_: groups with a finance arm (KCHOL, SAHOL, SISE, TCELL).
ROW = re.compile(r'<tr class="[a-z-]+_role_(\d+)-row-\d+[^"]*"[^>]*>(.*?)(?=<tr class="[a-z-]+_role_|$)', re.S)
TEMPLATE = re.compile(r'<tr class="(par-banks|banks|insurance)_role_')
NAME = re.compile(r'taxonomy-field-name">\s*([^<|\s]+)')
CELL = re.compile(r'<td class="taxonomy-context-value[^"]*"[^>]*>(.*?)</td>', re.S)
TAG = re.compile(r'<[^>]+>')
END = re.compile(r'Cari Dönem\s+(\d\d)\.(\d\d)\.(\d{4})\b(?!\s*-)')      # heading of the balance sheet's first column


def number(text):
    text = html.unescape(TAG.sub('', text)).strip().replace('.', '').replace(',', '.')
    return float(text) if re.fullmatch(r'-?\d+(?:\.\d+)?', text) else None


def lender(text, template, unit):
    """[this period's column, the comparative] of a bank's or an insurer's notice, or None when the balance sheet does not close."""
    balance, income, totals = LENDERS[template]
    seen = {}
    for role, body in ROW.findall(text):
        name = NAME.search(body)
        cells = [number(c) for c in CELL.findall(body)] if name and role[0] in '23' else []
        if any(c is not None for c in cells):
            seen.setdefault((role[0], name.group(1)), cells)
    out = []
    for slot in (0, 1):
        column = {}
        for digit, fields, at in (('2', balance, totals[slot]), ('3', income, slot)):
            for field, name in fields.items():
                cells = seen.get((digit, name), [])
                if at < len(cells) and cells[at] is not None:
                    column[field] = round(cells[at] * unit, 3)
        total, outside = column.pop('total', None), column.pop('outside', 0)
        if not column.get('assets') or total is None or abs(total - column['assets']) > max(1, column['assets'] * 1e-6):
            column = {}
        elif 'equity' in column:
            column['parentEquity'] = round(column['equity'] - outside, 3)     # İş Yatırım's total holds the outside owners too
        for field in ('loans', 'deposits'):
            if column.get(field) == 0:
                del column[field]
        out.append(column)
    return out if out[0] and 'netIncome' in out[0] and 'equity' in out[0] else None


def parse(raw):
    """{'basis', 'unit', 'v': {field: million TL}, 'c': {...}} of one notice, or None when it holds no usable table."""
    text = raw.replace('\\u003c', '<').replace('\\u003e', '>').replace('\\u0026', '&').replace('\\"', '"')
    text = text.replace('\\r', ' ').replace('\\n', ' ')
    plain = re.sub(r'\s+', ' ', html.unescape(TAG.sub(' ', text)))
    unit = re.search(r'Sunum Para Birimi\s+([\d.]*\s*[A-Z]{2,3})\b', plain)
    unit = re.sub(r'[.\s]', '', unit.group(1)) if unit else None
    basis = re.search(r'Finansal Tablo Niteliği\s+(Konsolide(?:\s+[Oo]lmayan)?)', plain)
    if unit not in UNITS:
        return None
    kind = 'Konsolide olmayan' if basis and 'lmayan' in basis.group(1) else 'Konsolide' if basis else None
    if template := TEMPLATE.search(text):
        out = lender(text, template.group(1), UNITS[unit])
        return {'basis': kind, 'unit': unit, 'v': out[0], 'c': out[1]} if out else None
    seen = {}
    for role, body in ROW.findall(text):
        name = NAME.search(body)
        if not name or role[0] not in STATEMENTS:
            continue
        cells = [number(c) for c in CELL.findall(body)[:2]]
        if any(c is not None for c in cells):
            seen.setdefault((role[0], name.group(1)), cells)
    out = []
    for slot in (0, 1):
        column = {}
        for digit, fields in STATEMENTS.items():
            for field, names in fields.items():
                parts = [seen.get((digit, n)) for n in ([names] if isinstance(names, str) else names)]
                parts = [p[slot] for p in parts if p and slot < len(p) and p[slot] is not None]
                if parts and not (field == 'fcf' and len(parts) < 2):
                    column[field] = round(sum(parts) * UNITS[unit], 3)
        # Some filers leave the parent's share at zero or put the minority's figure there; the balance sheet
        # carries the parent's profit of the period, so it decides when it equals the total.
        profit, whole = column.get('periodEarnings'), column.get('groupNetIncome')
        if profit and whole and 'netIncome' in column and abs(whole - profit) <= max(0.5, abs(profit) * 1e-3) < abs(column['netIncome'] - profit):
            column['netIncome'] = whole
        if column.get('depreciation'):
            column['depreciation'] = abs(column['depreciation'])   # an add-back; a few filers print it negative
        # No minority interest line: the parent's share is the whole.
        for parent, whole in (('netIncome', 'groupNetIncome'), ('parentEquity', 'equity')):
            if parent not in column and whole in column:
                column[parent] = column[whole]
        out.append(column)
    now = out[0]
    if not now.get('assets') or now.get('equity') is None or 'netIncome' not in now:
        return None
    parts = [now.get(k) for k in ('currentLiabilities', 'noncurrentLiabilities', 'equity')]
    if any(p is None for p in parts) or abs(sum(parts) - now['assets']) > max(1, now['assets'] * 1e-3):
        return None   # the balance sheet must close
    return {'basis': kind, 'unit': unit, 'v': out[0], 'c': out[1]}


def period_end(raw):
    """'2026-03' from the balance sheet's own heading ("Cari Dönem 31.03.2026"), None when it states no date."""
    found = END.search(re.sub(r'\s+', ' ', html.unescape(TAG.sub(' ', raw.replace('\\u003c', '<').replace('\\u003e', '>').replace('\\"', '"')))))
    return f'{found.group(3)}-{found.group(2)}' if found else None


def pack(record):
    """Columns as lists in FIELDS order (compact file)."""
    return {**record, **{k: [record[k].get(f) for f in FIELDS] for k in ('v', 'c')}}


def fetch(index):
    request = Request(NOTICE.format(index), headers={'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'gzip'})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=60) as response:
                raw = response.read()
                if response.headers.get('Content-Encoding') == 'gzip':
                    import gzip
                    raw = gzip.decompress(raw)
            return raw
        except (OSError, HTTPException):
            if attempt == 2:
                return None
            time.sleep(3 * (attempt + 1))


def wanted(registry, universe, history, differing, undecided=()):
    """[(code, period, [notice index, …])] still useful, most useful first. `undecided`: companies not known to restate or not;
    two interim reports of one year decide it (statement_basis.interim_pair)."""
    primary = {}
    for issuer in universe:
        code = next((c for c in issuer['codes'] if c in history), None)
        for c in issuer['codes']:
            primary[c] = code
    by = {}
    for index, n in registry['notices'].items():
        for code in {primary.get(c) for c in n['codes']} - {None}:
            if n.get('period') and (history[code]['group'] == 'XI_29' or for_lender(n['period'], history[code])):
                by.setdefault((code, n['period']), []).append((n['published'], index))
    ranked = []
    # A new listing has no 2025/12 notice: its latest interim report shows whether it restates.
    listed = {code for code, period in by if period == '2025/12'}
    latest = {}
    for code, period in by:
        if code not in listed and period in history[code]['periods']:
            latest[code] = max(latest.get(code, period), period, key=lambda p: tuple(map(int, p.split('/'))))
    for (code, period), notices in by.items():
        annual = period.endswith('/12')
        if ahead(period, history[code]):
            ranked.append((-1, code, period, [i for _, i in sorted(notices)]))
            continue
        if code in differing:
            rank = 0
        elif annual:
            # 2025/12 decides the basis of the table; then the years a backtest needs as first filed.
            rank = {'2025/12': 1, '2022/12': 2, '2023/12': 3, '2021/12': 4}.get(period, 1 if period > '2025/12' else 5)
        elif latest.get(code) == period:
            rank = 1
        elif period == history[code]['periods'][-1] and year_before(period) not in history[code]['periods']:
            rank = 1        # İş Yatırım's table was read without the year-ago months: the notice's own comparative stands in for them
        elif code in undecided and period[:4] == history[code]['periods'][-1][:4]:
            rank = 1
        else:
            continue
        if period in history[code]['periods']:
            ranked.append((rank, code, period, [i for _, i in sorted(notices)]))
    return [r[1:] for r in sorted(ranked)]


def for_lender(period, company):
    """A bank's or insurer's notice is read only where the table cannot do: a period it does not have yet, or the newest interim
    report read without the same months a year earlier. They do not restate for inflation; the rest of the table is as filed."""
    return ahead(period, company) or period == company['periods'][-1] and not period.endswith('/12') and year_before(period) not in company['periods']


def same_scope(found, company, differing):
    """The notices in the scope of the stored table: a consolidated nine months is not added to a separate year."""
    if company['group'] == 'XI_29':
        return found
    scope = 'Konsolide' if company['group'] == 'UFRS_K' or differing else 'Konsolide olmayan'
    return [r for r in found if r['basis'] == scope]


def ahead(period, company):
    """Is this period newer than every one İş Yatırım's table has? It takes the table two to seven days to get a report (KONTR's
    nine months of 2026: a loss of 11.8 billion the site did not know of); the notice is read at once."""
    at = lambda p: tuple(map(int, p.split('/')))
    return at(period) > max(map(at, company['periods']))


def too_early(record, stored, period, company):
    """The separate report of a company that also files a consolidated one, read before that is out: not kept."""
    had = (stored or {}).get('periods', {})
    return ahead(period, company) and record['basis'] != 'Konsolide' and bool(had) and had[max(had, key=sort_key)]['basis'] == 'Konsolide'


def choose(candidates):
    """The consolidated report first, then the first published."""
    return min(candidates, key=lambda r: (r['basis'] != 'Konsolide', r['published'], r['notice'])) if candidates else None


REVISED_SINCE = '2021/12'      # year-ends whose other notices are read too: all the site shows with KAP figures


def unread(jobs, companies):
    """[(code, period, [notice index, …])]: notices of a stored year-end that have not been read. TUKAS filed 2025 twice: a loss
    of 564 million, four days later a profit of 512; the last twelve months still rested on the first (2026-12-30)."""
    out = []
    for code, period, notices in jobs:
        stored = companies.get(code, {}).get('periods', {}).get(period)
        if stored and period.endswith('/12') and period >= REVISED_SINCE:
            left = [i for i in notices if i != stored['notice'] and i not in stored.get('seen', [])]
            if left:
                out.append((code, period, left))
    return sorted(out, key=lambda j: j[1], reverse=True)


def differs(a, b):
    """Do two packed columns show another figure in a line both have, or a line only the second has?"""
    return any(y is not None and (x is None or abs(x - y) > max(0.002, 1e-6 * abs(x))) for x, y in zip(a, b))


def add_later(stored, notices, records):
    """Keep the other notices of a stored period beside it: `seen` names those read, `later` holds those with other figures.
    The stored first notice does not change."""
    stored['seen'] = sorted({*stored.get('seen', []), *notices}, key=int)
    other = [r for r in map(pack, records) if r['basis'] != stored['basis'] or differs(stored['v'], r['v'])]
    if other:
        stored['later'] = sorted([*stored.get('later', []), *other], key=lambda r: (r['published'], int(r['notice'])))


def fill(field, limit, workers):
    """Add one line to stored notices from the same notice. Only where the effective statements lack it (statement_basis.py):
    İş Yatırım's table has it for the rest. Nothing stored changes; a notice whose total assets differ now is left alone."""
    import statement_basis
    data, records = json.loads(OUT.read_text()), statement_basis.load(DATA)
    at, jobs = FIELDS.index(field), []
    for code, r in records.items():
        for p, n in data['companies'].get(code, {}).get('periods', {}).items():
            column = r['original'].get(p) if p in r['original'] else {f: v[r['periods'].index(p)] for f, v in r['values'].items()} if p in r['periods'] else None
            lifted = (r.get('yearLifted') or {}).get('to') == p       # its year-ago column is this notice's comparative
            before = statement_basis.year_before(p)
            if (lifted or before in r.get('comparative', [])) and before in r['periods'] and (r['values'].get(field) or [None] * len(r['periods']))[r['periods'].index(before)] is None:
                column = {'comparative': True}
            if column and column.get(field) is None and len(n['v']) <= at:
                jobs.append((code, p, n))
    batch, added = jobs[:limit], 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for (code, p, n), raw in zip(batch, pool.map(lambda j: fetch(j[2]['notice']), batch)):
            record = parse(raw.decode('utf-8', 'ignore')) if raw else None
            if not record or record['v'].get('assets') != n['v'][FIELDS.index('assets')]:
                print('okunamadı ya da farklı:', code, p)
                continue
            for k in ('v', 'c'):
                # No such line in a readable income statement: the company reports no such expense.
                n[k] = n[k] + [None] * (at - len(n[k])) + [record[k].get(field, 0.0)]
            added += 1
    data['fields'] = FIELDS
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{field}: {added} bildirime eklendi · bekleyen {len(jobs) - len(batch)}')


def add_ends(companies, registry, limit, workers):
    """Add the month a period really ends in to the stored notices of companies whose financial year is not the calendar's.

    The label does not say it: MARTI's 2025/12 ends in March 2026. Nothing stored changes; a notice whose total assets
    differ now is left alone. New notices carry it from their first reading."""
    off = {c for c, r in registry['companies'].items() if r.get('offCalendar')}
    jobs = [(c, p, n) for c in sorted(off & set(companies)) for p, n in companies[c]['periods'].items() if not n.get('end')]
    added = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for (code, period, n), raw in zip(jobs[:limit], pool.map(lambda j: fetch(j[2]['notice']), jobs[:limit])):
            text = raw.decode('utf-8', 'ignore') if raw else ''
            record, end = parse(text) if text else None, period_end(text)
            if not end or not record or record['v'].get('assets') != n['v'][FIELDS.index('assets')]:
                print('dönem sonu okunamadı ya da bilanço farklı:', code, period)
                continue
            n['end'] = end
            added += 1
    return added, len(jobs) - added


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=60, help='Most notices to read in one run')
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--codes', help='Only these codes (comma separated)')
    parser.add_argument('--periods', help='Only these periods (comma separated)')
    parser.add_argument('--fill', metavar='FIELD', help='Read stored notices again for this one line, where no ratio can be computed without it')
    args = parser.parse_args()
    if args.fill:
        return fill(args.fill, args.limit, args.workers)
    load = lambda name: json.loads((DATA / name).read_text())
    registry, history = load('statement-registry.json'), load('history.json')['companies']
    differing = {c for c, v in load('validation-report.json')['companies'].items() if v.get('crossSource') == 'differ'}
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    companies, failed = old.get('companies', {}), old.get('unreadable', {})
    import statement_basis
    # A shifted financial year hides the month its labels stand for: two of its reports do not decide.
    undecided = {c for c, r in statement_basis.load(DATA).items() if r['mode'] == 'unknown' and not registry['companies'].get(c, {}).get('offCalendar')}
    every = wanted(registry, load('kap-universe.json')['companies'], history, differing, undecided)
    jobs = [j for j in every if j[1] not in companies.get(j[0], {}).get('periods', {}) and f'{j[0]}:{j[1]}' not in failed]
    jobs = [j for j in jobs + unread(every, companies)
            if (not args.codes or j[0] in args.codes.split(',')) and (not args.periods or j[1] in args.periods.split(','))]
    batch, count = [], 0
    for job in jobs:
        if count >= args.limit:
            break
        batch.append(job)
        count += len(job[2])
    now = datetime.now(ISTANBUL).isoformat(timespec='minutes')

    def read(job):
        code, period, notices = job
        found, missing = [], False
        for index in notices[:4]:
            raw = fetch(index)
            if raw is None:
                missing = True
                continue
            record = parse(raw.decode('utf-8', 'ignore'))
            if record:
                end = period_end(raw.decode('utf-8', 'ignore'))
                found.append({**record, **({'end': end} if end else {}), 'notice': index, 'published': registry['notices'][index]['published'],
                              'retrieved': now, 'hash': hashlib.sha256(raw).hexdigest()[:16]})
        return code, period, found, missing

    added = later = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for (_, _, asked), (code, period, found, missing) in zip(batch, pool.map(read, batch)):
            stored = companies.get(code, {}).get('periods', {}).get(period)
            if stored:
                if not missing:
                    add_later(stored, asked[:4], found)
                    later += 1
                continue
            fitting = same_scope(found, history[code], code in differing)
            if found and not fitting and not missing:
                print(f'{code} {period}: tablonun kapsamındaki rapor henüz yok')
                continue
            # A lender's corrected notice comes the same evening (ANSGR: last year's column held another period), and no back-test reads it.
            record = choose(fitting) if history[code]['group'] == 'XI_29' else max(fitting, key=lambda r: (r['published'], r['notice']), default=None)
            if record and too_early(record, companies.get(code), period, history[code]):
                print(f'{code} {period}: yalnızca konsolide olmayan rapor var, konsolidesi bekleniyor')
                continue
            if record and not missing:
                stored = companies.setdefault(code, {'periods': {}})['periods'][period] = pack(record)
                if period.endswith('/12') and len(asked) > 1:
                    add_later(stored, [i for i in asked[:4] if i != record['notice']], [r for r in found if r is not record])
                added += 1
            elif not missing:   # read, but no table we can use: do not ask again
                failed[f'{code}:{period}'] = {'at': now, 'why': 'okunabilir TL tablosu yok ya da bilanço tutmuyor'}
    ends, waiting = add_ends(companies, registry, max(0, args.limit - count), args.workers)
    if ends or waiting:
        print(f'dönem sonu: {ends} bildirime eklendi · bekleyen {waiting}')
    for c in companies.values():
        c['periods'] = dict(sorted(c['periods'].items(), key=lambda x: tuple(map(int, x[0].split('/')))))
    total = sum(len(c['periods']) for c in companies.values())
    meta = contract.envelope('BIST', as_of=now[:10], sources=['KAP finansal rapor bildirimleri'],
                             coverage={'companies': len(companies), 'periods': total, 'unreadable': len(failed), 'waiting': len(jobs) - len(batch)},
                             validation='passed' if companies else 'failed', methodology='kap-statements@1',
                             limitations=['Bütün dönemler sanayi ve ticaret şablonundan (Seri XI No:29); banka ve sigortalarda yalnızca tabloda henüz olmayan ya da geçen yılı eksik olan dönem okunur.',
                                          'Aynı dönem için birden çok bildirim varsa konsolide ve ilk yayımlanan saklanır; yıl sonlarının öteki bildirimleri yanında durur (later) ve bugünkü hesaplar düzeltilmiş olanı kullanır.'])
    OUT.write_text(json.dumps({**meta, 'updatedAt': now, 'unit': 'Milyon TL', 'notice': NOTICE, 'fields': FIELDS,
                               'companies': dict(sorted(companies.items())), 'unreadable': dict(sorted(failed.items()))},
                              ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{added} dönem okundu · {later} dönemin öteki bildirimleri okundu · {len(batch) - added - later} okunamadı · toplam {total} dönem, {len(companies)} şirket · bekleyen {len(jobs) - len(batch)}')


if __name__ == '__main__':
    main()
