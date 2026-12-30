// "Benim ekranım": a saved list screen, kept in this browser only. Version 2 holds the filters, the sector, the column
// view and the sort; version 1 entries ({ name, keys }) from before still restore their filters and nothing else.
(function (root) {
  'use strict';
  const MAX = 8, KEY = 'mercek.screens';
  const str = x => typeof x === 'string' ? x : '';
  const arr = x => Array.isArray(x) ? x.filter(k => typeof k === 'string') : [];

  // The current list setup as a stored screen.
  function snapshot(st) {
    const cols = st.cols && typeof st.cols.preset === 'string' ? { preset: st.cols.preset, ...(Array.isArray(st.cols.custom) ? { custom: arr(st.cols.custom) } : {}) } : null;
    return { v: 2, keys: [...(st.screens || [])].filter(k => typeof k === 'string').sort(), sector: str(st.sector), cols, sort: str(st.sort), dir: st.dir < 0 ? -1 : 1 };
  }
  // A short name from what the screen holds: column view (unless the overview), filters, sector.
  function label(s, names) {
    const parts = [];
    if (s.cols && s.cols.preset && s.cols.preset !== 'genel') parts.push(names.preset(s.cols.preset));
    if (s.keys.length) parts.push(s.keys.map(names.screen).join(' + '));
    if (s.sector) parts.push(s.sector);
    const t = parts.filter(Boolean).join(' · ') || 'Tüm şirketler';
    return t.length > 60 ? t.slice(0, 59) + '…' : t;
  }
  const sig = s => JSON.stringify([s.keys, s.sector || '', s.cols ? [s.cols.preset, s.cols.custom || null] : null, s.sort || '', s.dir || 0]);
  // Adds a screen (named), replacing an identical one; the newest MAX are kept.
  function add(list, s, names) {
    const named = { ...s, name: label(s, names) };
    return [...list.filter(x => sig(x) !== sig(named)), named].slice(-MAX);
  }
  // Stored list, cleaned: entries need filter keys (v1) or the v2 shape.
  function read(raw) {
    if (!Array.isArray(raw)) return [];
    return raw.filter(x => x && typeof x === 'object' && Array.isArray(x.keys)).map(x => x.v === 2
      ? { v: 2, name: str(x.name), keys: arr(x.keys), sector: str(x.sector), cols: x.cols && typeof x.cols.preset === 'string' ? { preset: x.cols.preset, ...(Array.isArray(x.cols.custom) ? { custom: arr(x.cols.custom) } : {}) } : null, sort: str(x.sort), dir: x.dir < 0 ? -1 : 1 }
      : { name: str(x.name), keys: arr(x.keys) }).slice(-MAX);
  }
  // What to apply, checked against what exists now. Fields left undefined are not changed (v1 entries, gone sector).
  function restore(s, ok) {
    const out = { screens: s.keys.filter(k => ok.screen(k)) };
    if (s.v !== 2) return out;
    out.sector = s.sector && !ok.sector(s.sector) ? undefined : s.sector;
    if (s.cols && ok.preset(s.cols.preset)) out.cols = s.cols;
    if (s.sort && ok.sort(s.sort, out.cols)) { out.sort = s.sort; out.dir = s.dir; }
    return out;
  }

  const api = { MAX, KEY, snapshot, label, add, read, restore };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.Screens = api;
})(typeof window !== 'undefined' ? window : globalThis);
