"""Intraday bars for the technical chart: hourly bars for the last year and 15-minute bars for the last 60 days.

Writes data/intraday/<CODE>.json, read only by the chart on the share page (site/static/prochart.js):
    {"date": the session the bars end on, "h": hourly bars, "m": 15-minute bars}
each as {"t0": first bar start (unix seconds, whole minute), "dt": [minutes since the previous bar], "o", "h", "l", "c",
"v", "d"} (v only when some bar has one; d = the session the series was checked against). A key is left out
when its bars did not pass the checks below. The chart builds 30-minute bars from the 15-minute ones and 2- and
4-hour bars from the hourly ones.

Source: Yahoo Finance's public chart endpoint (interval=60m range=1y, interval=15m range=60d), the same
source as the daily bars (smc.py). Rules, nothing estimated or filled:
- only bars of sessions up to the reading's date (market-latest.json) are kept, so a run during a session never
  stores an unfinished bar;
- a bar with a missing or non-positive price, or whose high/low does not contain its open and close, is dropped;
- Yahoo reports a volume of 0 on the opening and closing auction bars of Borsa İstanbul and on bars it has no
  volume for: a 0 is stored as missing (null), never as zero trading;
- the last close must be the reading's session close within 1% of the official close in market-latest.json
  (İş Yatırım), otherwise the interval is left out ('tutmuyor', transient: the published file stays);
- a move beyond +25% / -25% between two bars (outside BIST's daily limits) is taken as an unadjusted split and the
  bars before it are dropped;
- each session is held against its daily candle (data/smc/<CODE>.json, whose range and volume equal İş Yatırım's): a wick
  outside the day's range falls back to the bar's own open and close (on 2026-10-16 Yahoo printed the previous close inside
  half of the shares' sessions), and a session whose bars add up to more than the day's whole volume loses its volumes
  (4% of sessions: TRMET 2026-10-30, 11.8 of 7.0 million shares).
Runs after smc.py on the after-close duty (and when smc.py catches up). data/intraday is not committed; the publish
step carries the published files over when a run does not rebuild them (intraday_merge.py).
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import contract

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
OUT = DATA / 'intraday'
API = 'https://query1.finance.yahoo.com/v8/finance/chart/{}.IS?range={}&interval={}'
INTERVALS = {'h': ('60m', '1y'), 'm': ('15m', '60d')}
TZ = 3 * 3600            # Europe/Istanbul, UTC+3 all year since 2016
MATCH = 0.01             # last intraday close vs the official close
FLOAT32 = 1e-6
WICK = 0.001             # a wick this far outside the day's range is not a trade of that day
OVER = 1.02              # bars above the day's volume by more than this are not its volume
STALE = 'Yahoo\'da son seansın gün içi çubukları yok'
MISMATCH = 'Son gün içi kapanış İş Yatırım ile tutmuyor'


def fetch(code, interval, span):
    request = Request(API.format(code, span, interval), headers={'User-Agent': 'Mozilla/5.0'})
    for attempt in range(4):
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 404 or attempt == 3:
                return None
            time.sleep(3 * (attempt + 1))
        except (OSError, ValueError, HTTPException):
            if attempt == 3:
                return None
            time.sleep(2 * (attempt + 1))


def local_day(stamp):
    return (stamp + TZ) // 86400


def parse(payload, reference, reference_day):
    """Yahoo chart payload -> (rows [(t, o, h, l, c, v)], None) or (None, reason)."""
    result = (((payload or {}).get('chart') or {}).get('result') or [None])[0]
    if not result or (result.get('meta') or {}).get('currency') != 'TRY':
        return None, 'Yahoo gün içi veri döndürmedi'
    q = (result.get('indicators', {}).get('quote') or [{}])[0]
    stamps = result.get('timestamp') or []
    cols = [q.get(k) or [None] * len(stamps) for k in ('open', 'high', 'low', 'close', 'volume')]
    rows = []
    for t, o, h, l, c, v in zip(stamps, *cols):
        if not isinstance(t, int) or local_day(t) > reference_day:
            continue
        if None in (o, h, l, c) or min(o, h, l, c) <= 0 or h < max(o, c) * (1 - FLOAT32) or l > min(o, c) * (1 + FLOAT32):
            continue
        if rows and t <= rows[-1][0]:
            continue
        rows.append((t, o, h, l, c, int(v) if isinstance(v, (int, float)) and v > 0 else None))
    for i in range(len(rows) - 1, 0, -1):
        move = rows[i][4] / rows[i - 1][4]
        if move > 1.25 or move < 0.75:
            rows = rows[i:]
            break
    if len(rows) < 20:
        return None, 'Yeterli gün içi veri yok'
    if local_day(rows[-1][0]) != reference_day:
        return None, STALE
    if not reference or abs(rows[-1][4] / reference - 1) > MATCH:
        return None, MISMATCH
    return rows, None


def against_daily(rows, daily):
    """The rows with each session checked against its daily candle; daily: {day: (high, low, close, volume or None)}. A session
    without a candle, or whose last price is over 10% from the candle's close (another price basis), stays as it is."""
    sessions = {}
    for r in rows:
        sessions.setdefault(local_day(r[0]), []).append(r)
    out = []
    for day, bars in sessions.items():
        high, low, close, volume = daily.get(day) or (None, None, None, None)
        if not (high and low and close) or abs(bars[-1][4] / close - 1) > 0.1:
            out += bars
            continue
        void = bool(volume) and sum(b[5] or 0 for b in bars) > volume * OVER
        for t, o, h, l, c, v in bars:
            h = max(o, c) if h > high * (1 + WICK) else h
            l = min(o, c) if l < low * (1 - WICK) else l
            out.append((t, o, h, l, c, None if void else v))
    return out


