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


def test_fetch_retries_a_body_cut_off_mid_read(research):
    # 2026-12-10: IncompleteRead (an HTTPException, not an OSError) ended the close run's prices.py at once.
    from http.client import IncompleteRead
    pr = research('prices')
    calls = []

    class Cut(Page):
        def read(self, *a):
            raise IncompleteRead(b'<table>par', 332066)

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
