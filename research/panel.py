"""Panel regression: which behavioural characteristics are associated with next month's return?

Observation: one liquid share in one month (month ends of the daily cache; the last session must be
finished, see daily-prices.py). Dependent variable: next month's simple return (from this month's
last close to next month's last close). Regressors, all known at the month end:
  mom      12-1 momentum: return from 12 months to 1 month ago (Jegadeesh & Titman 1993)
  hi52     close / highest close of the last 252 sessions (George & Hwang 2004: anchoring)
  max      highest daily return of the last 21 sessions (Bali, Cakici & Whitelaw 2011: lottery demand)
  abvol    log(average volume, last 21 sessions / average volume, last 252 sessions): attention
           proxy (Barber & Odean 2008; Gervais, Kaniel & Mingelgrin 2001)
  rev      this month's return (short-term reversal; Jegadeesh 1990)
Each regressor is standardised (z-score across shares within the month) so coefficients read as the
return difference per one cross-sectional standard deviation.

Main model: r(i, t+1) = b' x(i, t) + d_t + e, with month fixed effects d_t, which absorb everything
common to the month (the market): the cross-sectional reading used in asset pricing. Robustness:
adding firm fixed effects a_i (two-way), removed by alternating demeaning (exact for unbalanced
panels at convergence). With firm effects, regressors built from a share's own past returns (mom,
rev, hi52, max) are mechanically correlated with the demeaned error, because the firm mean contains
those returns (dynamic panel / Nickell bias); with 48 months that bias is large, so the two-way
model is shown as a check, not as the result. Standard errors are clustered two ways, by firm and
by month (Cameron, Gelbach & Miller 2011), with small-sample factors. The main model is also run on
both halves (before / from 2025).

These are associations, not causal effects; the identifying assumption for a predictive reading is
only that the regressors are known before the return is measured. Survivorship: shares listed today.
Writes data/panel.json (data contract) and data/panel-observations.csv for research use.
"""
import csv
import gzip
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import contract
import price_checks

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
DAILY = Path('/tmp/mercek-daily.json.gz')
OUT = DATA / 'panel.json'
OUT_CSV = DATA / 'panel-observations.csv'
EPOCH = date(1970, 1, 1)
ISTANBUL = timezone(timedelta(hours=3))
VARS = ['mom', 'hi52', 'max', 'abvol', 'rev']
LABELS = {'mom': 'Momentum 12-1', 'hi52': '52 hafta zirvesine yakınlık', 'max': 'MAX (piyango)',
          'abvol': 'Olağandışı hacim (dikkat)', 'rev': 'Geçen ayın getirisi (dönüş)'}
LIQ_CUT = 0.30          # drop the least traded 30% each month (60-session traded value)
SPLIT = date(2025, 1, 1)


def month_ends(days):
    """Indexes of the last trading day of each calendar month in a sorted list of day numbers."""
    out = []
    for i, d in enumerate(days):
        if i + 1 == len(days) or (EPOCH + timedelta(days=d)).month != (EPOCH + timedelta(days=days[i + 1])).month:
            out.append(i)
    return out


def features(s):
    """Per month end of one share: (day, features dict or None, next-month return or None, traded value 60)."""
    c, v, d = np.array(s['c'], float), np.array(s['v'], float), s['d']
    raw = np.array(s.get('craw', s['c']), float)   # traded value on Yahoo's own closes (price_checks.mended)
    me = month_ends(d)
    rows = []
    for k, i in enumerate(me):
        if i < 252:
            continue
        r = c[1:i + 1] / c[:i] - 1
        x = {
            'mom': c[me[k - 1]] / c[i - 252] - 1 if k >= 1 else None,
            'hi52': c[i] / c[i - 251:i + 1].max(),
            'max': float(np.max(r[-21:])),
            'abvol': math.log(v[i - 20:i + 1].mean() / v[i - 251:i + 1].mean()) if v[i - 251:i + 1].mean() > 0 and v[i - 20:i + 1].mean() > 0 else None,
            'rev': c[i] / c[me[k - 1]] - 1 if k >= 1 else None,
        }
        nxt = c[me[k + 1]] / c[i] - 1 if k + 1 < len(me) else None
        tv = float(np.mean(raw[i - 59:i + 1] * v[i - 59:i + 1]))
        rows.append((d[i], x, nxt, tv))
    return rows


def build_panel(series):
    """Long panel: list of dicts (code, month, y, x...) after the liquidity cut and z-scoring per month."""
    by_month = {}
    for code, s in series.items():
        if len(s['d']) < 300:
            continue
        for day, x, nxt, tv in features(s):
            if nxt is None or any(x[k] is None or not math.isfinite(x[k]) for k in VARS):
                continue
            m = (EPOCH + timedelta(days=day)).strftime('%Y-%m')
            by_month.setdefault(m, []).append({'code': code, 'month': m, 'y': nxt, 'tv': tv, **{k: x[k] for k in VARS}})
    panel = []
    for m, obs in sorted(by_month.items()):
        if len(obs) < 30:
            continue
        cut = np.quantile([o['tv'] for o in obs], LIQ_CUT)
        obs = [o for o in obs if o['tv'] >= cut]
        for k in VARS:
            vals = np.array([o[k] for o in obs])
            mu, sd = vals.mean(), vals.std()
            for o in obs:
                o['z_' + k] = (o[k] - mu) / sd if sd > 0 else 0.0
        panel.extend(obs)
    return panel


