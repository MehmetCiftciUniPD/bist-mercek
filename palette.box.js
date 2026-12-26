// The command palette's dialog for the smaller pages (kripto.html, egitim.html): Ctrl/⌘+K or the header button
// opens it. Ranking is palette.js; the page gives the items ({ kind, id, label, hint?, code?, keys?, run }) and the
// words. Every text goes in with textContent. index.html keeps its own copy inside the page.
(function (root) {
  'use strict';
  // o: { build: () => items, kinds?: { co: 'Coin', … }, placeholder, short?, none, button?: element before which the header button goes }
  function mount(doc, win, P, o) {
    const el = (tag, cls, text) => { const x = doc.createElement(tag); if (cls) x.className = cls; if (text !== undefined) x.textContent = text; return x; };
    const kinds = { ...P.KINDS, ...(o.kinds || {}) };
    const mac = /Mac|iPhone|iPad/.test(win.navigator?.platform || '');
    const touch = !!(win.matchMedia && win.matchMedia('(pointer: coarse)').matches);   // no keyboard to press Ctrl+K on
    const btn = el('button', 'palbtn', touch ? 'Ara' : mac ? '⌘K' : 'Ctrl K');
    btn.type = 'button'; btn.id = 'palBtn'; btn.title = o.title || 'Komut paleti';
    btn.setAttribute('aria-haspopup', 'dialog'); btn.setAttribute('aria-keyshortcuts', 'Control+K Meta+K');
    btn.setAttribute('aria-label', (touch ? 'Ara: ' : '') + (o.title || 'Komut paleti') + (touch ? '' : mac ? ' (⌘K)' : ' (Ctrl K)'));
    if (o.button) o.button.before(btn);

    const dlg = el('dialog', 'pal'); dlg.id = 'pal'; dlg.setAttribute('aria-label', 'Komut paleti');
    const head = el('div', 'pal-in'), q = el('input');
    q.id = 'palQ'; q.type = 'text'; q.autocomplete = 'off'; q.spellcheck = false;
    for (const [k, v] of [['role', 'combobox'], ['aria-expanded', 'false'], ['aria-controls', 'palList'], ['aria-autocomplete', 'list'], ['aria-label', o.placeholder]]) q.setAttribute(k, v);
    const x = el('button', 'pal-x', 'Kapat'); x.type = 'button';
    head.append(q, x);
    const list = el('ul'); list.id = 'palList'; list.setAttribute('role', 'listbox'); list.setAttribute('aria-label', 'Sonuçlar');
    const stat = el('p', 'pal-stat'); stat.setAttribute('role', 'status');
    const foot = el('p', 'pal-foot');
    for (const [k, t] of [['↑ ↓', 'seç'], ['Enter', 'aç'], ['Esc', 'kapat']]) { const s = el('span'); s.append(el('kbd', '', k), ' ' + t); foot.append(s); }
    dlg.append(head, list, stat, foot);
    doc.body.append(dlg);

    let items = [], hits = [], at = -1;
    const mark = () => {
      for (const li of list.querySelectorAll('[role=option]')) li.setAttribute('aria-selected', String(+li.dataset.i === at));
      const cur = doc.getElementById('pal-' + at);
      if (cur) { q.setAttribute('aria-activedescendant', cur.id); cur.scrollIntoView({ block: 'nearest' }); } else q.removeAttribute('aria-activedescendant');
    };
    const render = () => {
      const text = q.value.trim();
      hits = P.rank(items, text, text ? 12 : 40);
      at = hits.length ? 0 : -1;
      list.replaceChildren(...hits.map((it, i) => {
        const li = el('li', it.code ? '' : 'nc'); li.id = 'pal-' + i; li.dataset.i = i;
        li.setAttribute('role', 'option'); li.setAttribute('aria-selected', 'false');
        li.setAttribute('aria-label', [it.code, it.label, it.hint, kinds[it.kind]].filter(Boolean).join(', '));
        if (it.code) li.append(el('b', '', it.code));
        li.append(el('span', '', it.label));
        if (it.hint) li.append(el('small', '', it.hint));
        li.append(el('em', '', kinds[it.kind]));
        return li;
      }));
      if (!hits.length) { const li = el('li', 'pal-none', `Eşleşme yok: “${text}”. ${o.none || ''}`); li.setAttribute('role', 'presentation'); list.append(li); }
      q.setAttribute('aria-expanded', String(hits.length > 0));
      stat.textContent = hits.length ? `${hits.length} sonuç` : 'Eşleşme yok';
      mark();
    };
    const open = () => {
      if (dlg.open) return;
      items = o.build(); q.value = '';
      q.placeholder = win.innerWidth < 640 && o.short ? o.short : o.placeholder;
      dlg.showModal(); render(); q.focus();
    };
    const run = i => { const it = hits[i]; if (!it) return; dlg.close(); it.run(); };
    q.addEventListener('input', render);
    q.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = P.step(at, hits.length, e.key === 'ArrowDown' ? 1 : -1); mark(); }
      else if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); run(at); }
    });
    list.addEventListener('click', e => { const li = e.target.closest('[data-i]'); if (li) run(+li.dataset.i); });
    list.addEventListener('mousemove', e => { const li = e.target.closest('[data-i]'); if (li && +li.dataset.i !== at) { at = +li.dataset.i; mark(); } });
    dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
    x.addEventListener('click', () => dlg.close());
    btn.addEventListener('click', open);
    win.addEventListener('keydown', e => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || (e.key || '').toLowerCase() !== 'k') return;
      e.preventDefault();
      if (dlg.open) dlg.close(); else open();
    });
    return { open, close: () => dlg.close() };
  }
  // Bring a heading or block into view and give it the keyboard, clear of a bar stuck to the top.
  function goTo(node) {
    if (!node) return;
    if (!node.hasAttribute('tabindex')) node.setAttribute('tabindex', '-1');
    node.scrollIntoView({ block: 'start' });
    node.focus({ preventScroll: true });
  }
  const api = { mount, goTo };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.PaletteBox = api;
})(typeof window !== 'undefined' ? window : globalThis);
