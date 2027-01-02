"""Company statements in one stated purchasing power, KAP first (shared by site, scorecard, quant, screens, AI).

data/history.json keeps İş Yatırım's tables exactly as read. Three things in them made ratios and
growth wrong (all checked against KAP notices on 2026-12-22, see kap-statements.py):
1. its 2025/12 and 2024/12 columns are multiplied by the CPI change to the following report, for
   every industrial issuer. Growth 2025 over 2024 therefore came out 1.2432 times too high, and the
   valuation tab inflated last year's cash flow a second time;
2. its year-ago interim column holds restated income next to a balance sheet that is not restated,
   so last year's return on assets and asset turnover were 1.2973 times too high in the F-score;
3. two-report real estate trusts are unconsolidated, and KRDMD is the D class's share of the company.

`build()` returns, per company, the figures AS FILED in each period's own report plus `k`, the CPI
factor that carries a period to the purchasing power of the company's newest period:
  mode 'tms29'    the company restates (its own comparatives moved by the CPI): v * k is comparable
  mode 'nominal'  it does not (foreign functional currency, banks, insurers): k is 1, growth is nominal
  mode 'unknown'  not established: k is None, no growth is computed
2022/12 of a restating company was filed before inflation accounting; the table keeps the restated
column of its 2023 report (`power` says so), while as_known() gives backtests the original filing or
nothing. 2021/12 and older are nominal: k is None (not comparable), and the 2021/12 balance sheet,
which the table carries in 2023 money next to nominal income, is left out.
"""
import json
import math
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'
STOCKS = {'assets', 'currentAssets', 'noncurrentAssets', 'cash', 'currentLiabilities', 'noncurrentLiabilities', 'shortDebt',
          'longDebt', 'equity', 'parentEquity', 'shortInvestments', 'receivables', 'inventories', 'ppe', 'restrictedReserves',
          'priorYearsEarnings', 'periodEarnings', 'loans', 'deposits'}
FIRST_RESTATED = '2023/12'      # first reports under TMS 29
SAME = 0.004                    # two figures of the same statement
KAP_FIRST = 'KAP bildirimleri'


def key(period):
    y, m = period.split('/')
    return int(y), int(m)


def month(period):
    y, m = key(period)
    return f'{y}-{m:02d}'


def year_before(period):
    y, m = period.split('/')
    return f'{int(y) - 1}/{m}'


def near(a, b, tolerance=SAME):
    return bool(a) and bool(b) and abs(a / b - 1) <= tolerance


class Cpi:
    def __init__(self, series):
        self.v = dict(zip(series.get('m', []), series.get('v', [])))

    def factor(self, a, b):
        """CPI(b) / CPI(a) for two periods; None when either month is unknown."""
        x, y = self.v.get(month(a)), self.v.get(month(b))
        return y / x if x and y else None


class Shifted(Cpi):
    """The CPI for a company whose financial year ends `months` after its period labels say.

    `stated`: {period: months} where the notices give the date themselves (`stated_shifts`); a period without a notice has
    the shift of the first notice after it, because a company may change its year (BALSU: December until 2024, then June)."""
    def __init__(self, cpi, months, stated=None):
        self.v, self.months, self.stated = cpi.v, months, stated or {}

    def shift(self, period):
        after = [p for p in self.stated if key(p) >= key(period)]
        return self.stated[min(after, key=key)] if after else self.months

    def real_month(self, period):
        y, m = key(period)
        n = y * 12 + m - 1 + self.shift(period)
        return f'{n // 12}-{n % 12 + 1:02d}'

    def factor(self, a, b):
        x, y = self.v.get(self.real_month(a)), self.v.get(self.real_month(b))
        return y / x if x and y else None


def raw_columns(record):
    return {p: {f: col[i] for f, col in record['values'].items() if i < len(col) and col[i] is not None}
            for i, p in enumerate(record['periods'])}


def notice_columns(entry, fields):
    """{period: {'v', 'c', ...}} of kap-statements.json with the lists turned back into dicts."""
    out = {}
    for p, n in (entry or {}).get('periods', {}).items():
        out[p] = one_notice(n, fields)
        if n.get('later'):
            out[p]['later'] = [one_notice(x, fields) for x in n['later']]
    return out


def one_notice(n, fields):
    out = {**n, **{k: {f: x for f, x in zip(fields, n[k]) if x is not None} for k in ('v', 'c')}}
    at = fields.index('rdExpense') if 'rdExpense' in fields else None
    fin = fields.index('financeRevenue') if 'financeRevenue' in fields else None
    inv = fields.index('shortInvestments') if 'shortInvestments' in fields else None
    for k in ('v', 'c'):
        # Read for this line (longer lists) and not found beside a gross profit: the company reports no R&D.
        if at is not None and len(n[k]) > at and n[k][at] is None and 'grossProfit' in out[k]:
            out[k]['rdExpense'] = 0.0
        if fin is not None and len(n[k]) > fin and n[k][fin] is None and 'netIncome' in out[k]:
            out[k]['financeRevenue'] = 0.0   # read for it: no finance arm
        if inv is not None and len(n[k]) > inv and n[k][inv] is None and 'cash' in out[k]:
            out[k]['shortInvestments'] = 0.0
    for column in (out['v'], out['c']):
        # The parent's profit line left at zero (MRSHL, KARSN 2025) or holding the minority's part (ARSAN 10.9 instead of
        # -387.7): the balance sheet's profit of the period decides when it and the group's total bear that out.
        shown, own, whole = (column.get(f) for f in ('netIncome', 'periodEarnings', 'groupNetIncome'))
        if None not in (shown, own, whole):
            slack = max(0.5, 1e-3 * abs(own))
            if abs(shown - own) > slack and (abs(whole - own) <= slack or abs(shown + own - whole) <= slack):
                column['netIncome'] = own
        if column.get('depreciation'):
            column['depreciation'] = abs(column['depreciation'])   # an add-back; VBTYZ 2025 prints -341.6, the table has +341.6
    return out


def current_filings(raw, notices, scope=None):
    """{period: notice} where today's figures rest on another notice than the first: the last correction of the same scope
    (TUKAS 2025: a loss of 564 million, four days later a profit of 512), or, with `scope`, the report of that scope: a trust that filed
    two reports a year and now files the standalone one alone (ALGYO) is compared with its standalone year."""
    out = {}
    for p, n in notices.items():
        # Another month under the same label is another period (BALSU's year to June 2025), not a correction.
        later = [x for x in n.get('later') or [] if x.get('v') and not (x.get('end') and n.get('end') and x['end'] != n['end'])]
        for x in later:
            correct_units(raw, {p: x})
        every = [n, *later]
        want = scope if scope and any((x.get('basis') or '').casefold() == scope for x in every) else (n.get('basis') or '').casefold()
        best = max((x for x in every if (x.get('basis') or '').casefold() == want), key=lambda x: (x.get('published') or '', int(x.get('notice') or 0)), default=n)
        if best is not n and any(abs(best['v'].get(f, 0) - n['v'].get(f, 0)) > max(0.002, 1e-6 * abs(n['v'][f])) for f in n['v']):   # a line only the later reading has is no correction
            out[p] = best
    return out


