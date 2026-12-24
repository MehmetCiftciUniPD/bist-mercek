"""When was a financial statement known? Shared by quant.py and screens.py.

The first KAP publication of each period (statement-registry.py) decides:
a statement is usable from the day after it was published, whatever the hour,
because a signal computed from closing prices cannot trade on information
released during or after that close. Where the registry has no notice (it
starts in September 2021) the old calendar estimate is kept and counted, so
the output can say how much of a backtest rests on estimates.
"""
import json
import math
from bisect import bisect_right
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


def period_end_day(period):
    """Day number (since 1970-01-01) of a period's calendar end."""
    y, m = map(int, period.split('/'))
    end = date(y + (m == 12), 1 if m == 12 else m + 1, 1) - timedelta(days=1)
    return (end - date(1970, 1, 1)).days


MAX_SHRINK = 2.0   # a stored count above twice a later one (same split-adjusted scale) is inconsistent
STEP_LAG = 5        # days between a bonus issue's ex-date and the day İş Yatırım records the new count (374 issues: at most a session)


class Shares:
    """Point-in-time share count in today's split-adjusted units.

    value(code, day) = the share count in force on `day`. Two sources, in order:
      steps    İş Yatırım's daily paid-in capital (share-history.json 'steps'), the count really in force on
               the day, x every split/bonus ratio after that day: the prices are divided by those ratios
               too. From 2026-12-17 to 23 the ratios were left out, so a company that later gave a bonus
               issue looked cheaper and smaller in the past than it was (ONCSM 1/13 of its value)
               Where price-scale.json has the share, its measured multiplier (traded close / Yahoo close) takes the
               place of the recorded ratios: it also holds the rights issues Yahoo adjusts for without a record
      periods  paid-in capital of the latest statement usable at `day` (1 TL nominal per share) x
               every split/bonus ratio after that period's end
    Multiplied by a split-adjusted price it gives the market value of the
    time: bonus issues are carried by the ratios, rights and dedicated issues
    by the next statement's paid-in capital. Returns None when unknown; the
    caller decides the fallback and counts it.
    """

    def __init__(self, availability=None, path=DATA / 'share-history.json', splits=DATA / 'splits.json', current=None, unit=1.0, ratios=None, scale=DATA / 'price-scale.json'):
        # ratios: {code: [[day, ratio]]} the caller's price series is divided by, where they differ from splits.json
        # scale: price-scale.json for callers that use Yahoo's daily closes; None for another price series
        self.unit = unit   # e.g. 1e6 when callers count shares in millions
        self.avail = availability or Availability()
        doc = json.loads(path.read_text()) if path.exists() else {}
        hist = doc.get('companies', {})
        self.steps = {c: sorted((int(d), n) for d, n in v) for c, v in (doc.get('steps') or {}).items() if v}
        self.splits = json.loads(splits.read_text())['companies'] if splits.exists() else {}
        self.splits.update(ratios or {})
        self.scale = json.loads(scale.read_text())['companies'] if scale and scale.exists() else {}
        self.steps = {c: self._on_ex_dates(c, v) for c, v in self.steps.items()}
        self.rows = {c: sorted(((p, n) for p, n in v.items()), key=lambda x: tuple(map(int, x[0].split('/'))))
                     for c, v in hist.items() if c not in self.steps}
        self.used = self.missing = 0
        # Calibration: a company is used only when its latest stored count, carried to today by the
        # split ratios, matches today's share count (market value / price) within 2%. Otherwise the
        # series is suspect (unit, missing corporate action) and the caller falls back.
        self.rejected = []
        if current:
            for code in list(self.rows):
                now = current.get(code)
                if not now or not self.rows[code]:
                    continue
                period, n = self.rows[code][-1]
                est = n / self.unit
                for d, ratio in self.splits.get(code, []):
                    if d > period_end_day(period):
                        est *= ratio
                if abs(est / now - 1) > 0.02:
                    self.rejected.append(code)
                    del self.rows[code]
        # Bonus timing: two consecutive statements with the same paid-in capital and a split dated between them
        # means one of them is on the wrong side of the split. Either the earlier one already holds the bonus
        # (registered before its ex-date: LINK 2025/12, then 41:1 on 2026-03-16) and would count it twice, or the
        # later one does not hold it yet (registered after the period end: AZTEK 2025/12, 10:1 on 2025-12-01).
        # The next statement (or today's count after the last one) decides: the row is corrected by the ratio.
        self.correction = {}
        for code, rows in self.rows.items():
            for k in range(len(rows) - 1):
                (pa, na), (pb, nb) = rows[k], rows[k + 1]
                r = 1.0
                for d, ratio in self.splits.get(code, []):
                    if period_end_day(pa) < d <= period_end_day(pb):
                        r *= ratio
                if not na or abs(nb / na - 1) > 0.01 or abs(math.log(r)) < math.log(1.05):
                    continue
                scaled_b = nb * self._factor(code, pb)
                if k + 2 < len(rows):
                    pc, nc = rows[k + 2]
                    ref = nc * self._factor(code, pc)
                else:
                    ref = (current or {}).get(code, 0) * self.unit
                if ref > 0 and abs(math.log(ref / (scaled_b * r))) < abs(math.log(ref / scaled_b)):
                    fix = self.correction.setdefault(code, {})
                    fix[pb] = fix.get(pb, 1.0) * r                          # the later row misses the split
                else:
                    fix = self.correction.setdefault(code, {})
                    fix[pa] = fix.get(pa, 1.0) / r                          # the earlier row already holds it
        # Wrong split ratio: the adjusted count falls from one statement to the next although the paid-in
        # capital itself rose or stayed (ESEN 2023-11-29: Yahoo 5.77:1, capital 64 -> 260 = 4.06:1; NATEN
        # 7.85:1 against 33 -> 165 = 5:1; MAGEN 3.61:1 against 410 -> 1180 = 2.88:1). The capital increase was
        # the bonus, so the earlier row is scaled to the later one. Newest pair first, so the fix carries back.
        for code, rows in self.rows.items():
            for k in range(len(rows) - 2, -1, -1):
                (pa, na), (pb, nb) = rows[k], rows[k + 1]
                sa, sb = na * self._factor(code, pa), nb * self._factor(code, pb)
                if sb > 0 and sa > 1.02 * sb and na <= nb and sa <= MAX_SHRINK * sb:
                    fix = self.correction.setdefault(code, {})
                    fix[pa] = fix.get(pa, 1.0) * sb / sa
        # Consistency: on today's split-adjusted scale a company's share count does not shrink to under half
        # (a capital decrease large enough for that moves the price and starts the series anew, price_checks.py).
        # A row still more than twice a later one has a split ratio Yahoo reports but did not apply to the closes
        # (TNZTP 2025-03-06 763,587:1) or a unit error (INTEM, OYAYO, KBORU). Such rows are not used: value()
        # returns None and the caller falls back to today's count (counted).
        self.inconsistent = {}
        for code, rows in self.rows.items():
            later = float('inf')
            for period, n in reversed(rows):
                scaled = n * self._factor(code, period)
                if scaled > MAX_SHRINK * later:
                    self.inconsistent.setdefault(code, set()).add(period)
                else:
                    later = min(later, scaled)

    def _on_ex_dates(self, code, pts):
        """Steps with a bonus issue's change moved to its ex-date: İş Yatırım records some a session early, when the
        price has not been divided yet. Only a change in the direction of the split, STEP_LAG days around it."""
        out = [list(p) for p in pts]
        m = self.scale.get(code, {}).get('m', [])
        measured = [[b[0], a[1] / b[1]] for a, b in zip(m, m[1:])]
        for d, ratio in self.splits.get(code, []) + [x for x in measured if x[0] not in {d for d, _ in self.splits.get(code, [])}]:
            near = [k for k in range(1, len(out)) if 0 < abs(pts[k][0] - d) <= STEP_LAG and (pts[k][1] - pts[k - 1][1]) * (ratio - 1) > 0]
            if near and not any(p[0] == d for p in pts):
                k = min(near, key=lambda k: abs(pts[k][0] - d))
                if (k == 1 or out[k - 1][0] < d) and (k + 1 == len(out) or d < out[k + 1][0]):
                    out[k][0] = d
        return [tuple(p) for p in out]

    def _factor(self, code, period):
        end = period_end_day(period)
        factor = self.correction.get(code, {}).get(period, 1.0) if hasattr(self, 'correction') else 1.0
        for d, ratio in self.splits.get(code, []):
            if d > end:
                factor *= ratio
        return factor

    def multiplier(self, code, number):
        """Traded close / split-adjusted close on a day number: measured, else the product of the later recorded ratios."""
        got = self.scale.get(code)
        after = max(number, got['to']) if got else number
        later = math.prod(ratio for d, ratio in self.splits.get(code, []) if d > after)
        if not got:
            return later
        i = bisect_right(got['m'], [number, float('inf')]) - 1
        if i < 0:       # before the first measured day: its multiplier x the splits recorded in between
            later *= math.prod(ratio for d, ratio in self.splits.get(code, []) if number < d <= got['m'][0][0])
        return got['m'][max(i, 0)][1] * later

    def value(self, code, day):
        """day: datetime.date or day number."""
        when = day if isinstance(day, date) else date(1970, 1, 1) + timedelta(days=int(day))
        pts = self.steps.get(code)
        if pts:
            i = bisect_right(pts, ((when - date(1970, 1, 1)).days, float('inf'))) - 1
            if i < 0:                       # before the first known count
                self.missing += 1
                return None
            self.used += 1
            number = (when - date(1970, 1, 1)).days
            return pts[i][1] * self.multiplier(code, number) / self.unit
        known = [(p, n) for p, n in self.rows.get(code, []) if self.avail(code, p) <= when]
        if not known:
            self.missing += 1
            return None
        period, shares = known[-1]
        if period in self.inconsistent.get(code, ()):
            self.missing += 1
            return None
        self.used += 1
        return shares * self._factor(code, period) / self.unit

    def summary(self):
        return {'pointInTime': self.used, 'fallbackCurrent': self.missing, 'rejected': sorted(self.rejected),
                'corrected': {c: {p: round(r, 4) for p, r in sorted(v.items())} for c, v in sorted(self.correction.items())},
                'inconsistent': {c: sorted(v) for c, v in sorted(self.inconsistent.items())},
                'steps': len(self.steps), 'measuredScale': len(self.scale),
                'rule': 'günlük SERMAYE değişim noktaları (steps) x işlem gören kapanış / düzeltilmiş kapanış (price-scale.json; ölçülmemişse sonraki bölünme oranları); yoksa son bilinen bilançonun ödenmiş sermayesi x dönem sonundan sonraki bölünme/bedelsiz oranları; yoksa bugünkü pay sayısı'}