def demean(M, g1, g2=None, tol=1e-10, it=500):
    """Remove group means of g1 (and g2) from every column of M by alternating projections."""
    M = M.copy()
    groups = [g for g in (g1, g2) if g is not None]
    for _ in range(it):
        delta = 0.0
        for g in groups:
            sums = np.zeros((g.max() + 1, M.shape[1]))
            np.add.at(sums, g, M)
            cnt = np.bincount(g, minlength=g.max() + 1)[:, None]
            means = sums / np.maximum(cnt, 1)
            M -= means[g]
            delta = max(delta, float(np.abs(means).max()))
        if delta < tol or len(groups) == 1:
            break
    return M


def cluster_vcov(X, e, groups, dof):
    """Two-way (or one-way) cluster-robust covariance (Cameron, Gelbach & Miller 2011)."""
    XtXi = np.linalg.inv(X.T @ X)
    n, k = X.shape

    def meat(g):
        G = g.max() + 1
        S = np.zeros((G, k))
        np.add.at(S, g, X * e[:, None])
        c = G / (G - 1) * (n - 1) / (n - dof)
        return c * S.T @ S
    if len(groups) == 1:
        B = meat(groups[0])
    else:
        g1, g2 = groups
        inter = np.unique(g1 * (g2.max() + 1) + g2, return_inverse=True)[1]
        B = meat(g1) + meat(g2) - meat(inter)
    V = XtXi @ B @ XtXi
    # Two-way can produce a non-positive diagonal in small samples; fall back to the larger one-way.
    if len(groups) == 2 and np.any(np.diag(V) <= 0):
        V = max((XtXi @ meat(g) @ XtXi for g in groups), key=lambda m: np.trace(m))
    return V


def fit(panel, firm_fe=True):
    codes = {c: i for i, c in enumerate(sorted({o['code'] for o in panel}))}
    months = {m: i for i, m in enumerate(sorted({o['month'] for o in panel}))}
    gf = np.array([codes[o['code']] for o in panel])
    gt = np.array([months[o['month']] for o in panel])
    M = np.array([[o['y']] + [o['z_' + k] for k in VARS] for o in panel])
    M = demean(M, gt, gf if firm_fe else None)
    y, X = M[:, 0], M[:, 1:]
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b
    dof = len(VARS) + len(months) + (len(codes) if firm_fe else 0)
    V = cluster_vcov(X, e, [gf, gt], dof)
    se = np.sqrt(np.diag(V))
    sst = float(((y - y.mean()) ** 2).sum())
    return {'n': len(panel), 'firms': len(codes), 'months': len(months), 'within_r2': 1 - float((e ** 2).sum()) / sst if sst else None,
            'coef': {k: {'b': float(b[j]), 'se': float(se[j]), 't': float(b[j] / se[j]) if se[j] > 0 else None} for j, k in enumerate(VARS)}}


def main():
    with gzip.open(DAILY, 'rt') as f:
        series = price_checks.clean(json.load(f))
    panel = build_panel(series)
    first, last = panel[0]['month'], panel[-1]['month']
    early = [o for o in panel if o['month'] < SPLIT.strftime('%Y-%m')]
    late = [o for o in panel if o['month'] >= SPLIT.strftime('%Y-%m')]
    models = {
        'month': fit(panel, firm_fe=False),
        'before2025': fit(early, firm_fe=False) if len(early) > 500 else None,
        'from2025': fit(late, firm_fe=False) if len(late) > 500 else None,
        'twoway': fit(panel, firm_fe=True),
    }
    with OUT_CSV.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['code', 'month', 'ret_next', *VARS, *('z_' + k for k in VARS)])
        for o in panel:
            w.writerow([o['code'], o['month'], f"{o['y']:.6f}", *(f'{o[k]:.6f}' for k in VARS), *(f"{o['z_' + k]:.4f}" for k in VARS)])
    doc = {**contract.envelope('BIST', as_of=f'{last}-01', sources=['Yahoo Finance günlük kapanış ve hacim'],
                               coverage={'observations': len(panel), 'firms': models['month']['firms'], 'months': models['month']['months']},
                               validation='passed', methodology='panel@1',
                               limitations=['İlişkidir, nedensellik değildir; tek varsayım değişkenlerin getiriden önce bilinmesidir.',
                                            'Yalnızca bugün işlem gören hisseler (hayatta kalanlar yanlılığı); her ay en az işlem gören %30 dışarıda.',
                                            'Brüt aylık getiri; işlem maliyeti yok.', 'Firma sabit etkili model geçmiş getiriden kurulan değişkenlerde mekanik yanlılık taşır (dinamik panel); yalnızca kontrol olarak gösterilir.']),
           'variables': {k: LABELS[k] for k in VARS}, 'from': first, 'to': last, 'dependent': 'Sonraki ayın getirisi',
           'scaling': 'Her değişken ay içinde standartlaştırılmış (z): katsayı = bir standart sapmalık farkın aylık getiri farkı',
           'se': 'Firma ve ay iki yönlü kümelenmiş (Cameron, Gelbach, Miller 2011)', 'main': 'month', 'models': models,
           'export': {'csv': OUT_CSV.name}}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n')
    for name, m in models.items():
        if m:
            print(name, m['n'], m['firms'], m['months'], ' '.join(f"{k} {m['coef'][k]['b'] * 100:+.2f}% t={m['coef'][k]['t']:.2f}" for k in VARS))


if __name__ == '__main__':
    main()
