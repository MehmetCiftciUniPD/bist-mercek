// Walk-forward (out-of-sample) test of portfolio construction methods.
// At each rebalance date the weights are fitted on the previous `est` weeks only, then held for
// `hold` weeks; weights drift with prices between rebalances. Each rebalance pays `cost` per unit of
// turnover (sum of |Δw|: buys plus sells). Nothing after a rebalance date is used to
// choose its weights. Tested in tests/frontend/walkforward.test.cjs.
(function (root) {
  'use strict';

  // X: T x N weekly returns (finite); fit(Xest) -> { method: weights }. Returns per method the net
  // weekly return series and the average turnover, plus the index of the first out-of-sample week.
  function run(X, fit, { est = 52, hold = 4, cost = 0.002 } = {}) {
    const T = X.length;
    if (T < est + hold) return null;
    const out = {};
    let prev = null;
    for (let t0 = est; t0 < T; t0 += hold) {
      const W = fit(X.slice(t0 - est, t0), t0 - est);      // and where that window starts, for the rate of its weeks
      for (const [m, w] of Object.entries(W)) {
        const o = out[m] || (out[m] = { returns: [], turnover: [], drift: null });
        const from = o.drift || w.map(() => 0);
        const to = w.reduce((s, x, i) => s + Math.abs(x - from[i]), 0);
        o.turnover.push(to);
        let cur = w.slice(), first = true;
        for (let t = t0; t < Math.min(t0 + hold, T); t++) {
          const r = cur.reduce((s, x, i) => s + x * X[t][i], 0);
          o.returns.push(r - (first ? to * cost : 0));
          first = false;
          const grown = cur.map((x, i) => x * (1 + X[t][i])), tot = grown.reduce((a, b) => a + b, 0);
          cur = tot > 0 ? grown.map(x => x / tot) : cur;
        }
        o.drift = cur;
      }
      prev = t0;
    }
    for (const o of Object.values(out)) delete o.drift;
    return { start: est, rebalances: Math.ceil((T - est) / hold), methods: out };
  }

  // Annualised summary of a weekly return series. rf: annual risk-free rate (decimal).
  function stats(r, rf = 0) {
    if (r.length < 8) return null;
    let v = 1, pk = 1, mdd = 0;
    for (const x of r) { v *= 1 + x; pk = Math.max(pk, v); mdd = Math.min(mdd, v / pk - 1); }
    const n = r.length, mean = r.reduce((a, b) => a + b, 0) / n;
    const sd = Math.sqrt(r.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1));
    const ann = Math.pow(v, 52 / n) - 1, vol = sd * Math.sqrt(52);
    return { ann, vol, sharpe: vol > 1e-9 ? (ann - rf) / vol : null, mdd, weeks: n };   // no Sharpe without volatility
  }

  // The result depends on the week of the first rebalance, and that week moves with every new week of
  // data. So the test runs on all `hold` possible schedules (first rebalance 0, 1, … weeks later) and is
  // scored on the weeks they share. A schedule that was already invested by then still pays its first purchase.
  // schedule(X, fit, k, opts): one of them; combine(list, rf): means, with the lowest and highest Sharpe
  // and in how many schedules each method had the best one.
  const MIN_WEEKS = 8;
  const needed = ({ est = 52, hold = 4 } = {}) => est + hold - 1 + MIN_WEEKS;
  function schedule(X, fit, k, { est = 52, hold = 4, cost = 0.002 } = {}) {
    if (X.length < needed({ est, hold })) return null;
    const res = run(X.slice(k), (Xe, from) => fit(Xe, from + k), { est, hold, cost });
    const cut = hold - 1 - k;
    for (const o of Object.values(res.methods)) {
      o.returns = o.returns.slice(cut);
      if (cut) o.returns[0] -= o.turnover[0] * cost;
    }
    return res;
  }
  function combine(list, rf = 0) {
    const mean = a => { const v = a.filter(x => x != null); return v.length ? v.reduce((x, y) => x + y, 0) / v.length : null; };
    const names = Object.keys(list[0].methods), st = {}, out = {};
    for (const m of names) st[m] = list.map(r => stats(r.methods[m].returns, rf));
    for (const m of names) {
      const sh = st[m].map(x => x && x.sharpe).filter(x => x != null);
      const later = list.map(r => r.methods[m].turnover.slice(1)).filter(t => t.length);   // without the first purchase
      out[m] = { sharpeMin: sh.length ? Math.min(...sh) : null, sharpeMax: sh.length ? Math.max(...sh) : null, best: 0,
        turnover: mean(later.map(mean)), weeks: list[0].methods[m].returns.length };
      for (const k of ['ann', 'vol', 'sharpe', 'mdd']) out[m][k] = mean(st[m].map(x => x && x[k]));
    }
    list.forEach((_, i) => {
      const ok = names.filter(m => st[m][i] && st[m][i].sharpe != null);
      if (ok.length) out[ok.reduce((a, b) => (st[b][i].sharpe > st[a][i].sharpe ? b : a))].best++;
    });
    return { schedules: list.length, methods: out };
  }

  // The same summary for fixed weights over the last `weeks` weeks (weekly rebalanced, no cost): what weights chosen with
  // the whole period in view made in the very weeks the test above is scored on, by the same formula.
  const fixed = (X, w, weeks, rf = 0) => stats(X.slice(-weeks).map(row => row.reduce((s, x, i) => s + x * w[i], 0)), rf);

  // The average yearly rate (decimal) of the weeks `idx`, from weekly percentages; null when none of them has one.
  const meanRate = (w, idx) => { const v = (w ? idx.map(t => w[t]) : []).filter(Number.isFinite); return v.length ? v.reduce((a, b) => a + b, 0) / v.length / 100 : null; };

  const api = { meanRate, run, stats, schedule, combine, needed, fixed };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.WalkForward = api;
})(typeof window !== 'undefined' ? window : globalThis);
