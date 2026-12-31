"""Literature-based screens for BIST, each tested on BIST itself.

Every screen is a rule taken from a paper or a practitioner book (source in
SCREENS below). For each one this computes:
- today's members (liquid companies only, see LIQ_CUT), with the value the
  rule ranks on;
- a BIST test: at the first trading day of every month since the data allow,
  the members as known on that day (prices up to that day; statements only
  after their publication dates, as in quant.py), then their equal-weighted
  return over the next 21 trading days against the equal-weighted liquid
  universe and against XU100. Reported: months, average members, average
  monthly excess return over the universe, the share of months it beat the
  universe, and a t-statistic. Costs are not deducted.
Inputs: the daily cache written by daily-prices.py (/tmp/mercek-daily.json.gz,
run it first), data/history.json, data/market-latest.json, data/buybacks.json,
data/insider-trades.json. Output: data/screens.json.
Limits: today's listed companies only (survivorship), past market value from
today's share count, TMS 29 restatement mixes purchasing power across years
(rules use ratios to limit this). Not investment advice.
"""
import gzip
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import contract
import price_checks
import dividends

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'screens.json'
DAILY = Path('/tmp/mercek-daily.json.gz')
ISTANBUL = timezone(timedelta(hours=3))
EPOCH = date(1970, 1, 1)
SPLIT_DAY = (date(2025, 1, 1) - date(1970, 1, 1)).days   # sub-period check: 2023-2024 vs 2025 on
COST_SIDE = 0.002   # base cost scenario per side (commission + spread); see docs/IMPLEMENTATION_PLAN.md
HOLD = 21
LIQ_CUT = 0.30
import point_in_time  # noqa: E402
import scorecard  # noqa: E402
import statement_basis  # noqa: E402
import stats  # noqa: E402
import execution  # noqa: E402
import insider_rows  # noqa: E402
AVAILABILITY = point_in_time.Availability()
SHARES = None   # point_in_time.Shares, set in main() once today's share counts are known
AVAILABILITY_SHARES = point_in_time.Availability()   # separate counter: share lookups must not inflate statement counts

