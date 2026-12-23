// Walk-forward (out-of-sample) test of portfolio construction methods.
// At each rebalance date the weights are fitted on the previous `est` weeks only, then held for
// `hold` weeks; weights drift with prices between rebalances. Each rebalance pays `cost` per unit of
// one-way turnover (sum of |Δw|, i.e. buys plus sells). Nothing after a rebalance date is used to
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
      const W = fit(X.slice(t0 - est, t0));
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

  const api = { run, stats };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.WalkForward = api;
})(typeof window !== 'undefined' ? window : globalThis);
