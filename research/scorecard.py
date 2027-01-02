"""Compute the fundamental scorecard (data/scorecard.json) from the statements as filed (statement_basis.py).

Method notes are in reports/Temel analiz skor kartı yöntemleri.md. Rules:

- A measure is computed only when every input exists for the same period;
  otherwise it stays null. Nothing is estimated.
- Issuers are scored by template. Piotroski, Altman, Greenblatt and
  net debt / EBITDA are computed for industrial issuers only. Banks, other
  financial firms, holdings and REITs get the measures that fit them.
- The basis is the latest period that has the same period a year earlier
  (2026/9 against 2025/9 today; 2026/12 against 2025/12 once annual reports
  arrive), otherwise the latest year-end alone. Flows set against a balance or a market value (Altman's EBIT
  term, net debt / EBITDA, Greenblatt, cash-flow yield, return on equity and
  assets) are the last twelve months (twelve_months() below). Piotroski compares
  the two nine-month periods directly.
- Year-on-year signals compare ratios, never TL levels, because each year's
  figures are in that year's own purchasing power (TMS 29). For the same
  reason ratios use year-end balances of the same report, and Beneish's
  M-Score (which needs a sales growth index) is not computed.
"""
import json
import statistics
from pathlib import Path

import statement_basis
import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
# Reported in the output for reference; the basis is chosen per issuer by basis_for().
BASES = [('2026/9', '2025/9', 9), ('2025/12', '2024/12', 12)]


def period_key(period):
    y, m = period.split('/')
    return int(y), int(m)


def months_between(a, b):
    (ya, ma), (yb, mb) = period_key(a), period_key(b)
    return (yb - ya) * 12 + (mb - ma)


def basis_for(periods, newest):
    """(period, same period a year earlier or None, months) — the latest comparable pair, else the latest
    year-end; never a period more than 12 months older than the newest period in the data."""
    have = set(periods)
    fresh = [p for p in periods if months_between(p, newest) <= 12]
    for period in sorted(fresh, key=period_key, reverse=True):
        y, m = period.split('/')
        if f'{int(y) - 1}/{m}' in have:
            return period, f'{int(y) - 1}/{m}', int(m)
    year_ends = sorted((p for p in fresh if p.endswith('/12')), key=period_key)
    return (year_ends[-1], None, 12) if year_ends else None
HOLDING_SECTORS = {'Holdingler', 'GYO', 'Yatırım Ortaklıkları'}
STATUTORY_TAX = 0.25   # Turkish corporate tax rate (2026); used only when the effective rate cannot be read
BANK_SECTORS = {'Bankacılık'}
FINANCIAL_SECTORS = {'Aracı Kurumlar', 'Fin.Kiralama ve Faktoring', 'Sigorta', 'Varlık Yönetim'}
MIN_PEERS = 5


def num(value):
    return isinstance(value, (int, float))


def ratio(a, b, positive_denominator=True):
    if not num(a) or not num(b) or b == 0 or (positive_denominator and b < 0):
        return None
    return a / b


def r(value, digits=4):
    return round(value, digits) if num(value) else None


class Year:
    """Values of one period; missing items read as None."""

    def __init__(self, record, period):
        self.values = {}
        if period in record['periods']:
            index = record['periods'].index(period)
            self.values = {k: v[index] for k, v in record['values'].items() if num(v[index])}

    def __getattr__(self, name):
        return self.values.get(name)

    def __bool__(self):
        return bool(self.values)