S = lambda authors, year, title, finding: {'authors': authors, 'year': year, 'title': title, 'finding': finding}
SCREENS = [
    # id, group, name, rule, source
    ('hi52', 'Teknik', '52 hafta zirvesine yakın', 'Kapanış son 252 günün en yüksek kapanışının %95\'i ya da üstünde.',
     S('George, Hwang', 2004, 'The 52-Week High and Momentum Investing (Journal of Finance)', 'Zirveye yakın hisseler sonraki 6–12 ayda uzak olanlardan belirgin daha çok getirdi; momentumun büyük kısmını bu açıklıyor.')),
    ('mom', 'Teknik', 'Momentum 12-1', 'Son 12 ayın getirisi (son ay hariç) en yüksek %20.',
     S('Jegadeesh, Titman', 1993, 'Returns to Buying Winners and Selling Losers (Journal of Finance)', 'Geçmiş 3–12 ayın kazananları sonraki 3–12 ayda kaybedenlerden yılda ~%12 fazla getirdi.')),
    ('minervini', 'Teknik', 'Minervini trend şablonu', 'Fiyat > 50 > 150 > 200 günlük ortalama, 200 günlük 1 aydır yükseliyor, fiyat 52 hafta dibinin %30 üstünde ve zirvesine %25\'ten yakın, 12 aylık getiri sıralaması ilk %30.',
     S('Minervini', 2013, 'Trade Like a Stock Market Wizard (McGraw-Hill)', 'Büyük yükselişlerin neredeyse hepsi bu "2. evre" yapısında başladı (uygulayıcı kitabı, akademik test değil).')),
    ('golden', 'Teknik', 'Altın kesişim', '50 günlük ortalama son 10 işlem gününde 200 günlüğü yukarı kesti.',
     S('Brock, Lakonishok, LeBaron', 1992, 'Simple Technical Trading Rules and the Stochastic Properties of Stock Returns (Journal of Finance)', 'Dow Jones\'ta 1897–1986 arasında ortalama kesişim kurallarının al sinyalleri sonrası getiriler sat sinyallerinden anlamlı yüksekti.')),
    ('sma200', 'Teknik', '200 günlük ortalama üstü', 'Kapanış 200 günlük basit ortalamanın üstünde.',
     S('Faber', 2007, 'A Quantitative Approach to Tactical Asset Allocation (Journal of Wealth Management)', '10 aylık ortalama üstünde kalma kuralı benzer getiriyle düşüşleri ve oynaklığı belirgin azalttı.')),
    ('rsi2', 'Teknik', 'RSI(2) geri çekilme', 'Fiyat 200 günlük ortalamanın üstündeyken 2 günlük RSI 10\'un altına indi.',
     S('Connors, Alvarez', 2008, 'Short Term Trading Strategies That Work (TradingMarkets)', 'Yükseliş trendindeki hisselerde kısa süreli aşırı satımlar sonraki günlerde ortalamanın üstünde getiri verdi (uygulayıcı testi).')),
    ('donchian', 'Teknik', '20 gün kırılımı', 'Kapanış son 20 günün en yüksek kapanışı.',
     S('Donchian; Faith', 2007, 'Way of the Turtle (McGraw-Hill)', 'Kanal kırılımı, "kaplumbağa" trend takipçilerinin temel giriş kuralıydı.')),
    ('pocket', 'Teknik', 'Pocket pivot', 'Yükseliş gününde hacim önceki 10 günün en büyük düşüş günü hacminden fazla ve fiyat 10 günlük ortalamanın üstünde.',
     S('Morales, Kacher', 2010, 'Trade Like an O\'Neil Disciple (Wiley)', 'Kurumsal alımın erken izi olarak, kırılımdan önce giriş noktası verdiği öne sürülür (uygulayıcı kitabı).')),
    ('hivol', 'Teknik', 'Yüksek hacim primi', 'Son 5 günün hacmi 50 günlük ortalamanın 2 katından fazla ve 5 günlük getiri pozitif.',
     S('Gervais, Kaniel, Mingelgrin', 2001, 'The High-Volume Return Premium (Journal of Finance)', 'Olağandışı yüksek hacim gören hisseler sonraki ay piyasadan fazla getirdi (dikkat çekme etkisi).')),
    ('squeeze', 'Teknik', 'Bollinger sıkışması', '20 günlük Bollinger bant genişliği son 120 günün en dar %10\'unda.',
     S('Bollinger', 2001, 'Bollinger on Bollinger Bands (McGraw-Hill)', 'Düşük oynaklık dönemlerini genellikle sert bir hareket izler; yönü söylemez.')),
    ('nr7', 'Teknik', 'NR7 dar gün', 'Bugünkü gün içi fark (yüksek − düşük) son 7 günün en darı; tavan, taban ve işlemsiz günler sayılmaz.',
     S('Crabel', 1990, 'Day Trading with Short Term Price Patterns and Opening Range Breakout (Traders Press)', 'Çok dar bir günü çoğunlukla geniş bir gün izler; yönü söylemez (uygulayıcı kitabı, akademik test değil).')),
    ('darvas', 'Teknik', 'Darvas kutu kırılımı', 'Kutunun tepesi 52 haftanın en yüksek günlük tepesi ve sonraki 3 gün aşılmadı; dibi, tepeden sonraki en düşük dip ve sonraki 3 gün kırılmadı; kapanış son 5 işlem gününde kutunun tepesini aştı ve hâlâ üstünde.',
     S('Darvas', 1960, 'How I Made $2,000,000 in the Stock Market (American Research Council)', 'Yeni zirve yapan hisseyi bir "kutu" içinde izleyip kutunun üstüne çıkınca almayı anlatır; üç günlük teyit yaygın yorumdur (uygulayıcı kitabı, akademik test değil).')),
    ('adx', 'Teknik', 'ADX güçlü yükseliş', '14 günlük ADX 25\'in üstünde ve +DI, −DI\'nin üstünde.',
     S('Wilder', 1978, 'New Concepts in Technical Trading Systems (Trend Research)', 'ADX trendin gücünü, +DI/−DI yönünü ölçer; 25 üstü güçlü trend sayılır (uygulayıcı kitabı, akademik test değil).')),
    ('lowvol', 'Teknik', 'Düşük oynaklık', 'Son 252 günün günlük getiri oynaklığı en düşük %20.',
     S('Ang, Hodrick, Xing, Zhang', 2006, 'The Cross-Section of Volatility and Expected Returns (Journal of Finance)', 'Yüksek oynaklıklı hisseler beklenenin tersine düşük getirdi; düşük oynaklık riske göre daha iyi.')),
    ('beta', 'Teknik', 'Düşük beta (BAB)', 'Son 252 günde piyasayla birlikte hareketi (beta) en düşük %20. Korelasyon 3 günlük, oynaklık günlük getirilerden; piyasa, BIST hisselerinin eşit ağırlıklı ortalaması.',
     S('Frazzini, Pedersen', 2014, 'Betting Against Beta (Journal of Financial Economics)', 'ABD\'de ve incelenen 20 hisse piyasasının çoğunda düşük betalı hisseler, taşıdıkları riske göre yüksek betalılardan daha çok getirdi. Makale düşük betayı borçla büyütüp yüksek betayı açığa satar; buradaki sınama yalnızca düşük beta hisselerini alır.')),
    ('max', 'Teknik', 'Piyango hisseleri (MAX)', 'Son 21 işlem gününün en yüksek günlük getirisi en yüksek %20 (bu bir kaçınma listesidir; BIST\'te bir günde uygulanan sınır fiilen ±%10\'dur).',
     S('Bali, Cakici, Whitelaw', 2011, 'Maxing Out: Stocks as Lotteries and the Cross-Section of Expected Returns (Journal of Financial Economics)', 'Son ayda en yüksek günlük getirisi büyük olan hisseler sonraki ay belirgin düşük getirdi; yatırımcıların piyango benzeri getiriye fazla ödediği yorumlanır.')),
    ('dogs', 'Temel', 'Temettü köpekleri', 'Piyasa değeri en büyük 30 likit hisse içinde son 12 ayın temettü verimi en yüksek 10 hisse (hak düşüm günündeki tutarlar / bugünkü kapanış).',
     S('O\'Higgins, Downes', 1991, 'Beating the Dow (HarperCollins)', 'Dow Jones\'un en yüksek temettü verimli 10 hissesi 1973–1989\'da endeksi geçti; sonraki dönemlerde sonuç zayıfladı (uygulayıcı kitabı).')),
    ('piotroski', 'Temel', 'Piotroski F-skoru 8+', 'Son iki yıllık bilançodan 9 sağlık testinin en az 8\'i geçiyor (kârlılık, nakit, borçluluk, likidite, marj, devir; finans, holding ve GYO hariç).',
     S('Piotroski', 2000, 'Value Investing: The Use of Historical Financial Statement Information (Journal of Accounting Research)', 'Ucuz hisseler içinde F-skoru yüksekler düşüklerden yılda ~%23 fazla getirdi.')),
    ('magic', 'Temel', 'Sihirli formül', 'Faaliyet kârı / şirket değeri ve sermaye getirisi sıralamalarının toplamı ilk %20 (finans şirketleri, holding, GYO ve yatırım ortaklıkları hariç).',
     S('Greenblatt', 2005, 'The Little Book That Beats the Market (Wiley)', 'Hem ucuz hem kârlı şirketleri birlikte seçmek 1988–2004\'te piyasayı belirgin geçti.')),
    ('altman', 'Temel', 'Altman Z\'\' güvenli', 'Gelişen piyasa Z\'\' = 6,56·İS/TA + 3,26·DK/TA + 6,72·FK/TA + 1,05·ÖK/TB, 2,6\'nın üstünde (finans şirketleri, holding, GYO ve yatırım ortaklıkları hariç).',
     S('Altman', 1995, 'Predicting Financial Distress of Companies (Altman Z\'\' for emerging markets)', 'Z\'\' 1,1 altı iflas riski, 2,6 üstü güvenli bölge olarak sınıflandı.')),
    ('beneish', 'Temel', 'Beneish M-skoru uyarısı', 'Sekiz değişkenli M-skoru -1,78\'in üstünde: kâr makyajı riski (bu bir kaçınma listesidir; finans, holding ve GYO hariç).',
     S('Beneish', 1999, 'The Detection of Earnings Manipulation (Financial Analysts Journal); satış büyümesi BIST medyanına göre alınır (enflasyon)', 'Eşik üstündeki şirketlerin muhasebe hilesi yapma olasılığı belirgin yüksekti; bu hisseler sonradan zayıf getirdi.')),
    ('gp', 'Temel', 'Brüt kârlılık', 'Brüt kâr / toplam varlık en yüksek %20 (finans, holding ve GYO hariç).',
     S('Novy-Marx', 2013, 'The Other Side of Value: The Gross Profitability Premium (Journal of Financial Economics)', 'Brüt kârlı şirketler, değer faktörü kadar güçlü bir getiri primi verdi.')),
    ('accrual', 'Temel', 'Düşük tahakkuk', '(Net kâr − faaliyet nakit akışı) / toplam varlık en düşük %20 (finans, holding ve GYO hariç).',
     S('Sloan', 1996, 'Do Stock Prices Fully Reflect Information in Accruals and Cash Flows About Future Earnings? (The Accounting Review)', 'Kârı nakde dayanan şirketler, tahakkuku yüksek olanlardan yılda ~%10 fazla getirdi.')),
    ('issue', 'Temel', 'Nakit sermaye artıranlar', 'Son yıllık nakit akış tablosunda sermaye artırımından giren nakit toplam varlıkların %1\'inden fazla (halka arz ya da bedelli; bedelsiz sayılmaz; bu bir kaçınma listesidir).',
     S('Loughran, Ritter', 1995, 'The New Issues Puzzle (Journal of Finance)', 'ABD\'de 1970–1990 arasında hisse satarak para toplayan şirketler sonraki beş yılda benzerlerinden belirgin az getirdi (halka arzlarda yılda ortalama %5, sonraki ihraçlarda %7).')),
    ('graham', 'Temel', 'Graham değeri', 'F/K < 15, PD/DD < 1,5, F/K × PD/DD < 22,5 ve cari oran > 1,5.',
     S('Graham', 1949, 'The Intelligent Investor (Harper)', 'Savunmacı yatırımcı için ölçülü fiyat ve sağlam bilanço kriterleri.')),
    ('buyback', 'Olay', 'Geri alım ve ucuzluk', 'Son 1 ayda pay geri alımı ve PD/DD piyasanın en ucuz %40\'ında.',
     S('Ikenberry, Lakonishok, Vermaelen', 1995, 'Market Underreaction to Open Market Share Repurchases (Journal of Financial Economics)', 'Geri alım açıklayan, özellikle ucuz şirketler sonraki 4 yılda piyasayı belirgin geçti.')),
    ('insider', 'Olay', 'İçeriden net alım', 'Son 30 günde yönetici ve hakim ortakların net alımı pozitif.',
     S('Lakonishok, Lee', 2001, 'Are Insider Trades Informative? (Review of Financial Studies)', 'İçeriden alımlar, özellikle küçük şirketlerde, sonraki getirileri öngördü; satışlar daha az bilgi taşıdı.')),
]


