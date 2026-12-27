// "Karşılaştır" on kripto.html: up to four coins side by side, a chart of their change since a common first day and the
// page's own figures in one table. Closed daily candles only (crypto/<SYM>.json); a missing day breaks the line, it is
// never filled, and a figure without its input stays empty. Nothing here is a score or a ranking.
(function (root) {
  'use strict';
  const MAX = 4, KEY = 'mercek.kriptoCmp', MIN_CORR = 30;
  const has = x => typeof x === 'number' && Number.isFinite(x);
  const DAY = 864e5, num = d => Date.parse(d + 'T00:00:00Z') / DAY;

  // Four places; a coin keeps its place (and colour) until it is taken out.
  function clean(saved, valid) {
    const out = Array(MAX).fill(null), seen = new Set();
    if (Array.isArray(saved)) saved.slice(0, MAX).forEach((s, i) => { if (valid(s) && !seen.has(s)) { out[i] = s; seen.add(s); } });
    return out;
  }
  // → { slots, result: 'added' | 'there' | 'full' }
  function add(slots, sym) {
    if (slots.includes(sym)) return { slots, result: 'there' };
    const i = slots.indexOf(null);
    if (i < 0) return { slots, result: 'full' };
    const next = slots.slice(); next[i] = sym;
    return { slots: next, result: 'added' };
  }
  const remove = (slots, sym) => slots.map(s => (s === sym ? null : s));

  // files: [{ sym, d: [...], c: [...] }]. The window ends on the last day all have and starts `days` days before it, or
  // on the first later day all of them have. → { dates, start, end, asked, late: [syms that shorten it], lines: [{ sym, close, chg }] }
  function align(files, days) {
    const maps = files.map(f => { const m = new Map(); f.d.forEach((d, i) => { if (has(f.c[i]) && f.c[i] > 0) m.set(d, f.c[i]); }); return m; });
    if (!maps.length || maps.some(m => !m.size)) return null;
    const shared = [...maps[0].keys()].filter(d => maps.every(m => m.has(d))).sort();
    if (shared.length < 2) return null;
    const end = shared[shared.length - 1], from = num(end) - days;
    const start = shared.find(d => num(d) >= from);
    if (start === end) return null;
    const dates = [];
    for (let t = num(start); t <= num(end); t++) dates.push(new Date(t * DAY).toISOString().slice(0, 10));
    const late = files.filter((f, i) => { const first = [...maps[i].keys()].sort()[0]; return num(first) > from + 1; }).map(f => f.sym);
    return { dates, start, end, asked: days, late, lines: files.map((f, i) => {
      const close = dates.map(d => maps[i].get(d) ?? null), base = close[0];
      return { sym: f.sym, close, chg: close.map(c => (c === null ? null : c / base - 1)) };
    }) };
  }
  // Deepest fall from an earlier close in the window; null without two closes.
  function maxDrawdown(close) {
    let top = null, dd = 0, n = 0;
    for (const c of close) { if (c === null) continue; n++; if (top === null || c > top) top = c; dd = Math.min(dd, c / top - 1); }
    return n > 1 ? dd : null;
  }
  // Correlation of the daily log returns two coins share (both closes of both days); null under 30 pairs.
  function correlation(a, b) {
    const x = [], y = [];
    for (let i = 1; i < Math.min(a.length, b.length); i++) if ([a[i], a[i - 1], b[i], b[i - 1]].every(has)) { x.push(Math.log(a[i] / a[i - 1])); y.push(Math.log(b[i] / b[i - 1])); }
    const n = x.length;
    if (n < MIN_CORR) return null;
    const mx = x.reduce((s, v) => s + v, 0) / n, my = y.reduce((s, v) => s + v, 0) / n;
    let sxy = 0, sx = 0, sy = 0;
    for (let i = 0; i < n; i++) { const p = x[i] - mx, q = y[i] - my; sxy += p * q; sx += p * p; sy += q * q; }
    return sx > 0 && sy > 0 ? sxy / Math.sqrt(sx * sy) : null;
  }
  // Labels at the line ends, moved apart to at least `gap` and kept between lo and hi.
  function spread(ys, gap, lo, hi) {
    const order = ys.map((y, i) => [y, i]).sort((a, b) => a[0] - b[0]), out = [];
    let prev = -Infinity;
    for (const o of order) { o[0] = Math.max(o[0], prev + gap, lo); prev = o[0]; }
    let next = Infinity;
    for (const o of order.reverse()) { o[0] = Math.min(o[0], next - gap, hi); next = o[0]; out[o[1]] = o[0]; }
    return out;
  }
  // Round steps for the change axis (fractions): the step that gives closest to five lines.
  function ticks(lo, hi) {
    const raw = (hi - lo) / 5, mag = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].map(k => k * mag).reduce((a, b) => (Math.abs(Math.log(b / raw)) < Math.abs(Math.log(a / raw)) ? b : a));
    const out = [];
    for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) out.push(Math.abs(v) < step / 1e6 ? 0 : v);
    return out;
  }
  const GEO = { L: 58, R: 62, T: 12, B: 26 };
  // slotOf: sym → place 0–3 (class k0–k3). W, H: the box in pixels, so text keeps its size on a phone.
  function chart(al, slotOf, W, H) {
    const { L, R, T, B } = GEO, all = al.lines.flatMap(l => l.chg).filter(has);
    let lo = Math.min(0, ...all), hi = Math.max(0, ...all);
    const pad = (hi - lo || .02) * .06; lo -= pad; hi += pad;
    const n = al.dates.length, X = i => L + i / (n - 1) * (W - L - R), Y = v => T + (hi - v) / (hi - lo) * (H - T - B);
    const pc = v => (v > 0 ? '+' : v < 0 ? '−' : '') + '%' + (Math.abs(v) * 100).toLocaleString('tr-TR', { maximumFractionDigits: Math.abs(hi - lo) < .1 ? 1 : 0 });
    let g = '';
    for (const v of ticks(lo, hi)) g += `<line class="${v === 0 ? 'zero' : 'grid'}" x1="${L}" x2="${W - R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}"/><text x="${L - 8}" y="${(Y(v) + 4).toFixed(1)}" text-anchor="end">${pc(v)}</text>`;
    const marks = W < 520 ? 3 : 5;
    for (let k = 0; k < marks; k++) { const i = Math.round(k * (n - 1) / (marks - 1)), d = al.dates[i]; g += `<text x="${X(i).toFixed(1)}" y="${H - 6}" text-anchor="${k === 0 ? 'start' : k === marks - 1 ? 'end' : 'middle'}">${d.slice(8, 10)}.${d.slice(5, 7)}.${d.slice(2, 4)}</text>`; }
    for (const l of al.lines) {
      let p = '', pen = false;
      l.chg.forEach((v, i) => { if (v === null) { pen = false; return; } p += (pen ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1); pen = true; });
      g += `<path class="ln k${slotOf(l.sym)}" d="${p}"/>`;
    }
    const ends = al.lines.map(l => Y(l.chg[n - 1])), at = spread(ends, 15, T + 6, H - B - 2);
    al.lines.forEach((l, i) => { g += `<path class="lead k${slotOf(l.sym)}" d="M${X(n - 1).toFixed(1)} ${ends[i].toFixed(1)}L${W - R + 8} ${at[i].toFixed(1)}"/><text class="lab" x="${W - R + 11}" y="${(at[i] + 4).toFixed(1)}">${l.sym}</text>`; });
    return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${al.lines.map(l => l.sym).join(', ')}: ortak ilk güne göre değişim, ${al.start} – ${al.end}. Son: ${al.lines.map(l => l.sym + ' ' + pc(l.chg[n - 1])).join(', ')}">${g}<line class="cross" y1="${T}" y2="${H - B}" hidden/></svg>`;
  }
  // Day index under the pointer, and the x of a day.
  const indexAt = (px, W, n) => Math.max(0, Math.min(n - 1, Math.round((px - GEO.L) / (W - GEO.L - GEO.R) * (n - 1))));
  const xAt = (i, W, n) => GEO.L + i / (n - 1) * (W - GEO.L - GEO.R);

  const api = { MAX, KEY, clean, add, remove, align, maxDrawdown, correlation, spread, ticks, chart, indexAt, xAt };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.KriptoCompare = api;
})(typeof window !== 'undefined' ? window : globalThis);
