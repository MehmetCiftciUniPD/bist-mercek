"""How a macro shock passes into BIST 100 over the following weeks: local projections (Jordà 2005).

Weekly data, about five years: BIST 100 and USD/TRY from benchmarks.json (Yahoo weekly closes),
Brent (DCOILBRENTEU), VIX (VIXCLS) and the US 10-year yield (DGS10) from FRED, the last
observation of each calendar week. Shocks are weekly changes: log change of USD/TRY and Brent,
point change of VIX and the 10-year yield. Responses: BIST 100 log return in TL and in dollars.

For each shock s, response y and horizon h = 0..H:
    y(t) + ... + y(t+h) = a + b_h s(t) + c' [other shocks(t)] + d' [s(t-1), s(t-2), y(t-1), y(t-2)] + e
b_h is the cumulative response h weeks after a shock in week t, holding the other shocks of
that week fixed. Overlapping horizons make the errors autocorrelated: Newey-West standard errors
with h+1 lags (Bartlett). A week with any input missing is dropped, never filled. Responses are
reported per standard shock size (SHOCK). These are past co-movements; the identifying
assumption that s(t) is not driven by BIST news in the same week is weak for USD/TRY.
Writes data/macro-lp.json (data contract).
"""
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np

import contract
import lab_data

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'macro-lp.json'
EPOCH = date(1970, 1, 1)
H = 8
LAGS = 2
SHOCKS = {'fx': ('Dolar/TL', '+%1', math.log(1.01)), 'brent': ('Brent petrol', '+%10', math.log(1.10)),   # log changes
          'vix': ('VIX', '+5 puan', 5.0), 'us10y': ('ABD 10 yıllık faiz', '+0,25 puan', 0.25)}
RESPONSES = {'tl': 'BIST 100 (TL)', 'usd': 'BIST 100 (dolar)'}
FRED = {'brent': ('DCOILBRENTEU', 'log'), 'vix': ('VIXCLS', 'diff'), 'us10y': ('DGS10', 'diff')}
MIN_OBS = 120


def week(d):
    """Calendar week key of a day number (Monday-based, as in lab_data)."""
    return (d + 3) // 7


def weekly_last(points):
    """{week: last value} from [(day, value)]."""
    out = {}
    for d, v in sorted(points):
        if v is not None and math.isfinite(v):
            out[week(d)] = v
    return out


def changes(levels, weeks, how):
    """Weekly change on consecutive weeks; None where either week is missing."""
    out = []
    for a, b in zip(weeks, weeks[1:]):
        x, y = levels.get(a), levels.get(b)
        if x is None or y is None or (how == 'log' and (x <= 0 or y <= 0)):
            out.append(None)
        else:
            out.append(math.log(y / x) if how == 'log' else y - x)
    return out


def ols_hac(y, X, lags):
    """OLS coefficients and Newey-West (Bartlett) standard errors."""
    n, k = X.shape
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b
    u = X * e[:, None]
    S = u.T @ u
    for l in range(1, lags + 1):
        w = 1 - l / (lags + 1)
        G = u[l:].T @ u[:-l]
        S += w * (G + G.T)
    XtXi = np.linalg.inv(X.T @ X)
    V = XtXi @ S @ XtXi * n / (n - k)
    return b, np.sqrt(np.diag(V))


def project(y, shocks, name, horizons=H, lags=LAGS):
    """Cumulative responses b_h (h = 0..horizons) of y to shocks[name]; None when too few weeks."""
    T = len(y)
    s = shocks[name]
    others = [v for k, v in shocks.items() if k != name]
    res = []
    for h in range(horizons + 1):
        rows, ys = [], []
        for t in range(lags, T - h):
            window = y[t:t + h + 1]
            ctrl = [s[t - j] for j in range(1, lags + 1)] + [y[t - j] for j in range(1, lags + 1)]
            vals = [s[t], *(o[t] for o in others), *ctrl, *window]
            if any(v is None for v in vals):
                continue
            rows.append([1.0, s[t], *(o[t] for o in others), *ctrl])
            ys.append(sum(window))
        if len(ys) < MIN_OBS:
            return None
        b, se = ols_hac(np.array(ys), np.array(rows), h + 1)
        res.append((b[1], se[1], len(ys)))
    return res


