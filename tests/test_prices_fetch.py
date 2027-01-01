"""prices.py retries a timed-out read of the İş Yatırım table instead of losing the day's prices."""
import io

import pytest


class Page(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_fetch_retries_a_timeout_then_reads_the_page(research):
    pr = research('prices')
    calls, waits = [], []

    def opener(request, timeout):
        calls.append(timeout)
        if len(calls) < 3:
            raise TimeoutError('The read operation timed out')
        return Page('<table>ok</table>'.encode())

    assert pr.fetch('https://example.invalid/', opener, waits.append) == '<table>ok</table>'
    assert len(calls) == 3 and waits == list(pr.WAITS)


def test_a_page_cut_off_again_and_again_is_asked_for_a_quarter_of_an_hour(research):
    # 2026-12-31: three cuts within four minutes left the evening without its closes until the next run.
    from http.client import IncompleteRead
    pr = research('prices')
    waits, answers = [], [IncompleteRead(b'')] * 4 + [Page(b'<table>ok</table>')]

    def opener(request, timeout):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    assert pr.fetch('https://example.invalid/', opener, waits.append) == '<table>ok</table>'
    assert waits == [30, 90, 240, 480]


def test_fetch_retries_a_body_cut_off_mid_read(research):
    # 2026-12-10: IncompleteRead (an HTTPException, not an OSError) ended the close run's prices.py at once.
    from http.client import IncompleteRead
    pr = research('prices')
    calls = []

    class Cut(Page):
        def read(self, *a):
            raise IncompleteRead(b'<table>par', 332066)
        read1 = read

    def opener(request, timeout):
        calls.append(timeout)
        return Cut(b'') if len(calls) == 1 else Page('<table>ok</table>'.encode())

    assert pr.fetch('https://example.invalid/', opener, lambda s: None) == '<table>ok</table>'
    assert len(calls) == 2


def test_fetch_asks_for_the_page_compressed_and_retries_a_short_one(research):
    # 2026-12-23: the plain 1.70 MB page was cut a third time; compressed it is 0.28 MB.
    import gzip
    pr = research('prices')
    packed, asked = gzip.compress('<table>İş</table>'.encode() * 200), []

    def opener(request, timeout):
        asked.append(request.get_header('Accept-encoding'))
        return Page(packed[:-40] if len(asked) == 1 else packed)      # the first answer ends early without an error

    assert pr.fetch('https://example.invalid/', opener, lambda s: None) == '<table>İş</table>' * 200
    assert asked == ['gzip', 'gzip']


def test_fetch_raises_after_the_last_attempt(research):
    pr = research('prices')

    def opener(request, timeout):
        raise OSError('connection reset')

    with pytest.raises(OSError):
        pr.fetch('https://example.invalid/', opener, lambda s: None)


# --- session date (2026-12-06): the table carries no date ---------------------------------------------
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=3))


@pytest.fixture(scope='module')
def prices(research):
    return research('prices')


def table(prices):
    return [{'code': f'C{i}', 'price': p} for i, p in enumerate(prices)]


def test_new_session_takes_the_clock_date(prices):
    old = {'date': '2026-12-03', 'companies': table([10.0] * 100)}
    new = table([10.0] * 5 + [11.0] * 95)                      # 5% unchanged: a normal session
    assert prices.session_date(datetime(2026, 12, 4, 19, 40, tzinfo=IST), new, old) == '2026-12-04'


def test_unchanged_table_keeps_the_previous_date(prices):
    # A weekday holiday (Friday 2027-01-01) or a run before the source updated: the same prices as before.
    old = {'date': '2026-12-31', 'companies': table([10.0] * 100)}
    new = table([10.0] * 98 + [10.5] * 2)
    assert prices.session_date(datetime(2027, 1, 1, 19, 40, tzinfo=IST), new, old) == '2026-12-31'


def test_weekend_and_first_run_use_the_clock(prices):
    old = {'date': '2026-12-04', 'companies': table([10.0] * 100)}
    assert prices.session_date(datetime(2026, 12, 6, 13, 36, tzinfo=IST), table([10.0] * 100), old) == '2026-12-04'
    assert prices.session_date(datetime(2026, 12, 4, 19, 40, tzinfo=IST), table([10.0] * 100), None) == '2026-12-04'


def shares(price=10.0, week=2.0, n=20):
    return [{'code': f'C{i}', 'price': price, 'return': 1.0 if week is not None else None, 'weekReturn': week,
             'monthReturn': week, 'ytdReturn': week} for i in range(n)]


