// Market heat map (Sektörler): area = market value, colour = change over the chosen period, clipped at a stated
// limit. Squarified treemap (Bruls, Huizing, van Wijk 2000): sectors first, then companies inside each sector.
// A company without a market value has no area and is counted, not drawn; a missing change is drawn hatched,
// never as zero.
(function (root) {
  'use strict';
  const fin = x => typeof x === 'number' && Number.isFinite(x);
  // Period key, label, colour clip in percent (the colour is full at ±clip and does not grow beyond it).
  const PERIODS = [['chg', 'Günlük', 5], ['wk', '1 hafta', 10], ['mo', '1 ay', 20], ['ytd', 'Yılbaşı', 60]];

  // Worst aspect ratio of a row of areas laid along a side of length `side`.
  function worst(areas, sum, side) {
    let m = 0;
    for (const a of areas) m = Math.max(m, (side * side * a) / (sum * sum), (sum * sum) / (side * side * a));
    return m;
  }
  // Rectangles for positive values (sorted largest first by the caller) inside x, y, w, h. Same order as `values`.
  function squarify(values, x, y, w, h) {
    const total = values.reduce((a, b) => a + b, 0);
    const out = values.map(() => null);
    if (!(total > 0) || !(w > 0) || !(h > 0)) return out;
    const area = values.map(v => v / total * w * h);
    let i = 0;
    while (i < area.length) {
      const side = Math.min(w, h);
      const row = [area[i]], idx = [i];
      let sum = area[i], bad = worst(row, sum, side), j = i + 1;
      while (j < area.length) {
        const next = worst([...row, area[j]], sum + area[j], side);
        if (next > bad) break;
        row.push(area[j]); idx.push(j); sum += area[j]; bad = next; j++;
      }
      if (w >= h) {   // a column on the left
        const cw = sum / h; let yy = y;
        for (const k of idx) { const hh = area[k] / cw; out[k] = { x, y: yy, w: cw, h: hh }; yy += hh; }
        x += cw; w -= cw;
      } else {        // a row on top
        const rh = sum / w; let xx = x;
        for (const k of idx) { const ww = area[k] / rh; out[k] = { x: xx, y, w: ww, h: rh }; xx += ww; }
        y += rh; h -= rh;
      }
      i = j;
    }
    return out;
  }

  // items: [{ code, sector, mc, chg }]. Returns { sectors: [{ name, mc, x, y, w, h, head }], tiles: [{ ...item, x, y, w, h }],
  // missing: count without a positive market value }. `head` px is kept for the sector's name when the box is big enough.
  function layout(items, W, H, head = 16) {
    const groups = new Map();
    let missing = 0;
    for (const it of items) {
      if (!fin(it.mc) || it.mc <= 0) { missing++; continue; }
      const k = it.sector || 'Diğer';
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(it);
    }
    const secs = [...groups].map(([name, list]) => ({ name, list: list.sort((a, b) => b.mc - a.mc), mc: list.reduce((a, b) => a + b.mc, 0) }))
      .sort((a, b) => b.mc - a.mc);
    const boxes = squarify(secs.map(s => s.mc), 0, 0, W, H);
    const sectors = [], tiles = [];
    secs.forEach((s, i) => {
      const b = boxes[i]; if (!b) return;
      const hd = b.h > head * 3 && b.w > 70 ? head : 0;
      sectors.push({ name: s.name, mc: s.mc, n: s.list.length, ...b, head: hd });
      const r = squarify(s.list.map(x => x.mc), b.x, b.y + hd, b.w, b.h - hd);
      s.list.forEach((it, k) => { if (r[k]) tiles.push({ ...it, ...r[k] }); });
    });
    return { sectors, tiles, missing };
  }

  // Colour strength in [-1, 1] for a change in percent, clipped at ±clip; null when the change is missing.
  function tone(chg, clip) {
    if (!fin(chg)) return null;
    if (!(clip > 0)) return 0;
    return Math.max(-1, Math.min(1, chg / clip));
  }

  // Text alternative for the map: companies up, down and unchanged, those without a change, and the n largest by
  // market value with their change (null stays null; a screen reader hears what the big tiles show).
  function summary(tiles, n = 5) {
    const out = { up: 0, down: 0, flat: 0, none: 0, top: [] };
    for (const t of tiles || []) { if (!fin(t.chg)) out.none++; else if (t.chg > 0) out.up++; else if (t.chg < 0) out.down++; else out.flat++; }
    out.top = (tiles || []).filter(t => fin(t.mc)).sort((a, b) => b.mc - a.mc).slice(0, n).map(t => ({ code: t.code, chg: fin(t.chg) ? t.chg : null }));
    return out;
  }

  const api = { PERIODS, squarify, layout, tone, worst, summary };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.Heatmap = api;
})(typeof window !== 'undefined' ? window : globalThis);
