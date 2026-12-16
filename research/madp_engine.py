"""MADP research pilot. Every row t represents a decision AFTER close t."""
import numpy as np
from madp_patterns import matches, volatility, analogue_prob, vol_models
from madp_scenario import scenario, simulate
from stats import benjamini_hochberg, newey_west_t, p_two_sided

HORIZONS = (1, 3, 5, 10, 20)
SPLIT = '2025-01-01'
START, FIRST, STEP = 252, 630, 126
NAMES = ('base', 'momentum', 'reverse', 'markov', 'sequence', 'regime',
         'technical', 'hybrid', 'boost', 'v1', 'knn', 'dtw', 'garch', 'egarch', 'mix')


def clean(df):
    df = df[['o','h','l','c','v']].astype(float)
    if df.index.has_duplicates or not df.index.is_monotonic_increasing or df.index.hasnans:
        raise ValueError('invalid session dates')
    if not np.isfinite(df.values).all() or (df.v<0).any():
        raise ValueError('invalid data')
    df = df[df.v>0]
    if (df<=0).any().any() or (df.h < df.l).any():
        raise ValueError('invalid bars')
    if (df.c.pct_change().abs()>.65).any():
        raise ValueError('review possible unadjusted split')
    return df



def states(z):
    return (np.digitize(z, [-1.5, -.5, .5, 1.5]) - (z == .5) - (z == 1.5)).astype(int)


def transition(s):
    """Five-state counts and posterior rows with five prior observations."""
    n = np.bincount(s[:-1] * 5 + s[1:], minlength=25).reshape(5, 5)
    prior = (n.sum(0) + 1) / (n.sum() + 5)
    p = (n + 5 * prior) / (n.sum(1, keepdims=True) + 5)
    return n, p


def hmm(r, warm=START):
    """Three Gaussian volatility states. EM only on warmup, then forward filtering."""
    x = r[1:warm+1]
    scale = max(x.std(), 1e-6)
    var = scale**2 * np.array([.25, 1., 4.])
    a = .85 * np.eye(3) + .05
    init = np.ones(3) / 3

    def emission(y):
        return np.exp(-.5 * (y[:, None]**2 / var).clip(0, 100)) / np.sqrt(var)

    def forward(b):
        f = np.empty_like(b)
        prev = init
        for i, row in enumerate(b):
            tmp = (prev @ a) * row
            prev = f[i] = tmp / tmp.sum()
        return f

    for _ in range(12):
        b = emission(x)
        f = forward(b)
        g = f.copy()
        pairs = np.ones((3, 3)) * .2
        for i in range(len(x)-2, -1, -1):
            joint = f[i, :, None] * a
            joint *= g[i+1] / joint.sum(0)
            pairs += joint
            g[i] = joint.sum(1)
        var = np.maximum(g.T @ (x*x) / g.sum(0), scale**2 * .04)
        a = pairs / pairs.sum(1, keepdims=True)
    return forward(emission(r[1:]))[:, np.argsort(var)]


def features(df):
    c = df.c
    r = np.log(c).diff()
    vol = r.rolling(60).std().clip(lower=1e-6)
    z = ((r - r.rolling(60).mean().shift()) / vol.shift()).to_numpy()
    s = states(z)
    reg = np.vstack([np.full(3, np.nan), hmm(r.to_numpy())])
    tech = np.column_stack([*(np.log(c/c.shift(k))/vol/k**.5 for k in (1,3,5,10,20,60)),
                            r.rolling(10).std()/vol, (c/c.rolling(60).max()-1)/vol,
                            np.log(df.v / df.v.rolling(20).mean()), (df.h-df.l)/c/vol])
    ret = r.to_numpy()
    return (s, reg, np.clip(tech, -8, 8), vol.to_numpy(), ret,
            matches(ret, FIRST), volatility(ret, START, STEP))


def targets(c, vol, h):
    # The final h targets never enter training, scoring or ensemble updates.
    f = np.full(len(c), np.nan)
    f[:-h] = np.log(c[h:] / c[:-h])
    band = .35 * vol * np.sqrt(h)
    y = np.full(len(c), -1)
    ok = np.isfinite(f + band)
    y[ok] = 1 + (f[ok] > band[ok]).astype(int) - (f[ok] < -band[ok]).astype(int)
    return f, y, band


def conditional(keys, y, h, prior, strength, window=756):
    """Trailing conditional counts by origin. At t the last eligible origin is t-h."""
    counts = np.zeros((int(keys.max())+1, 3))
    n = np.zeros_like(prior)
    for t in range(START+h, len(keys)):
        j = t-h
        counts[keys[j], y[j]] += 1
        if j-window >= START:
            counts[keys[j-window], y[j-window]] -= 1
        n[t] = counts[keys[t]]
    support = n.sum(1, keepdims=True)
    return (n + strength * prior) / (support + strength), support[:, 0]