def test_page_without_the_return_table_is_read_again(research, monkeypatch):
    # 2026-12-29 12:51: prices and ratios complete, no return table; 629 weekly returns were overwritten with nothing.
    pr = research('prices')
    pages, waits = [shares(week=None), shares(week=None), shares()], []
    monkeypatch.setattr(pr, 'parse', lambda page: page)
    assert not pr.returns_missing(pr.read_table(lambda: pages.pop(0), waits.append)) and waits == list(pr.WAITS)
    pages[:] = [shares()]
    waits.clear()
    assert pr.read_table(lambda: pages.pop(0), waits.append) and not waits      # complete at once: read once
    assert pr.returns_missing([{'code': 'A', 'price': 1.0}]) and not pr.returns_missing([])


def test_returns_are_kept_only_for_the_same_close(research):
    pr = research('prices')
    old = {'date': '2026-12-28', 'companies': shares()}
    now = shares(week=None)
    now[0]['price'] = 11.0                                                     # another price: its return is not known
    assert pr.keep_returns(now, old, '2026-12-28') == 19
    assert now[1]['weekReturn'] == 2.0 and now[0]['weekReturn'] is None
    assert pr.keep_returns(shares(week=None), old, '2026-12-29') == 0           # a new session: stays empty
    assert pr.keep_returns(shares(week=None), None, '2026-12-28') == 0


def test_health_reports_missing_returns(research):
    h = research('health')
    assert h.returns_gap(shares()) is None
    assert '0/20 hissede' in h.returns_gap(shares(week=None))


def daily(pr, closes, adjusted=None):
    """A series of official closes {day: raw close}."""
    days = [(datetime.fromisoformat(d).date() - pr.isyatirim.EPOCH).days for d in closes]
    return {'d': days, 'c': list(closes.values()), 'a': adjusted or list(closes.values())}


def test_a_return_of_exactly_one_is_measured_on_the_official_closes(research):
    # PEKGY 2026-12-18: the table said +1.0% after a close of 1.00; the share had fallen from 1.00 to 0.90.
    pr, day, asked = research('prices'), '2026-12-18', []
    closes = daily(pr, {'2025-12-31': 2.0, '2026-11-18': 1.2, '2026-12-11': 1.0, '2026-12-17': 1.0, '2026-12-18': 0.9})
    row = lambda code, **k: {'code': code, 'price': 0.9, 'return': -3.0, 'weekReturn': 4.0, 'monthReturn': -25.0, 'ytdReturn': -55.0, **k}
    rows = [row('PEKGY', **{'return': 1.0, 'weekReturn': 1.0}), row('OTHER')]
    read = lambda code, a, b: asked.append(code) or closes
    assert pr.unit_returns(rows, day, history=read) == [('PEKGY', 'return', -10.0), ('PEKGY', 'weekReturn', -10.0)]
    assert asked == ['PEKGY'] and rows[0]['monthReturn'] == -25.0 and rows[1] == row('OTHER')
    assert pr.official_return(closes, 'monthReturn', day) == -25.0 and pr.official_return(closes, 'ytdReturn', day) == -55.0
    # A dividend is counted: the adjusted closes are used.
    assert pr.official_return(daily(pr, {'2026-12-17': 1.0, '2026-12-18': 0.95}, [0.9, 0.95]), 'return', day) == 5.56


def test_a_return_that_cannot_be_measured_is_left_empty(research):
    pr, day = research('prices'), '2026-12-18'
    def down(*_):
        raise OSError('no answer')
    row = lambda value: {'code': 'PEKGY', 'price': 0.9, 'return': value}
    rows = [row(1.0)]
    assert pr.unit_returns(rows, day, history=down) == [('PEKGY', 'return', None)] and rows[0]['return'] is None
    rows = [row(1.0)]                                                                     # the day's close is not in the series yet
    assert pr.unit_returns(rows, day, history=lambda *_: daily(pr, {'2026-12-17': 1.0})) and rows[0]['return'] is None
    before = {'date': day, 'companies': [row(-10.0)]}                                     # the run before had measured this close
    rows = [row(1.0)]
    assert pr.unit_returns(rows, day, before, down) and rows[0]['return'] == -10.0
    rows = [row(1.0)]
    assert pr.unit_returns(rows, day, {**before, 'date': '2026-12-17'}, down) and rows[0]['return'] is None
    rows = [row(1.0)]                                                                     # a real +1%
    assert pr.unit_returns(rows, day, history=lambda *_: daily(pr, {'2026-12-17': 2.0, '2026-12-18': 2.02})) == [] and rows[0]['return'] == 1.0
