"""The short run after the Istanbul close (.github/workflows/kapanis.yml): is it due, and is the day's close there yet?

The full close run (analyses.yml, 16:20 UTC) reads statements for half an hour first and publishes last, so the day's
Smart Money reading reached the site near 21:00 Istanbul (2026-12-29: 21:07), while the reading itself takes two
minutes. The owner asked for half an hour after the close (2026-12-30). GitHub drops most of the afternoon's schedules (2026-12-31: four of
four), but on each of the last 18 weekdays some run ended between 11:00 and 18:30 Istanbul: this run starts when another one ends,
and waits here. A job may last six hours, so the wait is split in two.

  python research/close_run.py due    # run=true|false for GITHUB_OUTPUT: a weekday evening whose session is not read yet
  python research/close_run.py early  # sleeps to 16:00 (the first job)
  python research/close_run.py wait   # sleeps to 18:32, then asks until the closes are there or GIVE_UP; writes them to
                                      # $MERCEK_CLOSES (smc.py and intraday.py read it) and prints ready=true|false
  python research/close_run.py check  # exit 1 when Yahoo had no bar of today for more than 10% of the shares (smc_due.py)

Whose closes: İş Yatırım's table, the source of market-latest.json, still held the day before at 19:03 on 2026-12-30, an hour
after the close. Yahoo's last price of the day equalled the official close in 522 of the 522 shares İş Yatırım's
per-share service had for that day by then, so the short run reads Yahoo and checks SAMPLE shares with the service: any difference means wait.
The service answers patchily in the first hour; from UNCHECKED on its silence no longer holds the run back. market-latest.json
stays as it is: the full run writes it from the table that evening and reads Smart Money again against the official closes.
"""
import json
import os
import sys
import time
from datetime import datetime, time as clock, timedelta, timezone
from pathlib import Path

import isyatirim
import live
import smc_due

DATA = Path(__file__).resolve().parents[1] / 'data'
ISTANBUL = timezone(timedelta(hours=3))
OPEN_FROM, HALFWAY, FROM, UNCHECKED, GIVE_UP = clock(11, 0), clock(16, 0), clock(18, 32), clock(18, 45), clock(19, 50)   # Istanbul
HOLIDAYS = {(1, 1), (4, 23), (5, 1), (5, 19), (7, 15), (8, 30), (10, 29)}   # no session by law (as freshness.js); the bayrams are found at the source
CLOSED = clock(18, 0)   # the last trades are stamped 18:00-18:10 (closing auction, then trades at the closing price)
EVERY = 150        # seconds between two questions
SHARES = 0.8       # of the shares must carry a price of today, and of those SETTLED one stamped after CLOSED
SETTLED = 0.8
SAMPLE, ENOUGH = 24, 8   # shares asked at the per-share service, and answers for today that make a check
BAND = 0.11        # as live.py: beyond the daily limit the two prices are not on one scale (a split); that share waits


def closes_file():
    return Path(os.environ.get('MERCEK_CLOSES') or '/tmp/mercek-closes.json')


def market(data=DATA):
    """The closes a reading is made against: market-latest.json, or in the short run the day's own (MERCEK_CLOSES)."""
    path = closes_file() if os.environ.get('MERCEK_CLOSES') else data / 'market-latest.json'
    return json.loads(path.read_text())


def due(now, summary):
    """True on a weekday that is no national holiday, from OPEN_FROM to GIVE_UP when the Smart Money reading is not of today yet."""
    return now.weekday() < 5 and (now.month, now.day) not in HOLIDAYS and OPEN_FROM <= now.time() < GIVE_UP and (summary or {}).get('date') != now.date().isoformat()


def quotes(codes, read=live.fetch, sleep=time.sleep):
    """code -> (last price, its time) from Yahoo, in TL."""
    out = {}
    for start in range(0, len(codes), live.BATCH):
        for item in read(codes[start:start + live.BATCH]):
            meta = ((item.get('response') or [{}])[0]).get('meta') or {}
            price, stamp = meta.get('regularMarketPrice'), meta.get('regularMarketTime')
            if meta.get('currency') == 'TRY' and price and price > 0 and stamp:
                out[(item.get('symbol') or '').removesuffix('.IS')] = (round(price, 4), datetime.fromtimestamp(stamp, ISTANBUL))
        sleep(0.3)
    return out


