'use strict';
// Indicators for the technical chart (prochart.js) and their usage notes (also shown on the education page).
// Formulas are the published, public ones, written here from their definitions (no third-party code is copied):
// J. Welles Wilder (RSI, ATR, ADX, Parabolic SAR; "New Concepts in Technical Trading Systems", 1978), John Bollinger,
// Chester Keltner / Linda Raschke (ATR form of the Keltner channel), Richard Donchian, Goichi Hosoda (Ichimoku),
// Alan Hull, Olivier Seban (Supertrend), Tushar Chande (Aroon, Stochastic RSI with Stanley Kroll), Gene Quong and
// Avrum Soudack (MFI), Marc Chaikin (CMF), Larry Williams (%R), Bill Williams (Awesome Oscillator), John Carter
// (TTM Squeeze; the momentum line as in LazyBear's open-source "Squeeze Momentum" script on TradingView), Joseph
// Granville (OBV). Parameters are the commonly used ones (most match TradingView's defaults). Reference for the definitions:
// StockCharts ChartSchool (chartschool.stockcharts.com).
// Rules: a value is left empty (null) until its window is full; an indicator that needs volume is empty over any
// window with a missing volume (never counted as 0).
(function () {
const fin = x => typeof x === 'number' && Number.isFinite(x);

// Rolling helpers over arrays that may hold null (a window with a null gives null).
function sma(a, n) {
  return a.map((_, i) => {
    if (i < n - 1) return null;
    let s = 0;
    for (let j = i - n + 1; j <= i; j++) { if (!fin(a[j])) return null; s += a[j]; }
    return s / n;
  });
}
function wma(a, n) {
  const den = n * (n + 1) / 2;
  return a.map((_, i) => {
    if (i < n - 1) return null;
    let s = 0;
    for (let k = 0; k < n; k++) { const v = a[i - n + 1 + k]; if (!fin(v)) return null; s += v * (k + 1); }
    return s / den;
  });
}
// Exponential (alpha = 2/(n+1)) or Wilder's (alpha = 1/n) average, seeded with the simple average of the first n values
// of the first unbroken run; a null after the seed breaks the series (null until a new run of n values).
function smooth(a, n, alpha) {
  const out = Array(a.length).fill(null);
  let prev = null, run = 0, sum = 0;
  for (let i = 0; i < a.length; i++) {
    const v = a[i];
    if (!fin(v)) { prev = null; run = 0; sum = 0; continue; }
    if (prev === null) { run++; sum += v; if (run === n) { prev = sum / n; out[i] = prev; } continue; }
    prev = prev + alpha * (v - prev); out[i] = prev;
  }
  return out;
}
const ema = (a, n) => smooth(a, n, 2 / (n + 1));
const rma = (a, n) => smooth(a, n, 1 / n);
function highest(a, n, i) { let m = -Infinity; for (let j = i - n + 1; j <= i; j++) { if (!fin(a[j])) return null; if (a[j] > m) m = a[j]; } return m; }
function lowest(a, n, i) { let m = Infinity; for (let j = i - n + 1; j <= i; j++) { if (!fin(a[j])) return null; if (a[j] < m) m = a[j]; } return m; }
const roll = (a, n, f) => a.map((_, i) => (i < n - 1 ? null : f(a, n, i)));
function stdev(a, n) {   // population standard deviation, as Bollinger bands use
  const m = sma(a, n);
  return a.map((_, i) => {
    if (m[i] === null) return null;
    let s = 0;
    for (let j = i - n + 1; j <= i; j++) s += (a[j] - m[i]) ** 2;
    return Math.sqrt(s / n);
  });
}
function trueRange(b) { return b.map((x, i) => (i === 0 ? x.high - x.low : Math.max(x.high - x.low, Math.abs(x.high - b[i - 1].close), Math.abs(x.low - b[i - 1].close)))); }
function rsi(c, n) {
  const up = c.map((v, i) => (i === 0 || !fin(v) || !fin(c[i - 1]) ? null : Math.max(v - c[i - 1], 0)));
  const dn = c.map((v, i) => (i === 0 || !fin(v) || !fin(c[i - 1]) ? null : Math.max(c[i - 1] - v, 0)));
  const au = rma(up, n), ad = rma(dn, n);
  return c.map((_, i) => (au[i] === null || ad[i] === null ? null : ad[i] === 0 ? (au[i] === 0 ? 50 : 100) : 100 - 100 / (1 + au[i] / ad[i])));
}
// Least-squares line through the last n values, read at the last point (TradingView's linreg(src, n, 0)).
function linreg(a, n) {
  return a.map((_, i) => {
    if (i < n - 1) return null;
    let sx = 0, sy = 0, sxy = 0, sxx = 0;
    for (let k = 0; k < n; k++) { const y = a[i - n + 1 + k]; if (!fin(y)) return null; sx += k; sy += y; sxy += k * y; sxx += k * k; }
    const slope = (n * sxy - sx * sy) / (n * sxx - sx * sx), icpt = (sy - slope * sx) / n;
    return icpt + slope * (n - 1);
  });
}
// On-balance volume (Granville): running sum of the volume of up closes minus down closes. KLineChart's own OBV counts a
// missing volume as 0; here that bar is empty and the sum starts again after it (only the slope of OBV is read).
function obv(b) {
  let sum = null;
  return b.map((x, i) => {
    if (!fin(x.volume)) { sum = null; return { obv: null }; }
    const p = i ? b[i - 1].close : null;
    sum = sum === null ? 0 : sum + (x.close > p ? x.volume : x.close < p ? -x.volume : 0);
    return { obv: sum };
  });
}
const col = (b, k) => b.map(x => (fin(x[k]) ? x[k] : null));
const vols = b => b.map(x => (fin(x.volume) ? x.volume : null));

// ---- calculations: (bars, params) -> array of objects keyed like the figures ----
const CALC = {
  HMA(b, [n]) {
    const c = col(b, 'close'), h = Math.max(1, Math.floor(n / 2)), s = Math.max(1, Math.round(Math.sqrt(n)));
    const w1 = wma(c, h), w2 = wma(c, n), d = c.map((_, i) => (w1[i] === null || w2[i] === null ? null : 2 * w1[i] - w2[i]));
    return wma(d, s).map(v => ({ hma: v }));
  },
  SUPERTREND(b, [n, m]) {
    const atr = rma(trueRange(b), n), out = b.map(() => ({}));
    let lo = null, hi = null, trend = 1;
    for (let i = 0; i < b.length; i++) {
      if (atr[i] === null) continue;
      const mid = (b[i].high + b[i].low) / 2, bl = mid - m * atr[i], bu = mid + m * atr[i], pc = i ? b[i - 1].close : null;
      const nlo = lo !== null && pc > lo ? Math.max(bl, lo) : bl, nhi = hi !== null && pc < hi ? Math.min(bu, hi) : bu;
      if (lo !== null) { if (trend === -1 && b[i].close > hi) trend = 1; else if (trend === 1 && b[i].close < lo) trend = -1; }
      lo = nlo; hi = nhi;
      out[i] = trend === 1 ? { up: lo, dir: 1 } : { dn: hi, dir: -1 };
    }
    return out;
  },
  ICHIMOKU(b, [t, k, s]) {
    const h = col(b, 'high'), l = col(b, 'low'), c = col(b, 'close'), shift = k - 1;
    const mid = n => h.map((_, i) => (i < n - 1 ? null : (highest(h, n, i) + lowest(l, n, i)) / 2));
    const ten = mid(t), kij = mid(k), sb = mid(s);
    return b.map((_, i) => {
      const j = i - shift, a = j >= 0 && ten[j] !== null && kij[j] !== null ? (ten[j] + kij[j]) / 2 : null;
      return { tenkan: ten[i], kijun: kij[i], spanA: a, spanB: j >= 0 ? sb[j] : null, chikou: i + shift < b.length ? c[i + shift] : null };
    });
  },
  KC(b, [n, m, an]) {
    const mid = ema(col(b, 'close'), n), atr = rma(trueRange(b), an);
    return b.map((_, i) => (mid[i] === null || atr[i] === null ? { mid: mid[i] } : { up: mid[i] + m * atr[i], mid: mid[i], dn: mid[i] - m * atr[i] }));
  },
  DC(b, [n]) {
    const h = col(b, 'high'), l = col(b, 'low');
    return b.map((_, i) => { if (i < n - 1) return {}; const u = highest(h, n, i), d = lowest(l, n, i); return { up: u, mid: (u + d) / 2, dn: d }; });
  },
  VWAP(b, [n]) {
    const v = vols(b), pv = b.map((x, i) => (v[i] === null ? null : ((x.high + x.low + x.close) / 3) * v[i]));
    const sp = sma(pv, n), sv = sma(v, n);
    return b.map((_, i) => ({ vwap: sp[i] !== null && sv[i] ? sp[i] / sv[i] : null }));
  },
  ATR(b, [n]) { return rma(trueRange(b), n).map(v => ({ atr: v })); },
  ADX(b, [n, sm]) {
    const pdm = b.map((x, i) => { if (!i) return null; const u = x.high - b[i - 1].high, d = b[i - 1].low - x.low; return u > d && u > 0 ? u : 0; });
    const mdm = b.map((x, i) => { if (!i) return null; const u = x.high - b[i - 1].high, d = b[i - 1].low - x.low; return d > u && d > 0 ? d : 0; });
    const tr = trueRange(b).map((v, i) => (i ? v : null)), atr = rma(tr, n), p = rma(pdm, n), m = rma(mdm, n);
    const pdi = b.map((_, i) => (atr[i] ? 100 * p[i] / atr[i] : null)), mdi = b.map((_, i) => (atr[i] ? 100 * m[i] / atr[i] : null));
    const dx = b.map((_, i) => (pdi[i] === null || mdi[i] === null ? null : pdi[i] + mdi[i] === 0 ? 0 : 100 * Math.abs(pdi[i] - mdi[i]) / (pdi[i] + mdi[i])));
    const adx = rma(dx, sm);
    return b.map((_, i) => ({ adx: adx[i], pdi: pdi[i], mdi: mdi[i] }));
  },
  AROON(b, [n]) {
    return b.map((_, i) => {
      if (i < n) return {};
      let hi = i - n, lo = i - n;
      for (let j = i - n; j <= i; j++) { if (b[j].high >= b[hi].high) hi = j; if (b[j].low <= b[lo].low) lo = j; }
      return { up: 100 * (n - (i - hi)) / n, dn: 100 * (n - (i - lo)) / n };
    });
  },
  STOCHRSI(b, [k, d, rl, sl]) {
    const r = rsi(col(b, 'close'), rl);
    const st = r.map((v, i) => { if (v === null || i < sl - 1) return null; const hh = highest(r, sl, i), ll = lowest(r, sl, i); return hh === null || hh === ll ? null : 100 * (v - ll) / (hh - ll); });
    const K = sma(st, k), D = sma(K, d);
    return b.map((_, i) => ({ k: K[i], d: D[i] }));
  },
  WPR(b, [n]) {
    const h = col(b, 'high'), l = col(b, 'low');
    return b.map((x, i) => { if (i < n - 1) return {}; const hh = highest(h, n, i), ll = lowest(l, n, i); return { wr: hh === ll ? null : -100 * (hh - x.close) / (hh - ll) }; });
  },
  MFI(b, [n]) {
    const v = vols(b), tp = b.map(x => (x.high + x.low + x.close) / 3);
    return b.map((_, i) => {
      if (i < n) return {};
      let pos = 0, neg = 0;
      for (let j = i - n + 1; j <= i; j++) {
        if (v[j] === null) return { mfi: null };
        const f = tp[j] * v[j];
        if (tp[j] > tp[j - 1]) pos += f; else if (tp[j] < tp[j - 1]) neg += f;
      }
      return { mfi: pos + neg === 0 ? null : 100 * pos / (pos + neg) };
    });
  },
  CMF(b, [n]) {
    const v = vols(b), mfv = b.map((x, i) => (v[i] === null ? null : (x.high === x.low ? 0 : ((x.close - x.low) - (x.high - x.close)) / (x.high - x.low)) * v[i]));
    const a = sma(mfv, n), sv = sma(v, n);
    return b.map((_, i) => ({ cmf: a[i] !== null && sv[i] ? a[i] / sv[i] : null }));
  },
  SQZ(b, [n, bm, km]) {
    const c = col(b, 'close'), h = col(b, 'high'), l = col(b, 'low');
    const basis = sma(c, n), dev = stdev(c, n), rng = sma(trueRange(b), n);
    const src = c.map((v, i) => { if (basis[i] === null) return null; const mid = (highest(h, n, i) + lowest(l, n, i)) / 2; return v - (mid + basis[i]) / 2; });
    const mom = linreg(src, n);
    return b.map((_, i) => {
      if (basis[i] === null || rng[i] === null) return { mom: mom[i] };
      const ub = basis[i] + bm * dev[i], lb = basis[i] - bm * dev[i], uk = basis[i] + km * rng[i], lk = basis[i] - km * rng[i];
      return { mom: mom[i], on: lb > lk && ub < uk ? 1 : lb < lk && ub > uk ? 0 : 2 };
    });
  },
  // Benchmark on the price scale: BIST 100 rebased to the first bar in view. It needs the benchmark's weekly
  // closes and the chart's own bars; both arrive as the indicator's extendData { bench, key, bars } (prochart.js
  // builds them through relativeLine), so the calculation here is just the alignment the chart gives it.
  BENCH(b, _params, ind) {
    const e = ind && ind.extendData;
    if (!e || !e.line) return b.map(() => ({ bench: null }));
    const at = new Map(e.line.map(p => [p.timestamp, p.value]));
    return b.map(x => ({ bench: at.has(x.timestamp) ? at.get(x.timestamp) : null }));
  },
};

// Menu, in TradingView's groups. kind: 'builtin' (KLineChart's own, with these parameters) or 'custom' (CALC above).
// main: drawn on the price pane. needs: 'hl' (high and low), 'v' (volume) — left out on a close-only line.
const OBV_FIG = [{ key: 'obv', title: 'OBV: ', type: 'line' }];
const DEFS = [
  { k: 'MA', name: 'Hareketli ortalama', cat: 'Trend', main: true, kind: 'builtin', params: [20, 50, 200] },
  { k: 'EMA', name: 'Üssel ortalama', cat: 'Trend', main: true, kind: 'builtin', params: [20, 50] },
  { k: 'HMA', name: 'Hull ortalaması', cat: 'Trend', main: true, kind: 'custom', params: [9] },
  { k: 'SUPERTREND', name: 'Supertrend', cat: 'Trend', main: true, kind: 'custom', params: [10, 3], needs: 'hl' },
  { k: 'ICHIMOKU', name: 'Ichimoku bulutu', cat: 'Trend', main: true, kind: 'custom', params: [9, 26, 52], needs: 'hl' },
  { k: 'SAR', name: 'Parabolik SAR', cat: 'Trend', main: true, kind: 'builtin', needs: 'hl' },
  { k: 'ADX', name: 'ADX / DMI', cat: 'Trend', kind: 'custom', params: [14, 14], needs: 'hl' },
  { k: 'AROON', name: 'Aroon', cat: 'Trend', kind: 'custom', params: [14], needs: 'hl' },
  { k: 'BOLL', name: 'Bollinger bantları', cat: 'Oynaklık ve kanallar', main: true, kind: 'builtin', params: [20, 2] },
  { k: 'KC', name: 'Keltner kanalı', cat: 'Oynaklık ve kanallar', main: true, kind: 'custom', params: [20, 2, 10], needs: 'hl' },
  { k: 'DC', name: 'Donchian kanalı', cat: 'Oynaklık ve kanallar', main: true, kind: 'custom', params: [20], needs: 'hl' },
  { k: 'ATR', name: 'ATR (ortalama gerçek aralık)', cat: 'Oynaklık ve kanallar', kind: 'custom', params: [14], needs: 'hl' },
  { k: 'SQZ', name: 'Sıkışma momentumu (SQZ)', cat: 'Oynaklık ve kanallar', kind: 'custom', params: [20, 2, 1.5], needs: 'hl' },
  { k: 'RSI', name: 'RSI', cat: 'Momentum', kind: 'builtin', params: [14] },
  { k: 'STOCHRSI', name: 'Stokastik RSI', cat: 'Momentum', kind: 'custom', params: [3, 3, 14, 14] },
  { k: 'MACD', name: 'MACD', cat: 'Momentum', kind: 'builtin', params: [12, 26, 9] },
  { k: 'KDJ', name: 'Stokastik (KDJ)', cat: 'Momentum', kind: 'builtin', params: [9, 3, 3], needs: 'hl' },
  { k: 'CCI', name: 'CCI', cat: 'Momentum', kind: 'builtin', params: [20], needs: 'hl' },
  { k: 'WPR', name: 'Williams %R', cat: 'Momentum', kind: 'custom', params: [14], needs: 'hl' },
  { k: 'AO', name: 'Awesome Oscillator', cat: 'Momentum', kind: 'builtin', params: [5, 34], needs: 'hl' },
  { k: 'VOL', name: 'Hacim', cat: 'Hacim', kind: 'builtin', needs: 'v' },
  { k: 'OBV', name: 'OBV (denge hacmi)', cat: 'Hacim', kind: 'builtin', needs: 'v' },
  { k: 'MFI', name: 'MFI (para akışı endeksi)', cat: 'Hacim', kind: 'custom', params: [14], needs: 'v' },
  { k: 'CMF', name: 'Chaikin para akışı', cat: 'Hacim', kind: 'custom', params: [20], needs: 'v' },
  { k: 'VWAP', name: 'VWAP (kayan, 20 mum)', cat: 'Hacim', main: true, kind: 'custom', params: [20], needs: 'v' },
  { k: 'BENCH', name: 'Karşılaştırma: BIST 100', cat: 'Karşılaştırma', main: true, kind: 'custom', params: [] },
];

// Figures (legend titles and line kinds) of the custom indicators, and the reference levels drawn as dashed lines.
const FIG = {
  HMA: [['hma', 'HMA']],
  SUPERTREND: [['up', 'Yükseliş'], ['dn', 'Düşüş']],
  ICHIMOKU: [['tenkan', 'Tenkan'], ['kijun', 'Kijun'], ['spanA', 'Span A'], ['spanB', 'Span B'], ['chikou', 'Chikou']],
  KC: [['up', 'Üst'], ['mid', 'Orta'], ['dn', 'Alt']],
  DC: [['up', 'Üst'], ['mid', 'Orta'], ['dn', 'Alt']],
  VWAP: [['vwap', 'VWAP']],
  ATR: [['atr', 'ATR']],
  ADX: [['adx', 'ADX'], ['pdi', '+DI'], ['mdi', '−DI']],
  AROON: [['up', 'Yukarı'], ['dn', 'Aşağı']],
  STOCHRSI: [['k', 'K'], ['d', 'D']],
  WPR: [['wr', '%R']],
  MFI: [['mfi', 'MFI']],
  CMF: [['cmf', 'CMF']],
  SQZ: [['mom', 'Momentum', 'bar']],
  BENCH: [['bench', 'BIST 100']],
};
// Line colours like TradingView's defaults (index = figure order); 'up'/'down' are the candle colours.
const LINES = {
  SUPERTREND: ['up', 'down'], ICHIMOKU: ['#2962ff', '#b71c1c', '#43a047', '#e57373', '#9c27b0'], KC: ['#2962ff', '#ff6d00', '#2962ff'],
  DC: ['#2962ff', '#ff6d00', '#2962ff'], HMA: ['#ff6d00'], VWAP: ['#2962ff'], ATR: ['#b71c1c'], ADX: ['#ff6d00', 'up', 'down'],
  AROON: ['up', 'down'], STOCHRSI: ['#2962ff', '#ff6d00'], WPR: ['#7e57c2'], MFI: ['#7e57c2'], CMF: ['#43a047'], BENCH: ['accent'],
};
const LEVELS = { RSI: [30, 70], STOCHRSI: [20, 80], MFI: [20, 80], WPR: [-20, -80], CCI: [-100, 100], CMF: [0], ADX: [25], AROON: [30, 70] };

// Usage notes: what it shows, how it is read, what to watch for, where it comes from. Plain Turkish, one or two
// sentences each; the education page lists the same notes.
const HELP = {
  MA: { what: 'Son 20, 50 ve 200 kapanışın basit ortalaması; fiyatın ana yönünü yumuşatarak gösterir.', read: 'Fiyat ortalamanın üstündeyse eğilim yukarı sayılır. 50 günlüğün 200 günlüğü yukarı kesmesine “altın kesişim”, aşağı kesmesine “ölüm kesişimi” denir.', watch: 'Geriden gelir: dönüşü ancak gerçekleştikten sonra gösterir; yatay piyasada sık sık yanlış kesişim verir.', src: 'Klasik teknik analiz; basit ortalama (SMA).' },
  EMA: { what: 'Yakın tarihli kapanışlara daha çok ağırlık veren ortalama (20 ve 50).', read: 'Basit ortalamadan daha çabuk döner; fiyatın 20 EMA’yı geri test edip tutunması güçlü eğilimlerde sık görülür.', watch: 'Hızlı olduğu için yatay piyasada daha çok yanlış sinyal üretir.', src: 'Üssel ortalama, α = 2/(n+1).' },
  HMA: { what: 'Alan Hull’un, gecikmeyi azaltmak için ağırlıklı ortalamaları birleştiren ortalaması (9).', read: 'Çizginin eğimi yön değiştirdiğinde kısa vadeli eğilim de dönmüş sayılır; renk yerine eğime bakın.', watch: 'Çok duyarlıdır; tek başına kullanıldığında gürültüyü sinyal sanmak kolaydır.', src: 'Alan Hull (2005): WMA(2·WMA(n/2) − WMA(n), √n).' },
  SUPERTREND: { what: 'Fiyatın ATR kadar altında (yükselişte, yeşil) ya da üstünde (düşüşte, kırmızı) duran iz süren çizgi (10, 3).', read: 'Kapanış çizgiyi kırınca renk ve taraf değişir; birçok yatırımcı yeşil çizgiyi izleyen zarar durdur seviyesi olarak kullanır.', watch: 'Yatay piyasada sık taraf değiştirir ve geriden gelir; ilk birkaç mumdaki yön başlangıç varsayımına bağlıdır.', src: 'Olivier Seban; orta fiyat ± çarpan × ATR (Wilder).' },
  ICHIMOKU: { what: 'Tenkan (9), Kijun (26), bulut (Span A ve B, 26 mum ileri kaydırılır) ve Chikou (kapanış 26 mum geri) ile trend, destek ve momentumu birlikte gösterir.', read: 'Fiyat bulutun üstündeyse eğilim yukarı, altındaysa aşağı; bulutun kalınlığı desteğin/direncin gücüdür. Tenkan’ın Kijun’u yukarı kesmesi kısa vadeli güç işaretidir.', watch: 'Bulutun geleceğe uzanan son 26 mumluk kısmı bu grafikte çizilmez (grafik son mumdan ileri tarih açmaz). Haftalık ve aylık mumlarda dönemler de haftaya/aya göre okunur.', src: 'Goichi Hosoda (1969); parametreler 9-26-52.' },
  SAR: { what: 'Mumların altında ya da üstünde noktalar; eğilim sürdükçe fiyata yaklaşan bir zarar durdur izi.', read: 'Noktalar mumun altındaysa eğilim yukarı; fiyat noktaya değince taraf değişir. Bir günün noktası, o gün işlem başlamadan belli olan seviyedir.', watch: 'Güçlü trendlerde iyi, yatay piyasada sürekli taraf değiştirir.', src: 'J. Welles Wilder (1978), Parabolik SAR; hızlanma 0,02’den başlar, 0,02 artar, en çok 0,20.' },
  ADX: { what: 'ADX eğilimin gücünü (yönünü değil), +DI ve −DI ise yukarı ve aşağı baskıyı ölçer (14).', read: 'ADX 25’in üstündeyse belirgin bir eğilim var demektir; +DI −DI’nin üstündeyse baskı alıcılarda. ADX düşüyorsa trend zayıflıyor.', watch: 'ADX yükselişte de düşüşte de artar; yönü DI çizgilerinden okuyun.', src: 'J. Welles Wilder (1978), Directional Movement Index.' },
  AROON: { what: 'Son 14 mumda en yüksek ve en düşük seviyeden bu yana geçen süreyi 0–100 arasında gösterir.', read: 'Yukarı çizgi 70’in üstünde ve aşağı çizgi 30’un altındaysa yeni zirveler sık geliyor, eğilim yukarı. İkisi de düşükse piyasa yatay.', watch: 'Fiyatın ne kadar değiştiğini değil, ne zaman zirve/dip yaptığını ölçer.', src: 'Tushar Chande (1995).' },
  BOLL: { what: '20 günlük ortalama ve onun iki standart sapma üstü ile altı; oynaklığa göre genişleyip daralan bant.', read: 'Bantların daralması oynaklığın azaldığını ve sert bir hareketin gelebileceğini gösterir. Güçlü trendde fiyat üst bandı “yürüyebilir”.', watch: 'Üst banda değmek tek başına “pahalı” demek değildir; bant dışına çıkış trendin başlangıcı da olabilir.', src: 'John Bollinger (1980’ler); 20 dönem, 2σ.' },
  KC: { what: '20 günlük üssel ortalamanın 2 ATR üstü ve altı; Bollinger’e benzer ama sapma yerine gerçek aralığı kullanır.', read: 'Kanalın dışına kapanış güçlü bir hareket işaretidir; kanal içinde ortaya geri dönüşler sık görülür.', watch: 'Bollinger’den daha düzgün olduğu için ani sıçramaları daha geç yansıtır.', src: 'Chester Keltner (1960); ATR’li biçim Linda Raschke.' },
  DC: { what: 'Son 20 mumun en yüksek ve en düşük seviyesi ile ortası.', read: 'Fiyatın önceki 20 mumun en yükseğini aşması (üst bandın yukarı sıçraması) yeni 20 mumluk zirve demektir; “kaplumbağa” trend takip kuralları bu kırılımlarla işlem yapar.', watch: 'Kırılımların çoğu başarısız olur; kural, birkaç büyük trendin kazancıyla çok sayıdaki küçük kaybı karşılamaya dayanır.', src: 'Richard Donchian (1950’ler).' },
  ATR: { what: 'Bir mumun ortalama gerçek aralığı (boşluklar dahil); fiyat biriminde oynaklık ölçüsü (14).', read: 'Zarar durdur mesafesini ve pozisyon büyüklüğünü ayarlamak için kullanılır: örneğin 2 ATR uzaklıkta stop.', watch: 'Yön göstermez; fiyat yükseldikçe TL cinsinden ATR de büyür, karşılaştırma için fiyata oranlayın.', src: 'J. Welles Wilder (1978).' },
  SQZ: { what: 'Bollinger bantları Keltner kanalının içine girince “sıkışma” (sıfır çizgisinde koyu nokta); histogram, kapanışın 20 mumluk Donchian ortası ile 20 günlük ortalamanın ortalamasından farkına uydurulan doğrusal regresyondur (momentum).', read: 'Sıkışma bitince (nokta açık renge dönünce) histogramın yönündeki sert hareket aranır; çubuklar küçülmeye başlarsa momentum zayıflıyor.', watch: 'Sıkışma yönü söylemez; yön histogramdan okunur ve sıkça yanıltır. Noktalar Carter’ın tanımıyla (Bollinger 2σ, Keltner 1,5 ATR) hesaplanır; LazyBear betiğinde bant sapması 1,5 ile çarpıldığından TradingView’daki noktalardan farklı olabilir.', src: 'John Carter (TTM Squeeze); momentum çizgisi LazyBear’ın TradingView’daki açık kaynak “Squeeze Momentum” betiğindeki gibi.' },
  RSI: { what: 'Son 14 mumdaki yükseliş ve düşüşlerin oranına göre 0–100 arasında momentum.', read: '70 üstü aşırı alım, 30 altı aşırı satım bölgesi sayılır. Fiyat yeni zirve yaparken RSI yapmıyorsa (uyumsuzluk) momentum zayıflıyor olabilir.', watch: 'Güçlü trendde RSI uzun süre 70’in üstünde kalabilir; aşırı alım tek başına satış gerekçesi değildir.', src: 'J. Welles Wilder (1978).' },
  STOCHRSI: { what: 'RSI’nın kendi son 14 değerine göre nerede olduğunu gösterir; RSI’dan daha hızlı ve oynak.', read: '80 üstü aşırı alım, 20 altı aşırı satım; K çizgisinin D’yi kesmesi kısa vadeli dönüş işareti olarak izlenir.', watch: 'Çok sık sinyal üretir; daha uzun bir trend filtresiyle birlikte kullanılır.', src: 'Tushar Chande ve Stanley Kroll (1994); 3-3-14-14.' },
  MACD: { what: '12 ve 26 dönemlik üssel ortalamaların farkı, bunun 9 dönemlik ortalaması (sinyal) ve aradaki histogram.', read: 'MACD sinyali yukarı keserse momentum artıyor; sıfır çizgisinin üstü yükseliş eğilimi. Histogram küçülüyorsa hareket yavaşlıyor.', watch: 'Ortalamalardan türediği için gecikir; yatay piyasada kesişimler güvenilmez.', src: 'Gerald Appel (1970’ler).' },
  KDJ: { what: 'Kapanışın son 9 mumun aralığında nerede olduğunu gösteren stokastik; J çizgisi K ve D’den türetilir.', read: 'K’nin D’yi 20 altında yukarı kesmesi alım, 80 üstünde aşağı kesmesi satım bölgesi sinyali olarak okunur.', watch: 'Yatay piyasada işe yarar, güçlü trendde sürekli “aşırı” bölgede kalır.', src: 'George Lane’in stokastiği (1950’ler); KDJ biçimi.' },
  CCI: { what: 'Tipik fiyatın 20 günlük ortalamasından ortalama sapmaya göre ne kadar uzaklaştığı.', read: '+100 üstü güçlü yukarı, −100 altı güçlü aşağı hareket; sıfırı kesmesi yön değişimi olarak izlenir.', watch: 'Sınırı yoktur; uç değerler trendin gücünü de gösterebilir.', src: 'Donald Lambert (1980).' },
  WPR: { what: 'Kapanışın son 14 mumun en yüksek–en düşük aralığındaki konumu; 0 (en yüksekte) ile −100 (en düşükte) arasında.', read: '−20 üstü aşırı alım, −80 altı aşırı satım bölgesi; stokastiğin ters ölçeklisidir.', watch: 'Trend içinde uzun süre uçta kalabilir.', src: 'Larry Williams (1973).' },
  AO: { what: 'Orta fiyatın 5 ve 34 mumluk basit ortalamaları arasındaki fark; momentum histogramı.', read: 'Sıfırın üstü yukarı momentum; çubukların renk değiştirmesi momentumun hızlanıp yavaşladığını gösterir.', watch: 'Gecikmeli bir momentum ölçüsüdür, tek başına giriş sinyali değildir.', src: 'Bill Williams.' },
  VOL: { what: 'Her mumda işlem gören pay adedi; mum yükselişse yeşil, düşüşse kırmızı.', read: 'Kırılımların yüksek hacimle gelmesi hareketin güvenilirliğini artırır; düşük hacimli yükselişler zayıf sayılır.', watch: 'Son seansın hacmi Yahoo’da henüz yazılmamışsa boş görünür (sıfır sayılmaz).', src: 'Yahoo Finance günlük verisi.' },
  OBV: { what: 'Yükselen günlerin hacmini ekleyip düşen günlerinkini çıkaran birikimli toplam.', read: 'OBV fiyatla birlikte yükseliyorsa hareket hacimle destekleniyor; fiyat yatayken OBV yükseliyorsa birikim olabilir.', watch: 'Mutlak değeri anlamsızdır, yalnızca eğimi okunur. Hacmi eksik bir mumda çizgi kesilir ve toplam yeniden başlar.', src: 'Joseph Granville (1963).' },
  MFI: { what: 'Hacimle ağırlıklandırılmış RSI: tipik fiyat × hacim akışının yükselen ve düşen günler arasındaki oranı (14).', read: '80 üstü aşırı alım, 20 altı aşırı satım; fiyat ile MFI’ın ayrışması dikkat çekicidir.', watch: 'Hacmi eksik bir gün olan pencerede değer boş bırakılır.', src: 'Gene Quong ve Avrum Soudack (1989).' },
  CMF: { what: 'Son 20 mumda kapanışların mum aralığının üst yarısında mı alt yarısında mı olduğunu hacimle ağırlıklandırır; −1 ile +1 arası.', read: 'Sıfırın üstü alım baskısı (birikim), altı satış baskısı (dağıtım) olarak okunur.', watch: 'Boşluklu açılışları görmez (yalnızca gün içi aralığa bakar).', src: 'Marc Chaikin.' },
  VWAP: { what: 'Son 20 mumun hacim ağırlıklı ortalama fiyatı; son 20 mumda alanların ortalama maliyetine yakın bir ölçü.', read: 'Fiyatın VWAP’ın üstünde olması son dönemde alanların ortalama olarak kârda olduğuna işaret eder; geri çekilmelerde destek olarak izlenir.', watch: 'Gün içi VWAP değildir: burada günlük mumlarla 20 mumluk kayan bir hesap kullanılır. Hacmi eksik gün varsa o pencere boş kalır.', src: 'Hacim ağırlıklı ortalama fiyat; kayan pencere biçimi.' },
  BENCH: { what: 'BIST 100 endeksinin haftalık kapanış çizgisi; hisse ile endeksin verisinin birlikte başladığı ilk günde hissenin fiyatına eşitlenir.', read: 'Çizgi hissenin mumlarının üstündeyse endeks o ilk günden bu yana daha çok kazandırmıştır; altındaysa hisse. Ekrandaki aralığın başından değil, ilk ortak günden ölçülür.', watch: 'Endeks haftalık kapanışlarla yayımlanır, günlük hareket etmez; çizgi bir eğilim karşılaştırmasıdır, işlem gören fiyat değildir. BIST 100 fiyat endeksidir, temettü dahil değildir.', src: 'Yahoo Finance haftalık kapanış.' },
};

// Registers the custom indicators with KLineChart (once). colors(): the chart's palette.
let registered = false;
function register(lib, colors) {
  if (registered || !lib || !lib.registerIndicator) return;
  registered = true;
  const alpha = (hex, a) => { const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(String(hex || '').trim()); return m ? `rgba(${parseInt(m[1], 16)}, ${parseInt(m[2], 16)}, ${parseInt(m[3], 16)}, ${a})` : hex; };
  for (const d of DEFS) {
    if (d.kind !== 'custom') continue;
    const figs = (FIG[d.k] || []).map(([key, title, type]) => ({ key, title: title + ': ', type: type || 'line' }));
    const def = { name: d.k, shortName: d.k === 'STOCHRSI' ? 'Stoch RSI' : d.k, calcParams: d.params, figures: figs, series: d.main ? 'price' : 'normal',
      calc: (list, ind) => CALC[d.k](list, ind.calcParams, ind) };
    if (!d.main) def.precision = d.k === 'CMF' ? 3 : 2;   // price-pane lines take the share's own price precision
    if (d.k === 'BENCH') def.figures = [{ key: 'bench', title: 'BIST 100: ', type: 'line', styles: ({ data }) => ({ color: colors().accent || colors().muted }) }];
    if (d.k === 'SQZ') {
      def.figures = [{ key: 'mom', title: 'Momentum: ', type: 'bar', baseValue: 0,
        styles: ({ data }) => { const p = data.prev?.mom, c = data.current?.mom, cs = colors(); if (!fin(c)) return { color: 'transparent' };
          const rising = fin(p) ? c > p : true; return { color: c >= 0 ? (rising ? cs.up : alpha(cs.up, 0.45)) : (rising ? alpha(cs.down, 0.45) : cs.down) }; } }];
    }
    def.draw = drawer(d.k, colors, alpha);
    lib.registerIndicator(def);
  }
}

// Extra drawing: dashed reference levels, the Ichimoku cloud, the squeeze dots. Returns false so the library still
// draws the figures.
function drawer(k, colors, alpha) {
  return ({ ctx, chart, indicator, bounding, xAxis, yAxis }) => {
    const cs = colors(), res = indicator.result || [], vr = chart.getVisibleRange ? chart.getVisibleRange() : { from: 0, to: res.length };
    const from = Math.max(0, vr.from - 1), to = Math.min(res.length, vr.to + 1);
    if (k === 'BENCH' && indicator.extendData && indicator.extendData.line) {
      // A plain line on the price scale: weekly closes are a step, so join the points day by day. Missing days
      // (before the benchmark's first print) start a new segment rather than drawing through the gap.
      ctx.save(); ctx.strokeStyle = cs.accent || cs.muted; ctx.lineWidth = 1.5; ctx.setLineDash([]);
      let started = false;
      for (let i = from; i < to; i++) {
        const v = res[i] && fin(res[i].bench) ? res[i].bench : null;
        if (v === null) { if (started) { ctx.stroke(); started = false; } continue; }
        const x = xAxis.convertToPixel(i), y = yAxis.convertToPixel(v);
        if (!started) { ctx.beginPath(); ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y);
      }
      if (started) ctx.stroke();
      ctx.restore();
      return false;
    }
    if (k === 'ICHIMOKU') {
      for (let i = from + 1; i < to; i++) {
        const a0 = res[i - 1], a1 = res[i];
        if (!a0 || !a1 || !fin(a0.spanA) || !fin(a0.spanB) || !fin(a1.spanA) || !fin(a1.spanB)) continue;
        const x0 = xAxis.convertToPixel(i - 1), x1 = xAxis.convertToPixel(i);
        ctx.beginPath(); ctx.moveTo(x0, yAxis.convertToPixel(a0.spanA)); ctx.lineTo(x1, yAxis.convertToPixel(a1.spanA));
        ctx.lineTo(x1, yAxis.convertToPixel(a1.spanB)); ctx.lineTo(x0, yAxis.convertToPixel(a0.spanB)); ctx.closePath();
        ctx.fillStyle = alpha(a1.spanA >= a1.spanB ? cs.up : cs.down, 0.12); ctx.fill();
      }
    }
    if (k === 'SQZ') {
      const y = yAxis.convertToPixel(0);
      for (let i = from; i < to; i++) {
        const r = res[i]; if (!r || r.on === undefined) continue;
        ctx.beginPath(); ctx.arc(xAxis.convertToPixel(i), y, 2, 0, Math.PI * 2);
        ctx.fillStyle = r.on === 1 ? cs.ink : r.on === 0 ? cs.muted : cs.accent; ctx.fill();
      }
    }
    levels(ctx, LEVELS[k], bounding, yAxis, cs);
    return false;
  };
}
function levels(ctx, lv, bounding, yAxis, cs) {
  if (!lv) return;
  ctx.save(); ctx.setLineDash([4, 4]); ctx.strokeStyle = cs.muted; ctx.globalAlpha = 0.7; ctx.lineWidth = 1;
  for (const v of lv) { const y = Math.round(yAxis.convertToPixel(v)) + 0.5; ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(bounding.width, y); ctx.stroke(); }
  ctx.restore();
}

// MACD as in the textbooks and on TradingView: line, signal and their difference. KLineChart draws twice the difference and
// titles it "MACD", so THYAO read "MACD −0,27" while its MACD line stood at +7,6. Averages start as the chart library's do.
function macd(b, params) {
  const [s, l, m] = params || [12, 26, 9], from = Math.max(s, l) - 1;
  let sum = 0, es = 0, el = 0, difSum = 0, dea = 0;
  return b.map((x, i) => {
    sum += x.close;
    if (i >= s - 1) es = i > s - 1 ? (2 * x.close + (s - 1) * es) / (s + 1) : sum / s;
    if (i >= l - 1) el = i > l - 1 ? (2 * x.close + (l - 1) * el) / (l + 1) : sum / l;
    if (i < from) return {};
    const dif = es - el; difSum += dif;
    if (i < from + m - 1) return { dif };
    dea = i > from + m - 1 ? (2 * dif + (m - 1) * dea) / (m + 1) : difSum / m;
    return { dif, dea, macd: dif - dea };
  });
}
// Parabolic SAR as Wilder defines it (and TradingView's ta.sar): a day's dot is known before that day trades. The chart library
// moves the dot with the day's own high or low and starts the acceleration at 0.04, which put the dots on the wrong side on 12% of
// days and flipped them 30% more often (20 large shares, five years). params in hundredths: start, step, maximum. `high` and `low`
// go with the dot because the library picks its colour from them.
function sar(b, params) {
  const [start, step, max] = (params && params.length === 3 ? params : [2, 2, 20]).map(x => x / 100);
  let up = true, ep = 0, af = start, s = 0;
  return b.map((x, i) => {
    if (i === 0) return {};
    const p = b[i - 1], q = i > 1 ? b[i - 2] : p;
    let fresh = i === 1;
    if (fresh) { up = x.close > p.close; ep = up ? x.high : x.low; s = up ? p.low : p.high; }
    s += af * (ep - s);
    if (up ? s > x.low : s < x.high) {   // touched: the stop turns to the extreme of the move that ended
      s = up ? Math.max(x.high, ep) : Math.min(x.low, ep);
      up = !up; ep = up ? x.high : x.low; af = start; fresh = true;
    }
    if (!fresh && (up ? x.high > ep : x.low < ep)) { ep = up ? x.high : x.low; af = Math.min(af + step, max); }
    s = up ? Math.min(s, p.low, q.low) : Math.max(s, p.high, q.high);   // never inside the last two bars
    return { sar: s, high: x.high, low: x.low };
  });
}
const macdFig = (up, down) => [{ key: 'dif', title: 'MACD: ', type: 'line' }, { key: 'dea', title: 'Sinyal: ', type: 'line' },
  { key: 'macd', title: 'Histogram: ', type: 'bar', baseValue: 0, styles: ({ data }) => {
    const v = data.current && data.current.macd, p = data.prev && data.prev.macd, color = v >= 0 ? up : down;
    return { style: fin(p) && p < v ? 'stroke' : 'fill', color, borderColor: color };
  } }];
const MercekInd = { DEFS, HELP, obv, OBV_FIG, macd, macdFig, sar, FIG, LEVELS, LINES, CALC, register, levels, sma, ema, rma, wma, rsi, linreg, stdev, trueRange };
if (typeof window !== 'undefined') window.MercekInd = MercekInd;
if (typeof module !== 'undefined') module.exports = MercekInd;
})();
