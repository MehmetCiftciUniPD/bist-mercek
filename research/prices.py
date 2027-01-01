"""Refresh prices and multiples for every issuer in one request.

Writes data/market-latest.json in the same shape as the dated baseline
(data/market-2026-11-09.json), which stays untouched for the Mercek app.
Runs on GitHub's servers from the daily workflow, so it costs no assistant
usage. If the page cannot be read or looks incomplete, the previous file is
kept and the script exits with an error.
"""
import json
import sys
import time
import zlib
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

import contract
import isyatirim
from netread import read_all

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
SOURCE = 'https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/Temel-Degerler-Ve-Oranlar.aspx'
BASELINE = DATA / 'market-2026-11-09.json'
OUT = DATA / 'market-latest.json'
ISTANBUL = timezone(timedelta(hours=3))


class Tables(HTMLParser):
    """Collect every table as rows of cell texts."""

    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.tables.append([])
        elif tag == 'tr' and self.tables:
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            if self.row:
                self.tables[-1].append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)


def number(text):
    try:
        return float(text.replace('.', '').replace(',', '.').replace('%', ''))
    except ValueError:
        return None


def last_close(now):
    """Date of the most recent session close; exchange holidays are not known here."""
    day = now.date()
    if now.weekday() >= 5 or (now.hour, now.minute) < (18, 30):
        day -= timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day.isoformat()


SAME_SESSION = 0.9   # share of identical prices above which no new session has closed


def session_date(now, companies, previous):
    """Close date of the fetched table. The clock gives the latest weekday session (last_close), but the
    table carries no date: on an exchange holiday, or when a run reads it before İş Yatırım has updated
    after the close, it still holds the previous session. Then nearly every price equals the previous
    fetch (between two real sessions at most 7% did in Nov-Dec 2026; with no session between, 100%),
    and the previous date is kept."""
    day = last_close(now)
    old_date = (previous or {}).get('date')
    if not old_date or old_date >= day:
        return day
    old = {c['code']: c.get('price') for c in previous.get('companies', []) if c.get('price')}
    common = [c for c in companies if c.get('price') and c['code'] in old]
    if common and sum(c['price'] == old[c['code']] for c in common) / len(common) >= SAME_SESSION:
        return old_date
    return day


def parse(raw):
    parser = Tables()
    parser.feed(raw)
    market = {}
    for table in parser.tables:
        if table and 'Sektör' in table[0]:
            for r in table[1:]:
                if len(r) == 8:
                    market[r[0]] = {'code': r[0], 'name': r[1], 'sector': r[2], 'price': number(r[3]), 'marketCap': number(r[4])}
    for table in parser.tables:
        if not table:
            continue
        if 'Son Dönem' in table[0]:
            for r in table[1:]:
                if r and r[0] in market and len(r) >= 7:
                    market[r[0]].update(zip(['pe', 'multiple', 'evSales', 'pb'], map(number, r[2:6])), ratioPeriod=r[6])
        if any('Günlük Getiri' in cell for cell in table[0]):
            for r in table[1:]:
                if r and r[0] in market and len(r) >= 6:
                    market[r[0]].update(zip(['return', 'weekReturn', 'monthReturn', 'ytdReturn'], map(number, r[2:6])))
    return list(market.values())


WAITS = (30, 90)   # seconds before the 2nd and 3rd attempt
LONGER = (240, 480)   # and before two more when the page itself could not be read: on 2026-12-31 it was cut off three times in four minutes,
                      # and the evening's closes waited for the next run, an hour and a half later


def fetch(url, opener=urlopen, sleep=time.sleep):
    """The page's HTML. A timeout, connection error or cut-off body is retried after WAITS and LONGER (2026-12-04: one read timeout
    lost the day's prices and score card); the last error is raised when every attempt fails."""
    # Compressed since 2026-12-23: 0.28 instead of 1.70 MB. The source sends slowly and cut the plain page three times
    # in December (4, 10 and 23), each time losing the close.
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'tr-TR,tr;q=0.9', 'Accept-Encoding': 'gzip'})
    for attempt, wait in enumerate((0,) + WAITS + LONGER):
        if wait:
            print(f'{attempt + 1}. deneme {wait} sn sonra', file=sys.stderr)
            sleep(wait)
        try:
            with opener(request, timeout=90) as response:
                return read_all(response, 180).decode('utf-8', 'replace')
        # URLError and socket timeouts are OSError; a connection cut mid-body is http.client.IncompleteRead,
        # an HTTPException (2026-12-10: the close run lost the day's prices to one after 1.36 of 1.70 MB).
        # A compressed body that ends early is EOFError or zlib.error.
        except (TimeoutError, OSError, HTTPException, EOFError, zlib.error) as error:
            last = error
    raise last


