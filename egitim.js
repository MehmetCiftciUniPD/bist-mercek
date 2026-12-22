'use strict';
// Education page (egitim.html): the indicator notes from indicators.js, the "read" marks (kept only in this
// browser), the theme, and opening an indicator linked from the chart (#g-<KEY>).
(function () {
const KEY = 'mercek.egitim';

// Indicators grouped by their menu category, in menu order.
function groups(defs) {
  const out = [];
  for (const d of defs) {
    let g = out.find(x => x.cat === d.cat);
    if (!g) { g = { cat: d.cat, items: [] }; out.push(g); }
    g.items.push(d);
  }
  return out;
}

// Read marks: module ids that exist on the page; anything else in storage is ignored.
function loadDone(store, ids) {
  try { const v = JSON.parse(store.getItem(KEY) || '[]'); return Array.isArray(v) ? v.filter(x => ids.includes(x)) : []; } catch { return []; }
}
function saveDone(store, list) { try { store.setItem(KEY, JSON.stringify(list)); } catch { } }

function progressText(done, total) { return `Okunan modül: ${done} / ${total}`; }

function indicatorList(doc, MI) {
  const el = (tag, cls, text) => { const x = doc.createElement(tag); if (cls) x.className = cls; if (text !== undefined) x.textContent = text; return x; };
  const frag = doc.createDocumentFragment();
  for (const g of groups(MI.DEFS)) {
    frag.append(el('h4', 'cat', g.cat));
    for (const d of g.items) {
      const h = MI.HELP[d.k];
      if (!h) continue;
      const box = el('details', 'ind'); box.id = 'g-' + d.k;
      const sum = el('summary', '', d.name);
      sum.append(el('small', 'where', d.main ? 'fiyat üzerinde' : 'alt panelde'));
      if (d.params) sum.append(el('small', 'par', d.params.join(', ')));
      box.append(sum);
      for (const [lab, txt] of [['Ne gösterir', h.what], ['Nasıl okunur', h.read], ['Dikkat', h.watch], ['Kaynak', h.src]]) {
        const p = el('p'); p.append(el('b', '', lab + ': '), doc.createTextNode(txt)); box.append(p);
      }
      frag.append(box);
    }
  }
  return frag;
}

function init(doc, win) {
  const store = (() => { try { return win.localStorage; } catch { return null; } })() || { getItem: () => null, setItem: () => { } };
  const root = doc.documentElement, theme = doc.getElementById('theme');
  const apply = light => { root.classList.toggle('light', light); theme.textContent = light ? 'Koyu tema' : 'Açık tema'; };
  let saved = null;
  try { saved = JSON.parse(store.getItem('mercek.theme')); } catch { }
  apply(saved === 'light');
  theme.addEventListener('click', () => { const light = !root.classList.contains('light'); apply(light); try { store.setItem('mercek.theme', JSON.stringify(light ? 'light' : 'dark')); } catch { } });

  const list = doc.getElementById('indList');
  if (list && win.MercekInd) list.replaceChildren(indicatorList(doc, win.MercekInd));
  else if (list) list.textContent = 'Gösterge notları yüklenemedi.';

  const mods = [...doc.querySelectorAll('[data-mod]')].map(s => s.id);
  let done = loadDone(store, mods);
  const show = () => {
    for (const b of doc.querySelectorAll('button[data-done]')) {
      const on = done.includes(b.dataset.done);
      b.setAttribute('aria-pressed', String(on)); b.textContent = on ? 'Okundu ✓' : 'Okudum olarak işaretle';
    }
    for (const a of doc.querySelectorAll('.toc a')) a.classList.toggle('read', done.includes(a.getAttribute('href').slice(1)));
    doc.getElementById('prog').textContent = progressText(done.length, mods.length);
    doc.getElementById('pbar').style.width = (mods.length ? 100 * done.length / mods.length : 0) + '%';
  };
  doc.addEventListener('click', e => {
    const b = e.target.closest('button[data-done]');
    if (!b) return;
    const id = b.dataset.done;
    done = done.includes(id) ? done.filter(x => x !== id) : done.concat(id);
    saveDone(store, done); show();
  });
  show();
  // The module being read is marked in the list.
  if ('IntersectionObserver' in win) {
    const links = [...doc.querySelectorAll('.toc a')];
    const io = new win.IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) for (const a of links) a.classList.toggle('here', a.getAttribute('href') === '#' + e.target.id); }, { rootMargin: '-25% 0px -65% 0px' });
    for (const id of mods) io.observe(doc.getElementById(id));
  }

  // A link from the chart's note (#g-RSI) opens that indicator.
  const open = () => {
    const id = decodeURIComponent((win.location.hash || '').slice(1));
    const t = id && doc.getElementById(id);
    if (t && t.tagName === 'DETAILS') { t.open = true; t.scrollIntoView({ block: 'start' }); }
  };
  win.addEventListener('hashchange', open);
  open();
}

const api = { groups, loadDone, saveDone, progressText, indicatorList, init, KEY };
if (typeof module !== 'undefined' && module.exports) module.exports = api;
if (typeof window !== 'undefined') {
  window.MercekEgitim = api;
  if (typeof document !== 'undefined' && document.getElementById('indList')) init(document, window);
}
})();
