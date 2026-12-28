// Workspace: three desktop modes (terminal = list + company file, tablo = the list on the whole width, odak = one
// company on the whole width), a sidebar that folds to an icon rail, and a draggable splitter between the list and
// the file. Only layout changes: filters, sort, search, the open tab and chart settings stay where page.html keeps them.
// Preferences are this browser's only (localStorage, versioned key).
const WS_KEY = 'mercek.ui.v1';
const MODES = ['terminal', 'screener', 'focus'];
const SPLIT = { min: 0.3, max: 0.75, def: 0.524, narrow: 0.46 };   // list share; 0.524 = the old 11fr / 10fr
// Default split by window width: up to 1500 px the file gets more room (its tabs and chart need ~620 px).
const defSplit = w => (Number.isFinite(w) && w <= 1500 ? SPLIT.narrow : SPLIT.def);

function clampSplit(x) {
  return Number.isFinite(x) ? Math.min(SPLIT.max, Math.max(SPLIT.min, Math.round(x * 1000) / 1000)) : SPLIT.def;
}
// Stored preferences, checked field by field; an unknown or broken value falls back to the default.
function readPrefs(raw, width) {
  let x = raw;
  if (typeof raw === 'string') { try { x = JSON.parse(raw); } catch { x = null; } }
  x = x && typeof x === 'object' ? x : {};
  return { mode: MODES.includes(x.mode) && x.mode !== 'focus' ? x.mode : 'terminal', rail: x.rail === true, split: Number.isFinite(x.split) ? clampSplit(x.split) : defSplit(width) };
}
// Splitter keys (WAI-ARIA window splitter): arrows 2%, Page keys 10%, Home / End the limits, Enter the default.
function keySplit(split, key, width) {
  const step = { ArrowLeft: -0.02, ArrowRight: 0.02, PageDown: -0.1, PageUp: 0.1 }[key];
  if (step !== undefined) return clampSplit(split + step);
  if (key === 'Home') return SPLIT.min;
  if (key === 'End') return SPLIT.max;
  if (key === 'Enter') return defSplit(width);
  return null;
}
// The company before / after `code` in the list as it is shown (filters and sort applied); null at either end.
function neighbour(codes, code, dir) {
  const i = codes.indexOf(code);
  if (i < 0) return codes.length ? codes[dir > 0 ? 0 : codes.length - 1] : null;
  const j = i + (dir > 0 ? 1 : -1);
  return j >= 0 && j < codes.length ? codes[j] : null;
}

