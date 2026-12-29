"""Read a whole HTTP response within a time limit.

urlopen's `timeout` limits each wait for the next bytes, not the download: a server that sends a few bytes a minute keeps
a script waiting for hours (share-history.py hung on 2026-12-18 and 2026-12-29). A body cut short raises
http.client.IncompleteRead, which is no OSError, so the usual retry missed it (broker-reports.py, 2026-12-28 and -29).
Here both end as an OSError that the callers' retries already handle. A compressed body (ask for it with the header GZIP: a
month of İş Yatırım's daily series is 5 instead of 15 KB, its share list 134 instead of 629 KB) is unpacked.
"""
import gzip
import time
import zlib
from http.client import HTTPException

CHUNK = 1 << 16
GZIP = {'Accept-Encoding': 'gzip'}


def read_all(response, seconds, clock=time.monotonic):
    """The body of `response`; TimeoutError after `seconds` in all, ConnectionError when it ends before its length."""
    one = getattr(response, 'read1', None)      # returns what has arrived; read(n) would wait for n bytes
    if one is None:
        return response.read()
    end, parts = clock() + seconds, []
    try:
        while part := one(CHUNK):
            parts.append(part)
            if clock() > end:
                raise TimeoutError(f'yanıt {seconds:g} saniyede bitmedi')
    except HTTPException as error:
        raise ConnectionError(f'yanıt yarıda kesildi: {type(error).__name__}') from error
    left = getattr(response, 'length', None)
    if left:
        raise ConnectionError(f'yanıt yarıda kesildi: {left} bayt eksik')
    body = b''.join(parts)
    if body[:2] != b'\x1f\x8b':
        return body
    try:
        return gzip.decompress(body)
    except (EOFError, zlib.error) as error:
        raise ConnectionError('sıkıştırılmış yanıt yarıda kesildi') from error