def load(name, default=None):
    path = DATA / name
    return json.loads(path.read_text()) if path.exists() else default


def xu100_daily():
    req = Request('https://query1.finance.yahoo.com/v8/finance/chart/XU100.IS?range=5y&interval=1d', headers={'User-Agent': 'Mozilla/5.0'})
    with urlopen(req, timeout=30) as r:
        res = json.load(r)['chart']['result'][0]
    out = {}
    for t, c in zip(res['timestamp'], res['indicators']['quote'][0]['close']):
        if c:
            out[(datetime.fromtimestamp(t, ISTANBUL).date() - EPOCH).days] = c
    return out


def sma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        c = np.cumsum(np.insert(x, 0, 0.0))
        out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def rolling(x, n, fn):
    from numpy.lib.stride_tricks import sliding_window_view
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1:] = fn(sliding_window_view(x, n), axis=1)
    return out


def rsi(x, n):
    d = np.diff(x, prepend=x[0])
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = np.zeros(len(x)), np.zeros(len(x))
    if len(x) <= n:
        return np.full(len(x), np.nan)
    au[n], ad[n] = up[1:n + 1].mean(), dn[1:n + 1].mean()
    for i in range(n + 1, len(x)):
        au[i] = (au[i - 1] * (n - 1) + up[i]) / n
        ad[i] = (ad[i - 1] * (n - 1) + dn[i]) / n
    rs = np.where(ad > 0, au / np.where(ad > 0, ad, 1), np.inf)
    out = 100 - 100 / (1 + rs)
    out[:n] = np.nan
    return out


def wilder(x, n):
    """Wilder's smoothing (an EMA with alpha 1/n), seeded with the mean of the first n values."""
    out = np.full(len(x), np.nan)
    if len(x) > n:
        out[n] = np.mean(x[1:n + 1])
        for i in range(n + 1, len(x)):
            out[i] = out[i - 1] + (x[i] - out[i - 1]) / n
    return out


def adx(h, l, c, n=14):
    """Wilder's ADX, +DI and -DI (New Concepts in Technical Trading Systems, 1978)."""
    hp, lp, cp = np.roll(h, 1), np.roll(l, 1), np.roll(c, 1)
    up, dn = h - hp, lp - l
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = np.maximum(h - l, np.maximum(abs(h - cp), abs(l - cp)))
    pdm[0] = mdm[0] = tr[0] = 0.0
    atr = wilder(tr, n)
    with np.errstate(invalid='ignore', divide='ignore'):
        pdi = 100 * wilder(pdm, n) / atr
        mdi = 100 * wilder(mdm, n) / atr
        dx = 100 * abs(pdi - mdi) / (pdi + mdi)
    a = np.full(len(c), np.nan)
    ok = np.where(np.isfinite(dx))[0]
    if len(ok) > n:
        a[ok] = wilder(np.concatenate([[0.0], dx[ok]]), n)[1:]
    return a, pdi, mdi


def indicators(s):
    c = np.array(s['c'], float)
    v = np.array(s['v'], float)
    raw = np.array(s.get('craw', s['c']), float)   # the traded (not dividend-adjusted) close: traded value, market cap
    tv = raw * v / 1e6
    r = np.diff(c, prepend=c[0]) / np.where(np.roll(c, 1) > 0, np.roll(c, 1), np.nan)
    r[0] = 0
    sd20 = rolling(c, 20, np.std)
    bw = np.where(sma(c, 20) > 0, 4 * sd20 / sma(c, 20), np.nan)
    up, down = execution.limit_locks(c, s['h'], s['l']) if 'h' in s and 'l' in s else (np.zeros(len(c), bool),) * 2
    if 'h' in s and 'l' in s:   # high/low come scaled for dividends like the close (dividends.adjust)
        hi, lo = np.array(s['h'], float), np.array(s['l'], float)
        rng = np.where(up | down | (v <= 0), np.nan, hi - lo)   # a locked or untraded day has no real range
        ax, pdi, mdi = adx(hi, lo, c)
    else:
        rng = ax = pdi = mdi = np.full(len(c), np.nan)
        hi = lo = None
    applied = s.get('divYield') or {}   # ex-date bars of the dividends dividends.adjust applied (implausible ones are not)
    divs = [(int(day), amt) for day, amt in (s.get('divs') or []) if int(np.searchsorted(s['d'], day)) < len(s['d'])
            and int(s['d'][int(np.searchsorted(s['d'], day))]) in applied]
    return {'divs': divs, 'd': np.array(s['d']), 'c': c, 'craw': raw, 'v': v, 'tv': tv, 'r': r, 'up': up, 'down': down,
            'sma10': sma(c, 10), 'sma50': sma(c, 50), 'sma150': sma(c, 150), 'sma200': sma(c, 200),
            'max252': rolling(c, 252, np.max), 'min252': rolling(c, 252, np.min), 'max20': rolling(c, 20, np.max),
            'vol252': rolling(r, 252, np.std), 'max21': rolling(r, 21, np.max), 'rsi2': rsi(c, 2), 'bw': bw,
            'bwq': rolling(bw, 120, lambda w, axis: np.nanpercentile(w, 10, axis=axis)),
            'v50': sma(v, 50), 'v5': sma(v, 5), 'tv60': sma(tv, 60), 'rng': rng, 'adx': ax, 'pdi': pdi, 'mdi': mdi,
            'hi': hi, 'lo': lo, 'hmax252': rolling(hi, 252, np.max) if hi is not None else None}


BETA_WIN, BETA_LAG = 252, 3


def market_index(ind):
    """(days, log level) of an equal-weighted index of every share in the cache: the mean of the daily returns of
    the shares with a bar that day. Built from the same prices as the test, so no outside series can be missing."""
    total, count = {}, {}
    for x in ind.values():
        for d, r in zip(x['d'][1:], x['r'][1:]):
            if np.isfinite(r):
                total[int(d)] = total.get(int(d), 0.0) + float(r)
                count[int(d)] = count.get(int(d), 0) + 1
    days = np.array(sorted(total))
    return days, np.cumsum(np.log1p([total[d] / count[d] for d in days]))