def twelve_months(record, period, months):
    """(Year, stretched): the balance sheet of `period` with twelve months of income and cash flow beside it.

    Year-end + this year's interim - last year's, all in today's money, as the P/E does. Nine months times 12/9 repeats three
    seasons and drops the fourth: net income had the other sign at 55 of 413 companies (DGNMO -48, really -1,238 million).
    Stretched only where last year's interim is missing or not comparable; one rule for all lines, so margins do not mix."""
    now = Year(record, period)
    if months == 12:
        return now, False
    flows = [f for f in now.values if f not in statement_basis.STOCKS and f != 'capitalIncrease']
    year = {f: statement_basis.trailing(record, f) for f in flows} if period == max(record['periods'], key=period_key) else {}
    stretched = not all(num(year.get(f)) for f in ('netIncome', 'revenue', 'operating') if f in flows)
    if stretched:
        year = {f: now.values[f] * 12 / months for f in flows}
    out = Year(record, None)
    out.values = {f: v for f, v in {**now.values, **{f: year.get(f) for f in flows}}.items() if num(v)}
    return out, stretched


def real_return(record, now, period, cpi, stretched=False):
    """{'roeReal', 'inflation'} of a bank or insurer (no inflation accounting): the last twelve months' profit less what
    inflation took from the equity of a year before, over today's equity. Approximate: all equity is taken as money and
    claims and as unchanged but for the profit. Property and shares that rose with prices, and dividends paid, make it too
    low; new capital makes it too high. None where it cannot be computed (the nominal ratio must not stand in for it);
    {} for companies that apply inflation accounting."""
    year, month = period.split('/')
    start = f'{int(year) - 1}/{month}'
    if not record['group'].startswith('UFRS'):
        return {}
    if stretched or start not in record['periods']:
        return {'roeReal': None}
    opening, closing = statement_basis.owners_equity(Year(record, start).values), statement_basis.owners_equity(now.values)
    factor = cpi.factor(start, period)
    if not all(num(x) for x in (opening, closing, now.netIncome, factor)) or opening <= 0 or closing <= 0:
        return {'roeReal': None}
    return {'roeReal': r((now.netIncome - (factor - 1) * opening) / closing), 'inflation': r(factor - 1)}


def add(*items):
    return sum(items) if all(num(i) for i in items) else None


def piotroski(now, before):
    """Nine binary signals (Piotroski 2000), with same-year denominators."""
    income = statement_basis.group_income
    roa, roa0 = ratio(income(now.values), now.assets), ratio(income(before.values), before.assets)
    cfo = ratio(now.ocf, now.assets)
    lever, lever0 = ratio(now.longDebt, now.assets), ratio(before.longDebt, before.assets)
    liquid, liquid0 = ratio(now.currentAssets, now.currentLiabilities), ratio(before.currentAssets, before.currentLiabilities)
    margin, margin0 = ratio(now.grossProfit, now.revenue), ratio(before.grossProfit, before.revenue)
    turn, turn0 = ratio(now.revenue, now.assets), ratio(before.revenue, before.assets)

    def test(key, a, b, passed):
        return {'k': key, 'pass': passed if num(a) and (b is None or num(b)) else None, 'a': r(a), 'b': r(b)}

    def cmp(key, a, b, better):
        return {'k': key, 'pass': better(a, b) if num(a) and num(b) else None, 'a': r(a), 'b': r(b)}

    items = [
        test('roa', roa, None, num(roa) and roa > 0),
        test('cfo', cfo, None, num(cfo) and cfo > 0),
        cmp('droa', roa, roa0, lambda a, b: a > b),
        cmp('accrual', cfo, roa, lambda a, b: a > b),
        cmp('lever', lever, lever0, lambda a, b: a < b),
        cmp('liquid', liquid, liquid0, lambda a, b: a > b),
        test('issue', now.capitalIncrease, None, num(now.capitalIncrease) and now.capitalIncrease <= 0),
        cmp('margin', margin, margin0, lambda a, b: a > b),
        cmp('turnover', turn, turn0, lambda a, b: a > b),
    ]
    judged = [i for i in items if i['pass'] is not None]
    return {'score': sum(i['pass'] for i in judged), 'n': len(judged), 'items': items}