def ml(tech, full, y, h, base):
    """Fixed hyperparameters. Refit on a deterministic clock with an extra gap."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.preprocessing import StandardScaler
    out = [base.copy() for _ in range(3)]
    for t in range(FIRST, len(y), STEP):
        a = slice(START+60, t-h)
        b = slice(t, t+STEP)
        if len(np.unique(y[a])) < 3:
            continue
        for k, x in enumerate([tech, full, full]):
            if k < 2:
                scale = StandardScaler().fit(x[a])
                model = LogisticRegression(C=.012, max_iter=300)
                p = model.fit(scale.transform(x[a]), y[a]).predict_proba(scale.transform(x[b]))
            else:
                model = HistGradientBoostingClassifier(learning_rate=.055, max_iter=22,
                         max_leaf_nodes=5, min_samples_leaf=55, l2_regularization=8,
                         early_stopping=False, random_state=17)
                p = model.fit(x[a], y[a]).predict_proba(x[b])
            out[k][b] = p
    return out


def combine(pred, y, h, anchor=None, overlap=False):
    """Use only previously matured forecasts. Shrink recent loss weights toward equal.

    anchor: the 15% floor goes to this model (the base rate) instead of being spread evenly, so a
    blend that keeps losing falls back toward trailing frequencies. overlap: divide the loss sums by h,
    because h-day labels overlap and 252 rows hold only about 252/h independent outcomes."""
    p = np.stack(pred, axis=1)
    loss = np.zeros(p.shape[:2])
    ix = np.arange(FIRST, len(y)-h)
    loss[ix+h] = -np.log(p[ix, :, y[ix]].clip(1e-10))
    cum = loss.cumsum(0)
    cum[252:] -= cum[:-252].copy()
    w = np.exp(-(.12/h if overlap else .12)*(cum - cum.min(1, keepdims=True)))
    w = .85*w/w.sum(1, keepdims=True)
    if anchor is None:
        w += .15/len(pred)
    else:
        w[:, anchor] += .15
    return (w[:, :, None] * p).sum(1), w


def predict(df, x, h):
    s, reg, tech, vol, ret, match, sig = x
    c = df.c.to_numpy()
    f, y, band = targets(c, vol, h)
    base, _ = conditional(s*0, y, h, np.ones((len(s),3))/3, 3)
    p, n = conditional(s, y, h, base, 35)
    k = s + 5*np.roll(s, 1)
    p2, _ = conditional(k, y, h, p, 22)
    p3, count = conditional(k + 25*np.roll(s, 2), y, h, p2, 14)
    pr, _ = conditional(s + 5*reg.argmax(1), y, h, p, 35)
    full = np.column_stack([tech, reg, p, p2, p3, pr, np.eye(5)[s]])
    simple, hybrid, boost = ml(tech, full, y, h, base)
    old, _ = combine([base,p,p3,pr,simple,hybrid,boost], y, h)
    knn, dtw = [analogue_prob(ix, y, base, FIRST) for ix in match]
    garch, egarch = vol_models(sig,ret,vol,y,h,base,START,FIRST,STEP)
    extra, w = combine([knn,dtw,garch,egarch],y,h)
    # v3: the final blend weighs base, v1 and the new models on matured losses, anchored on base.
    mix, blend = combine([base,old,extra],y,h,anchor=0,overlap=True)
    trend = np.eye(3)[np.nan_to_num(np.sign(tech[:,0])).astype(int)+1]
    pred = np.stack([base,.8*base+.2*trend,.8*base+.2*trend[:,::-1],p,p3,pr,simple,hybrid,boost,old,knn,dtw,garch,egarch,mix],1)
    if not (np.isfinite(pred[FIRST:]).all() and np.allclose(pred[FIRST:].sum(2),1)):
        raise ValueError('invalid probabilities')
    return pred, f, y, band, n, count, w, blend


def report(y, p, ix, h):
    if not len(ix):
        return None
    t, probs = y[ix], p[ix]
    brier = ((probs-np.eye(3)[t, None])**2).sum(2)
    hit = (probs.argmax(2)==t[:, None]).mean(0)
    log = -np.log(probs[np.arange(len(t)), :, t].clip(1e-10)).mean(0)
    skill = brier[:,0]-brier[:,-1]
    nw = newey_west_t(skill, max(5, 2*h)) if len(ix)>=60 else None
    delta = brier[:,9]-brier[:,-1]
    vs_old = newey_west_t(delta, max(5,2*h)) if len(ix)>=60 else None
    return dict(tOld=vs_old,pOld=p_two_sided(vs_old),n=len(ix), hit=hit.tolist(), brier=brier.mean(0).tolist(),
                log=log.tolist(), t=nw, p=p_two_sided(nw))


def summarize(df, h, x, dates, market, calendar):
    pred, f, y, band, n, count, w, blend = predict(df, x, h)
    i = np.arange(FIRST, len(df)-h)
    pre = i[dates[i+h] < SPLIT]
    test = i[dates[i] >= SPLIT]
    # Calibration by up-probability bucket. Bins display actual frequencies and sample sizes.
    up = pred[test,-1,2]
    bins = []
    for k in range(10):
        ids = test[np.minimum((10*up).astype(int),9)==k]
        if len(ids):
            bins.append([k,len(ids),pred[ids,-1,2].mean(),(y[ids]==2).mean()])
    s = x[0]
    ids = np.arange(max(START, len(s)-h-756),len(s)-h)
    sample = np.expm1(f[ids[s[ids]==s[-1]]])
    quant = None if len(sample)<20 else [sample.mean(),*np.quantile(sample,[.05,.5,.95])]
    p = pred[-1,-1]
    last = [[dates[j], *pred[j,-1], int(y[j])] for j in i[-20:]]
    # Per-row Brier of every model on the test rows, for the pooled cross-stock test (not published).
    pool = (test, ((pred[test]-np.eye(3)[y[test], None])**2).sum(2).astype(np.float32))
    examples = []
    for idx in x[5][:,-1]:
        payoffs = np.expm1(f[idx])
        examples.append(dict(n=len(idx),mean=payoffs.mean(),median=np.median(payoffs),
                             up=(y[idx]==2).mean(),first=[[dates[j],dates[j+h],np.expm1(f[j])] for j in idx[:5]]))
    return dict(h=h, neighbours=examples, scenario=scenario(df,dates,test,pred[:,-1],h,market=='BIST',calendar),
                forecasts=pred[-1].tolist(), score=50+50*(p[2]-p[0]),
                support=int(n[-1]), triples=int(count[-1]), band=band[-1],
                distribution=quant, weights=w[-1].tolist(), blend=blend[-1].tolist(), bins=bins, recent=last,
                pre=report(y,pred,pre,h), test=report(y,pred,test,h),
                first=dates[test[0]] if len(test) else None, last=dates[test[-1]] if len(test) else None,
                _pool=(dates[pool[0]].tolist(), pool[1]))


def analyze(df, market, source, calendar):
    if len(df)<FIRST+120:
        raise ValueError('insufficient history')
    dates = df.index.strftime('%Y-%m-%d').to_numpy()
    x = features(df)
    s, reg = x[:2]
    cnt, mat = transition(s[max(61,len(s)-757):])
    return dict(market=market, source=source, date=dates[-1], start=dates[0], rows=len(df),
                sigma=x[6][-1].tolist(),state=int(s[-1]), regime=reg[-1].tolist(), counts=cnt.tolist(), matrix=mat.tolist(),
                bars=[[d,*v] for d,v in zip(dates[-90:],df[['o','h','l','c']].values[-90:])],
                simulation=simulate(s[-757:],df.c.to_numpy()[-757:],mat),
                horizons=[summarize(df,h,x,dates,market,calendar) for h in HORIZONS])


def pooled(acc, h, minimum=60):
    """Cross-stock test for one market and horizon. acc: {date: [sum of per-model Brier, stocks]}.
    Each date's losses are averaged over the stocks that have a test row that day; the date series of
    base minus model (and v1 minus final) differences gets a Newey-West t with max(5, 2h) lags.
    Each date weighs the same in the reported Brier and in the test, so the shown gap and t agree;
    overlapping labels and the shared dates are what the lags absorb."""
    days = sorted(acc)
    if not days:
        return None
    mean = np.array([acc[d][0] / acc[d][1] for d in days])
    stocks = np.array([acc[d][1] for d in days])
    tests = []
    for k in range(mean.shape[1]):
        t = newey_west_t((mean[:, 0] - mean[:, k]).tolist(), max(5, 2*h)) if k and len(days) >= minimum else None
        tests.append(t)
    vs_old = newey_west_t((mean[:, 9] - mean[:, -1]).tolist(), max(5, 2*h)) if len(days) >= minimum else None
    return dict(h=h, days=len(days), first=days[0], last=days[-1], stocks=int(stocks.max()), rows=int(stocks.sum()),
                brier=mean.mean(0).tolist(), t=tests, p=[p_two_sided(t) for t in tests],
                tOld=vs_old, pOld=p_two_sided(vs_old))


def adjust_pooled(markets):
    """BH across markets and horizons: the primary family is final vs base (one test per market and
    horizon); final vs v1 is a second family; every component vs base is a third, exploratory one."""
    rows = [r for m in markets.values() for r in m if r]
    for r, q in zip(rows, benjamini_hochberg([r['p'][-1] for r in rows])):
        r['q'] = q
    for r, q in zip(rows, benjamini_hochberg([r['pOld'] for r in rows])):
        r['qOld'] = q
    cells = [(r, k) for r in rows for k in range(1, len(r['p']) - 1)]
    for r in rows:
        r['qModels'] = [None] * len(r['p'])
    for (r, k), q in zip(cells, benjamini_hochberg([r['p'][k] for r, k in cells])):
        r['qModels'][k] = q


def adjust_tests(companies):
    items = [h['test'] for c in companies.values() for h in c['horizons'] if h['test']]
    for row,q in zip(items,benjamini_hochberg([r['p'] for r in items])):
        row['q'] = q
    for row,q in zip(items,benjamini_hochberg([r['pOld'] for r in items])):
        row['qOld'] = q