def lone_scope(code, newest, filings, notices, summary):
    """(scope, first day known) of a company that now files one report a period, else (None, None).

    Read from the newest back to the last period with two reports. The scope is the newest one known there, from the notice itself or from
    the KAP summary (2026/9 only: reading it for the newest period alone would have brought ALGYO's and ICUGS's consolidated years back
    with their 2026/12 reports); the day is that of the earliest report known to have it."""
    scope = since = None
    for p in sorted((p for p in filings if key(p) <= key(newest)), key=key, reverse=True):
        if filings[p][2] != 1:
            break
        basis = ((notices.get(p) or {}).get('basis') or (summary or {}).get(f'{code}:{p}', {}).get('basis') or '').casefold()
        if basis and scope and basis != scope:
            break
        if basis:
            scope, since = basis, filings[p][0]
    return scope, since


def correct_units(raw, notices):
    """Periods whose notice states a currency unit its figures are not in, put right in place.

    ONCSM's 2025 report says "1.000.000 TL" above figures in plain lira: revenue of 709 trillion instead of 709 million; the
    same at ARENA 2024 and GWIND 2022, a thousandfold at BURCE and KBORU 2023. The total assets of İş Yatırım's table decide:
    it differs from the filing by inflation at most (0.1 to 10 times), a wrong unit by a thousand or a million."""
    fixed = []
    for p, n in notices.items():
        shown, table = n['v'].get('assets'), raw.get(p, {}).get('assets')
        if not shown or not table or abs(shown / table) < 100:
            continue
        part = next((f for f in (1e-3, 1e-6) if 0.1 < abs(shown / table) * f < 10), None)
        if part:
            for k in ('v', 'c'):
                n[k] = {f: round(x * part, 3) for f, x in n[k].items()}
            fixed.append(p)
    return sorted(fixed, key=key)


INCOME_LINES = ('revenue', 'financeRevenue', 'grossProfit', 'operating', 'pretax', 'groupNetIncome', 'netIncome', 'marketingExpense', 'adminExpense', 'rdExpense')


def correct_income(raw, notices):
    """Year-ends whose notice carries an interim income statement, put right in place.

    TURGG's 2025 report prints the nine-month income statement (net income 72.6) beside a balance sheet with the year's
    profit (179.5). Where İş Yatırım's table, in the filing's money, confirms the balance sheet, and the filed profit is
    the table's nine-month one, the table's income lines are used."""
    fixed = []
    for p, n in notices.items():
        table, interim = raw.get(p, {}), raw.get(f'{p[:4]}/9', {})
        shown, own = n['v'].get('netIncome'), n['v'].get('periodEarnings')
        factor = common_factor(table, n['v'])
        if not p.endswith('/12') or not factor or not _num(shown) or not _num(own) or not _num(table.get('netIncome')) or not interim.get('netIncome'):
            continue
        close = lambda a, b: abs(a - b) <= max(0.5, 2e-3 * abs(b))
        # The nine-month column may stand in later money: any one factor between 1 and 2 with the same pretax ratio.
        ratios = [interim[f] / n['v'][f] for f in ('netIncome', 'pretax', 'operating') if interim.get(f) and n['v'].get(f)]
        same = len(ratios) == 3 and 0.99 < min(ratios) and max(ratios) < 2 and max(ratios) - min(ratios) < 2e-3 * max(ratios)
        if same and not close(shown, own) and close(table['netIncome'] / factor, own):
            for f in INCOME_LINES:
                n['v'].pop(f, None)
            n['v'].update({f: round(table[f] / factor, 3) for f in INCOME_LINES if table.get(f) is not None})
            fixed.append(p)
    return fixed


def lift_year(raw, notices, cpi):
    """A new listing's 2025/12 column whose income stands in older money than its balance sheet, put right in place.

    İş Yatırım replaces the balance sheet with the comparative of the newest report (2026/9 money) and leaves the income and
    cash lines as the prospectus printed them (2026/3 or 2026/6 money): VEYAS's profit reads 2,967 beside a balance sheet
    that holds 3,352 for the same year. The two differ by exactly the CPI change between those months, which also shows that
    the company restates. Returns (month of the income lines, report whose money the column now has, factor), else None."""
    table = raw.get('2025/12') or {}
    shown, own = table.get('netIncome'), table.get('periodEarnings')
    if '2025/12' in notices or not _num(shown) or not _num(own) or min(abs(shown), abs(own)) < 5:
        return None
    for report in ('2026/9', '2026/6'):
        beside = notices.get(report, {}).get('c', {})
        if not (near(table.get('assets'), beside.get('assets'), 1e-4) and near(own, beside.get('periodEarnings'), 1e-4)):
            continue
        for start in ('2026/3', '2026/6'):
            f = cpi.factor(start, report) if key(start) < key(report) else None
            if f and near(own / shown, f, 5e-4):
                table.update({k: round(v * f, 3) for k, v in table.items() if k not in STOCKS and _num(v)})
                return start, report, round(f, 5)
    return None


def current_quarter(raw, filed, report, cpi):
    """Did the filer put this year's last quarter under the heading of last year's nine months? CITAS's report of 2026/9 has
    the two columns swapped: 2,528.6 = 8,089.0 - 5,267.0 x 1.0557, its nine months less its half year."""
    half = raw.get(f'{report[:4]}/{int(report[5:]) - 3}', {})
    f = cpi.factor(f'{report[:4]}/{int(report[5:]) - 3}', report)
    return bool(f) and all(_num(half.get(k)) and _num(filed['v'].get(k)) and near(filed['c'].get(k), filed['v'][k] - half[k] * f, 2e-3)
                           for k in ('revenue', 'netIncome'))


def free_cash(values):
    """Cash from operations less net capital expenditure (`capex` is negative and net of disposals), None when one is missing.

    The source's own line (4CB) adds every investing flow to the operating cash: time deposits, funds, shares bought and sold.
    It differed from this by more than 2% at 253 of 452 companies and had the other sign at 35 (SISE +8.6 billion, really
    -7.5; TCELL -31.9, really +3.3). data/history.json keeps the source's line as read."""
    operating, spent = values.get('ocf'), values.get('capex')
    return round(operating + spent, 3) if _num(operating) and _num(spent) else None


def total_revenue(columns):
    """The columns with `revenue` as the company's whole revenue: the commercial line plus the finance arm's (interest, fees,
    premiums), which groups with a bank, insurer or lender report on a line of their own.

    Gross profit, costs and profit cover both. Until 2026-12-28 revenue was the commercial line alone: SAHOL 146 of 915
    billion (gross profit 219), KCHOL 2,002 of 2,819, UNLU zero. Where a company has a finance arm and the line of one
    period is not known, that period's revenue is None, never the part. A negative line is a cost on the wrong line (AGROT
    2026/6: -947 beside no cost of sales), not revenue."""
    arm = any((c.get('financeRevenue') or 0) > 0 for c in columns.values())
    def whole(c):
        own, finance = c.get('revenue'), c.get('financeRevenue')
        if not arm:
            return c
        return {**c, 'revenue': round((own or 0) + max(finance, 0), 3) if _num(finance) else None}
    return {p: whole(c) for p, c in columns.items()}


def core_operating(values):
    """Gross profit less marketing, administration and R&D (stored negative): the operating profit behind the source's EBITDA.

    The official line `operating` also counts "other operating income and expense": exchange differences and the interest in
    trade credit. With it our EV/EBITDA stood 16% (median) from the source's, without it 2%, and one card showed TKNSA at
    2.3 times EBITDA beside a leverage built on another EBITDA. None when a line is missing."""
    parts = [values.get(k) for k in ('grossProfit', 'marketingExpense', 'adminExpense', 'rdExpense')]
    return round(sum(parts), 3) if all(_num(v) for v in parts) else None