def altman(now):
    """Z'' for non-manufacturers and emerging markets, book equity (Altman 1995/2005)."""
    liabilities = add(now.assets, -now.equity if num(now.equity) else None)
    retained = add(now.priorYearsEarnings, now.periodEarnings, now.restrictedReserves)
    x1 = ratio(add(now.currentAssets, -now.currentLiabilities if num(now.currentLiabilities) else None), now.assets)
    x2, x3 = ratio(retained, now.assets), ratio(now.coreOperating, now.assets)
    x4 = ratio(now.equity, liabilities)
    if not all(num(x) for x in (x1, x2, x3, x4)):
        return None
    z = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4
    return {'z': r(z, 2), 'zone': 'safe' if z > 2.60 else 'grey' if z >= 1.10 else 'distress',
            'x': [r(x1), r(x2), r(x3), r(x4)]}


def places(values):
    """Place of each value, smallest first; equal values share the better place (1, 2, 2, 4)."""
    first = {}
    for place, v in enumerate(sorted(values), start=1):
        first.setdefault(v, place)
    return [first[v] for v in values]


def return_on_capital(now, scale=lambda v: v):
    """(roic, rate_source) for one period: EBIT x (1 - tax) / (equity + interest-bearing debt - cash and
    short-term investments).

    The tax rate is that period's own (pretax - net income) / pretax, the period the EBIT comes from; net income
    before the outside owners' part, which is not tax (AEFES). A negative
    rate reads as zero (a deferred-tax gain); a loss before tax or a rate over 100% falls back to the statutory 25%
    and says so ('statutory'). `scale` turns the period's EBIT into a yearly figure. Missing inputs give
    (None, None) rather than a guessed ratio."""
    ebit = scale(now.coreOperating)
    cash = statement_basis.liquid(now.values)
    invested = add(now.equity, now.shortDebt, now.longDebt, -cash if num(cash) else None)
    if not num(ebit) or not num(invested) or invested <= 0:
        return None, None
    rate, source = STATUTORY_TAX, 'statutory'
    after_tax = statement_basis.group_income(now.values)
    if num(now.pretax) and num(after_tax) and now.pretax > 0 and after_tax >= 0:
        rate, source = max(0.0, (now.pretax - after_tax) / now.pretax), 'effective'
    return r(ebit * (1 - rate) / invested), source


def dupont(now):
    """Net income is the parent's, so the equity is its shareholders' too (statement_basis.owners_equity)."""
    margin, turnover, multiplier = ratio(now.netIncome, now.revenue), ratio(now.revenue, now.assets), ratio(now.assets, statement_basis.owners_equity(now.values))
    if not all(num(x) for x in (margin, turnover, multiplier)):
        return None
    return {'margin': r(margin), 'turnover': r(turnover), 'multiplier': r(multiplier), 'roe': r(margin * turnover * multiplier)}


def classify(record, sector):
    if sector in BANK_SECTORS:
        return 'bank'
    if record['group'] != 'XI_29' or sector in FINANCIAL_SECTORS:
        return 'financial'
    if sector in HOLDING_SECTORS:
        return 'holding'
    return 'industrial'