def rolling_corr_sd(a, b, n):
    """Rolling correlation of a and b, and the standard deviation of each, over the last n values."""
    out = [np.full(len(a), np.nan) for _ in range(3)]
    if len(a) >= n:
        s = lambda x: (lambda c: c[n:] - c[:-n])(np.cumsum(np.insert(x, 0, 0.0))) / n
        a, b = a - a.mean(), b - b.mean()
        ma, mb = s(a), s(b)
        va, vb = np.clip(s(a * a) - ma ** 2, 0, None), np.clip(s(b * b) - mb ** 2, 0, None)
        with np.errstate(invalid='ignore', divide='ignore'):
            out[0][n - 1:] = np.where((va > 1e-12) & (vb > 1e-12), (s(a * b) - ma * mb) / np.sqrt(va * vb), np.nan)
        out[1][n - 1:], out[2][n - 1:] = np.sqrt(va), np.sqrt(vb)
    return out


def beta_series(d, c, market, n=BETA_WIN, lag=BETA_LAG):
    """Beta as Frazzini and Pedersen estimate it: correlation (overlapping `lag`-day log returns, against prices that
    react late) times the ratio of daily volatilities. One window of n days for both (the paper uses five years for the
    correlation; the cache holds five years in all). Market returns span the share's own bars, halts included."""
    days, level = market
    out = np.full(len(c), np.nan)
    if len(c) < n + lag or not np.all(c > 0):
        return out
    own = np.log(c)
    k = np.searchsorted(days, d, side='right') - 1
    mkt = np.where(k >= 0, level[np.clip(k, 0, None)], 0.0)
    _, sd, sdm = rolling_corr_sd(np.diff(own), np.diff(mkt), n)
    rho, _, _ = rolling_corr_sd(own[lag:] - own[:-lag], mkt[lag:] - mkt[:-lag], n - lag + 1)
    with np.errstate(invalid='ignore', divide='ignore'):
        out[lag:] = rho * (sd / sdm)[lag - 1:]
    return out


ISSUE_MIN = 0.01      # cash from a capital increase, share of total assets: below this it is a rounding of the statement
DARVAS_DAYS, DARVAS_SPAN = 3, 60


def darvas_break(hi, lo, c, hmax, j, n=DARVAS_DAYS, span=DARVAS_SPAN):
    """Top of the Darvas box that close j breaks out of, else None; reads bars up to j only.
    Box: a top at a 52-week daily high not exceeded on the next n days; then a bottom at the lowest low since
    the top, not undercut on the next n days. The box is complete once both stand; a close above the top is the
    breakout, a close below the bottom ends the box. A new high above the top before the box completes moves the
    top. Built over the last `span` sessions before j."""
    state, t, b = 'seek', None, None
    for k in range(max(1, j - span), j):
        if not (np.isfinite(hi[k]) and np.isfinite(lo[k]) and np.isfinite(c[k])):
            continue
        if state == 'box':
            if c[k] > hi[t]:
                state = 'seek'          # an earlier breakout used this box
            elif c[k] < lo[b]:
                state = 'seek'
        if state in ('top', 'bottom') and hi[k] > hi[t]:
            state = 'seek'              # a higher high before the box completed: a new top
        if state == 'seek':
            if np.isfinite(hmax[k]) and hi[k] >= hmax[k]:
                state, t = 'top', k
            continue
        if state == 'top' and k - t >= n:
            state, b = 'bottom', min(range(t + 1, k + 1), key=lambda i: lo[i])
        elif state == 'bottom':
            if lo[k] < lo[b]:
                b = k
            elif k - b >= n:
                state = 'box'
    if state == 'box' and np.isfinite(c[j]) and c[j] > hi[t]:
        return hi[t]
    return None


def statements(hist):
    out = {}
    for code, h in hist.items():
        rows = []
        for i, period in enumerate(h['periods']):
            avail = AVAILABILITY(code, period)   # first KAP publication + 1 day; estimate before Sep 2021
            rows.append((avail, period, {k: (v[i] if i < len(v) else None) for k, v in h['values'].items()}))
        out[code] = sorted(rows + statement_basis.corrections(h), key=lambda r: r[:2])
    return out


def g(x, k):
    v = x.get(k)
    return v if isinstance(v, (int, float)) and math.isfinite(v) else None


def sga(x):
    """Selling, general and administrative expense; None when neither line is reported."""
    parts = [abs(v) for v in (g(x, 'adminExpense'), g(x, 'marketingExpense')) if v is not None]
    return sum(parts) if parts else None


def piotroski(a, b):
    """Piotroski F-score (0-9) from two consecutive annual statements; None if any input is unknown.

    A reported zero counts as zero; a missing line makes the score unknown
    instead of silently passing or failing a test.
    """
    need = {k: (g(a, k), g(b, k)) for k in ('assets', 'longDebt', 'currentAssets',
                                              'currentLiabilities', 'grossProfit', 'revenue')}
    need['netIncome'] = (statement_basis.group_income(a), statement_basis.group_income(b))
    cfo, issued = g(a, 'ocf'), g(a, 'capitalIncrease')
    if cfo is None or issued is None or any(x is None for pair in need.values() for x in pair):
        return None
    (ta, tb), (ni, ni0) = need['assets'], need['netIncome']
    if ta <= 0 or tb <= 0 or not need['currentLiabilities'][0] or not need['currentLiabilities'][1] \
            or not need['revenue'][0] or not need['revenue'][1]:
        return None
    roa, roa0 = ni / ta, ni0 / tb
    lev, lev0 = need['longDebt'][0] / ta, need['longDebt'][1] / tb
    cr, cr0 = (need['currentAssets'][0] / need['currentLiabilities'][0], need['currentAssets'][1] / need['currentLiabilities'][1])
    gm, gm0 = need['grossProfit'][0] / need['revenue'][0], need['grossProfit'][1] / need['revenue'][1]
    at, at0 = need['revenue'][0] / ta, need['revenue'][1] / tb
    tests = [roa > 0, cfo > 0, roa > roa0, cfo > ni, lev < lev0, cr > cr0, issued <= 0, gm > gm0, at > at0]
    return sum(tests)


# Tests of an operating business. Holdings, property and investment trusts book value gains as revenue (PAHOL's 2025
# "operating profit" was its portfolio, first in the magic formula while the company lost money in 2026), and the score
# card gives them none of these either (scorecard.classify). Their price ratios and share issues stay.
OPERATING_TESTS = ('f', 'z', 'm_rest', 'sgi', 'gp', 'acc', 'ey', 'roc')


def without_operating_tests(ratios):
    return {k: v for k, v in ratios.items() if k not in OPERATING_TESTS}


