"""Exploratory long/cash scenario, separate from close-to-close labels."""
import numpy as np
import execution


def scenario(df, dates, test, p, h, bist, calendar):
    if not len(test):
        return None
    d = df.index.to_numpy(dtype='datetime64[D]').astype(int)
    cal = np.asarray(calendar)
    c = df.c.to_numpy()
    up, down = execution.limit_locks(c,df.h,df.l)
    if not bist:
        up[:] = down[:] = False
    deals = []
    rejected = delayed = open_count = 0
    free = -1
    for i in test:
        if i < free or p[i,2] < .50 or p[i,2]-p[i,0] < .15:
            continue
        entry = np.searchsorted(cal,d[i])+execution.ENTRY_LAG
        # A separate h-session holding period starts at the fill.
        if entry+h >= len(cal):
            break
        j = execution.buy_at(d,c,up,cal[entry])
        if j is None:
            rejected += 1
            continue
        k, unsold = execution.sell_at(d,c,down,cal[entry+h])
        delayed += int(d[k]>cal[entry+h])
        open_count += int(unsold)
        deals.append((c[k]/c[j],unsold))
        free = len(c) if unsold else k
    net = {name:float(np.prod([gross*(1-cost)**(1 if unsold else 2) for gross,unsold in deals])-1)
           for name,cost in execution.SCENARIOS.items()}
    return dict(trades=len(deals),rejected=rejected,delayed=delayed,unsold=open_count,net=net,
                hold=(c[-1]/c[test[0]+1])*(1-execution.SCENARIOS['base'])**2-1)


def simulate(s, c, mat, h=20, paths=10000):
    """State-conditional empirical rewards, posterior mean transitions held fixed."""
    rng = np.random.default_rng(42)
    r = np.diff(np.log(c))
    pools = [r[s[1:]==k] for k in range(5)]
    if min(map(len,pools))<10:
        return None
    state = np.full(paths,s[-1])
    cumulative = np.zeros(paths)
    cdf = mat.cumsum(1)
    cdf[:,-1] = 1.
    bands = []
    for _ in range(h):
        state = (rng.random((paths,1))>cdf[state]).sum(1)
        for k, pool in enumerate(pools):
            mask = state==k
            cumulative[mask] += rng.choice(pool, size=mask.sum())
        bands.append(np.quantile(np.expm1(cumulative), [.05,.5,.95]).tolist())
    return bands