RETURNS = ('return', 'weekReturn', 'monthReturn', 'ytdReturn')
WITH_RETURNS = 0.8   # share of priced rows that must carry a weekly return (629 of 629 in every complete page)


def returns_missing(companies):
    """True when the page came without (most of) its return table. health.py uses the same test."""
    priced = [c for c in companies if c.get('price')]
    return bool(priced) and any(sum(c.get(k) is not None for c in priced) < len(priced) * WITH_RETURNS for k in ('return', 'weekReturn', 'monthReturn'))


def read_table(read=lambda: fetch(SOURCE), sleep=time.sleep):
    """The parsed table; a page without its return table is read again after WAITS. 2026-12-29 12:51: prices and
    ratios were complete, the return table was not there, and all 629 weekly, monthly and year-to-date returns were
    overwritten with nothing. The page read two hours later was complete."""
    companies = parse(read())
    for wait in WAITS:
        if not returns_missing(companies):
            break
        print(f'Getiri tablosu eksik; {wait} sn sonra yeniden okunacak', file=sys.stderr)
        sleep(wait)
        again = parse(read())
        if len(again) >= len(companies) * 0.9:
            companies = again
    return companies


def keep_returns(companies, previous, day):
    """Fill missing returns from the previous file, only for the same session and an unchanged price: the return is
    then the same figure. Anything else stays empty. Gives how many shares were filled."""
    if not previous or previous.get('date') != day:
        return 0
    old, kept = {c['code']: c for c in previous.get('companies', [])}, 0
    for c in companies:
        was = old.get(c['code'])
        if was and c.get('price') and was.get('price') == c['price'] and all(c.get(k) is None for k in RETURNS) and was.get('return') is not None:
            c.update({k: was.get(k) for k in RETURNS})
            kept += 1
    return kept


def official_return(series, field, day):
    """One of the table's returns (%) from the share's own official closes, adjusted for splits and dividends as the table's are.
    Measured from the last close on or before 7 and 30 calendar days earlier, the session before, and the end of last year
    (19 sessions of December 2026: the median share agrees to the second decimal). None without a close on `day`."""
    end = (datetime.fromisoformat(day).date() - isyatirim.EPOCH).days
    if not series or series['d'][-1] != end:
        return None
    first = (datetime(int(day[:4]) - 1, 12, 31).date() - isyatirim.EPOCH).days
    limit = {'return': end - 1, 'weekReturn': end - 7, 'monthReturn': end - 30, 'ytdReturn': first}[field]
    before = [a for d, a in zip(series['d'], series['a']) if d <= limit and a]
    return round((series['a'][-1] / before[-1] - 1) * 100, 2) if before and series['a'][-1] else None


def unit_returns(companies, day, previous=None, history=None):
    """The table prints 1.0 for the daily and weekly return of every share whose earlier close was exactly 1.00 TL
    (PEKGY 2026-12-18: +1.0, really -10%; 17 such figures in 19 sessions). Each return that is exactly 1.0 is measured on the
    official daily closes; one that cannot be read keeps the last run's figure for the same close, else it is left empty.
    Gives [(code, field, new value)] of the figures changed."""
    history = history or (lambda code, a, b: isyatirim.history(code, a, b, cache={}))
    end = datetime.fromisoformat(day).date()
    old = {c['code']: c for c in previous.get('companies', [])} if previous and previous.get('date') == day else {}
    changed = []
    for c in companies:
        fields = [k for k in RETURNS if c.get(k) == 1.0]
        if not fields or not c.get('price'):
            continue
        try:
            series = history(c['code'], datetime(end.year - 1, 12, 15).date(), end)
        except Exception as error:
            print(f"{c['code']}: resmî seri okunamadı ({error})", file=sys.stderr)
            series = None
        was = old.get(c['code'], {})
        for k in fields:
            value = official_return(series, k, day)
            if value is None and was.get('price') == c['price']:
                value = was.get(k)
            if value != 1.0:
                c[k] = value
                changed.append((c['code'], k, value))
    return changed


GOLD = 'https://query1.finance.yahoo.com/v8/finance/chart/GC=F?range=2y&interval=1d'


