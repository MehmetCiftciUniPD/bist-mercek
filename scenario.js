// Scenario engine: historical sensitivities of weekly returns to market and currency moves.
// Ordinary least squares with an intercept; a scenario's estimated move is the slopes times the
// shocks (the intercept, a weekly drift, is left out) with a standard error from the coefficient
// covariance. It describes how returns moved together in the past; it is not a forecast.
(function (root) {
  'use strict';

  function solve(A, b) {             // Gaussian elimination with partial pivoting; null if singular
    const n = A.length, M = A.map((r, i) => [...r, b[i]]);
    for (let c = 0; c < n; c++) {
      let p = c;
      for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
      if (Math.abs(M[p][c]) < 1e-12) return null;
      [M[c], M[p]] = [M[p], M[c]];
      for (let r = 0; r < n; r++) {
        if (r === c) continue;
        const f = M[r][c] / M[c][c];
        for (let k = c; k <= n; k++) M[r][k] -= f * M[c][k];
      }
    }
    return M.map((r, i) => r[n] / r[i]);
  }

  function inverse(A) {
    const n = A.length, cols = [];
    for (let j = 0; j < n; j++) {
      const e = Array.from({ length: n }, (_, i) => (i === j ? 1 : 0));
      const x = solve(A, e);
      if (!x) return null;
      cols.push(x);
    }
    return A.map((_, i) => cols.map(c => c[i]));
  }

  // y: array of returns; X: array of regressor rows (no intercept column). Rows with a missing value are dropped.
  function ols(y, X) {
    const rows = [];
    y.forEach((v, t) => { if (Number.isFinite(v) && X[t] && X[t].every(Number.isFinite)) rows.push([1, ...X[t], v]); });
    const k = rows.length ? rows[0].length - 1 : 0, n = rows.length;
    if (n < k + 10) return null;
    const XtX = Array.from({ length: k }, (_, i) => Array.from({ length: k }, (_, j) => rows.reduce((s, r) => s + r[i] * r[j], 0)));
    const Xty = Array.from({ length: k }, (_, i) => rows.reduce((s, r) => s + r[i] * r[k], 0));
    const inv = inverse(XtX);
    if (!inv) return null;
    const beta = inv.map(r => r.reduce((s, v, j) => s + v * Xty[j], 0));
    const resid = rows.map(r => r[k] - r.slice(0, k).reduce((s, v, j) => s + v * beta[j], 0));
    const sse = resid.reduce((s, e) => s + e * e, 0), mean = rows.reduce((s, r) => s + r[k], 0) / n;
    const sst = rows.reduce((s, r) => s + (r[k] - mean) ** 2, 0);
    const s2 = sse / (n - k);
    const cov = inv.map(r => r.map(v => v * s2));
    return { beta, se: cov.map((r, i) => Math.sqrt(r[i])), cov, r2: sst > 0 ? 1 - sse / sst : null, n, residSd: Math.sqrt(s2) };
  }

  // Estimated move for shocks (same order as the regressors), with its standard error.
  function scenario(fit, shocks) {
    if (!fit) return null;
    const v = [0, ...shocks];
    const move = v.reduce((s, x, i) => s + x * fit.beta[i], 0);
    const varM = v.reduce((s, x, i) => s + x * v.reduce((t, y, j) => t + fit.cov[i][j] * y, 0), 0);
    return { move, se: Math.sqrt(Math.max(varM, 0)) };
  }

  const api = { ols, scenario, solve, inverse };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Scenario = api;
})(typeof window !== 'undefined' ? window : globalThis);
