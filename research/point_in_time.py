"""When was a financial statement known? Shared by quant.py and screens.py.

The first KAP publication of each period (statement-registry.py) decides:
a statement is usable from the day after it was published, whatever the hour,
because a signal computed from closing prices cannot trade on information
released during or after that close. Where the registry has no notice (it
starts in September 2021) the old calendar estimate is kept and counted, so
the output can say how much of a backtest rests on estimates.
"""
import json
from datetime import date, datetime, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'
# Calendar estimate used before the registry existed: period month -> (month, day) of the following availability.
ESTIMATE = {'12': (4, 1), '9': (11, 15), '6': (9, 1), '3': (5, 15)}


def estimate(period):
    year, month = period.split('/')
    m, d = ESTIMATE.get(month, (12, 31))
    return date(int(year) + (1 if month == '12' else 0), m, d)


def publications(path=DATA / 'statement-registry.json', universe=DATA / 'kap-universe.json'):
    """code -> {period: first publication datetime}; every listed code of an issuer shares its dates."""
    if not path.exists():
        return {}
    notices = json.loads(path.read_text()).get('notices', {})
    groups = {c: issuer['codes'] for issuer in json.loads(universe.read_text())['companies'] for c in issuer['codes']} \
        if universe.exists() else {}
    out = {}
    for n in notices.values():
        if not n.get('period'):
            continue
        published = datetime.fromisoformat(n['published'])
        for code in {c for listed in n['codes'] for c in groups.get(listed, [listed])}:
            seen = out.setdefault(code, {})
            if n['period'] not in seen or published < seen[n['period']]:
                seen[n['period']] = published
    return out


class Availability:
    """available(code, period) -> first day the statement may be used; counts actual vs estimated dates."""

    def __init__(self, pubs=None):
        self.pubs = publications() if pubs is None else pubs
        self.actual = self.estimated = self.later_than_estimate = 0

    def __call__(self, code, period):
        published = self.pubs.get(code, {}).get(period)
        if published is None:
            self.estimated += 1
            return estimate(period)
        self.actual += 1
        day = published.date() + timedelta(days=1)
        if day > estimate(period):
            self.later_than_estimate += 1
        return day

    def summary(self):
        return {'actual': self.actual, 'estimated': self.estimated, 'actualAfterEstimate': self.later_than_estimate,
                'rule': 'KAP ilk yayın gününden sonraki gün; kayıt yoksa takvim tahmini (1 Nis, 15 May, 1 Eyl, 15 Kas)'}
