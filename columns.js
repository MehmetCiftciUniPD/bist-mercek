// List columns (screener): presets over fields that already exist in data.json, a custom view chosen by the
// visitor (kept in this browser), and which columns stay visible on narrow screens. The value getters and cell
// renderers live in page.html (they need its formatters); this file only says what each column is and which show.
(function (root) {
  'use strict';
  // key -> [label, short description shown in the chooser]
  const META = {
    c: ['Şirket', 'Kod ve kısa ad'],
    s: ['Sektör', 'KAP sektörü'],
    px: ['Fiyat', 'Gecikmeli fiyat ya da son kapanış'],
    chg: ['Günlük', 'Son kapanışa göre değişim'],
    // The official table's windows: 7 and 30 calendar days back, dividends counted (measured on 19 sessions of December 2026).
    wk: ['1 hafta', 'Son 7 gün, temettü dahil, %'],
    mo: ['1 ay', 'Son 30 gün, temettü dahil, %'],
    ytd: ['Yılbaşı', 'Yılbaşından beri, temettü dahil, %'],
    tl1: ['1 yıl (TL)', '1 yıllık fiyat değişimi, TL'],
    usd: ['1 yıl ($)', '1 yıllık fiyat değişimi, dolar bazında'],
    rel: ['1 yıl XU100', "1 yıllık değişim, BIST 100'e göre"],
    dd: ['Zirveden', '52 haftalık zirveye uzaklık'],
    lo52: ['52 hafta dip', 'Son 52 haftanın en düşük kapanışı (günlük kapanışlar; günlük serisi olmayan hissede haftalık)'],
    rv20: ['Göreli hacim', 'Son seansın hacmi ÷ önceki 20 seansın ortalaması; 1 = olağan'],
    pspk: ['52 hafta', 'Haftalık kapanış çizgisi, son 52 hafta (fiyat serisindeki kırılmadan sonrası); kesikli çizgi başladığı düzey. Satır ekrana gelince indirilir.'],
    smcT: ['Fiyat yapısı', 'Smart money yapısı (yükseliş / düşüş)'],
    smcB: ['Son kırılım', 'Smart money: son yapı kırılımının yönü, türü ve kaç seans önce olduğu, son kapanışa göre. CHoCH: yön değişimi, BOS: eğilimin devamı. Geri döndü: fiyat kırılan seviyenin gerisine döndü'],
    smcZ: ['Bölge', 'Smart money: son kapanış, son salınım aralığının ucuz (indirim) mu pahalı (premium) yarısında mı'],
    mc: ['Piyasa değeri', 'TL'],
    pe: ['F/K', 'Fiyat / kazanç'],
    pb: ['PD/DD', 'Piyasa değeri / defter değeri'],
    roe: ['Özk. kârlılığı', 'Yıllık kâr (son 12 ay, yoksa son yıl) / ana ortaklık özkaynağı; ≈ banka ve sigortada enflasyondan arındırılmış yaklaşık değer'],
    roic: ['ROIC', 'Vergi sonrası faaliyet kârı / yatırılan sermaye (özkaynak + finansal borç − nakit ve kısa vadeli finansal yatırımlar); son 12 ay, yoksa son yıl'],
    eqa: ['Özkaynak/varlık', 'Özkaynak / toplam varlık'],
    nde: ['Net borç/özk.', 'Net borç / özkaynak'],
    lev: ['Net borç/FAVÖK', 'Finans şirketlerinde hesaplanmaz'],
    f: ['F-Skor', 'Piotroski, 9 üzerinden'],
    z: ["Altman Z''", 'Finans şirketlerinde hesaplanmaz'],
    rev: ['Hasılat 12 ay', 'Son 12 ayın hasılatı, son bilançonun parasıyla, TL'],
    ni: ['Net kâr 12 ay', 'Son 12 ayın net kârı (ana ortaklık), son bilançonun parasıyla, TL; F/K’daki kâr'],
    revG: ['Hasılat artışı', 'Şirketin son mali yılı, bir önceki yıla göre. Enflasyon muhasebesi uygulayanlarda reel (iki yıl aynı parayla), uygulamayanlarda ve bankalarda nominal; belirlenemeyenlerde boş. Şirket önceki yılı son raporunda değiştirdiyse yeni rakamına göre'],
    niG: ['Kâr artışı', 'Şirketin son mali yılı, bir önceki yıla göre, iki yıl da kârlıysa. Enflasyon muhasebesi uygulayanlarda reel, ötekilerde nominal'],
    revC: ['Hasılat 5 yıl', 'Son mali yıla kadar beş yılın yıllık bileşik büyümesi, nominal TL'],
    spark: ['Net kâr 6 yıl', 'Son altı mali yılın net kârı'],
    last: ['Son dönem', 'Son mali tablo dönemi'],
    val: ['Değer skoru', 'Faktör puanı, 0–100'],
    mom: ['Momentum skoru', 'Faktör puanı, 0–100'],
    qual: ['Kalite skoru', 'Faktör puanı, 0–100'],
    fs: ['Sektör içi faktör', 'Sektör içi bileşik faktör puanı, 0–100'],
    isy: ['İş Y. hedef', 'İş Yatırım hedef fiyatına uzaklık'],
    cons: ['Konsensüs', 'Kurum hedef ortalamasına uzaklık'],
    vol1: ['Oynaklık', 'Yıllık, son 1 yıl'],
    beta1: ['Beta', "BIST 100'e göre, 1 yıl"],
    mdd3: ['En büyük düşüş', 'Son 3 yıl'],
    adv: ['İşlem hacmi', 'Günlük ortalama, 20 gün'],
    dc: ['Veri kontrolü', 'Mali tablo ve fiyat verisinin 8 kontrolünden kaçı geçti; yatırım puanı değildir'],
    bbr: ['Geri alım / sermaye', 'Geri alınan payların sermayeye oranı, KAP bildirimlerindeki son toplam (bir ayın alımı değil); şirket oran yazmadıysa programdaki alımlardan hesaplanır. Son 30 günde geri alım bildirimi olmayanlarda boş'],
    ins: ['Patron net', 'Son 30 gün, adet'],
    fhc: ['Fon payı', 'Tasfiye fonlarındaki pay, sermayeye oranı (%)'],
    frn: ['Yabancı payı', 'Takasta yabancı oranı'],
    frw: ['Yabancı (hafta)', 'Yabancı payındaki haftalık değişim, puan'],
    divD: ['Kâr payı bildirimi', 'Son nakit kâr payı bildiriminin KAP tarihi; sitenin kayıtları başlamadan önceki kararlar burada yok'],
    divG: ['Pay başı brüt', 'Son bildirilen nakit kâr payı, pay başı brüt TL; taksitliyse toplamı'],
    divY: ['Son kâr payı / fiyat', 'Son bildirilen brüt tutar (taksitliyse toplamı) ÷ bugünkü fiyat; yıllık verim değildir, sonrasında bölünme ya da bedelsiz varsa boş'],
  };
  const PRESETS = [
    ['genel', 'Genel bakış', ['c', 's', 'px', 'chg', 'mc', 'bbr', 'fhc', 'dd', 'usd', 'smcT', 'pe', 'pb', 'f', 'rev', 'ni', 'spark', 'last']],
    ['temel', 'Temel analiz', ['c', 'px', 'pe', 'pb', 'f', 'roe', 'roic', 'eqa', 'nde', 'z', 'mc', 'rev', 'ni', 'last']],
    ['teknik', 'Teknik analiz', ['c', 'px', 'wk', 'pspk', 'mo', 'ytd', 'chg', 'dd', 'smcT', 'smcZ', 'tl1', 'rel', 'vol1']],
    ['smart', 'Smart money', ['c', 'px', 'smcB', 'smcT', 'smcZ', 'chg', 'rv20', 'wk', 'mo', 'dd', 'adv']],
    ['deger', 'Değerleme', ['c', 'px', 'pe', 'pb', 'val', 'isy', 'cons', 'mc', 'dd']],
    ['buyume', 'Büyüme', ['c', 'px', 'revG', 'niG', 'revC', 'spark', 'rev', 'ni', 'last']],
    ['risk', 'Risk', ['c', 'px', 'vol1', 'beta1', 'mdd3', 'dd', 'adv', 'rv20', 'z', 'lev', 'dc']],
    ['kurum', 'Kurumsal hareketler', ['c', 'px', 'bbr', 'ins', 'frw', 'fhc', 'frn', 'isy', 'chg']],
    ['temettu', 'Temettü', ['c', 'px', 'divY', 'divD', 'divG', 'mc', 'pe']],
    ['ozel', 'Benim görünümüm', null],
  ];
  const KEY = 'mercek.cols.v1';
  const FIXED = ['c'];   // the company column is always first

  // Stored view: { preset, custom }. Unknown keys are dropped; an empty custom list falls back to the overview.
  function readView(raw) {
    let x = raw;
    if (typeof raw === 'string') { try { x = JSON.parse(raw); } catch { x = null; } }
    x = x && typeof x === 'object' ? x : {};
    const preset = PRESETS.some(p => p[0] === x.preset) ? x.preset : 'genel';
    const custom = Array.isArray(x.custom) ? [...new Set(x.custom.filter(k => typeof k === 'string' && Object.hasOwn(META, k) && !FIXED.includes(k)))] : [];
    return { preset, custom };
  }
  // Ordered column keys for a view.
  function columns(view) {
    const p = PRESETS.find(x => x[0] === view.preset) || PRESETS[0];
    if (p[2]) return p[2].slice();
    return view.custom.length ? [...FIXED, ...view.custom] : PRESETS[0][2].slice();
  }
  // Which columns give way first on narrow screens: the first three always show, the fourth from 761 px (so the
  // narrow Terminal list shows four whole columns), the rest only on a wide list (container classes cq1..cq9 in
  // page.html, in order).
  function prio(i) {
    if (i < 3) return '';
    if (i < 4) return 'hide-s';
    return `hide-s hide-m cq${Math.min(9, i - 3)}`;
  }
  // Lowest first for the multiples (cheapest on top), largest first for everything else; names A to Z.
  function sortDir(key) { return ['pe', 'pb', 'c', 's'].includes(key) ? 1 : -1; }
  // A preset sorts by its lead column (the third, after company and price); the overview by market value.
  function defaultSort(view) {
    const cols = columns(view);
    return view.preset === 'genel' || cols.length < 3 ? 'mc' : cols[2];
  }
  // Custom view edits: add or remove a column, move one left or right.
  function toggle(custom, key) {
    if (!META[key] || FIXED.includes(key)) return custom.slice();
    return custom.includes(key) ? custom.filter(k => k !== key) : [...custom, key];
  }
  function move(custom, key, dir) {
    const i = custom.indexOf(key), j = i + dir;
    if (i < 0 || j < 0 || j >= custom.length) return custom.slice();
    const out = custom.slice();
    [out[i], out[j]] = [out[j], out[i]];
    return out;
  }
  // Growth from two values: null unless both are positive (a change from a loss is not a growth rate).
  function growth(a, b) {
    return typeof a === 'number' && typeof b === 'number' && a > 0 && b > 0 ? (b / a - 1) * 100 : null;
  }
  function cagr(a, b, years) {
    return typeof a === 'number' && typeof b === 'number' && a > 0 && b > 0 && years > 0 ? (Math.pow(b / a, 1 / years) - 1) * 100 : null;
  }

  // Weekly closes for the list's price line (column pspk): only after a price break (as the file's chart), positive
  // closes, the 52 weeks up to the last close. Null with fewer than 8 closes. `old` when the last close is more than
  // 21 days before `today` (days since 1970). Nothing is filled in: a missing week is simply not a point.
  function priceLine(p, today, weeks = 52) {
    if (!p || !Array.isArray(p.d) || !Array.isArray(p.c)) return null;
    let k = 0;
    if (p.brk && Number.isFinite(p.brk.d)) { const i = p.d.findIndex(d => d >= p.brk.d); if (i > 0) k = i; }
    const d = [], c = [];
    for (let i = k; i < p.d.length; i++) if (Number.isFinite(p.d[i]) && Number.isFinite(p.c[i]) && p.c[i] > 0) { d.push(p.d[i]); c.push(p.c[i]); }
    if (!d.length) return null;
    const to = d[d.length - 1], start = d.findIndex(x => x >= to - weeks * 7);
    if (d.length - start < 8) return null;
    return { c: c.slice(start), d: d.slice(start), from: d[start], to, old: Number.isFinite(today) && today - to > 21 };
  }

  // A price line's SVG polylines, x by date: a gap of more than `maxGap` days between closes (a missing or rejected
  // week) splits the line, so it is not drawn across. Returns { parts: ['x,y x,y', ...], end: [x, y], y0 } or null.
  function linePaths(pl, w, h, maxGap = 10) {
    if (!pl || !Array.isArray(pl.c) || !Array.isArray(pl.d) || pl.c.length < 2 || pl.c.length !== pl.d.length) return null;
    const lo = Math.min(...pl.c), hi = Math.max(...pl.c), span = hi - lo || 1, t0 = pl.d[0], tw = pl.d[pl.d.length - 1] - t0 || 1;
    const pt = i => [+((pl.d[i] - t0) / tw * w).toFixed(1), +(h - 1 - (pl.c[i] - lo) / span * (h - 2)).toFixed(1)];
    const parts = [];
    let cur = [];
    for (let i = 0; i < pl.c.length; i++) {
      if (i && pl.d[i] - pl.d[i - 1] > maxGap) { parts.push(cur); cur = []; }
      cur.push(pt(i).join(','));
    }
    parts.push(cur);
    return { parts: parts.filter(x => x.length > 1).map(x => x.join(' ')), end: pt(pl.c.length - 1), y0: pt(0)[1], gaps: parts.length - 1 };
  }

  const api = { META, PRESETS, KEY, FIXED, readView, columns, prio, defaultSort, sortDir, toggle, move, growth, cagr, priceLine, linePaths };
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.Columns = api;
})(typeof window !== 'undefined' ? window : globalThis);