def fundamentals(rows, when, mcap):
    """Ratios from the statements known at `when` (annual pairs for change tests)."""
    known = statement_basis.latest_rows(rows, when)
    annual = [r[2] for r in known if r[1].endswith('/12')]
    if not annual:
        return {}
    a = annual[-1]
    b = annual[-2] if len(annual) > 1 and not annual[-2].get('lastOldYear') else None
    latest = known[-1][2]
    out = {}
    ta, ni, cfo = g(a, 'assets'), g(a, 'netIncome'), g(a, 'ocf')
    group = statement_basis.group_income(a)   # assets and cash flow are the whole group's
    if not ta or ta <= 0:
        return out
    eq = statement_basis.owners_equity(latest)   # the market value and net income are the parent's shareholders' too
    # A missing line is unknown, not zero (KAP tables report a real zero as 0;
    # null comes with whole statements in another template, mostly banks).
    debt = None if g(latest, 'longDebt') is None and g(latest, 'shortDebt') is None \
        else (g(latest, 'longDebt') or 0) + (g(latest, 'shortDebt') or 0)
    cash = statement_basis.liquid(latest)
    ebit = g(a, 'coreOperating')   # gross profit less the operating expenses, as on the score card
    # Piotroski (ratios, so TMS 29 restatement matters less)
    if b and g(b, 'assets'):
        tb = b['assets']
        f = piotroski(a, b)
        if f is not None:
            out['f'] = f
        # Beneish M-score (8 variables)
        try:
            rec, rec0 = g(a, 'receivables'), g(b, 'receivables')
            s1, s0 = a['revenue'], b['revenue']
            dsri = (rec / s1) / (rec0 / s0)
            gm, gm0 = a['grossProfit'] / s1, b['grossProfit'] / s0
            gmi = gm0 / gm
            aqi = (1 - (a['currentAssets'] + a['ppe']) / ta) / (1 - (b['currentAssets'] + b['ppe']) / tb)
            sgi = s1 / s0
            dep1, dep0 = abs(a['depreciation']), abs(b['depreciation'])
            depi = (dep0 / (dep0 + b['ppe'])) / (dep1 / (dep1 + a['ppe']))
            sga1 = sga(a)
            sga0 = sga(b)
            sgai = (sga1 / s1) / (sga0 / s0)
            lvgi = ((a['currentLiabilities'] + a['noncurrentLiabilities']) / ta) / ((b['currentLiabilities'] + b['noncurrentLiabilities']) / tb)
            tata = (group - cfo) / ta   # TypeError (skipped) when either is unknown
            # SGI enters later relative to the market median: in high inflation
            # nominal sales growth alone would push a third of BIST over the line.
            rest = -4.84 + 0.92 * dsri + 0.528 * gmi + 0.404 * aqi + 0.115 * depi - 0.172 * sgai + 4.679 * tata - 0.327 * lvgi
            if math.isfinite(rest) and math.isfinite(sgi) and sgi > 0:
                out['m_rest'], out['sgi'] = rest, sgi
        except (TypeError, ZeroDivisionError, KeyError):
            pass
    # Altman Z'' (emerging markets)
    try:
        wc = a['currentAssets'] - a['currentLiabilities']
        # Retained earnings: the three equity lines that hold them; a statement
        # without the prior-years line is skipped rather than read as zero.
        if g(a, 'priorYearsEarnings') is None or ebit is None:
            raise TypeError
        re_ = a['priorYearsEarnings'] + (g(a, 'restrictedReserves') or 0) + (g(a, 'periodEarnings') or 0)
        tl = a['currentLiabilities'] + a['noncurrentLiabilities']
        out['z'] = 6.56 * wc / ta + 3.26 * re_ / ta + 6.72 * ebit / ta + 1.05 * a['equity'] / tl
    except (TypeError, ZeroDivisionError, KeyError):
        pass
    if g(a, 'grossProfit') is not None:
        out['gp'] = a['grossProfit'] / ta
    if group is not None and cfo is not None:
        out['acc'] = (group - cfo) / ta
    if g(a, 'capitalIncrease') is not None:
        out['issue'] = a['capitalIncrease'] / ta
    if mcap and ebit is not None and debt is not None and cash is not None and g(a, 'currentAssets') is not None \
            and g(a, 'currentLiabilities') is not None and g(a, 'cash') is not None and g(a, 'ppe') is not None:
        owners_value = mcap + (statement_basis.outside_owners(latest) or 0)   # EBIT is the whole group's
        ev = statement_basis.usable_ev(owners_value + debt - cash, owners_value)
        capital = statement_basis.tangible_capital({**a, 'shortDebt': g(a, 'shortDebt')})   # as on the score card
        if ev and capital:
            out['ey'], out['roc'] = ebit / ev, ebit / capital
    if mcap and eq and eq > 0:
        out['pb'] = mcap / eq
    if mcap and ni and ni > 0:
        out['pe'] = mcap / ni
    if g(a, 'currentLiabilities') and g(a, 'currentAssets') is not None:
        out['cr'] = a['currentAssets'] / a['currentLiabilities']
    return out


def classify(screens, q_max=0.05, min_months=24, min_count=5, min_capacity=10.0):
    """Research class (master prompt §14) of every screen, with a real holdout. A screen is chosen on the months
    before 2025 (BH q over all screens' pre-2025 NW t) and confirmed on 2025 onwards: the same sign at BH
    q <= q_max among the chosen ones. Robust when it also keeps its sign under the high-cost scenario with a
    capacity of at least `min_capacity` million TL. Not chosen: in-sample tested if the full-sample q passes,
    else exploratory. Sets bt['class'], and the q of each half in bt['halves']."""
    bts = [x['bt'] for x in screens if x.get('bt')]
    early = [bt for bt in bts if ((bt.get('halves') or {}).get('before2025') or {}).get('t') is not None]
    for bt, q in zip(early, stats.benjamini_hochberg([stats.p_two_sided(bt['halves']['before2025']['t']) for bt in early])):
        bt['halves']['before2025']['q'] = round(q, 4)
    chosen = [bt for bt in early if bt['halves']['before2025']['q'] <= q_max
              and ((bt['halves'].get('from2025') or {}).get('t') is not None)]
    for bt, q in zip(chosen, stats.benjamini_hochberg([stats.p_two_sided(bt['halves']['from2025']['t']) for bt in chosen])):
        bt['halves']['from2025']['q'] = round(q, 4)
    chosen_ids = {id(bt) for bt in chosen}
    for bt in bts:
        h = bt.get('halves') or {}
        e, l = h.get('before2025') or {}, h.get('from2025') or {}
        if bt.get('months', 0) < min_months or (bt.get('avgCount') or 0) < min_count or (e.get('months') or 0) < 6 or (l.get('months') or 0) < 6:
            bt['class'] = 'Insufficient data'
        elif id(bt) not in chosen_ids:
            bt['class'] = 'In-sample tested' if bt.get('q') is not None and bt['q'] <= q_max else 'Exploratory'
        else:
            sign = 1 if (e.get('t') or 0) > 0 else -1
            if sign * (l.get('t') or 0) <= 0 or l.get('q') is None or l['q'] > q_max:
                bt['class'] = 'In-sample tested'
            elif stats.survives_cost(sign, bt.get('excess'), bt.get('excessNetHigh')) and (bt.get('capacityMTL') or 0) >= min_capacity:
                bt['class'] = 'Robustness tested'
            else:
                bt['class'] = 'Out-of-sample tested'


def one_way(before, held):
    """One-way turnover of an equal-weight portfolio: half the sum of the weight changes. A list that shrinks from 100 names
    to 5 of them trades 95% although no name is new (until 2026-12-29 only new names counted)."""
    if not before:
        return 1.0
    a, b = 1 / len(before), 1 / len(held)
    return (sum(abs((b if c in held else 0) - (a if c in before else 0)) for c in before | held)) / 2