def candles(code):
    """{day: (high, low, close, volume)} of the share's daily candles, {} when smc.py wrote none."""
    path = DATA / 'smc' / f'{code}.json'
    b = (json.loads(path.read_text()).get('bars') or {}) if path.exists() else {}
    return {d: x for d, *x in zip(b.get('d') or [], b.get('h') or [], b.get('l') or [], b.get('c') or [], b.get('v') or [None] * len(b.get('d') or []))}


def rnd(value):
    return round(value, 2 if value >= 10 else 4)


def pack(rows, date=None):
    """Column arrays; times as the first bar's epoch second (t0) and minutes since the previous bar (dt), which
    keeps a year of hourly bars near 130 KB. d is the session the series was checked against."""
    out = {'t0': rows[0][0] // 60 * 60, 'dt': [r[0] // 60 - p[0] // 60 for p, r in zip(rows, rows[1:])],
           'o': [rnd(r[1]) for r in rows], 'h': [rnd(r[2]) for r in rows],
           'l': [rnd(r[3]) for r in rows], 'c': [rnd(r[4]) for r in rows]}
    if any(r[5] is not None for r in rows):
        out['v'] = [r[5] for r in rows]
    if date:
        out['d'] = date
    return out


def run(code, reference, reference_day, date, get=fetch, daily=None):
    """(code, document or None, reason of the hourly bars or None)."""
    doc, reasons = {'date': date}, {}
    for key, (interval, span) in INTERVALS.items():
        rows, reason = parse(get(code, interval, span), reference, reference_day)
        if rows:
            rows = against_daily(rows, daily or {})
            doc[key] = pack(rows, date)
        else:
            reasons[key] = reason
    if 'h' not in doc and 'm' not in doc:
        return code, None, reasons.get('h') or reasons.get('m')
    return code, doc, None


def main():
    market = json.loads((DATA / 'market-latest.json').read_text())
    closes = {c['code']: c.get('price') for c in market['companies']}
    reference_day = int(datetime.fromisoformat(market['date']).replace(tzinfo=timezone.utc).timestamp() // 86400)
    universe = json.loads((DATA / 'kap-universe.json').read_text())['companies']
    quotes = {c['code']: c for c in market['companies']}
    codes = [max(i['codes'], key=lambda c: quotes.get(c, {}).get('marketCap') or -1) for i in universe]
    OUT.mkdir(exist_ok=True)
    done, gaps = 0, {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(run, code, closes.get(code), reference_day, market['date'], daily=candles(code)) for code in codes]
        for count, future in enumerate(as_completed(futures), start=1):
            code, doc, reason = future.result()
            if doc:
                (OUT / f'{code}.json').write_text(json.dumps(doc, separators=(',', ':')))
                done += 1
            else:
                gaps[code] = reason
                (OUT / f'{code}.json').unlink(missing_ok=True)
            if count % 100 == 0 or count == len(codes):
                print(f'{count}/{len(codes)} · gün içi: {done} · açık: {len(gaps)}', flush=True)
    meta = contract.envelope('BIST', as_of=market['date'], sources=['Yahoo Finance gün içi çubuklar (60 ve 15 dakika)'],
                             coverage={'written': done, 'gaps': len(gaps)},
                             validation='partial' if len(gaps) > 0.1 * max(len(codes), 1) else 'passed', methodology='intraday@2',
                             limitations=['Açılış ve kapanış seansı çubuklarında Yahoo hacim vermez; hacim boş kalır.', 'Çubukların toplamı günün hacmini aşan seansta hacim boş bırakılır; günün aralığını aşan fitil alınmaz.'])
    (DATA / 'intraday-summary.json').write_text(json.dumps({**meta, 'date': market['date'], 'gaps': dict(sorted(gaps.items()))},
                                                           ensure_ascii=False, separators=(',', ':')) + '\n')
    return 0 if done else 1


if __name__ == '__main__':
    sys.exit(main())
