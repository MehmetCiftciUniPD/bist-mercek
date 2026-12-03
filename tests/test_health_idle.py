"""health.py: a source whose publisher issued nothing new is stated, not counted as a failure."""
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=3))


def test_source_idle(research):
    h = research('health')
    now = datetime(2026, 12, 3, 21, 0, tzinfo=IST)
    seen = {'at': '2026-12-03T18:30+03:00', 'sourceLatest': '2026-11-10'}
    assert 'yeni liste yayımlamadı' in h.source_idle(seen, '2026-11-10', now)
    assert h.source_idle({**seen, 'sourceLatest': '2026-12-01'}, '2026-11-10', now) is None   # newer on the source: our failure
    assert h.source_idle({**seen, 'at': '2026-11-20T10:00+03:00'}, '2026-11-10', now) is None  # not checked lately
    assert h.source_idle(None, '2026-11-10', now) is None
    assert h.source_idle({'at': seen['at']}, '2026-11-10', now) is None                       # source date unknown
