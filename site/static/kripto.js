'use strict';
// Kripto teknik analiz sayfası. Göstergeler research/crypto.py içinde hesaplanır; bu dosya yalnızca çizer.
const SYM = /^[A-Z0-9]{1,15}$/;
const TR = new Intl.NumberFormat('tr-TR');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const has = x => typeof x === 'number' && Number.isFinite(x);
const DASH = '<span class="dash">—</span>';
function fmt(x, digits) {
  return has(x) ? x.toLocaleString('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits }) : '—';
}
function price(x) {
  if (!has(x)) return '—';
  const a = Math.abs(x);
  if (a >= 100000) return fmt(x, 0);
  if (a >= 10) return fmt(x, 2);
  if (a >= 1) return fmt(x, 3);
  if (a === 0) return '0';
  return x.toLocaleString('tr-TR', { maximumSignificantDigits: 4 });
}
function pct(x, digits = 1) {
  if (!has(x)) return DASH;
  const v = x * 100, sign = Math.abs(v) < 0.5 * 10 ** -digits ? '' : v > 0 ? '+' : '−';
  // A price is never 100% down: a coin that lost 99,99% shows the last step before it.
  if (v >= -100 && v <= -100 + 0.5 * 10 ** -digits) return `<span class="num down">−%${fmt(100 - 10 ** -digits, digits)}’dan çok</span>`;
  return `<span class="num ${v > 0 ? 'up' : v < 0 ? 'down' : ''}">${sign}%${fmt(Math.abs(v), digits)}</span>`;
}
function money(x) {
  if (!has(x)) return '—';
  // Short units with no-break spaces, as on the BIST pages (trn, mlr, mn), so a card value stays on one line.
  const u = [[1e12, 'trn'], [1e9, 'mlr'], [1e6, 'mn']].find(([d]) => Math.abs(x) >= d);
  return u ? fmt(x / u[0], 2) + '\u00a0' + u[1] + '\u00a0$' : fmt(x, 0) + '\u00a0$';
}
const TREND = { up: 'Yükseliş eğilimi', down: 'Düşüş eğilimi', mixed: 'Kararsız', short: 'Kısa geçmiş' };
const TREND_NOTE = {
  up: 'Fiyat 50 günlük, 50 günlük de 200 günlük ortalamanın üstünde.',
  down: 'Fiyat 50 günlük, 50 günlük de 200 günlük ortalamanın altında.',
  mixed: 'Fiyat ve ortalamalar aynı yönü göstermiyor.',
  short: '200 günlük ortalama için geçmiş yetersiz.',
};
const SIGNAL = {
  golden: 'Altın kesişim: 50 günlük ortalama 200 günlüğün üstüne çıktı',
  death: 'Ölüm kesişimi: 50 günlük ortalama 200 günlüğün altına indi',
  above200: 'Fiyat 200 günlük ortalamanın üstüne çıktı',
  below200: 'Fiyat 200 günlük ortalamanın altına indi',
  macdUp: 'MACD sinyal çizgisini yukarı kesti',
  macdDown: 'MACD sinyal çizgisini aşağı kesti',
  break55: 'Kapanış önceki 55 günün zirvesini aştı',
  breakdown55: 'Kapanış önceki 55 günün dibinin altına indi',
  rsiHigh: 'RSI 70’in üstüne çıktı (aşırı alım bölgesi)',
  rsiLow: 'RSI 30’un altına indi (aşırı satım bölgesi)',
  squeeze: 'Bollinger bandı son 120 günün en dar seviyesinde',
};
const BULL = new Set(['golden', 'above200', 'macdUp', 'break55']), BEAR = new Set(['death', 'below200', 'macdDown', 'breakdown55']);
const FEAR = { 'Extreme Fear': 'Aşırı korku', Fear: 'Korku', Neutral: 'Nötr', Greed: 'Açgözlülük', 'Extreme Greed': 'Aşırı açgözlülük' };
function date(d) { return d ? d.slice(8, 10) + '.' + d.slice(5, 7) + '.' + d.slice(0, 4) : '—'; }
function rsiZone(r) { return !has(r) ? '' : r >= 70 ? 'high' : r <= 30 ? 'low' : 'mid'; }
function signalClass(k) { return BULL.has(k) ? 'up' : BEAR.has(k) ? 'down' : ''; }

function listing(coins, { q = '', trend = '', rsi = '', sort = 'rank' } = {}) {
  const query = q.trim().toLowerCase();
  const rows = coins.filter(c => (!query || c.sym.toLowerCase().includes(query) || String(c.name).toLowerCase().includes(query))
    && (!trend || c.trend === trend) && (!rsi || rsiZone(c.rsi) === rsi));
  const key = {
    rank: c => has(c.rank) ? c.rank : 1e9, r7: c => -(c.r7 ?? -9), r30: c => -(c.r30 ?? -9), r90: c => -(c.r90 ?? -9),
    rsi: c => c.rsi ?? 1e9, rsiHigh: c => -(c.rsi ?? -1), adx: c => -(c.adx ?? -1), vs200: c => -(c.vs200 ?? -9),
    rel30: c => -(c.rel30 ?? -9), vol: c => -(c.vol30 ?? -1),
  }[sort] || (c => c.rank);
  return rows.sort((a, b) => key(a) - key(b) || a.sym.localeCompare(b.sym));
}

// --- chart ------------------------------------------------------------------------------------
function extent(lists, from) {
  let lo = Infinity, hi = -Infinity;
  for (const l of lists) for (let i = from; i < l.length; i++) if (has(l[i])) { lo = Math.min(lo, l[i]); hi = Math.max(hi, l[i]); }
  return lo === Infinity ? [0, 1] : lo === hi ? [lo - 1, hi + 1] : [lo, hi];
}
function path(values, from, x, y) {
  let d = '', pen = false;
  for (let i = from; i < values.length; i++) {
    if (!has(values[i])) { pen = false; continue; }
    d += (pen ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(values[i]).toFixed(1);
    pen = true;
  }
  return d;
}
const W = 760, L = 8, R = 64, PANELS = { price: [8, 250], vol: [262, 44], rsi: [320, 78], macd: [414, 78] }, H = 506;
function chart(s, days, show = { sma: true, bb: true }) {
  const n = s.d.length, from = Math.max(0, n - days), m = n - from;
  const x = i => L + (i - from + .5) * (W - L - R) / m, bw = Math.max(1, (W - L - R) / m * .62);
  const scale = ([top, h], [lo, hi]) => v => top + h - (v - lo) / (hi - lo || 1) * h;
  const lines = [s.h, s.l, ...(show.bb ? [s.bbUp, s.bbLo] : []), ...(show.sma ? [s.sma20, s.sma50, s.sma200] : [])];
  const py = scale(PANELS.price, extent(lines, from));
  const [plo, phi] = extent(lines, from);
  let g = '';
  for (let k = 0; k < 5; k++) {
    const v = plo + (phi - plo) * k / 4, y = py(v);
    g += `<path d="M${L} ${y.toFixed(1)}H${W - R}" class="grid"/><text x="${W - 4}" y="${(y + 4).toFixed(1)}" text-anchor="end">${esc(price(v))}</text>`;
  }
  if (show.bb) g += `<path d="${path(s.bbUp, from, x, py)}" class="bb"/><path d="${path(s.bbLo, from, x, py)}" class="bb"/>`;
  for (let i = from; i < n; i++) {
    if (![s.o[i], s.h[i], s.l[i], s.c[i]].every(has)) continue;
    const up = s.c[i] >= s.o[i], top = py(Math.max(s.o[i], s.c[i])), bot = py(Math.min(s.o[i], s.c[i]));
    g += `<g class="${up ? 'cu' : 'cd'}"><path d="M${x(i).toFixed(1)} ${py(s.h[i]).toFixed(1)}V${py(s.l[i]).toFixed(1)}"/><rect x="${(x(i) - bw / 2).toFixed(1)}" y="${top.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(.8, bot - top).toFixed(1)}"/></g>`;
  }
  if (show.sma) g += `<path d="${path(s.sma20, from, x, py)}" class="s20"/><path d="${path(s.sma50, from, x, py)}" class="s50"/><path d="${path(s.sma200, from, x, py)}" class="s200"/>`;
  const [, vhi] = extent([s.v], from), vy = scale(PANELS.vol, [0, vhi]);
  for (let i = from; i < n; i++) if (has(s.v[i])) g += `<rect class="${s.c[i] >= s.o[i] ? 'vu' : 'vd'}" x="${(x(i) - bw / 2).toFixed(1)}" y="${vy(s.v[i]).toFixed(1)}" width="${bw.toFixed(1)}" height="${(PANELS.vol[0] + PANELS.vol[1] - vy(s.v[i])).toFixed(1)}"/>`;
  const ry = scale(PANELS.rsi, [0, 100]);
  g += `<path d="M${L} ${ry(70)}H${W - R}M${L} ${ry(30)}H${W - R}" class="band"/><text x="${W - 4}" y="${ry(70) + 4}" text-anchor="end">70</text><text x="${W - 4}" y="${ry(30) + 4}" text-anchor="end">30</text><path d="${path(s.rsi, from, x, ry)}" class="rsi"/>`;
  const [mlo, mhi] = extent([s.macd, s.signal, s.hist], from), lim = Math.max(Math.abs(mlo), Math.abs(mhi)), my = scale(PANELS.macd, [-lim, lim]);
  for (let i = from; i < n; i++) if (has(s.hist[i])) { const y0 = my(0), y1 = my(s.hist[i]); g += `<rect class="${s.hist[i] >= 0 ? 'vu' : 'vd'}" x="${(x(i) - bw / 2).toFixed(1)}" y="${Math.min(y0, y1).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(.5, Math.abs(y1 - y0)).toFixed(1)}"/>`; }
  g += `<path d="M${L} ${my(0)}H${W - R}" class="grid"/><path d="${path(s.macd, from, x, my)}" class="macd"/><path d="${path(s.signal, from, x, my)}" class="sig"/>`;
  for (const [k, label] of [['vol', 'Hacim'], ['rsi', 'RSI 14'], ['macd', 'MACD 12-26-9']]) g += `<text x="${L + 2}" y="${PANELS[k][0] + 11}" class="lab">${label}</text>`;
  const months = [];
  for (let i = from; i < n; i++) if (i === from || s.d[i].slice(5, 7) !== s.d[i - 1].slice(5, 7)) months.push(i);
  if (months.length > 1 && x(months[1]) - x(from) < 42) months.shift();   // a short first month would print over the next
  const step = Math.ceil(months.length / 8);
  months.filter((_, k) => k % step === 0).forEach(i => { g += `<text x="${x(i).toFixed(1)}" y="${H - 2}" text-anchor="${i === from ? 'start' : 'middle'}">${s.d[i].slice(5, 7)}.${s.d[i].slice(2, 4)}</text>`; });
  const last = n - 1;
  const label = `${days} günlük fiyat grafiği: son kapanış ${price(s.c[last])} USDT (${date(s.d[last])})`;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">${g}<rect class="hit" x="${L}" y="0" width="${W - L - R}" height="${H}"/></svg>`;
}
function hoverIndex(s, days, fraction) {
  const n = s.d.length, from = Math.max(0, n - days), m = n - from;
  return Math.min(n - 1, Math.max(from, from + Math.floor(fraction * m)));
}

// --- page -------------------------------------------------------------------------------------
// --- new coins and founders (data/crypto-new.json, data/crypto-founders.json) ---------------------------------
const EXCHANGE = { binance: 'Binance', bybit: 'Bybit', okx: 'OKX', kucoin: 'KuCoin', gate: 'Gate' };
function safeUrl(u) { return typeof u === 'string' && /^https?:\/\/[^\s"<>]+$/.test(u) ? u : null; }
function extLink(u, text) { const x = safeUrl(u); return x ? `<a href="${esc(x)}" target="_blank" rel="noopener noreferrer nofollow">${esc(text)}</a>` : ''; }
// Risk notes of a new coin, in the order of research/crypto-new.py notes(); th = the file's thresholds
function noteLabels(row, th = {}) {
  const L = {
    young: `${th.young ?? 30} günden yeni`,
    lowFloat: `dolaşımdaki arz %${fmt((th.lowFloat ?? .25) * 100, 0)}’in altında`,
    deep: `listelenmeden sonraki zirvesinin %${fmt(-(th.deep ?? -.5) * 100, 0)}+ altında`,
    thin: `günlük hacim ${money(th.thin ?? 1e6)} altında`,
    small: `piyasa değeri ${money(th.small ?? 5e7)} altında`,
  };
  const S = { young: 'çok yeni', lowFloat: 'az dolaşım', deep: 'sert düşüş', thin: 'ince hacim', small: 'küçük' };
  return (row.notes || []).filter(k => L[k]).map(k => ({ k, text: L[k], short: S[k] }));
}
function newRows(coins, { kind = '', q = '', sort = 'listed' } = {}) {
  const needle = q.trim().toLowerCase();
  const rows = (coins || []).filter(c => SYM.test(c.sym)
    && (!kind || (kind === 'older' ? !!c.seenSince : !c.seenSince))
    && (!needle || c.sym.toLowerCase().includes(needle) || String(c.name).toLowerCase().includes(needle)));
  const key = { listed: c => c.listed || '', cap: c => c.cap ?? -Infinity, since: c => c.sinceListing ?? -Infinity, fromHigh: c => c.fromHigh ?? -Infinity }[sort] || (c => c.listed || '');
  return rows.sort((a, b) => { const x = key(a), y = key(b); return x < y ? 1 : x > y ? -1 : 0; });
}
// Founders of one coin with each person's other projects: [{name, url, via, pseudonym, source, also: [...]}]
function foundersOf(id, F) {
  const list = (F && F.coins && F.coins[id]) || [];
  const key = s => String(s || '').toLowerCase().replace(/[^a-z0-9]/g, '');
  return list.map(p => {
    const rec = (F.people || {})[key(p.name)];
    const also = rec ? [...rec.coins.filter(c => c !== id).map(c => ({ coin: c })), ...rec.others.map(o => ({ name: o.name, coin: o.coin || null }))] : [];
    return { name: p.name, url: safeUrl(p.wiki || p.url), via: p.via || null, pseudonym: !!p.pseudonym, human: p.human !== false, source: p.source, also };
  });
}
// People table: founders with at least `min` projects (coins on the page plus other Wikidata foundings)
// Sum of the market caps of a founder's coins on the page; null when none is known (never a partial guess shown as 0).
function capOf(coins, coinIndex) {
  const caps = coins.map(c => coinIndex[c]?.cap).filter(v => typeof v === 'number' && Number.isFinite(v));
  return caps.length ? caps.reduce((a, b) => a + b, 0) : null;
}
function peopleRows(F, coinIndex, { min = 1, q = '', sort = 'projects' } = {}) {
  const needle = q.trim().toLowerCase();
  const byRank = (a, b) => (coinIndex[a.coins[0]]?.rank ?? 1e9) - (coinIndex[b.coins[0]]?.rank ?? 1e9) || a.name.localeCompare(b.name, 'tr');
  const order = sort === 'cap' ? (a, b) => (b.cap ?? -1) - (a.cap ?? -1) || byRank(a, b) : (a, b) => b.n - a.n || byRank(a, b);
  return Object.values((F && F.people) || {}).map(p => ({ ...p, n: p.coins.length + p.others.length, cap: capOf(p.coins, coinIndex) }))
    .filter(p => p.n >= min && (!needle || p.name.toLowerCase().includes(needle) || p.coins.some(c => (coinIndex[c]?.sym || '').toLowerCase().includes(needle))))
    .sort(order);
}
// One line of facts about a coin for the founders table: rank, 1-year return (or return since listing for a new coin)
// and distance from its all-time high (or from its highest close since listing). Missing values are left out.
function coinFacts(x) {
  if (!x) return [];
  const out = [];
  if (typeof x.rank === 'number') out.push(x.rank + '. sıra');
  if (typeof x.r365 === 'number') out.push('1 yıl ' + pct(x.r365, 0));
  else if (typeof x.since === 'number') out.push('listelenmeden beri ' + pct(x.since, 0));
  if (typeof x.ath === 'number') out.push((x.ta ? 'zirveden ' : 'listelenme sonrası zirveden ') + pct(x.ath, 0));
  return out;
}

// "Veri ve yöntem" of the open coin (provenance.js): what the page has, from where and as of when.
function coinSources(c, { asOf, fetchedAt, founders = [], foundersAt = null, liveVenue = '', liveOn = true } = {}) {
  const missing = [['vs200', '200 günlük ortalama'], ['vs50', '50 günlük ortalama'], ['adx', 'ADX'], ['rsi', 'RSI'], ['r90', '90 günlük getiri'], ['r365', '1 yıllık getiri'], ['hi365', '1 yıllık zirve']]
    .filter(([k]) => !has(c[k])).map(x => x[1]);
  const who = [...new Set(founders.map(p => p.source))].map(x => (x === 'wikidata' ? 'Wikidata' : 'Wikipedia')).join(' ve ');
  return [
    { what: 'Günlük mumlar', source: `${EXCHANGE[c.exchange] || c.exchange} spot, ${c.pair}`, asOf,
      note: `Alınan geçmiş ${TR.format(c.bars)} kapanmış gün, ${date(c.first)} tarihinden bu yana. Gün 00:00 UTC’de kapanır; fiyatlar USDT cinsindendir.` },
    { what: 'Göstergeler ve eğilim', source: 'Mercek hesabı', asOf, note: 'Yalnızca kapanmış günlerden.' + (missing.length ? ` Geçmişi yetmediği için boş: ${missing.join(', ')}.` : '') },
    { what: 'Sıra, piyasa değeri, arz, zirve', source: 'CoinGecko', asOf: fetchedAt, url: /^[a-z0-9._-]+$/i.test(c.id || '') ? 'https://www.coingecko.com/en/coins/' + c.id : '' },
    (c.sym === 'BTC' || c.sym === 'ETH') && { what: 'Kapanış denetimi', source: `Coinbase ${c.sym}-USD`, asOf, note: 'Son kapanış %1,5’ten fazla ayrışırsa veri yayımlanmaz.' },
    { what: 'Canlı fiyat', source: liveVenue || 'Yok', note: liveVenue && !liveOn ? 'Canlı fiyatlar kapalı; açılınca tarayıcınız doğrudan borsadan okur.' : liveVenue ? 'Tarayıcınız doğrudan borsadan okur; hiçbir hesaba girmez.' : 'Coinin borsası tarayıcıdan okumaya izin vermiyor.' },
    who && { what: 'Kurucular', source: who, asOf: foundersAt, note: 'Herkesin düzenleyebildiği kaynaklardır.' },
  ].filter(Boolean);
}

function boot(data) {
  if (data?.version !== 'crypto@1' || !Array.isArray(data.coins) || !data.coins.length) throw Error('missing data');
  const el = id => document.getElementById(id);
  const coins = data.coins.filter(c => SYM.test(c.sym)), bySym = Object.fromEntries(coins.map(c => [c.sym, c]));
  const cache = {};
  let F = null, N = null;                       // crypto-founders.json, crypto-new.json (loaded after the list)
  const coinIndex = Object.fromEntries(coins.map(c => [c.id, { sym: c.sym, name: c.name, rank: c.rank, cap: c.cap, r365: c.r365, ath: c.athPct, ta: true }]));
  let sym = bySym[decodeURIComponent(location.hash.slice(1)).toUpperCase()] ? decodeURIComponent(location.hash.slice(1)).toUpperCase() : (bySym.BTC ? 'BTC' : coins[0].sym);
  let days = 180, detail = null, show = { sma: true, bb: true };
  const mk = data.market || {}, br = data.breadth || {}, fg = mk.fearGreed || [];
  const fact = (label, value, note = '') => `<div class="fact"><span>${label}</span><b class="num">${value}</b>${note ? `<small>${note}</small>` : ''}</div>`;
  el('market').innerHTML = `<div class="facts">
    ${fact('Toplam piyasa değeri', money(mk.cap), has(mk.capChange24h) ? `24 saatte <span class="${mk.capChange24h > 0 ? 'up' : mk.capChange24h < 0 ? 'down' : ''}">${pct(mk.capChange24h / 100)}</span>` : '')}
    ${fact('BTC hakimiyeti', has(mk.btcDominance) ? '%' + fmt(mk.btcDominance, 1) : '—', has(mk.ethDominance) ? 'ETH %' + fmt(mk.ethDominance, 1) : '')}
    ${fact('Korku ve açgözlülük', fg[0] ? String(fg[0].v) : '—', fg[0] ? esc(FEAR[fg[0].label] || fg[0].label) + ' · ' + date(fg[0].d) : '')}
    ${fact('200 günlük ortalamanın üstünde', br.above200 ? '%' + fmt(br.above200.share * 100, 0) : '—', br.above200 ? br.above200.n + ' coin' : '')}
    ${fact('50 günlük ortalamanın üstünde', br.above50 ? '%' + fmt(br.above50.share * 100, 0) : '—', has(br.rsiMedian) ? 'ortanca RSI ' + fmt(br.rsiMedian, 0) : '')}
    ${fact('Eğilim dağılımı', `${br.up ?? 0} / ${br.mixed ?? 0} / ${br.down ?? 0}`, 'yükseliş / kararsız / düşüş')}
  </div>${fg.length > 1 ? `<p class="fgcap">Korku ve açgözlülük, son ${fg.length} gün (0 aşırı korku, 100 aşırı açgözlülük)</p><div class="fg" aria-label="Son ${fg.length} günün korku ve açgözlülük değerleri">${[...fg].reverse().map(x => `<i style="height:${Math.max(2, x.v)}%" class="${x.v < 25 ? 'down' : x.v > 75 ? 'up' : ''}" title="${date(x.d)}: ${x.v}"></i>`).join('')}</div>` : ''}`;
  el('asof').textContent = `Son günlük kapanış ${date(data.asOf)} (00:00 UTC). Güncelleme ${new Date(data.fetchedAt).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul', dateStyle: 'short', timeStyle: 'short' })} TSİ; piyasa değeri ve sıra o andaki CoinGecko fiyatıyladır.${Date.now() - Date.parse(data.asOf + 'T00:00:00Z') > 3.5 * 864e5 ? ' Dikkat: gece güncellemesi gecikti, veriler eski.' : ''}`;
  el('codes').innerHTML = coins.map(c => `<option value="${esc(c.sym)}">${esc(c.name)}</option>`).join('');
  el('periods').innerHTML = [90, 180, 365].map(d => `<button type="button" data-days="${d}" aria-pressed="${d === days}">${d} gün</button>`).join('');

  function summaryTable(c) {
    const row = (label, value, note = '') => `<tr><th scope="row">${label}${note ? `<small>${note}</small>` : ''}</th><td>${value}</td></tr>`;
    const rsiNote = !has(c.rsi) ? '' : c.rsi >= 70 ? 'aşırı alım bölgesi' : c.rsi <= 30 ? 'aşırı satım bölgesi' : 'nötr bölge';
    const adxNote = !has(c.adx) ? '' : c.adx >= 25 ? 'güçlü eğilim' : c.adx < 20 ? 'zayıf eğilim' : 'orta';
    return `<table class="kv"><tbody>
      ${row('Eğilim', `<b class="${c.trend === 'up' ? 'up' : c.trend === 'down' ? 'down' : ''}">${TREND[c.trend] || '—'}</b>`, TREND_NOTE[c.trend] || '')}
      ${row('200 günlük ortalamaya göre', pct(c.vs200), '')}
      ${row('50 günlük ortalamaya göre', pct(c.vs50), '')}
      ${row('RSI (14)', has(c.rsi) ? fmt(c.rsi, 0) : '—', rsiNote)}
      ${row('ADX (14)', has(c.adx) ? fmt(c.adx, 0) : '—', adxNote)}
      ${row('Bollinger %B', has(c.pctB) ? fmt(c.pctB, 2) : '—', has(c.pctB) ? (c.pctB > 1 ? 'üst bandın üstünde' : c.pctB < 0 ? 'alt bandın altında' : 'bant içinde') : '')}
      ${row('Günlük ortalama gerçek aralık', has(c.atrPct) ? '%' + fmt(c.atrPct * 100, 1) : '—', 'ATR 14, fiyata oranı')}
      ${row('Oynaklık (30 gün, yıllık)', has(c.vol30) ? '%' + fmt(c.vol30 * 100, 0) : '—', '')}
      ${row('1 yıllık zirveden', pct(c.hi365), '')}
      ${row('Tüm zamanların zirvesinden', pct(c.athPct), c.athDate ? 'zirve ' + date(c.athDate) + (c.athSrc === 'exchange' ? ' (borsadaki en yüksek fiyat; CoinGecko kaydı daha düşük)' : '') : '')}
      ${row('BTC’ye göre (30 / 90 gün)', c.sym === 'BTC' ? '—' : pct(c.rel30) + ' / ' + pct(c.rel90), '')}
      ${row('Hacim (7 günün 90 güne oranı)', has(c.volRatio) ? fmt(c.volRatio, 2) + '×' : '—', '')}
    </tbody></table>`;
  }
  function drawCoin() {
    const c = bySym[sym];
    el('ticker').value = sym;
    el('coinTitle').textContent = `${c.name} (${sym}/USDT)`;
    el('coinLine').innerHTML = `Kapanış <b class="num">${esc(price(c.close))}</b> · 1 gün ${pct(c.r1)} · 7 gün ${pct(c.r7)} · 30 gün ${pct(c.r30)}${has(c.rank) ? ` · piyasa değerinde ${c.rank}. sıra (${money(c.cap)})` : ''}<br><span id="coinLive">${coinLive(c)}</span>`;
    el('summary').innerHTML = summaryTable(c);
    el('founders').innerHTML = founderBlock(c.id);
    drawSources(c);
    el('signals').innerHTML = c.signals?.length ? `<ul class="plain">${c.signals.map(x => `<li><span class="num">${date(x.d)}</span> <span class="${signalClass(x.k)}">${esc(SIGNAL[x.k] || x.k)}</span></li>`).join('')}</ul>` : '<p>Son 30 günde klasik grafik olayı yok.</p>';
    for (const b of el('periods').children) b.setAttribute('aria-pressed', String(+b.dataset.days === days));
    if (detail === null) { el('chart').innerHTML = '<p>Grafik yükleniyor…</p>'; return; }
    if (!detail) { el('chart').innerHTML = '<p>Bu coinin grafik verisi yüklenemedi.</p>'; return; }
    el('chart').innerHTML = chart(detail, days, show);
    readout(detail.d.length - 1);
    const svg = el('chart').querySelector('svg');
    svg.addEventListener('pointermove', e => {
      const r = svg.getBoundingClientRect(), f = ((e.clientX - r.left) / r.width * W - L) / (W - L - R);
      if (f >= 0 && f <= 1) readout(hoverIndex(detail, days, f));
    });
    svg.addEventListener('pointerleave', () => readout(detail.d.length - 1));
  }
  function drawSources(c) {
    const box = el('sources');
    if (typeof Provenance === 'undefined') return;
    const vk = LV ? LV.venueKey(c) : null, was = box.dataset.sym === c.sym && box.querySelector('details')?.open;
    box.innerHTML = Provenance.html(coinSources(c, { asOf: data.asOf, fetchedAt: data.fetchedAt, founders: F ? foundersOf(c.id, F) : [], foundersAt: F ? F.fetchedAt : null, liveVenue: vk ? LV.VENUES[vk.venue] : '', liveOn: el('liveOn').checked }));
    box.dataset.sym = c.sym;
    if (was) box.querySelector('details').open = true;
  }
  function coinRef(id, text) {
    const x = coinIndex[id];
    if (!x) return esc(text || id);
    const name = text || x.name;
    const label = String(name).toUpperCase() === x.sym ? esc(x.sym) : `${esc(name)} (${esc(x.sym)})`;
    return x.ta && bySym[x.sym] ? `<button type="button" class="link" data-sym="${esc(x.sym)}">${label}</button>` : label;
  }
  function founderBlock(id) {
    if (F === null) return '<p class="muted">Kurucu bilgisi yükleniyor…</p>';
    if (!F) return '<p class="muted">Kurucu verisi yüklenemedi.</p>';
    const list = foundersOf(id, F);
    if (!list.length) return '<p class="muted">Wikidata’da ya da doğrulanmış bir Wikipedia kaydında bu coinin kurucusu yok. Kayıt olmaması ekibin anonim olduğu anlamına gelmez.</p>';
    const items = list.map(p => {
      const name = p.url ? extLink(p.url, p.name) : esc(p.name);
      const tags = [!p.human ? 'kuruluş' : '', p.via && p.human ? esc(p.via) + ' kurucusu' : '', p.pseudonym ? 'takma ad' : ''].filter(Boolean);
      const also = p.also.length ? `<small>Kurduğu diğer projeler: ${p.also.map(a => a.coin ? coinRef(a.coin, a.name) : esc(a.name)).join(', ')}</small>` : '';
      return `<li>${name}${tags.length ? ` <span class="muted">(${tags.join(', ')})</span>` : ''}${also}</li>`;
    }).join('');
    const src = [...new Set(list.map(p => p.source))].map(x => x === 'wikidata' ? 'Wikidata' : 'Wikipedia').join(' ve ');
    return `<ul class="plain founders">${items}</ul><p class="src">Kaynak: ${src}.</p>`;
  }
  function drawNew() {
    if (!N) { el('newList').innerHTML = `<p class="muted">${N === null ? 'Yükleniyor…' : 'Yeni coin verisi yüklenemedi.'}</p>`; return; }
    const rows = newRows(N.coins, { kind: el('newKind').value, q: el('newFilter').value, sort: el('newSort').value });
    el('newCount').textContent = `${rows.length} / ${N.coins.length} coin`;
    const th = N.thresholds || {};
    el('newList').innerHTML = rows.length ? `<table class="mixed"><thead><tr><th class="t">Coin</th><th class="t">Borsa · listelenme</th><th>Piyasa değeri · dolaşımda</th><th>Listelenmeden beri</th><th>Zirveden</th><th>30 gün</th><th>Günlük hacim</th><th class="t">Kurucular</th><th class="t">Dikkat</th></tr></thead><tbody>${rows.map(c => {
      const fs = F ? foundersOf(c.id, F) : [];
      const notes = noteLabels(c, th).map(n => `<span class="tag" title="${esc(n.text)}">${esc(n.short)}</span>`).join(' ');
      const older = c.seenSince ? `<span class="tag old" title="${esc(EXCHANGE[c.exchange] || c.exchange)} listesine yeni girdi; CoinGecko kaydı: ${date(c.seenSince)}">eski coin</span> ` : '';
      const dv = has(c.dv7) ? money(c.dv7) + '<br><small>7 gün ort.</small>' : has(c.dv24) ? money(c.dv24) + '<br><small>24 saat</small>' : DASH;
      const links = [extLink(c.home, 'site'), extLink(c.github, 'GitHub'), extLink(c.paper, 'teknik belge')].filter(Boolean).join(' · ');
      return `<tr><td class="t">${c.ta && bySym[c.sym] ? `<button type="button" data-sym="${esc(c.sym)}" aria-label="${esc(c.name)} grafiğini aç">${esc(c.sym)}</button>` : `<b>${esc(c.sym)}</b>`} <span class="name">${esc(c.name)}</span>${links ? `<br><small class="links">${links}</small>` : ''}</td>`
        + `<td class="t">${esc(EXCHANGE[c.exchange] || c.exchange)}<br><span class="num">${date(c.listed)}</span> <small>${c.age} gün</small></td>`
        + `<td>${money(c.cap)}<br><small>${has(c.rank) ? c.rank + '. sıra · ' : ''}${has(c.float) ? 'dolaşımda %' + fmt(c.float * 100, 0) : 'dolaşım bilinmiyor'}</small></td>`
        + `<td>${pct(c.sinceListing, 0)}</td><td>${pct(c.fromHigh, 0)}</td><td>${pct(c.r30, 0)}</td><td>${dv}</td>`
        + `<td class="t who">${fs.length ? fs.map(p => p.url ? extLink(p.url, p.name) : esc(p.name)).join(', ') : '<span class="muted">kayıt yok</span>'}</td>`
        + `<td class="t notes">${notes || older ? older + notes : DASH}</td></tr>`;
    }).join('')}</tbody></table>` : '<p>Bu filtreye uyan coin yok.</p>';
    const ex = Object.entries(N.exchanges || {}).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${EXCHANGE[k] || k} ${v}`).join(', ');
    const all = noteLabels({ notes: ['young', 'lowFloat', 'deep', 'thin', 'small'] }, th);
    el('newLegend').textContent = 'Dikkat sütunu: ' + all.map(n => `${n.short}: ${n.text}`).join('; ')
      + '; eski coin: borsaya yeni girdi, CoinGecko kaydı listelenmeden 30 günden önce başlıyor.';
    el('newScope').textContent = `Son ${N.newDays} gün: Binance’te listelenen coinler ve CoinGecko’nun piyasa değerine göre ilk ${N.top} coini içinde fiyat geçmişi bu kadar kısa olanlar (Binance’te ya da Bybit, OKX, KuCoin, Gate’te USDT paritesi olanlar). Borsalara göre: ${ex || '—'}. Son kapanış ${date(N.asOf)}.`;
  }
  function drawPeople() {
    if (!F) { el('peopleList').innerHTML = `<p class="muted">${F === null ? 'Yükleniyor…' : 'Kurucu verisi yüklenemedi.'}</p>`; return; }
    for (const c of N?.coins || []) if (!coinIndex[c.id]) coinIndex[c.id] = { sym: c.sym, name: c.name, rank: c.rank, cap: c.cap, since: c.sinceListing, ath: c.fromHigh, ta: false };
    const rows = peopleRows(F, coinIndex, { min: el('peopleMulti').checked ? 2 : 1, q: el('peopleFilter').value, sort: el('peopleSort').value });
    const all = Object.keys(F.people || {}).length;
    el('peopleCount').textContent = `${rows.length} / ${all} kişi`;
    el('peopleList').innerHTML = rows.length ? `<table class="mixed"><thead><tr><th class="t">Kurucu</th><th class="t">Bu sayfadaki coinleri: sıra, getiri, zirveden uzaklık</th><th>Coinlerinin piyasa değeri</th><th class="t">Kurduğu diğer kuruluşlar ve projeler</th></tr></thead><tbody>${rows.map(p =>
      `<tr><td class="t">${p.wiki ? extLink(p.wiki, p.name) : p.qid ? extLink('https://www.wikidata.org/wiki/' + p.qid, p.name) : esc(p.name) + (safeUrl(p.src) ? ' <small>(' + extLink(p.src, 'kaynak') + ')</small>' : '')}${p.n > 1 ? ' <span class="badge">' + p.n + ' proje</span>' : ''}</td>`
      + `<td class="t"><ul class="track">${p.coins.map(id => { const f = coinFacts(coinIndex[id]); return `<li>${coinRef(id)}${p.companies?.[id] ? ' <small>(' + esc(p.companies[id]) + ' kurucusu)</small>' : ''}${f.length ? ' <small>' + f.join(' · ') + '</small>' : ''}</li>`; }).join('')}</ul></td>`
      + `<td>${money(p.cap)}</td><td class="t">${p.others.length ? p.others.map(o => o.coin ? coinRef(o.coin, o.name) : esc(o.name)).join(', ') : DASH}</td></tr>`).join('')}</tbody></table>` : '<p>Bu filtreye uyan kişi yok.</p>';
    const cov = F.coverage || {};
    el('peopleScope').textContent = `${cov.withFounder ?? 0} / ${cov.coins ?? 0} coinde kurucu kaydı var (teknik analiz listesi ve yeni coinler). Kaynak: Wikidata (kurucu, yaratıcı, mucit; geliştiren kuruluşun kurucuları) ve kurucularını adıyla yazan İngilizce Wikipedia makaleleri. Wikipedia’dan alınan her ad, makalede “kurdu, yarattı, başlattı, icat etti” gibi bir fiille aynı cümlede geçiyorsa yayımlanır; geliştirmek, desteklemek ya da satın almak kurmak sayılmaz.`;
  }
  function readout(i) {
    const s = detail;
    el('readout').innerHTML = `<span class="num">${date(s.d[i])}</span> A ${esc(price(s.o[i]))} · Y ${esc(price(s.h[i]))} · D ${esc(price(s.l[i]))} · K <b>${esc(price(s.c[i]))}</b> · RSI ${has(s.rsi[i]) ? fmt(s.rsi[i], 0) : '—'} · MACD ${has(s.hist[i]) ? `<span class="${s.hist[i] >= 0 ? 'up' : 'down'}">${s.hist[i] >= 0 ? 'pozitif' : 'negatif'}</span>` : '—'}`;
  }
  function select(k) {
    if (!bySym[k]) return;
    sym = k; detail = null; el('cmpSaid').textContent = '';
    if (location.hash.slice(1) !== k) history.replaceState(null, '', '#' + k);
    drawCoin(); drawList(); syncChart();
    series(k).then(d => { if (sym === k) { detail = d; drawCoin(); } });
  }
  // The coin's daily series, or false when it is missing or from another day than the page's figures.
  function series(k) {
    if (!cache[k]) cache[k] = fetch('crypto/' + encodeURIComponent(k) + '.json', { cache: 'no-store' }).then(r => r.ok ? r.json() : null).catch(() => null)
      .then(d => d && d.date === data.asOf && Array.isArray(d.c) ? d : false);
    return cache[k];
  }

  // Comparison (kripto.compare.js): read when its section comes near; the choice stays in this browser.
  const KC = typeof KriptoCompare !== 'undefined' ? KriptoCompare : null;
  let slots = [], cmpDays = 180, cmpSeen = false, cmpAl = null, cmpRun = 0;
  const cmpOf = k => slots.indexOf(k);
  function cmpLoad() {
    let saved = null;
    try { saved = JSON.parse(localStorage.getItem(KC.KEY)); } catch { }
    slots = KC.clean(Array.isArray(saved) ? saved : ['BTC', 'ETH', 'SOL'], k => !!bySym[k]);
  }
  function cmpSave() { try { localStorage.setItem(KC.KEY, JSON.stringify(slots)); } catch { } }
  function cmpAdd(k) {
    const r = KC.add(slots, k);
    if (r.result === 'added') { slots = r.slots; cmpSave(); cmpSeen = true; drawCompare(); }
    return r.result === 'added' ? `${k} eklendi.` : r.result === 'there' ? `${k} zaten karşılaştırmada.` : 'Dört yer de dolu; önce bir coini çıkarın.';
  }
  // The chosen coins with the change on the read day (the last day unless the reader is on another).
  function cmpKey(i = null) {
    const n = cmpAl ? cmpAl.dates.length : 0, at = i === null ? n - 1 : i;
    const box = el('cmpKey'), now = slots.join();
    // The chips are built once per choice and only their figures change after that: rebuilding them while the reader
    // leaves the chart would swallow the click on ×.
    if (box.dataset.now !== now) {
      box.innerHTML = slots.map((s, k) => s ? `<span class="chip"><i class="k${k}"></i><b>${esc(s)}</b> <span data-chg="${esc(s)}"></span><button type="button" data-out="${esc(s)}" aria-label="${esc(bySym[s].name)} coinini karşılaştırmadan çıkar">×</button></span>` : '').join('') + '<span class="cmpday num"></span>';
      box.dataset.now = now;
    }
    for (const x of box.querySelectorAll('[data-chg]')) { const l = cmpAl && cmpAl.lines.find(y => y.sym === x.dataset.chg); x.innerHTML = l ? pct(l.chg[at]) : ''; }
    box.querySelector('.cmpday').textContent = cmpAl ? date(cmpAl.dates[at]) : '';
  }
  function cmpTable(list, btc) {
    const line = s => cmpAl && cmpAl.lines.find(x => x.sym === s), txt = (x, f) => has(x) ? f(x) : '—';
    const from = cmpAl ? date(cmpAl.start) : '', big = x => money(x).replace(/\u00a0\$$/, '');
    const rows = [
      cmpAl && [`Dönem değişimi <small>${from} kapanışından</small>`, c => pct(line(c.sym)?.chg.at(-1))],
      cmpAl && ['Dönemdeki en büyük düşüş <small>kapanışlarla</small>', c => { const l = line(c.sym); return pct(l ? KC.maxDrawdown(l.close) : null); }],
      cmpAl && ['BTC ile korelasyon <small>günlük getiriler, aynı dönem</small>', c => c.sym === 'BTC' || !btc || !line(c.sym) ? '—' : txt(KC.correlation(line(c.sym).close, cmpAl.dates.map(d => btc.get(d) ?? null)), x => fmt(x, 2))],
      ['Kapanış ($)', c => esc(price(c.close))], ['7 gün', c => pct(c.r7)], ['30 gün', c => pct(c.r30)], ['90 gün', c => pct(c.r90)], ['1 yıl', c => pct(c.r365)],
      ['Eğilim', c => `<span class="${c.trend === 'up' ? 'up' : c.trend === 'down' ? 'down' : ''}">${(TREND[c.trend] || '—').replace(' eğilimi', '')}</span>`],
      ['200 günlük ortalamaya göre', c => pct(c.vs200)], ['RSI (14)', c => txt(c.rsi, x => fmt(x, 0))], ['ADX (14)', c => txt(c.adx, x => fmt(x, 0))],
      ['Oynaklık <small>30 gün, yıllık</small>', c => txt(c.vol30, x => '%' + fmt(x * 100, 0))], ['Tüm zamanların zirvesinden', c => pct(c.athPct)],
      ['Piyasa değeri ($)', c => big(c.cap)], ['Tam seyreltilmiş değer ($)', c => big(c.fdv)],
    ].filter(Boolean);
    return `<table class="cmp"><thead><tr><th>Ölçü</th>${list.map(c => `<th><i class="k${cmpOf(c.sym)}"></i>${esc(c.sym)}</th>`).join('')}</tr></thead><tbody>${rows.map(([lab, f]) => `<tr><th scope="row">${lab}</th>${list.map(c => `<td>${f(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  }
  async function drawCompare() {
    if (!KC) return;
    const list = slots.filter(Boolean).map(s => bySym[s]), run = ++cmpRun;
    for (const b of el('cmpDays').children) b.setAttribute('aria-pressed', String(+b.dataset.days === cmpDays));
    if (!list.length) { cmpAl = null; el('cmpKey').innerHTML = ''; el('cmpKey').dataset.now = ''; el('cmpChart').innerHTML = ''; el('cmpChart').hidden = true; el('cmpTable').innerHTML = ''; el('cmpWhy').textContent = 'Henüz coin seçilmedi. Yukarıdan bir kod ekleyin.'; return; }
    const got = await Promise.all([...list.map(c => series(c.sym)), bySym.BTC ? series('BTC') : false]);
    if (run !== cmpRun) return;                              // a newer choice is being drawn
    const btcFile = got.pop(), files = got.filter(Boolean), lost = list.filter((c, i) => !got[i]).map(c => c.sym);
    cmpAl = files.length ? KC.align(files, cmpDays) : null;
    el('cmpChart').hidden = !cmpAl;
    cmpDraw(); cmpKey();
    el('cmpTable').innerHTML = cmpTable(list, btcFile ? new Map(btcFile.d.map((d, i) => [d, btcFile.c[i]])) : null);
    el('cmpWhy').textContent = [
      cmpAl ? `Değişim ${date(cmpAl.start)} kapanışına göre, son gün ${date(cmpAl.end)}; USDT cinsinden.` : 'Seçilen coinlerin ortak fiyat dönemi yok.',
      cmpAl && cmpAl.late.length ? `${cmpAl.late.join(', ')} geçmişi daha kısa olduğu için ${cmpDays} günlük dönem bu tarihten başlıyor.` : '',
      lost.length ? `${lost.join(', ')} grafik verisi yüklenemedi; grafikte yok.` : '',
    ].filter(Boolean).join(' ');
  }
  function cmpDraw() {
    if (!cmpAl) { el('cmpChart').innerHTML = ''; return; }
    const w = Math.max(280, Math.round(el('cmpChart').clientWidth));
    el('cmpChart').innerHTML = KC.chart(cmpAl, cmpOf, w, w < 520 ? 260 : 320);
    cmpAt = null;
  }
  let cmpAt = null;
  function cmpRead(i) {
    if (!cmpAl) return;
    cmpAt = i;
    const svg = el('cmpChart').querySelector('svg'), line = svg && svg.querySelector('.cross');
    if (line) { if (i === null) line.classList.remove('on'); else { const x = KC.xAt(i, svg.viewBox.baseVal.width, cmpAl.dates.length).toFixed(1); line.setAttribute('x1', x); line.setAttribute('x2', x); line.classList.add('on'); } }
    cmpKey(i);
  }
  if (KC) {
    cmpLoad();
    el('cmpDays').innerHTML = [30, 90, 180, 365].map(d => `<button type="button" data-days="${d}" aria-pressed="${d === cmpDays}">${d} gün</button>`).join('');
    el('cmpDays').addEventListener('click', e => { if (e.target.dataset.days) { cmpDays = +e.target.dataset.days; drawCompare(); } });
    el('cmpForm').addEventListener('submit', e => {
      e.preventDefault();
      const k = el('cmpInput').value.trim().toUpperCase();
      el('cmpNote').textContent = !k ? 'Bir coin kodu yazın.' : bySym[k] ? cmpAdd(k) : `“${k}” listede yok.`;
      if (bySym[k]) el('cmpInput').value = '';
    });
    el('cmpKey').addEventListener('click', e => {
      const b = e.target.closest('[data-out]'); if (!b) return;
      slots = KC.remove(slots, b.dataset.out); cmpSave(); el('cmpSaid').textContent = ''; el('cmpNote').textContent = `${b.dataset.out} çıkarıldı.`;
      drawCompare(); el('cmpInput').focus({ preventScroll: true });
    });
    el('cmpAdd').addEventListener('click', () => { el('cmpSaid').textContent = cmpAdd(sym); });
    const box = el('cmpChart');
    box.addEventListener('pointermove', e => { const r = box.getBoundingClientRect(); if (cmpAl) cmpRead(KC.indexAt(e.clientX - r.left, r.width, cmpAl.dates.length)); });
    box.addEventListener('pointerleave', () => cmpRead(null));
    box.addEventListener('blur', () => cmpRead(null));
    box.addEventListener('keydown', e => {
      if (!cmpAl || !['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) return;
      e.preventDefault();
      const n = cmpAl.dates.length, i = cmpAt === null ? n - 1 : cmpAt;
      cmpRead(e.key === 'Home' ? 0 : e.key === 'End' ? n - 1 : Math.max(0, Math.min(n - 1, i + (e.key === 'ArrowLeft' ? -1 : 1))));
    });
    if (typeof ResizeObserver !== 'undefined') { let w = 0; new ResizeObserver(() => { const now = box.clientWidth; if (now && now !== w) { w = now; if (cmpAl) { cmpDraw(); cmpKey(); } } }).observe(box); }
    if (typeof IntersectionObserver !== 'undefined') {
      const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); if (!cmpSeen) { cmpSeen = true; drawCompare(); } } }, { rootMargin: '400px' });
      io.observe(el('cmpBox'));
    } else drawCompare();
  } else el('cmpBox').hidden = el('cmpAdd').hidden = true;

  // Command palette (palette.box.js): coins, sections, ready filters, commands and the other pages.
  function paletteItems() {
    const out = [], go = id => () => PaletteBox.goTo(el(id));
    const act = (id, label, keys, run) => out.push({ kind: 'act', id, label, keys, run });
    for (const [id, label, keys] of [['marketTitle', 'Piyasa görünümü', 'korku acgozluluk hakimiyet'], ['lcTitle', 'Canlı grafik', 'tradingview mum cizim'], ['coinTitle', 'Teknik özet ve günlük grafik', 'rsi adx kurucu sinyal'], ['cmpTitle', 'Karşılaştır', 'kiyasla yan yana'], ['listTitle', 'Coin taraması', 'liste tablo'], ['newTitle', 'Yeni coinler', 'kesif listelenen'], ['peopleTitle', 'Kurucular ve geçmişleri', 'founder kisiler']])
      out.push({ kind: 'view', id: 'v:' + id, label, keys, run: go(id) });
    const filter = (id, label, keys, trend, rsi, sort) => out.push({ kind: 'filter', id: 'f:' + id, label, keys, run: () => { el('filter').value = ''; el('trend').value = trend; el('rsiZone').value = rsi; el('sort').value = sort; drawList(); PaletteBox.goTo(el('listTitle')); } });
    filter('up', 'Yükseliş eğilimindekiler', 'trend', 'up', '', 'rank'); filter('down', 'Düşüş eğilimindekiler', 'trend', 'down', '', 'rank');
    filter('low', 'RSI 30 ve altı', 'asiri satim', '', 'low', 'rsi'); filter('high', 'RSI 70 ve üstü', 'asiri alim', '', 'high', 'rsiHigh');
    filter('rel', 'BTC’ye göre en güçlüler (30 gün)', 'goreli guc', '', '', 'rel30'); filter('all', 'Süzgeçleri temizle', 'sifirla tumu', '', '', 'rank');
    if (KC) act('a:cmp', `${sym} coinini karşılaştırmaya ekle`, 'karsilastir kiyasla', () => { el('cmpNote').textContent = cmpAdd(sym); PaletteBox.goTo(el('cmpTitle')); });
    act('a:live', el('liveOn').checked ? 'Canlı fiyatları kapat' : 'Canlı fiyatları aç', 'anlik', () => el('liveOn').click());
    act('a:theme', 'Açık / koyu tema', 'tema degistir koyu acik karanlik renk', () => el('theme').click());
    for (const [id, label, href] of [['m:bist', 'BIST Mercek (Borsa İstanbul)', './'], ['m:abd', 'ABD Mercek (S&P 500, Nasdaq)', '../abd-mercek/'], ['m:egitim', 'Eğitim', 'egitim.html']])
      out.push({ kind: 'page', id, label, keys: 'sayfa git', run: () => { location.href = href; } });
    for (const c of coins) out.push({ kind: 'co', id: 'co:' + c.sym, code: c.sym, label: c.name, hint: has(c.rank) ? c.rank + '. sıra' : '', order: has(c.rank) ? c.rank : 1e6, run: () => { select(c.sym); PaletteBox.goTo(el('coinTitle')); } });
    return out;
  }
  if (typeof PaletteBox !== 'undefined' && typeof Palette !== 'undefined') PaletteBox.mount(document, window, Palette, {
    build: paletteItems, kinds: { co: 'Coin', filter: 'Filtre' }, button: el('theme'), title: 'Komut paleti: coin, bölüm, filtre',
    placeholder: 'Coin kodu ya da adı, bölüm, filtre…', short: 'Coin, bölüm ya da komut…', none: 'Coin kodu, coin adı ya da bölüm adı deneyin.' });

  // Live prices (kripto.live.js): shown beside the daily analysis, never used in it.
  const LV = typeof KriptoLive !== 'undefined' ? KriptoLive : null;
  const unsupported = LV ? coins.filter(c => !LV.venueKey(c)).length : coins.length;
  const clock = t => new Date(t).toLocaleTimeString('tr-TR', { timeZone: 'Europe/Istanbul' });
  let live = null;
  function liveCell(c) {
    const v = live && live.running() ? live.view(c) : null;
    if (!v) return DASH;
    return `<span class="${v.stale ? 'stale' : ''}"${v.stale ? ' title="Son fiyat eski: ' + clock(v.t) + '"' : ''}>${esc(price(v.price))} ${pct(v.sinceClose)}</span>`;
  }
  function coinLive(c) {
    if (!LV || !LV.venueKey(c)) return `<span class="muted">Bu coinin borsası (${esc(({ kucoin: 'KuCoin', bybit: 'Bybit' })[c.exchange] || c.exchange)}) tarayıcıdan okunamıyor: canlı fiyat yok.</span>`;
    const v = live && live.running() ? live.view(c) : null;
    if (!v) return `<span class="muted">${live && live.running() ? 'Canlı fiyat bekleniyor…' : 'Canlı fiyatlar kapalı.'}</span>`;
    return `Canlı <b class="num${v.stale ? ' stale' : ''}">${esc(price(v.price))}</b> · son kapanıştan ${pct(v.sinceClose)} · 24 saat ${pct(v.chg24)} · ${esc(LV.VENUES[LV.venueKey(c).venue])} ${clock(v.t)}${v.arrived ? ' (alındığı saat; borsa işlem saatini vermiyor)' : ''}${v.stale ? ' <span class="muted">(eski)</span>' : ''}`;
  }
  function paintLive() {
    for (const td of el('list').querySelectorAll('td[data-live]')) { const c = bySym[td.dataset.live]; if (c) td.innerHTML = liveCell(c); }
    const box = el('coinLive');
    if (box && bySym[sym]) box.innerHTML = coinLive(bySym[sym]);
    el('liveStatus').textContent = live && live.running() ? LV.statusText(live.status(), unsupported, clock) : (LV ? 'Kapalı.' : 'Canlı fiyat modülü yüklenemedi.');
  }
  let ageTimer = null;
  function setLive(on) {
    if (!LV) { el('liveOn').disabled = true; paintLive(); return; }
    if (on && !live) live = LV.createLive(coins, paintLive);
    if (on && live) { live.start(); if (ageTimer === null) ageTimer = setInterval(paintLive, 5000); }
    if (!on && live) { live.stop(); if (ageTimer !== null) { clearInterval(ageTimer); ageTimer = null; } }
    paintLive();
    syncChart();
  }
  // Live candlestick chart of the open coin (kripto.chart.js); loaded when its section first comes into view.
  const LC = typeof KriptoChart !== 'undefined' ? KriptoChart : null;
  let lc = null, lcSeen = typeof IntersectionObserver === 'undefined', iv = '1d';   // long view first
  try { const v = localStorage.getItem('mercek.kriptoIv'); if (LC && LC.INTERVALS.some(x => x.id === v)) iv = v; } catch { }
  const css = () => { const st = getComputedStyle(document.documentElement), v = k => st.getPropertyValue('--' + k).trim(); return { base: v('pane'), ink: v('ink'), muted: v('muted'), line: v('line'), up: v('up'), down: v('down') }; };
  const timeText = (sec, kind) => {
    const o = kind === 'date' || (kind === 'full' && iv === '1d') ? { day: '2-digit', month: '2-digit', year: kind === 'full' ? 'numeric' : undefined }
      : kind === 'time' ? { hour: '2-digit', minute: '2-digit' } : { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' };
    return new Date(sec * 1000).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul', ...o });
  };
  // TradingView's own chart first (kripto.tv.js); the page's chart when it cannot load or with ?grafik=basit.
  const TV = typeof KriptoTV !== 'undefined' ? KriptoTV : null;
  let tvState = TV && !/[?&]grafik=basit\b/.test(location.search) ? 'on' : 'off', tvKey = null, tvUnmount = null;
  const unmountTv = () => { if (tvUnmount) { tvUnmount(); tvUnmount = null; } tvKey = null; el('tvChart').hidden = true; };
  function syncTv(c) {
    const symbol = TV.tvSymbol(c);
    el('lcTools').hidden = true; el('lcChart').hidden = true; el('tvNote').hidden = true;
    if (lc) lc.stop(true);
    if (!lcSeen) { el('lcStatus').textContent = 'Grafik bu bölüme gelince yüklenir.'; return; }
    if (!el('liveOn').checked) { unmountTv(); el('lcStatus').textContent = 'Canlı fiyatlar kapalı: grafik yüklenmedi.'; return; }
    const light = document.documentElement.classList.contains('light'), key = symbol + '|' + light;
    el('tvChart').hidden = false;
    if (tvKey !== key) {
      if (tvUnmount) tvUnmount();
      tvKey = key;
      tvUnmount = TV.mount(el('tvChart'), TV.config(symbol, { light, interval: iv, colors: { pane: css().base } }), () => { tvState = 'failed'; unmountTv(); syncChart(); });
    }
    el('lcStatus').textContent = `TradingView grafiği (${symbol}): çizim araçları solda, göstergeler üstteki “Göstergeler” menüsünde. Bu sayfa çizimleri saklamaz; coin ya da tema değişince silinir.`;
  }
  function syncChart() {
    const c0 = bySym[sym];
    el('lcTitle').textContent = `Canlı grafik: ${c0.sym}/USDT`;
    if (tvState === 'on' && TV.tvSymbol(c0)) { syncTv(c0); return; }
    unmountTv();
    el('tvNote').hidden = tvState !== 'failed';
    el('lcTools').hidden = false;
    if (!LC) { el('lcStatus').textContent = 'Canlı grafik modülü yüklenemedi.'; el('lcChart').hidden = true; return; }
    const c = c0, vk = LV ? LV.venueKey(c) : null, tv = LC.tradingViewUrl(c);
    el('lcTv').hidden = !tv;
    if (tv) el('lcTv').href = tv;
    for (const b of el('lcIntervals').children) b.setAttribute('aria-pressed', String(b.dataset.iv === iv));
    const on = el('liveOn').checked && !document.hidden;
    if (!lcSeen) { el('lcStatus').textContent = on ? 'Grafik bu bölüme gelince yüklenir.' : LC.statusText({ mode: 'off' }, clock); return; }
    if (!lc) lc = LC.createLiveChart(el('lcChart'), typeof LightweightCharts !== 'undefined' ? LightweightCharts : null, st => {
      if (tvState === 'on' && TV.tvSymbol(bySym[sym])) return;      // TradingView's chart is shown instead
      el('lcStatus').textContent = LC.statusText(st, clock);
      el('lcChart').hidden = st.mode === 'unsupported' || st.mode === 'nolib';
    }, { colors: css, timeText });
    if (on || !vk) lc.show(vk, iv, c.exchange);
    else lc.stop(lc.status().key !== vk.key || lc.status().interval !== iv);
  }
  function drawList() {
    const rows = listing(coins, { q: el('filter').value, trend: el('trend').value, rsi: el('rsiZone').value, sort: el('sort').value });
    el('count').textContent = `${rows.length} / ${coins.length} coin`;
    el('list').innerHTML = rows.length ? `<table><thead><tr><th>Coin</th><th>Kapanış ($)</th><th>Canlı · kapanıştan</th><th>7 gün</th><th>30 gün</th><th>90 gün</th><th>1 yıl</th><th>Eğilim</th><th>RSI</th><th>SMA200’e göre</th><th>ADX</th><th>BTC’ye göre 30 gün</th><th>Zirveden</th><th>Son olay</th></tr></thead><tbody>${rows.map(c => {
      const s = c.signals?.[0];
      return `<tr${c.sym === sym ? ' class="active"' : ''}><td><button type="button" data-sym="${esc(c.sym)}" aria-label="${esc(c.name)} grafiğini aç">${esc(c.sym)}</button> <span class="name">${esc(c.name)}</span></td><td>${esc(price(c.close))}</td><td class="lv" data-live="${esc(c.sym)}">${liveCell(c)}</td><td>${pct(c.r7)}</td><td>${pct(c.r30)}</td><td>${pct(c.r90)}</td><td>${pct(c.r365, 0)}</td><td class="${c.trend === 'up' ? 'up' : c.trend === 'down' ? 'down' : ''}">${(TREND[c.trend] || '—').replace(' eğilimi', '')}</td><td class="${rsiZone(c.rsi) === 'high' ? 'up' : rsiZone(c.rsi) === 'low' ? 'down' : ''}">${has(c.rsi) ? fmt(c.rsi, 0) : '—'}</td><td>${pct(c.vs200, 0)}</td><td>${has(c.adx) ? fmt(c.adx, 0) : '—'}</td><td>${c.sym === 'BTC' ? DASH : pct(c.rel30)}</td><td>${pct(c.athPct, 0)}</td><td class="sig">${s ? `<span class="${signalClass(s.k)}" title="${esc(SIGNAL[s.k] || s.k)}">${esc((SIGNAL[s.k] || s.k).split(':')[0].replace(/ \(.*\)$/, ''))}</span> <span class="num">${date(s.d).slice(0, 5)}</span>` : DASH}</td></tr>`;
    }).join('')}</tbody></table>` : '<p>Bu filtreye uyan coin yok.</p>';
  }
  for (const id of ['list', 'newList', 'peopleList', 'founders']) el(id).addEventListener('click', e => { const b = e.target.closest('button[data-sym]'); if (b) { select(b.dataset.sym); el('coinTitle').scrollIntoView({ block: 'start' }); } });
  for (const id of ['newKind', 'newSort']) el(id).addEventListener('change', drawNew);
  el('newFilter').addEventListener('input', drawNew);
  el('peopleMulti').addEventListener('change', drawPeople);
  el('peopleFilter').addEventListener('input', drawPeople);
  el('peopleSort').addEventListener('change', drawPeople);
  const load = f => fetch(f, { cache: 'no-store' }).then(r => r.ok ? r.json() : false).catch(() => false);
  Promise.all([load('crypto-founders.json'), load('crypto-new.json')]).then(([f, n]) => {
    F = f && f.version === 'crypto-founders@1' ? f : false;
    N = n && n.version === 'crypto-new@1' && Array.isArray(n.coins) ? n : false;
    drawPeople(); drawNew(); drawCoin();
  });
  drawNew(); drawPeople();
  for (const id of ['filter', 'trend', 'rsiZone', 'sort']) el(id).addEventListener(id === 'filter' ? 'input' : 'change', drawList);
  el('ticker').addEventListener('change', () => { const k = el('ticker').value.trim().toUpperCase(); if (bySym[k]) select(k); });
  el('periods').addEventListener('click', e => { if (e.target.dataset.days) { days = +e.target.dataset.days; drawCoin(); } });
  for (const k of ['sma', 'bb']) el('show-' + k).addEventListener('change', e => { show = { ...show, [k]: e.target.checked }; drawCoin(); });
  window.addEventListener('hashchange', () => { const k = decodeURIComponent(location.hash.slice(1)).toUpperCase(); if (k !== sym && bySym[k]) select(k); });
  const skipped = Object.keys(data.skipped || {}).length;
  const ex = data.exchanges || {};
  const exText = Object.keys(ex).length ? ' Borsalara göre: ' + Object.entries(ex).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${({ binance: 'Binance', bybit: 'Bybit', okx: 'OKX', kucoin: 'KuCoin', gate: 'Gate' })[k] || k} ${v}`).join(', ') + '.' : '';
  el('scope').textContent = `${coins.length} coin: CoinGecko’nun piyasa değerine göre ilk 250 coini içinden, sabit coinler, sarılı tokenler ve altın, emtia ya da hisse senedi izleyen tokenler hariç, Binance’te ya da Bybit, OKX, KuCoin, Gate’te USDT paritesi olanlar.${exText} ${skipped} coin dışarıda (hiçbir borsada paritesi yok, fiyatı eşleşmiyor ya da geçmişi kısa).`;
  if (LC) {
    el('lcIntervals').innerHTML = LC.INTERVALS.map(x => `<button type="button" data-iv="${x.id}" aria-pressed="${x.id === iv}">${x.label}</button>`).join('');
    el('lcIntervals').addEventListener('click', e => {
      const v = e.target.dataset && e.target.dataset.iv;
      if (!v || v === iv) return;
      iv = v;
      try { localStorage.setItem('mercek.kriptoIv', iv); } catch { }
      syncChart();
    });
  }
  el('theme').addEventListener('click', () => { if (lc) lc.theme(); syncChart(); });
  el('desk').hidden = false;
  el('status').hidden = true;
  if (!lcSeen) {
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { lcSeen = true; io.disconnect(); syncChart(); } }, { rootMargin: '300px' });
    io.observe(el('lcBox'));
  }
  select(sym);
  let liveWanted = true;
  try { liveWanted = localStorage.getItem('mercek.kriptoLive') !== 'off'; } catch { }
  if (/[?&]canli=0\b/.test(location.search)) liveWanted = false;
  el('liveOn').checked = liveWanted; drawSources(bySym[sym]);
  el('liveOn').addEventListener('change', e => {
    try { localStorage.setItem('mercek.kriptoLive', e.target.checked ? 'on' : 'off'); } catch { }
    setLive(e.target.checked); drawSources(bySym[sym]);
  });
  document.addEventListener('visibilitychange', () => { if (el('liveOn').checked) setLive(!document.hidden); });
  setLive(liveWanted && !document.hidden);
}

if (typeof document !== 'undefined') {
  const root = document.documentElement, btn = document.getElementById('theme');
  const apply = light => { root.classList.toggle('light', light); document.querySelector('meta[name=theme-color]')?.setAttribute('content', light ? '#f1f5fb' : '#0e131b'); btn.textContent = light ? 'Koyu tema' : 'Açık tema'; };
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem('mercek.theme')); } catch { }
  apply(saved === 'light');
  btn.onclick = () => { const light = !root.classList.contains('light'); apply(light); try { localStorage.setItem('mercek.theme', JSON.stringify(light ? 'light' : 'dark')); } catch { } };
  // Long tables open on their first rows; a button shows the rest (the choice holds while the table re-renders).
  for (const [id, n] of [['list', 25], ['newList', 15], ['peopleList', 12]]) {
    const box = document.getElementById(id); if (!box) continue;
    const more = document.createElement('button');
    more.type = 'button'; more.className = 'more'; more.hidden = true;
    box.after(more);
    box.classList.add('clip');
    const sync = () => {
      const rows = box.querySelectorAll(':scope table > tbody > tr').length;
      more.hidden = rows <= n;
      more.textContent = box.classList.contains('clip') ? `Tümünü göster (${rows})` : `İlk ${n} satırı göster`;
    };
    more.onclick = () => { box.classList.toggle('clip'); sync(); if (box.classList.contains('clip')) box.scrollIntoView({ block: 'nearest' }); };
    new MutationObserver(sync).observe(box, { childList: true, subtree: true });
  }
  fetch('crypto.json', { cache: 'no-store' }).then(r => r.json()).then(boot).catch(() => {
    document.getElementById('status').textContent = 'Kripto verisi yüklenemedi. BIST ya da ABD sayfasına dönebilirsiniz.';
  });
}
if (typeof module !== 'undefined') module.exports = { price, pct, money, listing, chart, extent, path, hoverIndex, rsiZone, signalClass, esc, date, SIGNAL, TREND, safeUrl, extLink, noteLabels, newRows, foundersOf, peopleRows, capOf, coinFacts, coinSources };
