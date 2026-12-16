"""Causal shape matches and volatility forecasts for daily completed bars."""
import itertools
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

LENGTH, GAP, WINDOW, K = 20, 40, 756, 100


def dtw(a, b, radius=2):
    """Squared-cost DTW on batches of paths, with a Sakoe-Chiba band."""
    n = a.shape[-1]
    prev = [np.inf] * (n+1)
    prev[0] = 0.
    for i in range(1, n+1):
        curr = [np.inf] * (n+1)
        for j in range(max(1, i-radius), min(n, i+radius)+1):
            best = np.minimum(np.minimum(prev[j],curr[j-1]),prev[j-1])
            curr[j] = best + (a[...,i-1]-b[...,j-1])**2
        prev = curr
    return np.sqrt(prev[n])


def matches(r, first):
    """Compare cumulative log-return paths in units of their own daily RMS.
    Keep the 100 nearest and separately rerank 200 candidates with DTW.
    The gap guarantees even a 20-day payoff ends before the query starts.
    """
    raw = sliding_window_view(r[1:], LENGTH)
    paths = np.zeros((len(r), LENGTH))
    paths[LENGTH:] = raw.cumsum(axis=1)/np.maximum(
        (raw**2).mean(axis=1,keepdims=True)**.5, 1.e-7)
    norms = (paths**2).sum(1)
    out = np.zeros((2,len(r),K),dtype=int)
    for begin in range(first,len(r),64):
        t = np.arange(begin,min(begin+64,len(r)))
        idx = np.arange(max(61,begin-GAP-WINDOW+1),t[-1]-GAP+1)
        dist = norms[t,None]+norms[idx]-2*(paths[t]@paths[idx].T)
        lag = t[:,None]-idx
        dist[(lag<GAP)|(lag>=GAP+WINDOW)] = np.inf
        shortlist = idx[np.argsort(dist,axis=1,kind='stable')[:,:200]]
        out[0,t] = shortlist[:,:K]
        cost = dtw(paths[t,None,:],paths[shortlist])
        order = np.argsort(cost,axis=1,kind='stable')[:,:K]
        out[1,t] = np.take_along_axis(shortlist,order,axis=1)
    return out


def analogue_prob(idx, y, base, first):
    labels = y[idx[first:]]
    if np.any(labels<0):
        raise ValueError('unresolved analogue outcome')
    p = base.copy()
    p[first:] = (np.eye(3)[labels].sum(1)+30*base[first:])/(idx.shape[1]+30)
    return p


def volatility(r, warm=252, step=126):
    """Zero-mean GARCH and EGARCH(1,1) bank. Gaussian QML grid, warmup targeting.
    sigma[t] forecasts t+1 from observations through t. No full-series fitting.
    """
    pars = np.array([(a,b) for a,b in itertools.product((.04,.08,.12,.16),(.74,.82,.88,.92,.95))
                     if a+b<.999])
    a,b = pars.T
    u,v,g = np.array(list(itertools.product((.07,.15,.25),(.85,.94,.98),(-.12,-.06,0,.06)))).T
    target = max(1.e-10,np.mean(r[1:warm+1]**2))
    h = np.full(a.shape,target)
    logh = np.full(u.shape,np.log(target))
    loss_g,loss_e = np.zeros_like(h),np.zeros_like(logh)
    sig = np.full((len(r),2),np.nan)
    for t,ret in enumerate(r[1:],1):
        evar = np.exp(logh)
        loss_g += np.log(h)+ret**2/h
        loss_e += logh+ret**2/evar
        h = (1-a-b)*target + a*ret**2 + b*h
        z = ret/np.sqrt(evar)
        logh = np.clip((1-v)*np.log(target)+v*logh+u*(abs(z)-np.sqrt(2/np.pi))+g*z,-24,0)
        if t>=warm:
            if (t-warm)%step==0:
                ig,ie = loss_g.argmin(),loss_e.argmin()
            sig[t] = np.sqrt(h[ig]), np.exp(logh[ie]*.5)
    return sig


def vol_models(sig, ret, vol, y, h, base, start, first, step):
    """Each conditional variance feeds a small directional logit, never treated as a sign."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    output = []
    for scale in sig.T:
        features = np.clip(np.column_stack([np.log(scale),scale/vol,ret/scale,
                                             np.abs(ret)/scale,ret/vol]),-12,12)
        p = base.copy()
        for t in range(first,len(y),step):
            a,b = slice(start+60,t-h),slice(t,t+step)
            if np.unique(y[a]).size<3:
                continue
            z = StandardScaler().fit(features[a])
            clf = LogisticRegression(C=.012,max_iter=300).fit(z.transform(features[a]),y[a])
            p[b] = clf.predict_proba(z.transform(features[b]))
        output.append(p)
    return output