def of_today(got, previous, today):
    """code -> close for the shares with a price of today on the scale of the previous official close; None while the
    session has not closed at the source (or there was none: a holiday)."""
    known = {c['code']: c['price'] for c in previous['companies'] if c.get('price')}
    fresh = {c: (p, t) for c, (p, t) in got.items() if c in known and t.date() == today}
    if len(fresh) < SHARES * len(known) or sum(t.time() >= CLOSED for _, t in fresh.values()) < SETTLED * len(fresh):
        return None
    return {c: p for c, (p, _) in fresh.items() if abs(p / known[c] - 1) <= BAND}


def official(closes, today, series=isyatirim.fetch):
    """(answers for today, differences) of the per-share service over a sample spread over the list."""
    codes = sorted(closes)
    day, seen, wrong = (today - isyatirim.EPOCH).days, 0, 0
    for code in codes[::max(1, len(codes) // SAMPLE)][:SAMPLE]:
        try:
            s = series(code, today - timedelta(days=1), today)
        except Exception:      # one share's timeout is not an answer; ENOUGH decides
            continue
        if s and s['d'] and s['d'][-1] == day:
            seen += 1
            wrong += abs(s['c'][-1] - closes[code]) > 0.0051
    return seen, wrong


def ready(now, previous, read=quotes, series=isyatirim.fetch):
    """The day's closes, or None while they are not there."""
    say = lambda text: print(f'{now:%H:%M} · {text}', file=sys.stderr, flush=True)
    closes = of_today(read([c['code'] for c in previous['companies'] if c.get('price')]), previous, now.date())
    if not closes:
        say('bugünün kapanışı henüz yok')
        return None
    seen, wrong = official(closes, now.date(), series)
    say(f'{len(closes)} kapanış; İş Yatırım {seen} hissede yanıt verdi, {wrong} fark')
    if wrong or (seen < ENOUGH and now.time() < UNCHECKED):
        return None
    return closes


def write(closes, today, previous, path=None):
    size = {c['code']: c.get('marketCap') for c in previous['companies']}   # only picks an issuer's main share
    (path or closes_file()).write_text(json.dumps({
        'date': today.isoformat(), 'source': 'Yahoo Finance son fiyatlar, İş Yatırım ile örnek denetimi',
        'companies': [{'code': c, 'price': closes.get(c), 'marketCap': size[c]} for c in sorted(size)]}, ensure_ascii=False) + '\n')


def sleep_to(hour, clock_now=lambda: datetime.now(ISTANBUL), sleep=time.sleep):
    left = (datetime.combine(clock_now().date(), hour, ISTANBUL) - clock_now()).total_seconds()
    if left > 0:
        sleep(left)


def wait(previous, clock_now=lambda: datetime.now(ISTANBUL), sleep=time.sleep, look=ready):
    """The day's closes as soon as they are there, or None at GIVE_UP."""
    sleep_to(FROM, clock_now, sleep)
    while clock_now().time() < GIVE_UP:
        closes = look(clock_now(), previous)
        if closes:
            return closes
        sleep(EVERY)
    return None


def load(name):
    try:
        return json.loads((DATA / name).read_text())
    except (OSError, ValueError):
        return None


def main(argv):
    if argv == ['due']:
        print(f"run={'true' if due(datetime.now(ISTANBUL), load('smc-summary.json')) else 'false'}")
    elif argv == ['early']:
        sleep_to(HALFWAY)
    elif argv == ['wait']:
        previous = load('market-latest.json')
        closes = wait(previous)
        if closes:
            write(closes, datetime.now(ISTANBUL).date(), previous)
        print(f"ready={'true' if closes else 'false'}")
    elif argv == ['check']:
        return 1 if smc_due.due(DATA) else 0
    else:
        sys.exit(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