REBASE_GAP = 0.01


def rebased(columns, k, notices, mode):
    """{field: last year's figure as the newest year-end report gives it, in that year-end's money} where the company
    changed it after filing (another classification, a merged or sold business), else {}.

    The growth of that year then compares two definitions: GUBRF's revenue fell 17% against what it first filed and grew
    31% in its own report. The stored columns stay as filed. Not taken: a comparative the filer forgot to index (SNICA),
    a notice whose own column is not the stored one, a group with a finance arm whose line was not read."""
    year = max((p for p in columns if p.endswith('/12')), key=key, default=None)
    before, notice = year and year_before(year), notices.get(year) or {}
    if not year or before not in columns or not k.get(year) or not k.get(before):
        return {}
    arm = any((c.get('financeRevenue') or 0) > 0 for c in columns.values())
    def line(values, field, period):
        v = (values or {}).get(field)
        if field != 'revenue' or not arm:
            return v
        finance = (values or {}).get('financeRevenue')
        if finance is None and columns[period].get('financeRevenue') == 0:
            finance = 0      # not read from the notice, and the table has none that year (KUVVA)
        return (v or 0) + max(finance, 0) if _num(finance) else None
    out = {}
    for field in ('revenue', 'netIncome'):
        own, base, stored, filed = line(notice.get('v'), field, year), line(notice.get('c'), field, before), columns[year].get(field), columns[before].get(field)
        if not all(_num(v) and v for v in (own, base, stored, filed)) or not near(own, stored, 2e-3):
            continue
        if abs(base / (filed * k[before] / k[year]) - 1) > REBASE_GAP and not (mode == 'tms29' and near(base, filed, 2e-3)):
            out[field] = round(base, 3)
    return out


MODE_LINES = ('assets', 'equity', 'currentAssets', 'revenue', 'grossProfit', 'netIncome', 'adminExpense')
PAIR_LINES = ('assets', 'parentEquity', 'currentAssets', 'currentLiabilities', 'cash', 'receivables', 'inventories')


def own_comparatives(notices, cpi):
    """'tms29', 'nominal' or None from a company's own reports: last year's lines against the same lines as filed a year
    earlier. Three of seven moved by exactly the CPI prove a restatement, even where the filer left the income lines
    as they were (SNICA 2025); three unmoved and none moved prove the opposite. One line alone does not decide: it can be
    reclassified (OYYAT's 2024 assets fell 4% while its income lines moved by the CPI)."""
    for period in sorted((p for p in notices if p.endswith('/12') and p > FIRST_RESTATED), key=key, reverse=True):
        before = year_before(period)
        f, shown, filed = cpi.factor(before, period), notices[period].get('c', {}), notices.get(before, {}).get('v', {})
        if not f or f < 1.05:
            continue
        ratios = [shown[k] / filed[k] for k in MODE_LINES if shown.get(k) and filed.get(k)]
        moved, still = (sum(near(x, target) for x in ratios) for target in (f, 1.0))
        if moved >= 3:
            return 'tms29'
        if still >= 3 and not moved:
            return 'nominal'
    # The same question asked of the year-end beside an interim report (BALSU's June 2026 in its September report: x 1.0557).
    for period in sorted((p for p in notices if not p.endswith('/12') and p > FIRST_RESTATED), key=key, reverse=True):
        before = f'{int(period[:4]) - 1}/12'
        f, shown, filed = cpi.factor(before, period), notices[period].get('c', {}), notices.get(before, {}).get('v', {})
        if not f or f < 1.03:
            continue
        ratios = [shown[k] / filed[k] for k in PAIR_LINES if shown.get(k) and filed.get(k)]
        moved, still = (sum(near(x, target) for x in ratios) for target in (f, 1.0))
        if moved >= 3 and not still:
            return 'tms29'
        if still >= 3 and not moved:
            return 'nominal'
    return None


def interim_pair(notices, cpi):
    """'tms29', 'nominal' or None from the same year-end shown beside two interim reports of one year.

    A new listing has no year-end notice, but each interim report carries the last year-end again: in the report's own money
    where the company restates (AAGYO's 2025/12 grew by exactly the CPI from the half year to nine months), unchanged where
    it does not (EKDMR, KARCL). Three balance sheet lines must agree and none may say the opposite."""
    interim = sorted((p for p in notices if not p.endswith('/12') and notices[p].get('c')), key=key)
    for early, late in reversed(list(zip(interim, interim[1:]))):
        f = cpi.factor(early, late)
        if early[:4] != late[:4] or not f or f < 1.03:
            continue
        a, b = notices[early]['c'], notices[late]['c']
        ratios = [b[k] / a[k] for k in PAIR_LINES if a.get(k) and b.get(k)]
        moved, still = (sum(near(x, target) for x in ratios) for target in (f, 1.0))
        if moved >= 3 and not still:
            return 'tms29'
        if still >= 3 and not moved:
            return 'nominal'
    return None


def nominal_years(raw, notices, cpi):
    """The last two year-ends of a new listing that does not restate, as the company filed them: {period: column or None}.

    İş Yatırım multiplies them by the CPI at some of these companies all the same (EKDMR) and leaves them alone at others
    (KARCL, MASFN). 2025/12 is judged by the comparative of the newest report, whose balance sheet is used; 2024/12 by the
    retained earnings, which in 2025 are those of 2024 plus the profit of 2024. A column that fits neither is None."""
    report = max((p for p in notices if p.startswith('2026') and notices[p].get('c', {}).get('assets')), key=key, default=None)
    if not report:
        return {}
    shown, year, older, out = notices[report]['c'], raw.get('2025/12'), raw.get('2024/12'), {}
    if year:
        reports = sorted({p for p in (*notices, *raw) if p.startswith('2026')}, key=key)       # which one the table was multiplied to
        factor = next((x for x in (1.0, *(cpi.factor('2025/12', p) for p in reports)) if x and near(year.get('assets'), shown['assets'] * x)
                       and near(year.get('periodEarnings'), (shown.get('periodEarnings') or 0) * x)), None)
        out['2025/12'] = {**scale(year, factor), **{k: v for k, v in shown.items() if k in STOCKS}} if factor else None
    if older:
        kept, carried = (older.get('priorYearsEarnings') or 0) + (older.get('periodEarnings') or 0), shown.get('priorYearsEarnings')
        factor = next((x for x in (1.0, cpi.factor('2024/12', '2025/12')) if x and carried and near(kept, carried * x)), None)
        out['2024/12'] = scale(older, factor) if factor else None
    return out


def fiscal_shift(notices, cpi):
    """Months between a period label and the real end of the period, for a company with another financial year, or None.

    The football clubs' 2025/12 ends in May 2026. A company that restates multiplies last year's figures by the CPI change
    between its own two year-ends, and that factor names the month: 1.3541 and 1.3261 at the clubs are May to May. Asked for:
    four of seven lines within 0.1% of the factor in at least two reports, and one single month that fits them all."""
    fits, reports = None, 0
    for period in sorted((p for p in notices if p.endswith('/12') and p > FIRST_RESTATED), key=key):
        shown, filed = notices[period].get('c', {}), notices.get(year_before(period), {}).get('v', {})
        ratios = [shown[k] / filed[k] for k in MODE_LINES if shown.get(k) and filed.get(k)]
        found = {m for m in range(1, 12) for f in [Shifted(cpi, m).factor(year_before(period), period)]
                 if f and f > 1.05 and sum(near(x, f, 1e-3) for x in ratios) >= 4}
        if found:
            fits, reports = found if fits is None else fits & found, reports + 1
    return next(iter(fits)) if reports >= 2 and len(fits) == 1 else None