def series():
    """Aligned weekly data: (weeks, responses dict, shocks dict)."""
    bench = json.loads((DATA / 'benchmarks.json').read_text())['series']
    xu = weekly_last(zip(bench['XU100']['d'], bench['XU100']['c']))
    fx = weekly_last(zip(bench['USDTRY']['d'], bench['USDTRY']['c']))
    weeks = sorted(set(xu) & set(fx))
    weeks = list(range(weeks[0], weeks[-1] + 1))      # consecutive weeks; gaps stay None
    r_tl, d_fx = changes(xu, weeks, 'log'), changes(fx, weeks, 'log')
    shocks = {'fx': d_fx}
    for k, (sid, how) in FRED.items():
        shocks[k] = changes(weekly_last(lab_data.fred_history(sid)), weeks, how)
    resp = {'tl': r_tl, 'usd': [None if a is None or b is None else a - b for a, b in zip(r_tl, d_fx)]}
    # The newest week can be partial (the weekly close is capped at the reference day) while the FRED values are
    # the last of the week: drop it, so every row covers the same days.
    return weeks[1:-1], {k: v[:-1] for k, v in resp.items()}, {k: v[:-1] for k, v in shocks.items()}


def main():
    weeks, resp, shocks = series()
    missing = [k for k, v in shocks.items() if sum(x is not None for x in v) < MIN_OBS]
    use = {k: v for k, v in shocks.items() if k not in missing}
    out = {}
    for r in RESPONSES:
        for s in use:
            res = project(resp[r], use, s)
            if not res:
                continue
            scale = SHOCKS[s][2]
            out.setdefault(r, {})[s] = {'b': [round(b * scale, 5) for b, _, _ in res],
                                        'lo': [round((b - 1.96 * se) * scale, 5) for b, se, _ in res],
                                        'hi': [round((b + 1.96 * se) * scale, 5) for b, se, _ in res],
                                        't': [round(b / se, 2) if se > 0 else None for b, se, _ in res],
                                        'n': res[0][2]}
    day = lambda w: (EPOCH + timedelta(days=w * 7 - 3 + 4)).isoformat()   # Friday of the week key
    meta = contract.envelope('BIST', as_of=day(weeks[-1]), sources=['Yahoo Finance haftalık kapanış (XU100.IS, USDTRY=X)', 'FRED DCOILBRENTEU, VIXCLS, DGS10'],
                             coverage={'weeks': len(weeks), 'shocks': len(use), 'responses': len(out)},
                             validation='passed' if not missing else 'partial', methodology='macro-lp@1',
                             limitations=['Geçmiş eş hareketlerdir; tahmin ya da nedensellik değildir. Aynı haftanın öteki şokları sabit tutulur.',
                                          'Dolar/TL şoku aynı haftanın BIST haberlerinden etkilenmiş olabilir; bu durumda yanıt nedensel okunamaz.',
                                          'Haftalık veri; FRED serileri revize edilmiş son değerlerdir (vintage değil). Eksik hafta atılır, doldurulmaz.'])
    doc = {**meta, 'from': day(weeks[0]), 'to': day(weeks[-1]), 'horizon': H, 'lags': LAGS,
           'shocks': {k: {'label': v[0], 'size': v[1]} for k, v in SHOCKS.items() if k in use},
           'responses': RESPONSES, 'missingShocks': missing, 'results': out,
           'method': "Yerel projeksiyon (Jordà 2005): h hafta sonraki birikimli getiri, bu haftanın şokuna; aynı haftanın öteki şokları, şokun ve getirinin iki gecikmesi kontrol. Newey-West, h+1 gecikme; %95 aralık."}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n')
    for r, by in out.items():
        for s, x in by.items():
            print(r, s, 'n', x['n'], 'h0', f"{x['b'][0] * 100:+.2f}%", 'h4', f"{x['b'][4] * 100:+.2f}%", 'h8', f"{x['b'][8] * 100:+.2f}% [{x['lo'][8] * 100:+.1f}, {x['hi'][8] * 100:+.1f}]")


if __name__ == '__main__':
    main()
