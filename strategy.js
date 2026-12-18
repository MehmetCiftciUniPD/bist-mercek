// Strategy builder engine: rule-based backtests on weekly closes.
// Rules are plain JSON from a fixed vocabulary; nothing the user types is executed as code.
//
// rule = { v: 1, entry: [cond], exit: [cond], stop: 0.15 | null, maxHold: 26 | null }
//   entry: every condition must hold (AND); exit: any condition (OR), or the stop / holding limit.
// cond = { a: operand, op: '>' | '<' | 'crossUp' | 'crossDown', b: operand }
// operand = { k: 'price' } | { k: 'sma' | 'ema' | 'rsi' | 'roc' | 'high' | 'low', n } | { k: 'value', x }
//   roc: % change over n weeks; high / low: % distance from the n-week highest / lowest close.
//
// Execution: a signal at week t's close fills at week t+1's close (no same-bar fills), with a
// per-side cost. Prices are split-adjusted, nominal TL, not adjusted for dividends.
(function (root) {
  'use strict';
  const KINDS = { price: 0, sma: 1, ema: 1, rsi: 1, roc: 1, high: 1, low: 1, value: 0 };
  const OPS = ['>', '<', 'crossUp', 'crossDown'];
  const MAX_N = 104, MAX_CONDS = 6;

  // Validate and normalise a rule object. Returns { ok, rule, errors }.
  function validate(input) {
    const errors = [];
    const r = input && typeof input === 'object' ? input : {};
    const operand = (o, where) => {
      if (!o || typeof o !== 'object' || !(o.k in KINDS)) { errors.push(`${where}: bilinmeyen gösterge`); return null; }
      if (o.k === 'value') {
        const x = Number(o.x);
        if (!Number.isFinite(x) || Math.abs(x) > 1e7) { errors.push(`${where}: sayı geçersiz`); return null; }
        return { k: 'value', x };
      }
      if (KINDS[o.k]) {
        const n = Number(o.n);
        if (!Number.isInteger(n) || n < (o.k === 'rsi' ? 2 : 1) || n > MAX_N) { errors.push(`${where}: dönem 1–${MAX_N} hafta arası tam sayı olmalı`); return null; }
        return { k: o.k, n };
      }
      return { k: o.k };
    };
    const conds = (list, name) => {
      if (!Array.isArray(list)) return [];
      if (list.length > MAX_CONDS) errors.push(`${name}: en fazla ${MAX_CONDS} koşul`);
      return list.slice(0, MAX_CONDS).map((c, i) => {
        const where = `${name} ${i + 1}`;
        if (!c || !OPS.includes(c.op)) { errors.push(`${where}: karşılaştırma geçersiz`); return null; }
        const a = operand(c.a, where), b = operand(c.b, where);
        if (a && b && a.k === 'value' && b.k === 'value') { errors.push(`${where}: iki sabit sayı karşılaştırılamaz`); return null; }
        return a && b ? { a, op: c.op, b } : null;
      }).filter(Boolean);
    };
    const entry = conds(r.entry, 'Giriş'), exit = conds(r.exit, 'Çıkış');
    if (!entry.length) errors.push('En az bir giriş koşulu gerekli.');
    const num = (v, lo, hi, label) => {
      if (v === null || v === undefined || v === '') return null;
      const x = Number(v);
      if (!Number.isFinite(x) || x < lo || x > hi) { errors.push(`${label}: ${lo}–${hi} arası olmalı`); return null; }
      return x;
    };
    const stop = num(r.stop, 0.01, 0.9, 'Zarar durdur');
    const maxHold = num(r.maxHold, 1, 260, 'En uzun tutma');
    if (maxHold !== null && !Number.isInteger(maxHold)) errors.push('En uzun tutma tam hafta olmalı');
    if (!exit.length && stop === null && maxHold === null) errors.push('Bir çıkış koşulu, zarar durdur ya da en uzun tutma gerekli.');
    return { ok: !errors.length, errors, rule: { v: 1, entry, exit, stop, maxHold } };
  }

  // ---- indicators on a close series (null during warm-up or where a close is missing) ----
  function sma(c, n) {
    const out = new Array(c.length).fill(null);
    let sum = 0, cnt = 0;
    for (let i = 0; i < c.length; i++) {
      if (c[i] === null) { sum = 0; cnt = 0; continue; }
      sum += c[i]; cnt++;
      if (cnt > n) { sum -= c[i - n]; cnt = n; }
      if (cnt === n) out[i] = sum / n;
    }
    return out;
  }
  function ema(c, n) {
    const out = new Array(c.length).fill(null), k = 2 / (n + 1);
    let prev = null, seen = 0, seed = 0;
    for (let i = 0; i < c.length; i++) {
      if (c[i] === null) { prev = null; seen = 0; seed = 0; continue; }
      if (prev === null) { seed += c[i]; seen++; if (seen === n) { prev = seed / n; out[i] = prev; } continue; }
      prev = c[i] * k + prev * (1 - k); out[i] = prev;
    }
    return out;
  }
  function rsi(c, n) {   // Wilder's smoothing
    const out = new Array(c.length).fill(null);
    let g = 0, l = 0, cnt = 0;
    for (let i = 1; i < c.length; i++) {
      if (c[i] === null || c[i - 1] === null) { g = 0; l = 0; cnt = 0; continue; }
      const d = c[i] - c[i - 1], up = Math.max(d, 0), dn = Math.max(-d, 0);
      if (cnt < n) { g += up; l += dn; cnt++; if (cnt === n) { g /= n; l /= n; out[i] = l === 0 ? 100 : 100 - 100 / (1 + g / l); } continue; }
      g = (g * (n - 1) + up) / n; l = (l * (n - 1) + dn) / n;
      out[i] = l === 0 ? 100 : 100 - 100 / (1 + g / l);
    }
    return out;
  }
  function roc(c, n) { return c.map((v, i) => i >= n && v !== null && c[i - n] ? (v / c[i - n] - 1) * 100 : null); }
  function extreme(c, n, hi) {
    return c.map((v, i) => {
      if (i < n - 1 || v === null) return null;
      let m = null;
      for (let j = i - n + 1; j <= i; j++) { if (c[j] === null) return null; m = m === null ? c[j] : hi ? Math.max(m, c[j]) : Math.min(m, c[j]); }
      return (v / m - 1) * 100;
    });
  }
  function series(c, o) {
    switch (o.k) {
      case 'price': return c;
      case 'sma': return sma(c, o.n);
      case 'ema': return ema(c, o.n);
      case 'rsi': return rsi(c, o.n);
      case 'roc': return roc(c, o.n);
      case 'high': return extreme(c, o.n, true);
      case 'low': return extreme(c, o.n, false);
      case 'value': return c.map(() => o.x);
    }
    return c.map(() => null);
  }
  function condSeries(c, cond) {
    const a = series(c, cond.a), b = series(c, cond.b);
    return c.map((_, i) => {
      if (a[i] === null || b[i] === null) return null;
      if (cond.op === '>') return a[i] > b[i];
      if (cond.op === '<') return a[i] < b[i];
      if (i === 0 || a[i - 1] === null || b[i - 1] === null) return null;
      if (cond.op === 'crossUp') return a[i - 1] <= b[i - 1] && a[i] > b[i];
      return a[i - 1] >= b[i - 1] && a[i] < b[i];
    });
  }

  // Backtest one close series. d: day numbers, c: closes (null allowed). cost: per side (0.002 = 0.2%).
  // Returns the equity curve from the first week every entry condition can be evaluated.
  function backtest(d, c, rule, cost = 0.002) {
    const close = c.map(v => (typeof v === 'number' && v > 0 ? v : null));
    const en = rule.entry.map(x => condSeries(close, x)), ex = rule.exit.map(x => condSeries(close, x));
    const start = close.findIndex((_, i) => en.every(s => s[i] !== null));
    if (start < 0 || start >= close.length - 2) return null;
    const eq = [1], dates = [d[start]], held = [false], trades = [];
    let inPos = false, pending = en.every(s => s[start] === true) ? 'buy' : null, entryPx = null, entryDay = null, entryI = null, value = 1;
    for (let t = start + 1; t < close.length; t++) {
      const px = close[t], prev = close[t - 1];
      if (inPos && px !== null && prev !== null) value *= px / prev;
      // Fill last week's decision at this week's close.
      if (pending && px !== null) {
        if (pending === 'buy') { value *= 1 - cost; inPos = true; entryPx = px; entryDay = d[t]; entryI = t; }
        else {
          value *= 1 - cost;
          trades.push({ in: entryDay, out: d[t], ret: (px / entryPx) * (1 - cost) * (1 - cost) - 1, weeks: t - entryI, why: pending });
          inPos = false; entryPx = null;
        }
        pending = null;
      }
      eq.push(value); dates.push(d[t]); held.push(inPos);
      if (px === null) continue;
      // Decide at this close for next week.
      if (!inPos) {
        if (en.every(s => s[t] === true)) pending = 'buy';
      } else {
        let why = null;
        if (ex.some(s => s[t] === true)) why = 'sinyal';
        else if (rule.stop !== null && px <= entryPx * (1 - rule.stop)) why = 'zarar durdur';
        else if (rule.maxHold !== null && t - entryI >= rule.maxHold) why = 'süre';
        if (why) pending = why;
      }
    }
    const last = close.length - 1;
    const open = inPos ? { in: entryDay, ret: close[last] / entryPx * (1 - cost) - 1, weeks: last - entryI } : null;
    // Buy and hold over the same window, one buy cost (no sale; marked to market).
    const bh = [1];
    let bv = 1 - cost;
    for (let t = start + 1; t < close.length; t++) { if (close[t] !== null && close[t - 1] !== null) bv *= close[t] / close[t - 1]; bh.push(bv); }
    return { dates, eq, bh, held, trades, open, start: d[start] };
  }

  // Summary statistics of an equity curve over weekly dates (day numbers).
  function stats(dates, eq) {
    if (!eq || eq.length < 3) return null;
    const years = (dates[dates.length - 1] - dates[0]) / 365.25;
    const total = eq[eq.length - 1] / eq[0] - 1;
    const rets = [];
    for (let i = 1; i < eq.length; i++) rets.push(eq[i] / eq[i - 1] - 1);
    const mean = rets.reduce((s, x) => s + x, 0) / rets.length;
    const sd = Math.sqrt(rets.reduce((s, x) => s + (x - mean) ** 2, 0) / (rets.length - 1));
    let peak = eq[0], mdd = 0;
    for (const v of eq) { peak = Math.max(peak, v); mdd = Math.min(mdd, v / peak - 1); }
    return { total, cagr: years > 0 ? Math.pow(1 + total, 1 / years) - 1 : null, vol: sd * Math.sqrt(52), maxDD: mdd, years };
  }

  function tradeStats(trades) {
    if (!trades.length) return { n: 0, win: null, avg: null, weeks: null };
    return {
      n: trades.length,
      win: trades.filter(t => t.ret > 0).length / trades.length,
      avg: trades.reduce((s, t) => s + t.ret, 0) / trades.length,
      weeks: trades.reduce((s, t) => s + t.weeks, 0) / trades.length,
    };
  }

  // Return over [i0, i1] of a curve, as a ratio.
  const span = (eq, i0, i1) => eq[i1] / eq[i0] - 1;

  // Chronological split: the first `share` of the window and the rest, strategy vs buy and hold.
  function split(res, share = 0.7) {
    const n = res.eq.length, cut = Math.floor((n - 1) * share);
    if (cut < 10 || n - 1 - cut < 10) return null;
    return {
      cutDay: res.dates[cut],
      first: { s: span(res.eq, 0, cut), bh: span(res.bh, 0, cut) },
      second: { s: span(res.eq, cut, n - 1), bh: span(res.bh, cut, n - 1) },
    };
  }

  function median(xs) {
    const v = xs.filter(Number.isFinite).sort((a, b) => a - b);
    if (!v.length) return null;
    const m = v.length >> 1;
    return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
  }

  const api = { validate, backtest, stats, tradeStats, split, median, indicators: { sma, ema, rsi, roc, extreme, series }, KINDS, OPS };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Strategy = api;
})(typeof window !== 'undefined' ? window : globalThis);
