// Offline shell: the page opens without a connection; data is always fetched
// fresh first and falls back to the last copy only when offline.
// Bump on every change of the data layout: old caches are deleted on activate,
// so files from different releases are never mixed offline.
const CACHE = 'bilanco-v53';   // v53: score card on the last twelve months; v52: free cash flow by its definition; v51: no Greenblatt rank on near-zero capital; v50: note where the profit behind a P/E does not come from operations; v49: portfolio test on four schedules; v48: factor test on four schedules; v47: no yield on a near-zero enterprise value; v46: accruals and cash flow yield with outside owners; v45: parent's equity of banks; v44: return on equity on the parent's equity, outside owners in enterprise value; v35: Kripto comparison and sources, command palette on Kripto and Eğitim; v34: delayed prices update in place, quote time 15 minutes back and never after the session; v33: 52-week low from the weekly closes, ROIC with the period's own tax rate; v30: rises green, falls red in every chart, blue-tinted surfaces; v29: figures as filed and in one purchasing power (statements.js); v28: screen-reader names (palette count, map summary, chart menus, snapshot pauses); v27: chart footer shows the dates on screen; v26: chart canvas named, focus ring shown; v25: Smart money tab drawn when opened; v24: chart starts building 600 px before it scrolls into the file pane; v23: research snapshot (snapshot.js), header daily change; v22: chart marks by first publication time and calendar period; v21: Benim ekranım (screens.js); v20: chart event marks; v19: data and method fold (provenance.js); v18: market map (heatmap.js); v17: command palette (palette.js), 52-week price line column; v16: column views (columns.js), sticky company line; v15: market strip (marketstrip.js), list shown after it renders; v14: intraday chart intervals, drawing styles, workspace modes (workspace.js); v13: indicators.js (custom indicators, usage notes) and the education page; v12: TradingView-style technical chart, full daily history in smc/; v11: Carbon redesign, filter panel (filters.js), chart builds on scroll; v10: the full score card moved to co/ (data.json keeps list_card); v9: live.json carries the delayed BIST 100 level; v8: buyback start wording and index start; v7: the official close supersedes a same-day delayed quote; v6: rows carry the latest split day (spl); v5: older buybacks/insider trades and fund/SPK texts moved to co/; v4: delayed-price wording (no 15-minute schedule); v3: insider texts, Piotroski items and the report feed moved out of data.json
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(['./', './index.html', './icon-192.png']))); });
self.addEventListener('activate', e => e.waitUntil(caches.keys()
  .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
  .then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  e.respondWith(fetch(e.request).then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); }
    return res;
  }).catch(() => caches.match(e.request)));
});
