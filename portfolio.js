// Portfolio engine: a transaction ledger for BIST and US shares, kept only in the browser.
// Pure functions, no DOM; tested in tests/frontend/portfolio.test.cjs.
//
// Transaction: { date: 'YYYY-MM-DD', market: 'BIST' | 'US', code, type, qty, price, fee }
//   type: 'buy' | 'sell'  qty shares at price (share currency), fee in share currency
//         'dividend'      cash received: qty = 1, price = amount (share currency)
//         'deposit' | 'withdraw'  external cash flow: qty = 1, price = amount, code = currency ('TRY' | 'USD')
// Share currency: BIST -> TRY, US -> USD. Cash is kept per currency. A buy larger than the cash
// balance is funded by an implicit deposit of the shortfall (counted as an external flow, flagged).
(function (root) {
  'use strict';
  const TYPES = ['buy', 'sell', 'dividend', 'deposit', 'withdraw'];
  const CCY = { BIST: 'TRY', US: 'USD' };
  const day = iso => Math.round(Date.parse(iso + 'T00:00:00Z') / 864e5);
  const key = t => `${t.market}:${t.code}`;

  function validate(t) {
    const e = [];
    if (!t || typeof t !== 'object') return ['kayıt geçersiz'];
    if (!/^\d{4}-\d{2}-\d{2}$/.test(t.date || '') || !Number.isFinite(day(t.date))) e.push('tarih YYYY-AA-GG olmalı');
    if (!TYPES.includes(t.type)) e.push('işlem türü geçersiz');
    if (t.type === 'deposit' || t.type === 'withdraw') {
      if (!['TRY', 'USD'].includes(t.code)) e.push('nakit için para birimi TRY ya da USD olmalı');
    } else {
      if (!CCY[t.market]) e.push('piyasa BIST ya da US olmalı');
      if (!/^[A-Z0-9.\-]{1,12}$/.test(t.code || '')) e.push('kod geçersiz');
    }
    if (!(Number.isFinite(t.qty) && t.qty > 0)) e.push('adet pozitif olmalı');
    if (!(Number.isFinite(t.price) && t.price >= 0)) e.push('fiyat/tutar sıfır ya da pozitif olmalı');
    if (t.fee != null && !(Number.isFinite(t.fee) && t.fee >= 0)) e.push('komisyon sıfır ya da pozitif olmalı');
    return e;
  }

  const sortTx = txs => txs.map((t, i) => [t, i]).sort((a, b) => a[0].date.localeCompare(b[0].date) || a[1] - b[1]).map(x => x[0]);

  // Replay transactions up to and including `until` (day number; default all). FIFO lots.
  function ledger(txs, until = Infinity) {
    const pos = {}, cash = { TRY: 0, USD: 0 }, realized = { TRY: 0, USD: 0 }, dividends = { TRY: 0, USD: 0 }, fees = { TRY: 0, USD: 0 };
    const flows = [], errors = [];
    for (const t of sortTx(txs)) {
      const d = day(t.date);
      if (d > until) break;
      const fee = t.fee || 0;
      if (t.type === 'deposit' || t.type === 'withdraw') {
        const amt = t.qty * t.price * (t.type === 'deposit' ? 1 : -1);
        cash[t.code] += amt; flows.push({ day: d, ccy: t.code, amount: amt, implicit: false });
        continue;
      }
      const ccy = CCY[t.market], k = key(t);
      const p = pos[k] || (pos[k] = { market: t.market, code: t.code, ccy, qty: 0, lots: [] });
      if (t.type === 'buy') {
        const cost = t.qty * t.price + fee;
        if (cash[ccy] < cost) { const need = cost - Math.max(cash[ccy], 0); cash[ccy] += need; flows.push({ day: d, ccy, amount: need, implicit: true }); }
        cash[ccy] -= cost; fees[ccy] += fee;
        p.lots.push({ day: d, qty: t.qty, unit: (t.qty * t.price + fee) / t.qty });
        p.qty += t.qty;
      } else if (t.type === 'sell') {
        if (t.qty > p.qty + 1e-9) { errors.push(`${t.date} ${t.code}: elde ${p.qty} adet varken ${t.qty} satılamaz`); continue; }
        let left = t.qty, basis = 0;
        while (left > 1e-12) {
          const lot = p.lots[0], take = Math.min(lot.qty, left);
          basis += take * lot.unit; lot.qty -= take; left -= take;
          if (lot.qty <= 1e-12) p.lots.shift();
        }
        const proceeds = t.qty * t.price - fee;
        realized[ccy] += proceeds - basis; cash[ccy] += proceeds; fees[ccy] += fee;
        p.qty -= t.qty;
      } else if (t.type === 'dividend') {
        const amt = t.qty * t.price; dividends[ccy] += amt; cash[ccy] += amt;
      }
    }
    for (const p of Object.values(pos)) p.cost = p.lots.reduce((s, l) => s + l.qty * l.unit, 0);
    return { positions: pos, cash, realized, dividends, fees, flows, errors };
  }

  // Value in TRY and USD. priceAt(key, day) -> close in share currency or null; fxAt(day) -> TRY per USD or null.
  // eurAt(day) -> TRY per EUR (optional): adds the euro value; without a rate EUR is null, never estimated.
  // A position without a price makes the value null (never zero).
  function value(state, d, priceAt, fxAt, eurAt) {
    const fx = fxAt(d);
    if (!Number.isFinite(fx)) return null;
    let tryV = state.cash.TRY, usdV = state.cash.USD, missing = [];
    const byPos = {};
    for (const [k, p] of Object.entries(state.positions)) {
      if (p.qty <= 1e-12) continue;
      const px = priceAt(k, d);
      if (!Number.isFinite(px)) { missing.push(k); continue; }
      const v = p.qty * px;
      byPos[k] = { native: v, TRY: p.ccy === 'TRY' ? v : v * fx, USD: p.ccy === 'USD' ? v : v / fx };
      if (p.ccy === 'TRY') tryV += v; else usdV += v;
    }
    if (missing.length) return { missing };
    const eur = eurAt ? eurAt(d) : null, TRY = tryV + usdV * fx;
    return { TRY, USD: usdV + tryV / fx, EUR: Number.isFinite(eur) && eur > 0 ? TRY / eur : null, byPos, fx };
  }

  // Weekly value series on `days` (ascending day numbers) with external flows between points, in TRY, USD
  // and (with eurAt) EUR. A flow is converted at its own day's rate; EUR is null when a rate is missing.
  function series(txs, days, priceAt, fxAt, eurAt) {
    const out = [];
    let prev = -Infinity;
    for (const d of days) {
      const st = ledger(txs, d), v = value(st, d, priceAt, fxAt, eurAt);
      const fx = fxAt(d), eur = eurAt ? eurAt(d) : null;
      const fl = st.flows.filter(f => f.day > prev && f.day <= d);
      const flow = { TRY: 0, USD: 0, EUR: eurAt ? 0 : null };
      for (const f of fl) {
        const fxF = fxAt(f.day) ?? fx;                    // historical rate on the flow's day
        const inTRY = f.ccy === 'TRY' ? f.amount : f.amount * fxF;
        flow.TRY += inTRY;
        flow.USD += f.ccy === 'USD' ? f.amount : f.amount / fxF;
        if (flow.EUR !== null) { const e = eurAt(f.day) ?? eur; flow.EUR = Number.isFinite(e) && e > 0 ? flow.EUR + inTRY / e : null; }
      }
      out.push({ day: d, value: v && !v.missing ? { TRY: v.TRY, USD: v.USD, EUR: v.EUR ?? null } : null, flow, missing: v?.missing || null });
      prev = d;
    }
    return out;
  }

  // Price series are adjusted for splits, bonus issues and most rights issues, so past weeks are in today's share units.
  // A ledger of actual buys (and bonus shares entered as zero-price buys) needs the price as traded: the weekly close
  // times the factor of its week. trd: [[first bar day, factor], ...], measured against the traded closes
  // (price_checks.traded_scale); no list means 1 throughout.
  function tradedFactor(trd, d) {
    let f = 1;
    for (const [from, x] of trd || []) if (from <= d && x > 0) f = x;
    return f;
  }

  // Splits after a position was opened with no zero-price buy (the bonus shares) within `window`
  // days of the split: the share count is probably missing them. Returns [{key, day, ratio}].
  function missingSplits(txs, splitsByKey, window = 45) {
    const out = [];
    for (const [k, spl] of Object.entries(splitsByKey || {})) {
      const own = sortTx(txs).filter(t => key(t) === k);
      for (const [sd, r] of spl || []) {
        const held = ledger(own, sd - 1).positions[k];
        if (!held || held.qty <= 1e-12) continue;
        const bonus = own.some(t => t.type === 'buy' && t.price === 0 && Math.abs(day(t.date) - sd) <= window);
        if (!bonus) out.push({ key: k, day: sd, ratio: r });
      }
    }
    return out;
  }

  // Time-weighted return: chain-linked sub-period returns, flows assumed at the end of each period.
  function twr(s, ccy) {
    let g = 1, n = 0;
    for (let i = 1; i < s.length; i++) {
      const a = s[i - 1].value, b = s[i].value, f = s[i].flow[ccy];
      if (!a || !b || !Number.isFinite(a[ccy]) || !Number.isFinite(b[ccy]) || !Number.isFinite(f)) {
        if (ccy === 'EUR' && a && b) return null;      // a missing euro rate inside the period: no euro return
        continue;
      }
      if (a[ccy] <= 0) continue;
      g *= (b[ccy] - f) / a[ccy]; n++;
    }
    return n ? g - 1 : null;
  }

  // Inflation-adjusted (real) time-weighted return in TL: each week's value and flows are divided by the CPI
  // of that week's month (cpi = {m: ['YYYY-MM'], v: [index]}, monthly averages, so this is an approximation).
  // Only weeks up to the last published CPI month count; a missing month inside the period gives null.
  // Returns { r, from, through } or null.
  function realTwr(s, cpi) {
    if (!cpi?.m?.length) return null;
    const C = Object.fromEntries(cpi.m.map((m, i) => [m, cpi.v[i]]));
    const mon = d => new Date(d * 864e5).toISOString().slice(0, 7);
    const last = cpi.m[cpi.m.length - 1];
    let g = 1, n = 0, from = null, through = null;
    for (let i = 1; i < s.length; i++) {
      const a = s[i - 1], b = s[i];
      if (mon(b.day) > last) break;
      if (!a.value || !b.value || !(a.value.TRY > 0)) continue;
      const ca = C[mon(a.day)], cb = C[mon(b.day)];
      if (!(ca > 0) || !(cb > 0)) return null;
      g *= ((b.value.TRY - b.flow.TRY) / cb) / (a.value.TRY / ca); n++;
      from = from || mon(a.day); through = mon(b.day);
    }
    return n ? { r: g - 1, from, through } : null;
  }

  // Money-weighted return (annual IRR): flows into the portfolio are negative for the investor.
  function xirr(cashflows) {      // [{day, amount}] investor's view: deposits negative, final value positive
    if (cashflows.length < 2 || !cashflows.some(c => c.amount < 0) || !cashflows.some(c => c.amount > 0)) return null;
    const d0 = cashflows[0].day;
    const npv = r => cashflows.reduce((s, c) => s + c.amount / Math.pow(1 + r, (c.day - d0) / 365.25), 0);
    let lo = -0.9999, hi = 10, flo = npv(lo), fhi = npv(hi);
    if (!(Number.isFinite(flo) && Number.isFinite(fhi)) || flo * fhi > 0) return null;
    for (let i = 0; i < 200; i++) {
      const m = (lo + hi) / 2, fm = npv(m);
      if (Math.abs(fm) < 1e-9 || hi - lo < 1e-10) return m;
      if (flo * fm < 0) { hi = m; fhi = fm; } else { lo = m; flo = fm; }
    }
    return (lo + hi) / 2;
  }

  // Historical VaR and expected shortfall of a return sample, as positive losses (e.g. 0.05 = 5%).
  function varES(returns, level = 0.95) {
    const r = returns.filter(Number.isFinite).sort((a, b) => a - b);
    if (r.length < 20) return null;
    const k = Math.max(1, Math.floor(r.length * (1 - level)));
    const tail = r.slice(0, k);
    return { var: -r[k - 1], es: -tail.reduce((s, x) => s + x, 0) / tail.length, n: r.length };
  }

  // Share of portfolio variance from each position: w_i (Σw)_i / (w'Σw).
  function riskContrib(w, cov) {
    const sw = cov.map(row => row.reduce((s, c, j) => s + c * w[j], 0));
    const total = w.reduce((s, x, i) => s + x * sw[i], 0);
    return total > 0 ? w.map((x, i) => x * sw[i] / total) : null;
  }

  const FIELDS = ['date', 'market', 'code', 'type', 'qty', 'price', 'fee'];
  function toCSV(txs) {
    const q = v => (/[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v ?? ''));
    return [FIELDS.join(','), ...sortTx(txs).map(t => FIELDS.map(f => q(t[f])).join(','))].join('\n') + '\n';
  }
  function parseCSV(text) {
    const lines = String(text || '').split(/\r?\n/).filter(l => l.trim());
    if (!lines.length) return { txs: [], errors: ['dosya boş'] };
    const head = lines[0].split(',').map(s => s.trim().toLowerCase());
    if (FIELDS.some(f => !head.includes(f))) return { txs: [], errors: [`başlık şu sütunları içermeli: ${FIELDS.join(', ')}`] };
    const txs = [], errors = [];
    lines.slice(1).forEach((line, i) => {
      const cells = line.split(',').map(s => s.trim().replace(/^"|"$/g, ''));
      const o = Object.fromEntries(head.map((h, j) => [h, cells[j]]));
      const t = { date: o.date, market: (o.market || '').toUpperCase(), code: (o.code || '').toUpperCase(), type: (o.type || '').toLowerCase(),
        qty: Number(o.qty), price: Number(o.price), fee: o.fee === '' || o.fee == null ? 0 : Number(o.fee) };
      const e = validate(t);
      if (e.length) errors.push(`satır ${i + 2}: ${e.join(', ')}`); else txs.push(t);
    });
    return { txs, errors };
  }
  // JSON export carries a schema version so a later format can migrate it.
  const SCHEMA = 1;
  const toJSON = txs => JSON.stringify({ schema: 'mercek.portfolio', version: SCHEMA, transactions: sortTx(txs) }, null, 1);
  function parseJSON(text) {
    let o; try { o = JSON.parse(text); } catch (e) { return { txs: [], errors: ['JSON okunamadı'] }; }
    const list = Array.isArray(o) ? o : o?.schema === 'mercek.portfolio' ? o.transactions : null;
    if (!Array.isArray(list)) return { txs: [], errors: ['Mercek portföy dosyası değil'] };
    const txs = [], errors = [];
    list.forEach((t, i) => { const e = validate(t); if (e.length) errors.push(`kayıt ${i + 1}: ${e.join(', ')}`); else txs.push(t); });
    return { txs, errors };
  }

  const api = { validate, ledger, value, series, tradedFactor, missingSplits, twr, realTwr, xirr, varES, riskContrib, toCSV, parseCSV, toJSON, parseJSON, day, key, CCY, TYPES, SCHEMA };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Portfolio = api;
})(typeof window !== 'undefined' ? window : globalThis);
