// Smart money chart (the file's Smart money tab): daily candles with the zones research/smc.py read from the last
// year. Drawn as SVG at the pane's own width, so its text keeps its size on every screen (a fixed 720-unit drawing
// scaled to a 360 px phone put 10 px labels at 5 px). On a narrow pane it shows the last six months.
// Order blocks are solid boxes, fair value gaps hatched ones, so the two never read as one block; a zone the price
// has come back to (tested) is paler. Premium / discount shading starts where the swing range starts, not at the
// left edge of the year. Liquidity is violet, structure breaks green / red with a halo behind their labels.
(function (root) {
  'use strict';
  const DAY = 864e5;

  // About `count` round steps between lo and hi (1, 2, 2.5, 5 x 10^k).
  function niceTicks(lo, hi, count) {
    if (!(hi > lo) || !(count > 0)) return [];
    const raw = (hi - lo) / count, mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map(f => f * mag).find(s => s >= raw) || 10 * mag;
    const out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(+v.toFixed(10));
    return out;
  }

  // Index of the first bar of the swing range smc.py reports (the later of its last high and last low is the end;
  // the earlier one is where the range starts). -1 when neither price is found.
  function rangeStart(b, rg) {
    if (!rg) return -1;
    const near = (a, v) => Math.abs(a - v) <= Math.max(1e-9, Math.abs(v) * 1e-6);
    let hi = -1, lo = -1;
    for (let i = b.h.length - 1; i >= 0 && (hi < 0 || lo < 0); i--) {
      if (hi < 0 && near(b.h[i], rg.hi)) hi = i;
      if (lo < 0 && near(b.l[i], rg.lo)) lo = i;
    }
    if (hi < 0 && lo < 0) return -1;
    if (hi < 0 || lo < 0) return Math.max(hi, lo);
    return Math.min(hi, lo);
  }

  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

  // x: smc/<CODE>.json, px: price for the tag (live or last close). opt: width (CSS px of the pane), fmt (price
  // text), axis (axis text), month (epoch day -> short month label).
  function draw(x, px, opt) {
    opt = opt || {};
    const W = Math.round(Math.max(300, Math.min(1100, opt.width || 720)));
    const narrow = W < 560, H = narrow ? 260 : 320;
    const fmt = opt.fmt || (v => v.toFixed(2)), axis = opt.axis || fmt;
    const month = opt.month || (d => new Date(d * DAY).toISOString().slice(0, 7));
    const span = narrow ? 183 : 366;
    const all = x.bars.d, last = all[all.length - 1];
    let start = all.findIndex(d => d > last - span);
    if (start < 0) start = 0;
    const b = {}; for (const k of ['d', 'o', 'h', 'l', 'c']) b[k] = x.bars[k].slice(start);
    const n = b.d.length, L = 6, R = 60, T = 12, B = 24, PW = W - L - R, PH = H - T - B, cw = PW / n;
    const Z = x.zones, first = b.d[0];

    let hi = Math.max(...b.h), lo = Math.min(...b.l);
    const zs = [...Z.demand, ...Z.supply, ...Z.fvgUp, ...Z.fvgDown];
    for (const z of zs) { if (z.top < hi * 1.25) hi = Math.max(hi, z.top); if (z.bot > lo * 0.75) lo = Math.min(lo, z.bot); }
    for (const q of [...Z.liqAbove, ...Z.liqBelow]) if (q.level < hi * 1.25 && q.level > lo * 0.75) { hi = Math.max(hi, q.level); lo = Math.min(lo, q.level); }
    const pad = (hi - lo) * 0.05; hi += pad; lo -= pad;
    const y = v => T + (hi - v) / (hi - lo) * PH, xi = i => L + (i + 0.5) * cw;
    const idx = d => { if (d < first) return 0; const k = b.d.findIndex(v => v >= d); return k < 0 ? n - 1 : k; };
    const right = L + PW, r1 = v => Math.round(v * 10) / 10;
    let g = '', top = '';

    // Grid and price axis: round levels; a level whose text would touch the price tag is left out.
    const pxIn = px != null && px <= hi && px >= lo;
    for (const v of niceTicks(lo, hi, narrow ? 5 : 8)) {
      const yy = y(v);
      if (yy < T + 4 || yy > T + PH - 2) continue;
      g += `<line class="grid" x1="${L}" x2="${right}" y1="${r1(yy)}" y2="${r1(yy)}"></line>`;
      if (!(pxIn && Math.abs(yy - y(px)) < 13)) top += `<text class="ax" x="${right + 6}" y="${r1(yy + 3.5)}">${esc(axis(v))}</text>`;
    }
    // Months along the bottom, as many as fit.
    const starts = [];
    for (let i = 1; i < n; i++) if (new Date(b.d[i] * DAY).getUTCMonth() !== new Date(b.d[i - 1] * DAY).getUTCMonth()) starts.push(i);
    const every = Math.max(1, Math.ceil(starts.length / Math.max(2, Math.floor(PW / 80))));
    starts.forEach((i, k) => {
      if (k % every || xi(i) < L + 22 || xi(i) > right - 22) return;   // a label cut by the edge is left out
      g += `<line class="tick" x1="${r1(xi(i))}" x2="${r1(xi(i))}" y1="${T + PH}" y2="${T + PH + 4}"></line>`;
      top += `<text class="ax" x="${r1(xi(i))}" y="${H - 6}" text-anchor="middle">${esc(month(b.d[i]))}</text>`;
    });

    // Premium / discount: only over the swing range it was measured on.
    const rg = x.range;
    if (rg) {
      const s = rangeStart(b, rg), x0 = s < 0 ? L : Math.max(L, xi(s) - cw / 2);
      const yt = y(Math.min(rg.hi, hi)), ye = y(rg.eq), yb = y(Math.max(rg.lo, lo));
      g += `<rect class="pd-prem" x="${r1(x0)}" width="${r1(right - x0)}" y="${r1(yt)}" height="${r1(Math.max(0, ye - yt))}"></rect>`
        + `<rect class="pd-disc" x="${r1(x0)}" width="${r1(right - x0)}" y="${r1(ye)}" height="${r1(Math.max(0, yb - ye))}"></rect>`
        + `<line class="eq" x1="${r1(x0)}" x2="${right}" y1="${r1(ye)}" y2="${r1(ye)}"></line>`;
      // Names just left of where the shading starts (inside it when the range starts near the left edge).
      const out = x0 - L > 64, lx = r1(out ? x0 - 4 : x0 + 4), anchor = out ? ' text-anchor="end"' : '';
      top += `<text class="lab pd" x="${lx}" y="${r1(yt + 11)}"${anchor}>Premium</text>`
        + `<text class="lab pd" x="${lx}" y="${r1(yb - 4)}"${anchor}>İndirim</text>`;
    }

    // Zones: order blocks solid, value gaps hatched; tested zones paler. Each box carries a short name at its start.
    const zone = (z, kind, dir) => {
      const i = idx(z.d), x0 = Math.max(L, xi(i) - cw / 2), yt = y(Math.min(z.top, hi)), yb = y(Math.max(z.bot, lo));
      if (z.top < lo || z.bot > hi) return;
      const h = Math.max(2, yb - yt), cls = `${kind} ${dir === 1 ? 'up' : 'dn'}${z.tested ? ' tested' : ''}`;
      g += `<rect class="${cls}" x="${r1(x0)}" width="${r1(right - x0)}" y="${r1(yt)}" height="${r1(h)}"></rect>`;
      // Its name at its start: inside a box tall enough, otherwise just below (demand) or above (supply) it, away from the candles.
      const name = kind === 'ob' ? 'OB' : 'FVG', nearEnd = right - x0 < 40;
      const ly = h >= 12 ? yt + Math.min(h, 22) / 2 + 3.5 : dir === 1 ? yb + 11 : yt - 3;
      top += `<text class="lab zn ${dir === 1 ? 'up' : 'dn'}" x="${r1(nearEnd ? right - 4 : x0 + 4)}" y="${r1(ly)}"${nearEnd ? ' text-anchor="end"' : ''}>${name}</text>`;
    };
    for (const z of Z.fvgUp) zone(z, 'fvg', 1);
    for (const z of Z.fvgDown) zone(z, 'fvg', -1);
    for (const z of Z.demand) zone(z, 'ob', 1);
    for (const z of Z.supply) zone(z, 'ob', -1);

    // Candles (rect bodies, line wicks).
    for (let i = 0; i < n; i++) {
      const up = b.c[i] >= b.o[i], c = up ? 'up' : 'dn', yo = y(b.o[i]), yc = y(b.c[i]), xx = r1(xi(i));
      g += `<line class="wick ${c}" x1="${xx}" x2="${xx}" y1="${r1(y(b.h[i]))}" y2="${r1(y(b.l[i]))}"></line>`
        + `<rect class="body ${c}" x="${r1(xi(i) - Math.max(0.5, cw * 0.35))}" width="${r1(Math.max(1, cw * 0.7))}" y="${r1(Math.min(yo, yc))}" height="${r1(Math.max(1, Math.abs(yc - yo)))}"></rect>`;
    }

    // Liquidity: equal highs / lows still waiting above or below.
    for (const q of [...Z.liqAbove, ...Z.liqBelow]) {
      if (q.level > hi || q.level < lo) continue;
      const x0 = xi(idx(q.from)), yy = y(q.level);
      g += `<line class="liq" x1="${r1(x0)}" x2="${right}" y1="${r1(yy)}" y2="${r1(yy)}"></line>`;
      top += `<text class="lab liqt" x="${r1(Math.min(x0 + 4, right - 70))}" y="${r1(yy + (q.dir === 1 ? -4 : 11))}">${q.dir === 1 ? 'Eşit tepeler' : 'Eşit dipler'}</text>`;
    }

    // Structure breaks: from the broken swing to the closing bar that broke it.
    for (const e of x.events) {
      if (e.d < first || e.level > hi || e.level < lo) continue;
      const x0 = xi(idx(e.from)), x1 = xi(idx(e.d)), yy = y(e.level), c = e.dir === 1 ? 'up' : 'dn';
      g += `<line class="brk ${c}" x1="${r1(x0)}" x2="${r1(x1)}" y1="${r1(yy)}" y2="${r1(yy)}"></line>`;
      top += `<text class="lab brkt ${c}" x="${r1(Math.max(L + 18, (x0 + x1) / 2))}" y="${r1(yy + (e.dir === 1 ? -5 : 12))}" text-anchor="middle">${e.k}</text>`;
    }

    // Price tag on the axis.
    if (pxIn) {
      const yy = y(px);
      top += `<line class="px" x1="${L}" x2="${right}" y1="${r1(yy)}" y2="${r1(yy)}"></line>`
        + `<rect class="pxtag" x="${right + 1}" y="${r1(yy - 8.5)}" width="${R - 2}" height="17" rx="2"></rect>`
        + `<text class="pxt" x="${right + 6}" y="${r1(yy + 4)}">${esc(fmt(px))}</text>`;
    }

    const clip = `smcclip${W}`;
    return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Günlük mum grafiği ve Smart Money bölgeleri, son ${narrow ? 'altı ay' : 'bir yıl'}">`
      + `<defs><clipPath id="${clip}"><rect x="${L}" y="${T}" width="${PW}" height="${PH}"></rect></clipPath>`
      + `<pattern id="smcHatchUp" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="5" class="hatch up"></line></pattern>`
      + `<pattern id="smcHatchDn" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="5" class="hatch dn"></line></pattern></defs>`
      + `<g clip-path="url(#${clip})">${g}</g>${top}</svg>`;
  }

  const api = { draw, niceTicks, rangeStart };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.SmcChart = api;
})(typeof window !== 'undefined' ? window : globalThis);