def cumulative(rows, cost):
    """Wealth of the screen's portfolio relative to the universe's, gross and net of costs, for the chart. Each
    point is dated at the end of its holding period (the next selection day; the last one about a month on)."""
    g = n = 1.0
    out = {'d': [], 'gross': [], 'net': []}
    for i, (x, c) in enumerate(zip(rows, cost)):
        base = x[6] if len(x) > 6 else 0.0                        # the universe's return of the month
        g *= (1 + base + x[0]) / (1 + base)
        n *= (1 + base + x[0] - c) / (1 + base)
        end = rows[i + 1][3] if i + 1 < len(rows) else x[3] + 30
        out['d'].append((EPOCH + timedelta(days=end)).isoformat())
        out['gross'].append(round(g - 1, 4))
        out['net'].append(round(n - 1, 4))
    return out


def half(rows):
    """Monthly excess, net excess and Newey-West t of one sub-period."""
    if len(rows) < 6:
        return {'months': len(rows)}
    ex = np.array([x[0] for x in rows])
    net = ex - execution.rebalance_cost(np.array([x[4] for x in rows]))
    t, after = stats.newey_west_t(list(ex), lags=1), stats.newey_west_t(list(net), lags=1)
    return {'months': len(rows), 'excess': round(float(ex.mean()) * 100, 2), 'excessNet': round(float(net.mean()) * 100, 2),
            't': round(t, 2) if t is not None else None, 'tNet': round(after, 2) if after is not None else None}


def pct_rank(values):
    items = sorted((v, k) for k, v in values.items() if v is not None and math.isfinite(v))
    n = len(items)
    return {k: i / (n - 1) for i, (v, k) in enumerate(items)} if n > 1 else {}


def members_at(day, ind, rows_of, shares, fin, buy_days=None, insider_days=None, invest=frozenset()):
    """screen id -> {code: ranking value} using only data known at `day`."""
    at = {}
    for code, x in ind.items():
        j = np.searchsorted(x['d'], day, side='right') - 1
        if j < 260 or x['d'][j] < day - 7:
            continue
        at[code] = j
    if len(at) < 50:
        return None, None
    tv = {c: ind[c]['tv60'][j] for c, j in at.items() if np.isfinite(ind[c]['tv60'][j])}
    cut = np.percentile(list(tv.values()), LIQ_CUT * 100) if tv else 0
    liquid = [c for c in at if tv.get(c, 0) >= cut and tv.get(c, 0) > 0]
    m = {s[0]: {} for s in SCREENS}
    mom = {}
    funds = {}
    when = EPOCH + timedelta(days=int(day))
    for c in liquid:
        x, j = ind[c], at[c]
        p = x['c'][j]
        if j >= 252 and x['c'][j - 252] > 0 and x['c'][j - 21] > 0:
            mom[c] = x['c'][j - 21] / x['c'][j - 252] - 1
        pit_shares = SHARES.value(c, when) if SHARES else None
        mcap = x['craw'][j] * (pit_shares or shares.get(c) or 0) or None   # raw close: a later dividend must not move it
        funds[c] = fundamentals(rows_of.get(c, []), when, mcap) if c not in fin else {}
        if c in invest:
            funds[c] = without_operating_tests(funds[c])
    mrank = pct_rank(mom)
    for c in liquid:
        x, j = ind[c], at[c]
        p = x['c'][j]
        s50, s150, s200 = x['sma50'][j], x['sma150'][j], x['sma200'][j]
        if np.isfinite(x['max252'][j]) and p >= 0.95 * x['max252'][j]:
            m['hi52'][c] = p / x['max252'][j]
        if c in mrank and mrank[c] >= 0.8:
            m['mom'][c] = mom[c]
        if all(np.isfinite([s50, s150, s200, x['sma200'][j - 21]])) and p > s50 > s150 > s200 and s200 > x['sma200'][j - 21] \
                and p >= 1.3 * x['min252'][j] and p >= 0.75 * x['max252'][j] and mrank.get(c, 0) >= 0.7:
            m['minervini'][c] = mom.get(c, 0)
        cross = [k for k in range(j - 9, j + 1) if k > 0 and np.isfinite(x['sma200'][k - 1])
                 and x['sma50'][k - 1] <= x['sma200'][k - 1] and x['sma50'][k] > x['sma200'][k]]
        if cross:
            m['golden'][c] = p / s200 - 1
        if np.isfinite(s200) and p > s200:
            m['sma200'][c] = p / s200 - 1
        if np.isfinite(s200) and p > s200 and x['rsi2'][j] < 10:
            m['rsi2'][c] = x['rsi2'][j]
        if np.isfinite(x['max20'][j]) and p >= x['max20'][j] and j > 20:
            m['donchian'][c] = x['r'][j]
        if j > 11 and x['r'][j] > 0 and np.isfinite(x['sma10'][j]) and p > x['sma10'][j]:
            downs = [x['v'][k] for k in range(j - 10, j) if x['r'][k] < 0]
            if downs and x['v'][j] > max(downs):
                m['pocket'][c] = x['v'][j] / max(downs)
        if np.isfinite(x['v50'][j]) and x['v50'][j] > 0 and x['v5'][j] > 2 * x['v50'][j] and x['c'][j] > x['c'][j - 5]:
            m['hivol'][c] = x['v5'][j] / x['v50'][j]
        if np.isfinite(x['bwq'][j]) and x['bw'][j] <= x['bwq'][j]:
            m['squeeze'][c] = x['bw'][j]
        last7 = x['rng'][j - 6:j + 1]
        if j >= 6 and np.isfinite(last7).all() and x['rng'][j] > 0 and x['rng'][j] <= last7.min():
            m['nr7'][c] = x['rng'][j] / p
        if x['hi'] is not None:
            tops = [darvas_break(x['hi'], x['lo'], x['c'], x['hmax252'], k) for k in range(j - 4, j + 1)]
            top = next((t for t in reversed(tops) if t), None)
            if top and p > top:
                m['darvas'][c] = p / top - 1
        if np.isfinite(x['adx'][j]) and x['adx'][j] > 25 and x['pdi'][j] > x['mdi'][j]:
            m['adx'][c] = x['adx'][j]
        f = funds.get(c, {})
        if f.get('f', -1) >= 8:
            m['piotroski'][c] = f['f']
        if f.get('z') is not None and f['z'] > 2.6:
            m['altman'][c] = f['z']
        if f.get('issue') is not None and f['issue'] > ISSUE_MIN:
            m['issue'][c] = f['issue']
        pe, pb, cr = f.get('pe'), f.get('pb'), f.get('cr')
        if pe and pb and cr and pe < 15 and pb < 1.5 and pe * pb < 22.5 and cr > 1.5:
            m['graham'][c] = pe * pb
    sgis = [funds[c]['sgi'] for c in liquid if funds.get(c, {}).get('sgi')]
    med = float(np.median(sgis)) if sgis else 1.0
    for c in liquid:
        f = funds.get(c, {})
        if f.get('m_rest') is not None:
            score = f['m_rest'] + 0.892 * (f['sgi'] / med)
            if score > -1.78:
                m['beneish'][c] = score
    vol = {c: ind[c]['vol252'][at[c]] for c in liquid if np.isfinite(ind[c]['vol252'][at[c]])}
    for c, q in pct_rank(vol).items():
        if q <= 0.2:
            m['lowvol'][c] = vol[c]
    beta = {c: ind[c]['beta'][at[c]] for c in liquid if 'beta' in ind[c] and np.isfinite(ind[c]['beta'][at[c]])}
    for c, q in pct_rank(beta).items():
        if q <= 0.2:
            m['beta'][c] = beta[c]
    mx = {c: ind[c]['max21'][at[c]] for c in liquid if np.isfinite(ind[c]['max21'][at[c]])}
    for c, q in pct_rank(mx).items():
        if q >= 0.8:
            m['max'][c] = mx[c]
    for key, src, top in (('gp', 'gp', True), ('accrual', 'acc', False)):
        vals = {c: funds[c].get(src) for c in liquid if funds.get(c, {}).get(src) is not None}
        for c, q in pct_rank(vals).items():
            if (q >= 0.8) if top else (q <= 0.2):
                m[key][c] = vals[c]
    ey = pct_rank({c: funds[c].get('ey') for c in liquid if funds.get(c, {}).get('ey') is not None})
    roc = pct_rank({c: funds[c].get('roc') for c in liquid if funds.get(c, {}).get('roc') is not None})
    both = {c: ey[c] + roc[c] for c in ey if c in roc}
    for c, q in pct_rank(both).items():
        if q >= 0.8:
            m['magic'][c] = both[c]
    caps = {c: ind[c]['craw'][at[c]] * ((SHARES.value(c, when) if SHARES else None) or shares.get(c) or 0) for c in liquid}
    big = sorted((c for c in liquid if caps.get(c)), key=lambda c: -caps[c])[:30]
    yld = {c: sum(a for t, a in ind[c]['divs'] if day - 365 < t <= day) / ind[c]['craw'][at[c]] for c in big
           if ind[c]['craw'][at[c]] > 0}
    for c in sorted((c for c in yld if yld[c] > 0), key=lambda c: -yld[c])[:10]:
        m['dogs'][c] = yld[c]
    pbr = pct_rank({c: funds[c].get('pb') for c in liquid if funds.get(c, {}).get('pb')})
    if buy_days is not None:
        for c in liquid:
            if any(day - 31 < d <= day for d in buy_days.get(c, ())) and pbr.get(c, 1) <= 0.4:
                m['buyback'][c] = funds[c].get('pb')
    if insider_days is not None:
        for c in liquid:
            net = sum(n for d, n in insider_days.get(c, ()) if day - 30 < d <= day)
            if net > 0:
                m['insider'][c] = net
    return m, liquid