// opts: { store (localStorage-like), list (the scrolling list element), desk, split (separator element),
// codes() → shown codes, current() → open code or null, open(code), onChange(mode) }
function mountWorkspace(opts) {
  const body = document.body, store = opts.store;
  const width = () => (typeof window !== 'undefined' ? window.innerWidth : NaN);
  let prefs = readPrefs(store && store.getItem(WS_KEY), width()), mode = prefs.mode, listTop = 0;
  const save = () => { try { store.setItem(WS_KEY, JSON.stringify({ mode: mode === 'focus' ? prefs.mode : mode, rail: prefs.rail, split: prefs.split })); } catch { } };
  const wide = () => typeof matchMedia === 'function' && matchMedia('(min-width: 1180px)').matches;
  const applySplit = () => {
    opts.desk.style.setProperty('--split', String(prefs.split));
    const pct = Math.round(prefs.split * 100);
    opts.split.setAttribute('aria-valuenow', String(pct));
    opts.split.setAttribute('aria-valuetext', `Liste genişliği yüzde ${pct}`);
  };
  const paint = () => {
    for (const m of MODES) body.classList.toggle('ws-' + m, m === mode);
    body.classList.toggle('ws-rail', prefs.rail);
    for (const b of document.querySelectorAll('[data-ws]')) b.setAttribute('aria-pressed', String(b.dataset.ws === mode));
    for (const b of document.querySelectorAll('[data-rail]')) { b.setAttribute('aria-pressed', String(prefs.rail)); b.title = prefs.rail ? 'Menüyü genişlet' : 'Menüyü daralt'; b.setAttribute('aria-label', b.title); }
    const focusBtn = document.querySelector('[data-ws="focus"]');
    if (focusBtn) focusBtn.disabled = !opts.current();
  };
  function setMode(next) {
    if (!MODES.includes(next) || next === mode) return;
    if (next === 'focus' && !opts.current()) return;
    if (mode !== 'focus') listTop = opts.list.scrollTop;   // the list keeps its place while the company is open
    if (next !== 'focus') prefs.mode = next;
    mode = next;
    paint(); save();
    if (next !== 'focus') requestAnimationFrame(() => { opts.list.scrollTop = listTop; });
    else window.scrollTo?.(0, 0);
    opts.onChange?.(mode);
  }
  // A company opened from the full-width list opens on the whole width (there is no room for the file beside it).
  function opened() { if (mode === 'screener' && wide()) setMode('focus'); else paint(); }
  function step(dir) { const c = neighbour(opts.codes(), opts.current(), dir); if (c) opts.open(c); return c; }
  function setRail(on) { prefs.rail = !!on; paint(); save(); }

  // Splitter: drag, keys, double-click to reset.
  const sp = opts.split;
  sp.addEventListener('pointerdown', e => {
    if (e.button !== 0) return;
    e.preventDefault(); sp.setPointerCapture?.(e.pointerId); body.classList.add('ws-dragging');
    const box = opts.desk.getBoundingClientRect();
    const move = ev => { prefs.split = clampSplit((ev.clientX - box.left) / box.width); applySplit(); };
    const up = () => { sp.removeEventListener('pointermove', move); sp.removeEventListener('pointerup', up); sp.removeEventListener('pointercancel', up); body.classList.remove('ws-dragging'); save(); };
    sp.addEventListener('pointermove', move); sp.addEventListener('pointerup', up); sp.addEventListener('pointercancel', up);
  });
  sp.addEventListener('keydown', e => { const v = keySplit(prefs.split, e.key, width()); if (v === null) return; e.preventDefault(); prefs.split = v; applySplit(); save(); });
  sp.addEventListener('dblclick', () => { prefs.split = defSplit(width()); applySplit(); save(); });
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-ws], [data-rail], [data-step]');
    if (!b || b.disabled) return;
    if (b.dataset.ws) setMode(b.dataset.ws === mode && mode === 'focus' ? prefs.mode : b.dataset.ws);
    else if (b.dataset.rail !== undefined) setRail(!prefs.rail);
    else if (b.dataset.step) step(Number(b.dataset.step));
  });
  applySplit(); paint();
  return { setMode, opened, step, setRail, mode: () => mode, prefs: () => ({ ...prefs }), paint };
}

// Compact company line for the sticky tab bar, shown once the file's header has scrolled away: code, price, change
// and what the price is (delayed at a time, or a dated close). q: { p, chg, delayed, time, date }; missing values stay out.
function idLine(code, q) {
  const e = x => String(x).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const n = (v, d) => new Intl.NumberFormat('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
  let out = `<b>${e(code)}</b>`;
  if (q && fin(q.p)) {
    out += ` <span class="num">${n(q.p, 2)}</span>`;
    if (fin(q.chg)) out += ` <span class="num ${q.chg > 0 ? 'up' : q.chg < 0 ? 'down' : ''}">${Math.abs(q.chg) < 0.005 ? '' : q.chg > 0 ? '+' : '−'}%${n(Math.abs(q.chg), 2)}</span>`;
    const when = q.delayed ? (q.time ? `gecikmeli ${q.time}` : 'gecikmeli') : q.date ? `${q.date} kapanışı` : '';
    if (when) out += ` <small>${e(when)}</small>`;
  }
  return out;
}

const Workspace = { WS_KEY, MODES, SPLIT, defSplit, clampSplit, readPrefs, keySplit, neighbour, mountWorkspace, idLine };
if (typeof module !== 'undefined') module.exports = Workspace;
if (typeof window !== 'undefined') window.Workspace = Workspace;
