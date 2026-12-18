"""share-history.Guard: downloads stop when the source is down or the time budget is spent (2026-12-18 hang)."""


def test_guard_stops_after_failures_in_a_row(research):
    g = research('share-history').Guard(15, limit=3, clock=lambda: 0)
    for ok in (False, False, True, False, False):       # a success resets the count
        assert g.allow()
        g.done(ok)
    assert g.allow()
    g.done(False)                                       # third failure in a row
    assert not g.allow() and not g.allow()
    assert g.skipped == 2


def test_guard_stops_when_time_is_spent(research):
    now = [0.0]
    g = research('share-history').Guard(1, clock=lambda: now[0])
    assert g.allow()
    now[0] = 59.0
    assert g.allow()
    now[0] = 60.0
    assert not g.allow()
    assert g.skipped == 1
