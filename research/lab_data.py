"""Weekly return matrix for the BIST portfolio lab (site/dist/lab.json).

From the committed weekly closes (price-history.json) the last three years of
weekly simple returns are built for every company, in TL and in US dollars
(USDTRY from benchmarks.json), plus BIST 100 and the weekly USD/TRY change (`fx`). Risk-free rates come from FRED:
the US 3-month Treasury yield (DGS3MO) for the dollar view and the OECD
Turkish immediate interbank rate (IRSTCI01TRM156N, monthly) for the TL view.
If FRED cannot be reached the rates are left empty and the page asks the
reader to enter one. The optimisation itself runs in the browser.
"""
import csv
import io
import json
import urllib.request
from pathlib import Path
from datetime import date, timedelta

WEEKS = 156
EPOCH = date(1970, 1, 1)


def fred(series):
    try:
        req = urllib.request.Request(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}', headers={'User-Agent': 'Mozilla/5.0 (research script)'})
        rows = [r for r in csv.reader(io.StringIO(urllib.request.urlopen(req, timeout=30).read().decode())) if len(r) == 2]
        for d, v in reversed(rows[1:]):
            try:
                return {'value': float(v), 'date': d, 'series': series}
            except ValueError:
                continue
    except Exception:
        return None


MACRO = {'brent': ('DCOILBRENTEU', 'pct'), 'vix': ('VIXCLS', 'diff'), 'us10y': ('DGS10', 'diff')}


def fred_history(series):
    """Daily FRED observations as [(day number, value)]; [] when FRED cannot be reached."""
    try:
        req = urllib.request.Request(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}', headers={'User-Agent': 'Mozilla/5.0 (research script)'})
        out = []
        for r in csv.reader(io.StringIO(urllib.request.urlopen(req, timeout=30).read().decode())):
            if len(r) != 2:
                continue
            try:
                out.append(((date.fromisoformat(r[0]) - EPOCH).days, float(r[1])))
            except ValueError:
                continue
        return out
    except Exception:
        return []


def macro_weekly(weeks, wk):
    """Weekly change of each MACRO series on the lab's weeks (last observation of the week); None where missing.
    Changes, not levels: levels of these series trend, and regressing returns on them would be spurious."""
    out = {}
    for name, (series, how) in MACRO.items():
        last = {}
        for d, v in fred_history(series):
            last[wk(d)] = v
        lv = [last.get(w) for w in weeks]
        out[name] = [None if a is None or b is None else round((b / a - 1) if how == 'pct' else (b - a), 6) for a, b in zip(lv, lv[1:])]
    return out


def tr_macro(weeks):
    """From data/tr-macro.json: {'cpi': {m, v}} and '_policy' (weekly point change of the funding cost on `weeks`);
    {} when the file is absent. Missing weeks stay None."""
    path = Path(__file__).resolve().parents[1] / 'data' / 'tr-macro.json'
    if not path.exists():
        return {}
    doc = json.loads(path.read_text())
    out = {}
    if doc.get('cpi', {}).get('m'):
        out['cpi'] = {'m': doc['cpi']['m'], 'v': doc['cpi']['v'], 'base': doc['cpi'].get('base')}
    f = doc.get('funding') or {}
    if f.get('w'):
        lv = dict(zip(f['w'], f['v']))
        pol = [None if lv.get(a) is None or lv.get(b) is None else round(lv[b] - lv[a], 4) for a, b in zip(weeks, weeks[1:])]
        if sum(x is not None for x in pol) >= 52:
            out['_policy'] = pol
    return out


def build(prices, bench):
    # Series are weekly but not all on the same weekday: align by calendar week (Monday-based).
    wk = lambda d: (d + 3) // 7
    usd = bench.get('USDTRY') if bench else None
    fx = {wk(d): c for d, c in zip(usd['d'], usd['c'])} if usd else {}
    last = max(wk(s['d'][-1]) for s in prices.values() if s.get('d'))
    weeks = list(range(last - WEEKS, last + 1))
    days = weeks
    out_tl, out_usd = {}, {}

    def series(s):
        m = {wk(d): c for d, c in zip(s['d'], s['c'])}
        px = [m.get(w) for w in weeks]
        tl = [None if (a is None or b is None or not a) else round(b / a - 1, 4) for a, b in zip(px, px[1:])]
        us = []
        for i, (a, b) in enumerate(zip(px, px[1:])):
            fa, fb = fx.get(days[i]), fx.get(days[i + 1])
            us.append(None if None in (a, b, fa, fb) or not a else round((b / fb) / (a / fa) - 1, 4))
        return tl, us

    for code, s in prices.items():
        tl, us = series(s)
        if sum(x is not None for x in tl) >= 100:
            out_tl[code], out_usd[code] = tl, us
    xu = bench.get('XU100') if bench else None
    b_tl, b_usd = series(xu) if xu else (None, None)
    # Weekly USD/TRY change (TL per dollar), so dollar returns of other markets can be put in TL:
    # tl = (1 + usd) * (1 + fx) - 1. None where a week's rate is missing.
    fxr = [None if fx.get(a) is None or fx.get(b) is None else round(fx[b] / fx[a] - 1, 6) for a, b in zip(weeks, weeks[1:])]
    # Turkish CPI and the CBRT funding cost (evds.py, data/tr-macro.json, only when EVDS_API_KEY was set).
    tr = tr_macro(weeks)
    policy = tr.pop('_policy', None)
    # label each week by its Friday
    return {**tr,'dates': [(EPOCH + timedelta(days=w * 7 + 1)).isoformat() for w in weeks[1:]], 'tl': out_tl, 'usd': out_usd, 'fx': fxr,
            'bench': {'tl': b_tl, 'usd': b_usd, 'label': 'BIST 100'},
            'rf': {'usd': fred('DGS3MO'), 'tl': fred('IRSTCI01TRM156N')},
            'macro': {**macro_weekly(weeks, wk), **({'policy': policy} if policy else {})},
            'macroSources': {**{k: f'FRED {v[0]} ({"haftalık % değişim" if v[1] == "pct" else "haftalık puan değişimi"})' for k, v in MACRO.items()},
                             **({'policy': 'TCMB EVDS TP.APIFON4 (ağırlıklı ortalama fonlama maliyeti, haftalık puan değişimi)'} if policy else {})}}


def write(out_dir, prices, bench):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import price_checks
    lab = build(price_checks.trim(prices, price_checks.load_flags()), bench)   # no week across a flagged jump
    (out_dir / 'lab.json').write_text(json.dumps(lab, separators=(',', ':')))
    return len(lab['tl'])
