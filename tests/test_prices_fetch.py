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


def test_fetch_raises_after_the_last_attempt(research):
    pr = research('prices')

    def opener(request, timeout):
        raise OSError('connection reset')

    with pytest.raises(OSError):
        pr.fetch('https://example.invalid/', opener, lambda s: None)