def stated_shifts(notices):
    """{period: months between its label and the end date the notice prints above the balance sheet} (kap-statements.py).
    {} without the newest notice's date: an older one does not say how the year ends now (BALSU's 2024/12 is a calendar year)."""
    out = {}
    if not notices or not notices[max(notices, key=key)].get('end'):
        return out
    for p, n in notices.items():
        if n.get('end'):
            (y, m), (a, b) = key(p), map(int, n['end'].split('-'))
            out[p] = (a - y) * 12 + b - m
    return out


def changed_year(raw, notices, cpi, money):
    """A company that moved its financial year: the last calendar year stands beside a year that ends elsewhere.

    BALSU's 2024/12 ends in December 2024 and its 2025/12 in June 2026: 18 months, no year-on-year. The newer report's own
    comparative (July 2024 to June 2025) is the year before. Returns (label, that year in its own money) or None. Only for
    a company whose own reports say whether it restates."""
    for year in sorted((p for p in notices if p.endswith('/12') and p in money.stated), key=key, reverse=True):
        before, shown = year_before(year), notices[year].get('c', {})
        if before not in raw or money.shift(before) == money.shift(year):
            continue
        mode = own_comparatives(notices, money)
        f = 1 if mode == 'nominal' else Shifted(cpi, money.shift(year)).factor(before, year)
        if mode and f and shown.get('assets') and _num(shown.get('netIncome')):
            return before, scale(shown, f)
    return None


