// Scenario engine against exact and textbook cases. Run: node tests/frontend/scenario.test.cjs
const assert = require('assert');
require('../../site/static/scenario.js');
const S = globalThis.Scenario || require('../../site/static/scenario.js');
const near = (a, b, tol = 1e-9) => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${a} != ${b}`);

// Exact linear relation: y = 0.001 + 1.2 m - 0.5 f recovers the coefficients, R² = 1, zero error.
const m = [], f = [], y = [];
for (let t = 0; t < 60; t++) { m.push(Math.sin(t) / 20); f.push(Math.cos(3 * t) / 30); y.push(0.001 + 1.2 * m[t] - 0.5 * f[t]); }
let fit = S.ols(y, m.map((v, t) => [v, f[t]]));
near(fit.beta[0], 0.001); near(fit.beta[1], 1.2); near(fit.beta[2], -0.5); near(fit.r2, 1);
let sc = S.scenario(fit, [-0.10, 0.10]);
near(sc.move, 1.2 * -0.10 - 0.5 * 0.10);           // the intercept (drift) is not part of a shock
assert.ok(sc.se < 1e-6);

// Single regressor with noise: slope = cov/var and its standard error match the textbook formulas.
const x = [], z = [];
let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647) - 0.5;
for (let t = 0; t < 200; t++) { x.push(rnd() / 10); z.push(0.8 * x[t] + rnd() / 20); }
fit = S.ols(z, x.map(v => [v]));
const mx = x.reduce((a, b) => a + b) / x.length, mz = z.reduce((a, b) => a + b) / z.length;
const sxx = x.reduce((s, v) => s + (v - mx) ** 2, 0), sxz = x.reduce((s, v, i) => s + (v - mx) * (z[i] - mz), 0);
near(fit.beta[1], sxz / sxx, 1e-9);
const a = mz - fit.beta[1] * mx, sse = z.reduce((s, v, i) => s + (v - a - fit.beta[1] * x[i]) ** 2, 0);
near(fit.se[1], Math.sqrt(sse / (x.length - 2) / sxx), 1e-9);
sc = S.scenario(fit, [0.05]);
near(sc.move, 0.05 * fit.beta[1]); near(sc.se, 0.05 * fit.se[1], 1e-9);

// Missing values drop the row; too few rows or collinear regressors give null, not numbers.
fit = S.ols([0.1, null, 0.2, ...Array(20).fill(0.01)], [[0.1], [0.2], [null], ...Array.from({ length: 20 }, (_, i) => [i / 100])]);
assert.strictEqual(fit.n, 21);
assert.strictEqual(S.ols([1, 2, 3], [[1], [2], [3]]), null);
assert.strictEqual(S.ols(Array(30).fill(0).map((_, i) => i), Array(30).fill(0).map((_, i) => [i, 2 * i])), null);
console.log('scenario tests passed');