def main():
    history = statement_basis.load()   # figures as filed on KAP, one purchasing power per column (statement_basis.py)
    cpi = statement_basis.Cpi(json.loads((DATA / 'tr-macro.json').read_text()).get('cpi') or {})
    codes_of = {c: i['codes'] for i in json.loads((DATA / 'kap-universe.json').read_text())['companies'] for c in i['codes']}
    latest = DATA / 'market-latest.json'
    market = json.loads((latest if latest.exists() else DATA / 'market-2026-11-09.json').read_text())
    quotes = {q['code']: q for q in market['companies']}
    cards = {}
    newest = max((p for record in history.values() for p in record['periods']), key=period_key)
    for code, record in history.items():
        quote = quotes.get(code, {})
        sector = quote.get('sector')
        template = classify(record, sector)
        basis = basis_for(record['periods'], newest)
        latest = Year(record, max(record['periods'], key=period_key))
        card = {'t': template, 'sector': sector}
        if basis is None:
            card['reason'] = 'karşılaştırılabilir dönem ya da yıl sonu tablosu yok'
            cards[code] = card
            continue
        year, previous, months = basis
        interim, before = Year(record, year), Year(record, previous) if previous else None   # equal lengths, for Piotroski
        now, stretched = twelve_months(record, year, months)
        card.update(year=year, months=months)
        if stretched:
            card['stretched'] = True   # said on the page
        card['dupont'] = dupont(now)
        card['equityAssets'] = r(ratio(now.equity, now.assets))
        cap, _ = statement_basis.issuer_cap(codes_of.get(code, [code]), quotes, record)
        multiples = statement_basis.multiples(record, quote, cap)
        value = {**multiples, 'evEbitda': None}   # industrial template only, below
        if num(value['pe']) and num(value['pb']) and value['pe'] > 0 and value['pb'] > 0:
            value['graham'] = r(value['pe'] * value['pb'], 2)
        card['val'] = value
        net_income = now.netIncome
        if template == 'bank':
            card['bank'] = {'roe': r(ratio(net_income, statement_basis.owners_equity(now.values))), 'roa': r(ratio(statement_basis.group_income(now.values), now.assets)),
                            'loanDeposit': r(ratio(now.loans, now.deposits)), 'loanAssets': r(ratio(now.loans, now.assets))}
        elif template == 'financial':
            card['fin'] = {'roe': r(ratio(net_income, statement_basis.owners_equity(now.values))), 'roa': r(ratio(statement_basis.group_income(now.values), now.assets))}
        if template in ('bank', 'financial'):
            card['bank' if template == 'bank' else 'fin'].update(real_return(record, now, year, cpi, stretched))
        if template not in ('bank', 'financial'):
            cash = statement_basis.liquid(now.values)
            net_debt = add(now.shortDebt, now.longDebt, -cash if num(cash) else None)
            card['netDebtEquity'] = r(ratio(net_debt, now.equity))
            if num(net_debt) and not num(now.shortInvestments):
                card['investUnknown'] = True   # cash alone was taken off; said on the page (RYGYO: the table is another scope than KAP's)
        if template == 'industrial':
            if before:
                card['prev'] = previous
                if not num(before.assets) and f'{int(previous[:4])}/12' in record['periods']:
                    # New listing: the report gives last year's nine-month income but no balance sheet of that day. The two
                    # year-ends are compared instead; every signal is a ratio inside one column.
                    card['fYear'], card['prev'] = f'{previous[:4]}/12', f'{int(previous[:4]) - 1}/12'
                    interim, before = Year(record, card['fYear']), Year(record, card['prev'])
                card['f'] = piotroski(interim, before)
            card['z'] = altman(now)
            card['grossProfitability'] = r(ratio(now.grossProfit, now.assets))
            ebitda = add(now.coreOperating, now.depreciation)
            ebitda = ebitda if statement_basis.depreciation_known(record, ebitda) else None
            cash = statement_basis.liquid(now.values)
            net_debt = add(now.shortDebt, now.longDebt, -cash if num(cash) else None)
            card['lev'] = {'netDebt': r(net_debt, 1), 'ebitda': r(ebitda, 1),
                           'ratio': r(net_debt / ebitda, 2) if num(net_debt) and num(ebitda) and ebitda > 0 else None}
            if num(now.shortInvestments) and now.shortInvestments > 0:
                card['lev']['investments'] = r(now.shortInvestments, 1)   # counted with the cash (statement_basis.liquid)
            if num(now.ocf) and num(now.capex) and now.capex > 0:
                card['assetSales'] = r(now.capex, 1)   # sold more than it bought: what it bought is unknown, no yield
            else:
                value.update(statement_basis.cash_yield(cap, statement_basis.outside_owners(now.values), net_debt, add(now.ocf, now.capex)))
            value.update(statement_basis.ev_ebitda(cap, statement_basis.outside_owners(now.values), net_debt, ebitda))
            # Greenblatt: EBIT / enterprise value and EBIT / (net working capital + net fixed assets).
            cash = statement_basis.liquid(latest.values)
            latest_debt = add(latest.shortDebt, latest.longDebt, -cash if num(cash) else None)
            owners_value = add(cap, statement_basis.outside_owners(latest.values))
            whole = add(owners_value, latest_debt)
            ev = statement_basis.usable_ev(whole, owners_value)
            capital = statement_basis.tangible_capital(now.values)
            ebit = now.coreOperating
            card['magic'] = {'yield': r(ratio(ebit, ev)), 'roc': r(ratio(ebit, capital))}
            if num(whole) and ev is None:
                card['magic']['netCash'] = True   # said on the page: mostly net cash, no yield and no rank
            if capital is None and all(num(now.values.get(k)) for k in ('currentAssets', 'cash', 'currentLiabilities', 'shortDebt', 'ppe', 'assets')):
                card['magic']['thin'] = True      # said on the page: no return on capital and no rank
            # Return on invested capital in the common form: EBIT x (1 - tax) / invested capital, the
            # calculation in return_on_capital() above. Greenblatt's roc (net working capital + fixed assets) is
            # a different measure and keeps its own field.
            roic, roic_tax = return_on_capital(now)
            if num(roic):
                card['roic'] = roic
                if roic_tax == 'statutory':
                    card['roicTax'] = 'statutory'
            card['fcfYield'] = value.get('fcfYield')
        cards[code] = card

    # Greenblatt rank: each measure ranked best-first, ranks summed, lowest total is best. Equal figures share a place:
    # until scorecard@18 194 of 438 companies had a sum equal to another's and were ordered by their place in the file.
    pool = [c for c in cards.values() if c['t'] == 'industrial' and c.get('magic') and num(c['magic']['yield']) and num(c['magic']['roc'])]
    for key in ('yield', 'roc'):
        for card, place in zip(pool, places([-c['magic'][key] for c in pool])):
            card['magic'][key + 'Rank'] = place
    for card, place in zip(pool, places([c['magic']['yieldRank'] + c['magic']['rocRank'] for c in pool])):
        card['magic'].update(rank=place, of=len(pool))

    # Sector medians of positive multiples, same template only.
    groups = {}
    for card in cards.values():
        if card.get('val'):
            groups.setdefault((card['t'], card['sector']), []).append(card)
    for group in groups.values():
        for key in ('pe', 'pb', 'evEbitda'):
            values = [c['val'][key] for c in group if num(c['val'].get(key)) and c['val'][key] > 0]
            median = statistics.median(values) if len(values) >= MIN_PEERS else None
            for card in group:
                card['val'][key + 'Median'] = r(median, 2)
                card['val'][key + 'Peers'] = len(values)

    meta = contract.envelope('BIST', as_of=market['date'], sources=['data/kap-statements.json (KAP) ve data/history.json (İş Yatırım), statement_basis.py', 'data/market-latest.json (İş Yatırım)'], coverage={'companies': len(cards)}, validation='passed', methodology='scorecard@18', limitations=['Eksik girdiden skor üretilmez; finans şirketlerinde bazı ölçüler hesaplanmaz.'])
    out = {**meta, 'bases': [list(b) for b in BASES], 'priceDate': market['date'],
           'report': 'reports/Temel analiz skor kartı yöntemleri.md', 'companies': dict(sorted(cards.items()))}
    (DATA / 'scorecard.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n')
    scored = [c for c in cards.values() if c.get('f')]
    print(f"{len(cards)} şirket · şablon: " + ', '.join(f"{t} {sum(c['t'] == t for c in cards.values())}" for t in ('industrial', 'holding', 'bank', 'financial'))
          + ' · esas: ' + ', '.join(f"{y} {n}" for y, n in sorted(__import__('collections').Counter(c.get('year') for c in cards.values() if c.get('year')).items()))
          + f" · F-Skor hesaplanan {len(scored)} · Altman {sum(bool(c.get('z')) for c in cards.values())} · Greenblatt {len(pool)}")


if __name__ == '__main__':
    main()