def detect_mode(raw, notices, cpi, filed_year_end=None):
    """Does this company restate prior periods? From the comparatives in its own notices, else unknown.
    `filed_year_end`: 2025/12 total assets as first filed (KAP summary), for a company whose only readable
    notice is an interim one (new listings): the balance sheet beside it is the restated year-end or the filed one."""
    # Both rest on the company's own reports alone; the table's columns, judged below, are not always multiplied (KARCL).
    own = own_comparatives(notices, cpi) or interim_pair(notices, cpi)
    if own:
        return own
    for period in sorted((p for p in notices if p.endswith('/12') and p > FIRST_RESTATED), key=key, reverse=True):
        before = year_before(period)
        f = cpi.factor(before, period)
        shown = notices[period]['c'].get('assets')
        if not f or not shown:
            continue
        filed = notices.get(before, {}).get('v', {}).get('assets')
        if filed:
            if near(shown, filed * f):
                return 'tms29'
            if near(shown, filed):
                return 'nominal'
        # The table's year-ago column is always `filed * f`.
        # Reclassified comparatives move single lines by a few per cent, the CPI factor all of them by 30 or more.
        table = raw.get(before, {})
        ratios = sorted(notices[period]['c'][k] / table[k] for k in ('assets', 'equity', 'currentAssets', 'revenue')
                        if table.get(k) and notices[period]['c'].get(k) and notices[period]['c'][k] / table[k] > 0)
        if ratios and f > 1.2:
            middle = ratios[len(ratios) // 2] if len(ratios) % 2 else (ratios[len(ratios) // 2 - 1] * ratios[len(ratios) // 2]) ** .5
            for mode, target in (('tms29', 1), ('nominal', 1 / f)):
                if abs(math.log(middle / target)) < math.log(f) / 2.2:
                    return mode
    for period in (p for p in notices if p[:4] == '2026' and not p.endswith('/12')):
        shown, f = notices[period]['c'].get('assets'), cpi.factor('2025/12', period)
        if shown and filed_year_end and f:
            if near(shown, filed_year_end * f):
                return 'tms29'
            if near(shown, filed_year_end):
                return 'nominal'
    return 'unknown'


def common_factor(table, filed):
    """One factor between two versions of the same statement (table = filed x factor), else None."""
    ratios = [table[f] / filed[f] for f in ('assets', 'equity', 'currentAssets') if table.get(f) and filed.get(f)]
    return sum(ratios) / len(ratios) if len(ratios) == 3 and max(ratios) - min(ratios) < 0.002 * max(ratios) else None


def scale(values, factor):
    return {f: round(v / factor, 3) for f, v in values.items()}


def merge(filed, table, same_scope):
    """KAP's figures; a line KAP leaves empty is taken from the table when that is the same statement (or a plain zero)."""
    extra = {f: v for f, v in table.items() if f not in filed and (same_scope or v == 0)}
    if same_scope and filed.get('financeRevenue') == 0 and (table.get('financeRevenue') or 0) > 0:
        extra, filed = {**filed, **extra}, {'financeRevenue': table['financeRevenue']}   # not found in the notice is not a filed zero
    return {**extra, **filed}


def year_ago_flows(raw, notice, report, cpi):
    """Income and cash lines of the same months a year earlier from the report's own comparative, in the report's money;
    {} when the table has that column already or the heading holds another period."""
    end = raw.get(f'{int(report[:4]) - 1}/12', {})
    if year_before(report) in raw or not notice.get('c') or current_quarter(raw, notice, report, cpi):
        return {}
    # A line the comparative leaves out is zero where the table has zero both for the year and for this report.
    zeros = {f: 0.0 for f in ('marketingExpense', 'adminExpense', 'rdExpense', 'financeRevenue')
             if end.get(f) == 0 and raw.get(report, {}).get(f) == 0}
    flows = {f: v for f, v in {**zeros, **notice['c']}.items() if f not in STOCKS}
    if abs(flows.get('depreciation') or 0) > abs(end.get('depreciation') or 0):
        flows.pop('depreciation', None)        # nine months above the whole year (SARAE 2.5 times): another line
    whole, f = end.get('revenue'), cpi.factor(f'{int(report[:4]) - 1}/12', report)
    if _num(whole) and _num(flows.get('revenue')) and flows['revenue'] > 1.05 * max(whole * (f or 1), 0):
        return {}          # part of the year above the whole of it: another scope (TRHOL's half year 556 million, its year 0.05)
    return flows if _num(flows.get('netIncome')) else {}


def industrial(raw, notices, cpi, off_calendar, late, filed_year_end=None, lifted=None):
    """Columns as filed, their purchasing power and the mode of one Seri XI No:29 issuer.
    `late`: periods added after the first collection (statement-update.py), whose year-ago column was not replaced.
    `lifted`: what lift_year() returned."""
    if lifted:
        # 2025/12 is in the report's money throughout; the money of the older prospectus years is not known.
        _, report, _ = lifted
        cols = {p: scale(t, cpi.factor(p, report)) if p == '2025/12' else dict(t) for p, t in raw.items()}
        power = {p: p if key(p) >= key('2025/12') else None for p in raw}
        cols.update({p: merge(notices[p]['v'], raw[p], True) for p in raw if notices.get(p, {}).get('v')})
        before = year_before(report)
        if flows := year_ago_flows(raw, notices[report], report, cpi):   # the report's own year-ago income, for the last twelve months
            cols[before], power[before] = scale(flows, cpi.factor(before, report)), before
        return 'tms29', cols, power, {**{p: 'kap' for p in raw if notices.get(p, {}).get('v')}, **({before: 'comparative'} if flows else {})}
    if off_calendar:
        # Flagged from late filing dates. The label is a calendar year after all when the table's own
        # rescaling of 2025/12 is exactly the CPI change since December.
        seen = common_factor(raw.get('2025/12', {}), notices.get('2025/12', {}).get('v', {}))
        off_calendar = not any(near(seen, cpi.factor('2025/12', p), 0.001) for p in ('2026/3', '2026/6', '2026/9'))
    mode = 'unknown' if off_calendar else detect_mode(raw, notices, cpi, filed_year_end)
    cols, power, source = {}, {}, {}
    new = '2025/12' not in notices and interim_pair(notices, cpi) == mode      # a new listing, judged by its interim reports
    years = nominal_years(raw, notices, cpi) if new and mode == 'nominal' else {}
    for p, table in raw.items():
        if p in years:
            if years[p]:
                cols[p], power[p] = years[p], p
            continue
        filed = notices.get(p, {}).get('v')
        f = None if off_calendar else cpi.factor(p, '2025/12' if p == '2024/12' else '2026/9')
        # Which factor sits in the table's column? Only the two year-ends it rescales itself.
        rescaled = p in ('2024/12', '2025/12')
        if filed:
            seen = common_factor(table, filed) or common_factor(table, notices[p].get('first') or {})   # the table may hold the uncorrected year
            cols[p], power[p], source[p] = merge(filed, scale(table, seen) if seen else table, bool(seen)), p, 'kap'
            continue
        if rescaled and mode != 'unknown':
            cols[p], power[p] = scale(table, f), p
        elif p == '2023/12' and mode == 'tms29':
            cols[p], power[p] = scale(table, cpi.factor(p, '2024/12')), p
        elif p.endswith('/12') or mode != 'tms29':
            cols[p], power[p] = dict(table), p
        else:                                      # interim column of a restating company
            after = f'{int(p[:4]) + 1}/{p[5:]}'
            up = cpi.factor(p, after)
            if after in raw and after not in late and up:
                cols[p] = {k: v if k in STOCKS else round(v / up, 3) for k, v in table.items()}
            else:
                cols[p] = dict(table)
            power[p] = p
    if mode == 'tms29':
        # Before the first inflation-adjusted reports: the comparable 2022 column is the one in the 2023 report.
        if '2022/12' in cols:
            shown = notices.get(FIRST_RESTATED, {}).get('c')
            table = raw.get('2022/12', {})
            if shown and shown.get('assets'):
                cols['2022/12'] = merge(shown, table, near(table.get('assets'), shown['assets']))
            else:
                cols['2022/12'] = dict(table)
            power['2022/12'], source['2022/12'] = FIRST_RESTATED, 'restated'
        for p in cols:
            if key(p) < key(FIRST_RESTATED) and p != '2022/12':
                power[p] = None
                if not notices.get(p) and p == '2021/12':
                    cols[p] = {k: v for k, v in cols[p].items() if k not in STOCKS}
        if new:                                    # the money of a prospectus's older years is not known (as in `lifted`)
            for p in cols:
                if key(p) < key('2025/12') and p.endswith('/12') and not notices.get(p):
                    cols[p], power[p] = dict(raw[p]), None
                    source.pop(p, None)
    # The newest report is a half year or a first quarter (or a new listing's nine months) and the table was read without the
    # same months a year earlier: 20 companies had no last twelve months for that (2026-12-30). The notice has them.
    last = max(cols, key=key)
    before, f = year_before(last), 1 if mode == 'nominal' else cpi.factor(year_before(last), last)
    if mode != 'unknown' and not last.endswith('/12') and last in notices and f and (flows := year_ago_flows(raw, notices[last], last, cpi)):
        cols[before], power[before], source[before] = scale(flows, f), before, 'comparative'
    return mode, cols, power, source


def first_filing(filed, table):
    """A notice's own figures; a line it leaves out is zero where İş Yatırım's table has zero for the same year."""
    zeros = {f: 0.0 for f in ('marketingExpense', 'adminExpense', 'rdExpense', 'financeRevenue') if table.get(f) == 0}
    values = {**zeros, **filed}
    return {**values, 'fcf': free_cash(values), 'coreOperating': core_operating(values)}


def ahead_of_table(raw, notices):
    """Periods a notice has and İş Yatırım's table not yet (it follows two to seven days later), newest reports. A notice that contradicts itself waits for the table: the parent's profit beside another one in the balance
    sheet (TURGG's year with a nine-month income statement), or assets of another size than the last report's (a wrong unit)."""
    last = max(raw, key=key)
    before, out = raw[last].get('assets'), []
    for p in sorted((p for p in notices if key(p) > key(last)), key=key):
        v = notices[p]['v']
        shown, own, assets = v.get('netIncome'), v.get('periodEarnings'), v.get('assets')
        if all(map(_num, (shown, own, assets, before))) and abs(shown - own) <= max(0.5, 2e-3 * abs(own)) and before > 0 and 0.05 < assets / before < 20:
            out.append(p)
    return out


def build(history, kap, cpi, registry=None, differing=(), summary=None):
    """{code: record}; a record has the keys of a history.json company plus mode, k, power and `filed`
    (periods read from KAP). `differing`: codes whose table contradicts KAP (validation-report.json); for
    them only KAP's own figures are used."""
    fields = kap.get('fields', [])
    off = {c for c, r in (registry or {}).get('companies', {}).items() if r.get('offCalendar')}
    out = {}
    for code, record in history['companies'].items():
        raw, late = raw_columns(record), set(record.get('provenance') or {})
        notices = notice_columns(kap.get('companies', {}).get(code), fields)
        early = ahead_of_table(raw, notices) if raw else []
        industry = record['group'] == 'XI_29'
        for p in early:
            # A line the notice leaves empty is zero where the report before it has zero (capital increase 833 of 833, debt 223 of
            # 226, inventories 152 of 152 stored periods); otherwise it stays unknown until the table comes.
            before = raw[max(raw, key=key)]
            raw[p] = {**{f: 0.0 for f, v in before.items() if v == 0 and f != 'depreciation'},
                      **{f: v for f, v in notices[p]['v'].items() if industry or f in record['values']}}
            late.add(p)
        wrong_unit = correct_units(raw, notices)
        filings = ((registry or {}).get('companies', {}).get(code) or {}).get('periods', {})
        scope, alone = lone_scope(code, record['periods'][-1], filings, notices, summary) if record['periods'] else (None, None)
        revised = current_filings(raw, notices, scope) if industry else {}
        first = {p: notices[p] for p in revised}
        correct_income(raw, first)      # TURGG's first 2025 notice carries the nine-month income statement
        notices = {**notices, **{p: {**n, 'first': first[p]['v']} for p, n in revised.items()}}
        wrong_income = correct_income(raw, notices) if record['group'] == 'XI_29' else []
        warnings = list(record.get('warnings') or [])
        entry, money, own_filing = {**record}, cpi, {}
        if early:
            entry['early'] = early      # read from the KAP notice alone so far
            entry['provenance'] = {**(record.get('provenance') or {}), **{p: {'source': f"https://www.kap.org.tr/tr/Bildirim/{notices[p]['notice']}",
                                   'retrieved': notices[p].get('retrieved'), 'kapPublished': notices[p]['published']} for p in early}}
        if wrong_income:
            entry['incomeFixed'] = wrong_income
        if wrong_unit:
            entry['unitFixed'] = wrong_unit
        if code in differing:
            short = (summary or {}).get(f'{code}:2026/9') or {}
            fraction = class_fraction(raw, short)
            if fraction:
                entry['classShare'] = fraction
            use = {p: n['v'] for p, n in notices.items() if p in raw}
            if not use and short.get('assets'):     # no readable notice: the KAP summary's few lines
                use = {'2026/9': {k: v for k, v in short.items() if k in record['values'] and isinstance(v, (int, float))}}
            if use:
                table = {p: dict(raw.get(p, {})) for p in use}
                mode, cols, power, source = industrial({p: table[p] or v for p, v in use.items()}, {p: notices.get(p) or {'v': v, 'c': {}} for p, v in use.items()},
                                                       cpi, code in off, late) if record['group'] == 'XI_29' else ('nominal', use, {p: p for p in use}, {})
                entry.update(basis='Konsolide' if short.get('basis') == 'Konsolide' or any(n.get('basis') == 'Konsolide' for n in notices.values()) else record['basis'],
                             origin='kap')
                warnings = []
            else:
                mode, cols, power, source = 'unknown', raw, {p: p for p in raw}, {}
        elif record['group'] == 'XI_29':
            lifted = None if code in off else lift_year(raw, notices, cpi)
            # Asked of every company, not only those flagged for late filings: MAVI's year ends in January and it files in time.
            stated = stated_shifts(notices) if code in off else {}
            months = stated[max(stated, key=key)] if stated else \
                fiscal_shift(notices, cpi) if notices.get('2025/12') and notices.get('2024/12') else None
            if months or any(stated.values()):     # its own months from here on, in place of the labels'
                money = Shifted(cpi, months, stated)
                if months:
                    entry['fiscalShift'] = months
                if moved := changed_year(raw, notices, cpi, money):
                    entry['yearMoved'], column = moved
                    own_filing = {entry['yearMoved']: notices.get(entry['yearMoved'], {}).get('v')}
                    notices = {**notices, entry['yearMoved']: {'v': column, 'c': {}}}
                    # Everything before that year stays with the old year-end.
                    money.stated = {**stated, entry['yearMoved']: months, f"{entry['yearMoved'][:4]}/11": stated.get(entry['yearMoved'], 0)}
            if stated and not months:
                entry['calendarYear'] = True       # flagged for late filings; its reports end with the calendar's months (KARTN, ULUSE)
            if lifted:
                entry['yearLifted'] = dict(zip(('from', 'to', 'factor'), lifted))
                if current_quarter(raw, notices[lifted[1]], lifted[1], cpi):
                    entry['yearLifted']['swapped'] = True   # the page says why there are no last twelve months
            mode, cols, power, source = industrial(raw, notices, money, code in off and months is None, late,
                                                   ((summary or {}).get(f'{code}:2026/9') or {}).get('previous', {}).get('assets'), lifted)
            if isinstance(money, Shifted) and stated:
                for p in cols:                     # years before the change stand beside no other: as the table has them, not compared
                    if money.shift(p) != months:
                        cols[p], power[p] = cols[p] if source.get(p) == 'kap' else dict(raw[p]), None
                        if source.get(p) != 'kap':
                            source.pop(p, None)
                if 'yearMoved' in entry:
                    source[entry['yearMoved']] = 'comparative'
        else:
            mode, cols, power, source = 'nominal', raw, {p: p for p in raw}, {}
            last = max(raw, key=key)
            before, c = year_before(last), notices.get(last, {}).get('c') or {}
            if not last.endswith('/12') and before not in raw and _num(c.get('netIncome')):     # the report's own year-ago income, for the last twelve months
                cols[before] = {f: v for f, v in c.items() if f not in STOCKS and f in record['values']}
                power[before], source[before] = before, 'comparative'
        if any('fcf' in c for c in cols.values()):
            cols = {p: {**c, 'fcf': free_cash(c)} for p, c in cols.items()}
        if record['group'] == 'XI_29':
            cols = {p: {**c, 'coreOperating': core_operating(c)} for p, c in cols.items()}
            original = {p: first_filing(notices[p]['v'], raw.get(p, {})) for p in ('2022/12',) if p in notices and mode == 'tms29'}
            for p, n in first.items():
                if p in cols:                      # the lines a notice leaves out come from the same table as before the correction
                    table = raw.get(p, {})
                    seen = common_factor(table, n['v'])
                    original[p] = first_filing(merge(n['v'], scale(table, seen) if seen else table, bool(seen)), table)
            original.update({p: first_filing(v, raw.get(p, {})) for p, v in own_filing.items() if v})
            both = total_revenue({**cols, **{('first', p): c for p, c in original.items()}})
            cols, original = {p: both[p] for p in cols}, {p: both['first', p] for p in original}
        else:
            original = {}
        periods = sorted(cols, key=key)
        last = periods[-1]
        k = [1.0 if mode == 'nominal' else None if mode == 'unknown' or not power.get(p) else
             1.0 if p == last else round(money.factor(power[p], last) or 0, 5) or None for p in periods]
        names = sorted({f for c in cols.values() for f in c})
        entry.update(periods=periods, values={f: [cols[p].get(f) for p in periods] for f in names}, mode=mode, k=k,
                     power=[power.get(p) for p in periods], filed=[p for p in periods if source.get(p) == 'kap'],
                     original=original)
        later = [p for p in periods if source.get(p) == 'comparative']
        if later:
            entry['comparative'] = later        # published with the next year's report, not in its own time
        changed = {p: {'notice': n['notice'], 'published': n['published'], 'values': {f: v for f, v in cols[p].items() if v is not None},
                       # Another scope counts once the company files in that scope alone.
                       'since': n['published'] if n.get('basis') == first[p].get('basis') else max(n['published'], alone or '')}
                   for p, n in revised.items() if p in cols and p not in own_filing}
        if changed:
            entry['revised'] = changed
        if record['group'] == 'XI_29' and (base := rebased(cols, dict(zip(periods, k)), notices, mode)):
            entry['rebased'] = base
        entry.pop('warnings', None)
        if warnings:
            entry['warnings'] = warnings
        out[code] = entry
    return out


def class_fraction(raw, short):
    """The table holds one share class's part of the company when every line is the same fraction of KAP's."""
    table = raw.get('2026/9', {})
    ratios = [table[f] / short[f] for f in ('assets', 'equity', 'revenue', 'currentAssets') if table.get(f) and short.get(f)]
    return round(sum(ratios) / len(ratios), 5) if len(ratios) == 4 and max(ratios) - min(ratios) < 1e-3 and ratios[0] < 0.95 else None


def as_known(records):
    """Statement columns a backtest may use: each period as first filed.

    A restating company's 2022/12 is replaced by the original filing, or dropped when that has not been
    read. For an issuer with several listed classes the figures are the quoted class's part, because
    the price and share count in the tests are that class's.
    A column taken from a later report's comparative was not known in its own time, and holds no balance sheet; where the
    company moved its year, the period's own filing takes its place, compared with no other year."""
    out = {}
    for code, r in records.items():
        keep, at, cols = [], [], {f: [] for f in r['values']}
        part = r.get('classShare') or 1
        for i, p in enumerate(r['periods']):
            if r['mode'] == 'tms29' and p == '2022/12' or p in r['original']:
                own = r['original'].get(p)
                if not own:
                    continue
                column = {f: own.get(f) for f in cols}
            else:
                column = {f: v[i] for f, v in r['values'].items()}
            if p in r.get('comparative', ()) and p not in r['original']:
                continue
            keep.append(p)
            at.append(i)
            for f in cols:
                v = column.get(f)
                cols[f].append(v * part if v is not None and part != 1 else v)
        if part != 1 and r.get('revised'):
            r = {**r, 'revised': {p: {**n, 'values': {f: v * part for f, v in n['values'].items()}} for p, n in r['revised'].items()}}
        out[code] = {**r, 'periods': keep, 'values': cols, **{x: [None if x == 'k' and r['periods'][i] == r.get('yearMoved') else r[x][i] for i in at] for x in ('k', 'power') if x in r}}
    return out


def corrections(record):
    """[(first day of use, period, values)] of the corrected year-ends: as_known() keeps the first filing, and from the day after its
    own publication the correction takes that row's place (latest_rows)."""
    fields = record['values']
    return [(date.fromisoformat(n['since'][:10]) + timedelta(days=1), p, {f: n['values'].get(f) for f in fields})
            for p, n in (record.get('revised') or {}).items() if p in record['periods']]


def latest_rows(rows, when):
    """The (day, period, values) rows known at `when`, one per period: a correction stands where the first filing stood."""
    known = {}
    for row in rows:
        if row[0] <= when:
            known[row[1]] = row
    return list(known.values())


def restated_pair(record, period):
    """(k of `period`, k of the year before) or None when the two cannot be compared."""
    if period not in record['periods'] or year_before(period) not in record['periods']:
        return None
    a, b = (record['k'][record['periods'].index(p)] for p in (period, year_before(period)))
    return (a, b) if a and b else None


def load(data=DATA):
    """The records of build() from the repository's data files."""
    read = lambda name, default: json.loads((data / name).read_text(encoding='utf-8')) if (data / name).exists() else default
    report = read('validation-report.json', {}).get('companies', {})
    return build(read('history.json', {'companies': {}}), read('kap-statements.json', {}), Cpi(read('tr-macro.json', {}).get('cpi') or {}),
                 read('statement-registry.json', {}), {c for c, v in report.items() if v.get('crossSource') == 'differ'},
                 read('kap-summary-2026-09.json', {}))


def _num(v):
    return isinstance(v, (int, float)) and v == v


def owners_equity(values):
    """Equity of the parent's own shareholders in one period, the counterpart of `netIncome` and of the market value.

    Total equity also holds the outside owners of subsidiaries (39% of it at KCHOL and SAHOL, whose return on equity read 5.4%
    instead of 8.8%, 3.6% instead of 5.9%). For banks and insurers history.py takes the minority line off the total. Where a table lacks that
    line total equity stands in, unless more than 10% of the profit goes to outside owners: then unknown, None."""
    own, net, group = (values.get(k) for k in ('parentEquity', 'netIncome', 'groupNetIncome'))
    if _num(own):
        return own
    if _num(net) and _num(group) and abs(group - net) > 0.1 * abs(net):
        return None
    return values.get('equity')


def outside_owners(values):
    """Book value of the outside owners' part, which enterprise value has to add to the market value: operating profit and
    debt are the whole group's. 0 where the part is negative; None where it is unknown."""
    total, own = values.get('equity'), owners_equity(values)
    return max(0, total - own) if _num(total) and _num(own) else None


# Enterprise value below this part of the owners' value (market value and outside owners) is no denominator: the company is
# mostly net cash, and a 10% price move changes EBIT / EV by 40% or more (PSDTC: 1 million of 916 showed -3,789%).
MIN_EV_SHARE = 0.25


def liquid(values):
    """Cash and the short-term financial investments beside it (deposits over three months, bonds, funds): what net debt,
    enterprise value and invested capital leave out. Until scorecard@14 only `cash` was: THYAO's 229 billion TL of investments
    stood nowhere. Cash alone where the line is not known (another financial year, or a table of
    another scope than the KAP report: merge()); None without cash."""
    cash, invested = values.get('cash'), values.get('shortInvestments')
    return None if not _num(cash) else cash + (invested if _num(invested) else 0)


def usable_ev(ev, owners_value):
    """`ev` when it can be divided by, else None (also when negative or unknown)."""
    return ev if _num(ev) and _num(owners_value) and owners_value > 0 and ev >= MIN_EV_SHARE * owners_value else None


MIN_CAPITAL_SHARE = 0.01


def tangible_capital(values):
    """Greenblatt's capital: net working capital without cash, short-term investments and short debt, not below zero, plus fixed assets. None when
    a line is missing, and when it is under 1% of total assets: the business then runs on something else (ESCOM's
    securities, BASGZ's gas concession) and EBIT over a few million means nothing (ESCOM 43,499%, first of 448)."""
    parts = [values.get(k) for k in ('currentAssets', 'cash', 'currentLiabilities', 'shortDebt', 'ppe', 'assets')]
    if not all(_num(v) for v in parts):
        return None
    current, _, owed, loans, ppe, assets = parts
    cash = liquid(values)
    capital = max(current - cash - owed + loans, 0) + ppe
    return capital if assets > 0 and capital >= MIN_CAPITAL_SHARE * assets else None


def group_income(values):
    """Net income of the whole group, the counterpart of its assets and cash flow (return on assets, accruals). The parent's
    share would read the outside owners' profit as cash earnings (AEFES). `netIncome` where the group's line is missing."""
    group = values.get('groupNetIncome')
    return group if _num(group) else values.get('netIncome')


def trailing(record, field):
    """Twelve months of a flow (income or cash line) in the newest period's money, or None when it cannot be built."""
    periods, last = record['periods'], record['periods'][-1]
    value = {}
    for p in (last, year_before(last), f'{int(last[:4]) - 1}/12'):
        if p not in periods:
            continue
        i = periods.index(p)
        v = (record['values'].get(field) or [None] * len(periods))[i]
        if v is not None and record['k'][i]:
            value[p] = v * record['k'][i]
    if last.endswith('/12'):
        return value.get(last)
    parts = [value.get(p) for p in (f'{int(last[:4]) - 1}/12', last, year_before(last))]
    return None if any(p is None for p in parts) else parts[0] + parts[1] - parts[2]


def profit_source(record):
    """'core' or 'other': does the profit behind the P/E come from the company's own business? None without a profit or a
    figure. The same test as profitSource in site/static/statements.js, which writes the note."""
    if not record or record.get('group') != 'XI_29':
        return None
    core = 'coreOperating' if trailing(record, 'coreOperating') is not None else 'operating'
    fields = (core, 'pretax', 'groupNetIncome', 'netIncome')
    sums = [trailing(record, f) for f in fields]
    if None in (sums[0], sums[1], sums[3]):          # no year-ago period: the newest report alone
        if not record['k'][-1]:                      # periods of unknown purchasing power: not judged, as on the page
            return None
        sums = [(record['values'].get(f) or [None])[-1] for f in fields]
    operating, pretax, group, parent = sums
    net = parent if group is None else group
    if None in (operating, pretax, net, parent) or net <= 0 or parent <= 0:
        return None
    return 'other' if pretax < 0.8 * net or operating < 0.5 * net else 'core'


def profit_turn(record):
    """'loss' or 'profit' when the last twelve months ended on the other side of zero than the newest full year, which the
    factor scores rest on (quant.fundamentals_at: the back-test has no twelve-month figures for earlier years). Else None."""
    years = [i for i, p in enumerate(record['periods']) if p.endswith('/12')]
    now = trailing(record, 'netIncome')
    year = (record['values'].get('netIncome') or [None] * len(record['periods']))[years[-1]] if years else None
    if now is None or year is None or now * year >= 0:
        return None
    return 'loss' if now < 0 else 'profit'


DEPRECIATION_GAP = 0.1   # an assumption: a contradiction that can move EBITDA by more than this leaves it unknown


def depreciation_known(record, ebitda):
    """False when the depreciation inside the last twelve months contradicts itself by more than a tenth of `ebitda`.

    The add-back is cumulative within a year, so a report that shows less than an earlier one of the same year left part of it
    out or moved it (SAMAT 0.0 after a half year of 8.6; CANTE 1,096 after 1,650, half of its EBITDA). Small drops are
    exchange differences and reclassifications (GRSEL, 2% of EBITDA) and are left alone."""
    values, last = record['values'].get('depreciation'), record['periods'][-1]
    if not values or not _num(ebitda):
        return False
    at = {p: v * k for p, v, k in zip(record['periods'], values, record['k']) if v is not None and k}
    month, gap = lambda p: int(p.split('/')[1]), 0
    for p in {last, year_before(last), f'{int(last[:4]) - 1}/12'} & set(at):
        gap += max([v - at[p] for q, v in at.items() if q[:4] == p[:4] and month(q) < month(p)] + [0])
    return gap <= DEPRECIATION_GAP * abs(ebitda)


def cash_yield(cap, outside, net_debt, free):
    """{'fcfYield', 'fcfWhy'?}: free cash flow / (market value + outside owners at book value + net debt).

    The notices put interest paid and lease principal under financing (see METHODOLOGY for the
    sample of 2027-01-02), so operating cash is what lenders and owners share. Until scorecard@17 it was divided
    by the owners' value alone, which made indebted companies look cheap: TKNSA 186%, KONTR 176%."""
    owners = cap + outside if _num(cap) and _num(outside) else None
    if not _num(owners) or not _num(net_debt) or not _num(free):
        return {'fcfYield': None}
    ev = usable_ev(owners + net_debt, owners)
    return {'fcfYield': round(free / ev, 4)} if ev is not None else {'fcfYield': None, 'fcfWhy': 'nakit'}


def ev_ebitda(cap, outside, net_debt, ebitda):
    """{'evEbitda', 'evWhy'?}: (market value + outside owners at book value + net debt) / twelve months' EBITDA.

    Until scorecard@15 İş Yatırım's figure stood here. At 292 of 303 companies it is the same sum without the outside owners;
    the others were wrong: 0.0 for SAMAT, a multiple for companies with a negative EBITDA (PRZMA, PSDTC), nothing above about
    40 (the sector medians came out too low) and nothing usable for companies without inflation accounting (THYAO, EREGL).
    evWhy: 'zarar' EBITDA is zero or below, 'nakit' mostly net cash (usable_ev), 'eksik' an input is missing."""
    owners = cap + outside if _num(cap) and _num(outside) else None
    if not _num(owners) or not _num(net_debt) or not _num(ebitda):
        return {'evEbitda': None, 'evWhy': 'eksik'}
    if ebitda <= 0:
        return {'evEbitda': None, 'evWhy': 'zarar'}
    ev = usable_ev(owners + net_debt, owners)
    return {'evEbitda': round(ev / ebitda, 1)} if ev is not None else {'evEbitda': None, 'evWhy': 'nakit'}


def trailing_net_income(record):
    return trailing(record, 'netIncome')


def issuer_cap(codes, quotes, record):
    """(market value in million TL, million shares) of the whole issuer.

    İş Yatırım quotes each class with its own market value. When the company figures are the whole
    company's but the quote is one class (record['classShare']), the classes are added up; None if one is missing."""
    main = max(codes, key=lambda c: quotes.get(c, {}).get('marketCap') or -1)
    q = quotes.get(main, {})
    cap, price = q.get('marketCap'), q.get('price')
    if not (record or {}).get('classShare'):
        return cap, (cap / price if cap and price else None)
    parts = [quotes.get(c, {}) for c in codes]
    if any(not p.get('marketCap') or not p.get('price') for p in parts):
        return None, None
    return round(sum(p['marketCap'] for p in parts), 1), sum(p['marketCap'] / p['price'] for p in parts)


def multiples(record, quote, cap):
    """P/E and P/B: İş Yatırım's, except where its figures are not the company's; and the reason of an empty P/E.

    For a company without inflation accounting the source inflates last year's profit all the same, which makes its
    P/E about 15% too low (THYAO 3.2 against 4.0). For restating companies the two agree within 0.5% (179 companies)."""
    pe, pb = quote.get('pe'), quote.get('pb')
    if not record:
        return {'pe': pe, 'pb': pb, **({} if pe else {'peWhy': 'tablo'})}
    trailing = trailing_net_income(record)
    own = record.get('origin') == 'kap' or bool(record.get('early'))      # early: the source's ratios rest on the report before
    # The source adds a new listing's year in March money to nine months in September money (VEYAS 18.5 against 16.1).
    inflated = record['group'] == 'XI_29' and record['mode'] == 'nominal' or bool(record.get('yearLifted'))
    # Banks and insurers: the source's trailing profit is not the parent's of the consolidated reports (ALBRK 2.2 against 1.7,
    # VAKBN 3.6 against 3.3); the sum of the reports gives a second source's figure for all sixteen (2026-12-29).
    lender = record['group'] != 'XI_29' and record['mode'] == 'nominal' and trailing is not None and bool(cap)
    out = {'pe': None if own or inflated or lender else pe, 'pb': None if own else pb}
    if own and cap:
        equity = (record['values'].get('parentEquity') or record['values'].get('equity') or [None])[-1]
        out['pb'] = round(cap / equity, 1) if equity and equity > 0 else None
        if out['pb'] is not None:
            out['pbOwn'] = True
    # The source rounds to one decimal: 0.07 and 0.14 both read 0.1, and most of the exchange trades below book value. The
    # exact ratio takes its place where it rounds to the source's.
    exact = owners_equity({f: v[-1] for f, v in record['values'].items() if v})
    if not out['pb'] and cap and _num(exact):      # nothing in the table: equity below zero, or a ratio it leaves out (ANELE 105)
        out['pb'] = None
        if exact > 0:
            out['pb'], out['pbOwn'] = round(cap / exact, 2 if cap < exact else 1), True
        else:
            out['pbWhy'] = 'eksi'
    elif out['pb'] and cap and _num(exact) and exact > 0:
        if abs(cap / exact - out['pb']) <= 0.0501:
            out['pb'] = round(cap / exact, 2)
        elif lender:      # ALBRK 0.6 against 0.49, ANSGR 0.9 against 1.04: not the last balance sheet's equity
            out['pb'], out['pbOwn'] = round(cap / exact, 2), True
    # The table keeps the first notice where the company corrected it the same day (ULUSE 6.2 against 6.5): one of 213 companies.
    if out['pe'] and cap and trailing and trailing > 0 and abs(cap / trailing - out['pe']) > max(0.06, 0.03 * out['pe']):
        out['pe'] = None
    if not out['pe']:
        out['pe'] = None
        if trailing is not None and trailing <= 0:
            out['peWhy'] = 'zarar'
        elif trailing and cap:
            out['pe'], out['peOwn'] = round(cap / trailing, 1), True
        elif trailing is None:      # the page says why (Statements.peWhy)
            out['peWhy'] = 'para' if record['mode'] == 'unknown' else 'donem'
        else:
            out['peWhy'] = 'deger'
    return out
