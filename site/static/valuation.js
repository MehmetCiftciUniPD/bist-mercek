// Valuation engine for the stock file (browser) and tests (Node).
// All figures in one purchasing power (real terms): real cash flows, real
// discount rate, real growth. Mixing a nominal rate with real cash flows is
// not possible through this interface.
(function (root) {
  'use strict';

  // Present value of an explicit forecast plus a Gordon terminal value.
  // fcf0: base free cash flow (year 0), growth: real growth in years 1..years,
  // wacc and gTerm: real rates. Returns null when the inputs are not usable.
  function dcf({ fcf0, growth, years = 5, wacc, gTerm, netDebt = 0, minority = 0, shares }) {
    if (![fcf0, growth, wacc, gTerm, shares].every(Number.isFinite) || shares <= 0) return null;
    // A cash flow that is zero or negative today never adds up to a share value, whatever the growth.
    if (fcf0 <= 0) return { error: 'Baz serbest nakit akışı sıfır ya da negatif: bu modelle pay değeri hesaplanamaz. Şirketin olağan bir yılda üreteceği nakdi biliyorsanız ilk kutuya yazın.' };
    if (gTerm >= wacc) return { error: 'Uç büyüme iskonto oranından küçük olmalı.' };
    let pv = 0, cf = fcf0;
    const flows = [];
    for (let t = 1; t <= years; t++) {
      cf *= 1 + growth;
      const d = cf / Math.pow(1 + wacc, t);
      flows.push({ year: t, fcf: cf, pv: d });
      pv += d;
    }
    const terminal = cf * (1 + gTerm) / (wacc - gTerm);
    const pvTerminal = terminal / Math.pow(1 + wacc, years);
    const ev = pv + pvTerminal;
    const equity = ev - netDebt - minority;   // the cash flow is the whole group's; outside owners' part is not the shareholders'
    return { flows, pvExplicit: pv, terminal, pvTerminal, ev, equity, perShare: equity / shares, terminalShare: pvTerminal / ev };
  }

  // Growth over the explicit years that makes the value per share equal to `price`,
  // other inputs held fixed. Bisection on [lo, hi]; null when no root in the range.
  function impliedGrowth(inputs, price, lo = -0.5, hi = 1.0) {
    const f = g => { const v = dcf({ ...inputs, growth: g }); return v && !v.error ? v.perShare - price : NaN; };
    let a = lo, b = hi, fa = f(a), fb = f(b);
    if (!Number.isFinite(fa) || !Number.isFinite(fb) || fa * fb > 0) return null;
    for (let i = 0; i < 100; i++) {
      const m = (a + b) / 2, fm = f(m);
      if (!Number.isFinite(fm)) return null;
      if (Math.abs(fm) < 1e-9 * Math.max(1, price) || b - a < 1e-7) return m;
      if (fa * fm <= 0) { b = m; fb = fm; } else { a = m; fa = fm; }
    }
    return (a + b) / 2;
  }

  // Value per share across discount rates (rows) and terminal growth rates (columns).
  function sensitivity(inputs, waccs, gs) {
    return waccs.map(w => gs.map(g => { const v = dcf({ ...inputs, wacc: w, gTerm: g }); return v && !v.error ? v.perShare : null; }));
  }

  // Justified price-to-book for banks and other financial firms: P/B = (ROE - g) / (r - g).
  function justifiedPB({ roe, g, r, bookPerShare }) {
    if (![roe, g, r, bookPerShare].every(Number.isFinite)) return null;
    if (g >= r) return { error: 'Büyüme özkaynak maliyetinden küçük olmalı.' };
    // ROE below growth: each lira retained earns less than it must grow; the steady-state formula gives a
    // negative multiple, which is not a price.
    if (roe <= g) return { error: 'ÖK kârlılığı uzun vade büyümenin altında: bu varsayımlarla model anlamlı bir değer vermez. Uzun vade büyümeyi kârlılığın altına indirin ya da kârlılığa şirketin olağan bir yılının oranını yazın.' };
    const pb = (roe - g) / (r - g);
    return { pb, perShare: pb * bookPerShare };
  }

  // The lasting ROE at which today's price is the justified one: g + P/B × (r − g).
  function impliedRoe({ price, bookPerShare, r, g }) {
    return [price, bookPerShare, r, g].every(Number.isFinite) && bookPerShare > 0 && price > 0 && r > g ? g + price / bookPerShare * (r - g) : null;
  }

  // Equity of the parent's own shareholders (net income and price are theirs) and the outside owners' part of the total.
  // Without the parent's line the total stands in, unless more than 10% of the profit goes to outside owners; then the
  // parent's part is unknown. Same rule as statement_basis.owners_equity.
  function owners(total, parent, net, group) {
    const known = Number.isFinite(parent), split = Number.isFinite(net) && Number.isFinite(group) && Math.abs(group - net) > 0.1 * Math.abs(net);
    const own = known ? parent : split ? null : total;
    return { own, minority: Number.isFinite(total) && Number.isFinite(own) ? Math.max(0, total - own) : null };
  }

  // Which model fits: a broker's or an insurer's cash flow is mostly its customers' money, so the scorecard's financial
  // companies are valued on their equity even when they report in the industrial format.
  const usesBook = (group, kind) => group !== 'XI_29' || kind === 'financial' || kind === 'bank';

  // A value more than three times the price, or under a third of it, says more about the base year than the share.
  const FAR = 3;
  const far = (value, price) => value > 0 && price > 0 && (value > FAR * price || value * FAR < price);

  // Mean free cash flow of the last `n` year-ends in today's money; null unless every one of them is known.
  // flows: [{ocf, capex, k}] oldest first, k: CPI factor to today. Capex above zero is a net sale: not a usable year.
  function meanCashFlow(flows, n = 3) {
    const last = flows.slice(-n);
    if (last.length < n || !last.every(x => [x.ocf, x.capex, x.k].every(Number.isFinite) && x.capex <= 0)) return null;
    return last.reduce((s, x) => s + (x.ocf + x.capex) * x.k, 0) / n;
  }

  // Cash and the short-term financial investments beside it, the site's one definition of what net debt leaves out
  // (statement_basis.liquid); cash alone where the line was not read, null without cash.
  const liquid = (cash, invested) => (Number.isFinite(cash) ? cash + (Number.isFinite(invested) ? invested : 0) : null);
  const api = { liquid, owners, usesBook, far, meanCashFlow, dcf, impliedGrowth, sensitivity, justifiedPB, impliedRoe };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Valuation = api;
})(typeof window !== 'undefined' ? window : globalThis);