def main():
    if not DAILY.exists():
        raise SystemExit('Önce research/daily-prices.py çalıştırılmalı (günlük önbellek yok).')
    with gzip.open(DAILY, 'rt') as f:
        daily, DIVIDENDS = dividends.adjust_all(price_checks.repaired(price_checks.on_market_days(json.load(f))))   # total-return prices (dividends.py)
    daily = price_checks.cut(daily)   # a flagged jump that could not be put right: from there on
    market = {c['code']: c for c in load('market-latest.json')['companies']}
    shares = {c: m['marketCap'] / m['price'] for c, m in market.items() if m.get('price') and m.get('marketCap')}
    global SHARES
    SHARES = point_in_time.Shares(AVAILABILITY_SHARES, current=shares, unit=1e6)   # shares in millions, as above
    hist = statement_basis.as_known(statement_basis.load())   # each period as first filed
    rows_of = statements(hist)
    invest = {c for c in hist if market.get(c, {}).get('sector') in scorecard.HOLDING_SECTORS}
    fin = {c for c, h in hist.items() if 'deposits' in h['values'] or 'loans' in h['values'] or market.get(c, {}).get('sector') in
           scorecard.BANK_SECTORS | scorecard.FINANCIAL_SECTORS}   # the source's own sector names
    ind = {c: indicators(s) for c, s in daily.items() if len(s['d']) > 260}
    index = market_index(ind)
    for x in ind.values():
        x['beta'] = beta_series(x['d'], x['c'], index)
    day_of = lambda s: (datetime.fromisoformat(s[:10]).date() - EPOCH).days
    buy_days = {}
    for x in load('buybacks.json', {'items': {}})['items'].values():
        for c in x['codes']:
            buy_days.setdefault(c, []).append(day_of(x['date']))
    # One row per trade, as on the company page: until 2026-12-29 a trade filed by the insider and by the company counted twice.
    trades = insider_rows.by_code(load('insider-trades.json', {'items': {}})['items'].values())
    insider_days = {}
    for issuer in load('kap-universe.json')['companies']:
        days = [(day_of(r['date']), (r['buy'] or 0) - (r['sell'] or 0)) for c in issuer['codes'] for r in trades.get(c, [])]
        if days:
            insider_days.update({c: days for c in issuer['codes']})

    # Today
    last_day = max(int(x['d'][-1]) for x in ind.values())
    today, liquid = members_at(last_day, ind, rows_of, shares, fin, buy_days, insider_days, invest)

    # BIST test: first trading day of each month, hold 21 trading days
    try:
        xu = xu100_daily()
    except OSError:
        xu = {}
    # XU100 is a price index; the backtests are total return: add the index's estimated dividends (dividends.py)
    pit = point_in_time.Shares(point_in_time.Availability(), current=shares, unit=1e6)   # own counters: not in the summary
    index_div = dividends.index_yield(daily, lambda c, d: pit.value(c, d) or shares.get(c))
    xu_days = sorted(xu)
    xu = {d: xu[d] * f for d, f in zip(xu_days, dividends.total_return_factor(xu_days, index_div))}
    cal = np.array(sorted({int(d) for x in ind.values() for d in x['d']}))
    starts = [d for i, d in enumerate(cal) if i > 0 and (EPOCH + timedelta(days=int(d))).month != (EPOCH + timedelta(days=int(cal[i - 1]))).month]
    results = {s[0]: [] for s in SCREENS}
    fills = {s[0]: [0, 0, 0, 0, 0] for s in SCREENS}   # rejected buys, delayed sells, attempted buys, filled buys, unsold
    previous = {}
    no_backtest = {'buyback', 'insider'}   # event data cover one year only
    for d in starts:
        i = np.searchsorted(cal, d)
        # Chosen on day d's close, bought at the next session's close, held HOLD sessions.
        if i + execution.ENTRY_LAG + HOLD >= len(cal):
            break
        entry = cal[i + execution.ENTRY_LAG]
        end = cal[i + execution.ENTRY_LAG + HOLD]
        m, uni = members_at(int(d), ind, rows_of, shares, fin, invest=invest)
        if not m:
            continue

        def fwd(c):
            # bought at the entry session's close only if the share traded that day off the upper limit; sold at
            # the exit session's close, or the first close after it off the lower limit; still locked or halted
            # when the data end: marked at the last close, never dropped (execution.py)
            x = ind[c]
            a = execution.buy_at(x['d'], x['c'], x['up'], entry)
            if a is None:
                return 'rejected'
            b, open_ = execution.sell_at(x['d'], x['c'], x['down'], end)
            if b <= a:
                return None
            if open_:
                unsold.add(c)
            elif x['d'][b] != end:
                delayed.add(c)
            return x['c'][b] / x['c'][a] - 1
        delayed, unsold = set(), set()
        rets = {c: fwd(c) for c in uni}
        rejected = {c for c, r in rets.items() if r == 'rejected'}
        rets = {c: r for c, r in rets.items() if r is not None and r != 'rejected' and abs(r) < 3}
        base = float(np.mean(list(rets.values())))
        xr = (xu[int(end)] / xu[int(entry)] - 1) if int(entry) in xu and int(end) in xu else None
        for sid, mem in m.items():
            if sid in no_backtest:
                continue
            rs = [rets[c] for c in mem if c in rets]
            fills[sid][0] += sum(1 for c in mem if c in rejected)
            fills[sid][1] += sum(1 for c in mem if c in delayed and c in rets)
            fills[sid][2] += sum(1 for c in mem if c in rets or c in rejected)
            fills[sid][3] += sum(1 for c in mem if c in rets)
            fills[sid][4] += sum(1 for c in mem if c in unsold and c in rets)
            if len(rs) >= 3:
                held = {c for c in mem if c in rets}
                before = previous.get(sid)
                turnover = one_way(before, held)
                previous[sid] = held
                advs = []
                for c in held:
                    k = np.searchsorted(ind[c]['d'], d, side='right') - 1
                    advs.append(float(ind[c]['tv60'][k]) if k >= 0 and np.isfinite(ind[c]['tv60'][k]) else None)
                results[sid].append((float(np.mean(rs)) - base, len(rs), None if xr is None else float(np.mean(rs)) - xr, int(d),
                                     turnover, execution.capacity(advs), base))
    out = []
    for sid, group, name, rule, src in SCREENS:
        mem = today.get(sid, {}) if today else {}
        r = results[sid]
        bt = None
        if len(r) >= 12:
            ex = np.array([x[0] for x in r])
            turn = np.array([x[4] for x in r])
            cost = execution.rebalance_cost(turn)
            caps = [x[5] for x in r if x[5] is not None]
            nw = stats.newey_west_t(list(ex), lags=1)
            vs_xu = [x[2] for x in r if x[2] is not None]
            bt = {'months': len(r), 'avgCount': round(float(np.mean([x[1] for x in r])), 1),
                  'excess': round(float(ex.mean()) * 100, 2), 'hit': round(float((ex > 0).mean()) * 100),
                  't': round(float(ex.mean() / (ex.std(ddof=1) / math.sqrt(len(ex)))), 2) if ex.std() > 0 else None,
                  'excessXu': round(float(np.mean(vs_xu)) * 100, 2) if vs_xu else None,
                  'tNW': round(nw, 2) if nw is not None else None, 'p': stats.p_two_sided(nw),
                  'turnover': round(float(turn.mean()), 2),
                  'excessNet': round(float((ex - cost).mean()) * 100, 2),
                  'excessNetLow': round(float((ex - execution.rebalance_cost(turn, 'low')).mean()) * 100, 2),
                  'excessNetHigh': round(float((ex - execution.rebalance_cost(turn, 'high')).mean()) * 100, 2),
                  'capacityMTL': round(float(np.median(caps)), 1) if caps else None,
                  'rejectedBuys': round(fills[sid][0] / fills[sid][2], 4) if fills[sid][2] else None,
                  'delayedSells': round(fills[sid][1] / fills[sid][3], 4) if fills[sid][3] else None,
                  'unsold': fills[sid][4],
                  # Rules come from the literature, not fitted here; the split shows whether the
                  # result holds in both halves rather than in one regime only.
                  'halves': {name: half(part) for name, part in (('before2025', [x for x in r if x[3] < SPLIT_DAY]),
                                                                 ('from2025', [x for x in r if x[3] >= SPLIT_DAY]))},
                  'from': (EPOCH + timedelta(days=r[0][3])).isoformat(), 'to': (EPOCH + timedelta(days=r[-1][3])).isoformat(),
                  'cum': cumulative(r, cost)}
        ranked = sorted(mem.items(), key=lambda kv: kv[1], reverse=sid not in ('lowvol', 'beta', 'accrual', 'squeeze', 'rsi2', 'graham'))
        out.append({'id': sid, 'group': group, 'name': name, 'rule': rule, 'source': src,
                    'members': [{'c': c, 'v': round(float(v), 4) if v is not None else None} for c, v in ranked],
                    'bt': bt})
    tested = [x['bt'] for x in out if x['bt'] and x['bt'].get('p') is not None]
    for bt, q in zip(tested, stats.benjamini_hochberg([bt['p'] for bt in tested])):
        bt['q'], bt['p'] = round(q, 4), round(bt['p'], 4)
    classify(out)
    meta = contract.envelope('BIST', as_of=(EPOCH + timedelta(days=last_day)), sources=['KAP', 'İş Yatırım mali tablolar', 'Yahoo Finance günlük kapanış'],
                             coverage={'screens': len(out), 'tested': len(tested), 'universe': len(liquid or [])},
                             validation='passed' if len(tested) == sum(1 for x in out if x['bt']) and tested else 'partial',
                             methodology='screens@16',
                             limitations=['Yalnızca bugün işlem gören şirketler (hayatta kalanlar yanlılığı).',
                                          'Mali tablolar KAP ilk yayımından bir gün sonra kullanılır; 2021 öncesi tarih tahminidir.',
                                          'Maliyetler varsayımdır (tek yön %0,1 / %0,2 / %0,4).',
                                          'Getiriler brüt nakit temettü dahildir (Yahoo temettü kayıtları; stopaj düşülmez); XU100\'e tahmini temettü eklenir (en büyük 100 hisse; Borsa İstanbul getiri endeksinin ücretsiz geçmişi yok); teknik seviyeler düzeltilmiş fiyatla hesaplanır.'])
    OUT.write_text(json.dumps({**meta, 'generatedAt': datetime.now(ISTANBUL).isoformat(timespec='minutes'),
                               'costPerSide': COST_SIDE, 'execution': {'entryLag': execution.ENTRY_LAG, 'scenarios': execution.SCENARIOS, 'limitLock': execution.LOCK,
                                                                       'participation': execution.PARTICIPATION, 'dividends': DIVIDENDS},
                               'benchmark': {'name': 'XU100 + tahmini temettü', **dividends.index_summary(index_div)},
                               'hypotheses': len(tested),
                               'asOf': (EPOCH + timedelta(days=last_day)).isoformat(), 'universe': len(liquid or []),
                               'hold': HOLD, 'liquidityCut': LIQ_CUT, 'availability': AVAILABILITY.summary(), 'shares': SHARES.summary() if SHARES else None, 'screens': out}, ensure_ascii=False, separators=(',', ':')) + '\n')
    for x in out:
        bt = x['bt']
        print(f"{x['name'][:28]:28s} bugün {len(x['members']):3d}" + (f" · {bt['months']} ay, ort. {bt['avgCount']} hisse, aylık fazla {bt['excess']:+.2f}%, isabet %{bt['hit']}, t={bt['t']}, XU100'e göre {bt['excessXu']}" if bt else ' · test yok'))


if __name__ == '__main__':
    main()