def gold_closes():
    """{day: close} of gold (ounce, dollars; Yahoo's GC=F, as in benchmarks.json); {} when it cannot be read."""
    try:
        with urlopen(Request(GOLD, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as response:
            r = json.load(response)['chart']['result'][0]
        shift = r['meta'].get('gmtoffset') or 0
        return {datetime.fromtimestamp(t + shift, timezone.utc).date().isoformat(): c
                for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c}
    except Exception as error:      # only the comparison with gold is left out
        print(f'altın okunamadı ({error})', file=sys.stderr)
        return {}


def session_marks(day, history=None, gold=gold_closes):
    """[[day, BIST 100, USD/TRY, gold], [day, ...]]: the session a year before `day` (the last one on or before it) and `day`
    itself. Index and dollar are columns of İş Yatırım's daily series of any share; [] when none of the shares asked has
    `day` yet. Gold is that day's close or the last one of the four days before (it does not trade on every session), else
    null. site.py measures the one-year returns with them."""
    history = history or (lambda code, a, b: isyatirim.history(code, a, b, cache={}))
    end = datetime.fromisoformat(day).date()
    year_ago = (end - timedelta(days=365)).isoformat()
    for code in ('THYAO', 'GARAN', 'AKBNK'):
        try:
            s = history(code, end - timedelta(days=380), end)
        except Exception as error:      # the prices stand without them
            print(f'{code}: endeks ve dolar okunamadı ({error})', file=sys.stderr)
            continue
        rows = [[(isyatirim.EPOCH + timedelta(days=d)).isoformat(), xu, usd] for d, xu, usd in zip(s['d'], s['xu'], s['usd']) if xu and usd] if s else []
        before = [r for r in rows if r[0] <= year_ago]
        if before and rows[-1][0] == day:
            closes = gold()
            near = lambda d: next((closes[x] for k in range(5) if (x := (datetime.fromisoformat(d) - timedelta(days=k)).date().isoformat()) in closes), None)
            return [[*r, near(r[0])] for r in (before[-1], rows[-1])]
    return []


def main():
    companies = read_table()
    baseline = {c['code'] for c in json.loads(BASELINE.read_text())['companies']}
    priced = [c for c in companies if c.get('price')]
    known = sum(c['code'] in baseline for c in priced)
    with_ratio = sum(1 for c in priced if c.get('pb') is not None)
    if known < len(baseline) * 0.9 or with_ratio < len(priced) * 0.8:
        sys.exit(f'Sayfa eksik görünüyor ({len(priced)} fiyat, {known} bilinen kod, {with_ratio} çarpan); eski dosya korundu.')
    now = datetime.now(ISTANBUL)
    try:
        previous = json.loads(OUT.read_text())
    except (OSError, ValueError):
        previous = None
    day = session_date(now, companies, previous)
    if day != last_close(now):
        print(f'Fiyatlar önceki çekimle aynı: yeni seans yok (tatil ya da kaynak henüz güncellenmedi), tarih {day} kalıyor.')
    kept = keep_returns(companies, previous, day) if returns_missing(companies) else 0
    for code, field, value in unit_returns(companies, day, previous):
        print(f'{code}: {field} tabloda 1,0; resmî kapanışlardan {value}')
    partial = returns_missing(companies)
    with_returns = sum(1 for c in priced if c.get('weekReturn') is not None)
    if kept:
        print(f'Getiri tablosu eksik geldi; aynı kapanışın {kept} getirisi önceki dosyadan korundu.')
    if partial:
        print(f'::warning::İş Yatırım getiri tablosu eksik: {with_returns}/{len(priced)} hissede haftalık getiri var; kalanlar boş.')
    meta = contract.envelope('BIST', as_of=day, sources=['İş Yatırım temel değerler ve oranlar tablosu'],
                             coverage={'rows': len(companies), 'priced': len(priced), 'withRatios': with_ratio,
                                                                   'withReturns': with_returns, 'returnsKept': kept},
                             validation='partial' if partial else 'passed', methodology='prices@1',
                             limitations=['Fiyat ve çarpanlar İş Yatırım tablosundandır; bağımsız denetim health.py ve validate-sources.py\'dedir.'])
    marks = session_marks(day)
    if not marks:
        print(f'::warning::{day} için endeks ve dolar kapanışı yok; bir yıllık getiriler son haftanın kapanışıyla kalır.')
    OUT.write_text(json.dumps({**meta, 'date': day, 'fetchedAt': now.isoformat(timespec='minutes'), 'source': SOURCE,
                               'marks': marks, 'companies': companies}, ensure_ascii=False, indent=1) + '\n')
    print(f'{len(companies)} satır · {len(priced)} fiyat · son kapanış {day} · çekim {now:%d.%m.%Y %H:%M}')


if __name__ == '__main__':
    main()
