"""Broker ideas are judged only from a reference price that was dealt (broker-scorecard@3)."""
import pytest


@pytest.fixture(scope='module')
def card(research):
    return research('broker-scorecard')


IDEA = {'date': '2026-11-30', 'entry': 10.0, 'target': 11.0, 'stop': 9.0, 'side': 'AL', 'horizon': 'kısa'}


def bars(*rows, first=30):       # (high, low, close, open)
    return [(f'2026-11-{first + i:02d}' if first + i <= 30 else f'2026-12-{first + i - 30:02d}', *r) for i, r in enumerate(rows)]


def test_a_reference_never_dealt_is_no_target(card):
    # TKNSA, Şeker, 2026-11-30: locked limit-up above the reference.
    r = card.judge(IDEA, bars(*[(11.4, 11.2, 11.3, 11.3)] * 10), '')
    assert r['outcome'] == 'alınamadı' and 'result' not in r
    r = card.judge(IDEA, bars((11.4, 11.2, 11.3, 11.3)), '')
    assert (r['outcome'], r.get('waiting')) == ('açık', True)


def test_watch_starts_when_the_reference_is_dealt(card):
    r = card.judge(IDEA, bars((11.4, 10.5, 10.6, 10.5), (10.4, 9.9, 10.1, 10.3), (11.2, 10.0, 11.1, 10.2)), '')
    assert (r['outcome'], r['days'], r['result']) == ('hedef', 3, 10.0)


def test_order_unknown_on_the_day_of_the_deal(card):
    assert card.judge(IDEA, bars((11.2, 9.9, 10.1, 10.6)), '')['outcome'] == 'belirsiz'
    assert card.judge(IDEA, bars((11.2, 9.9, 10.1, 9.95)), '')['outcome'] == 'hedef'
    # TOASO, 2026-11-13: closed beyond the target with the stop untouched, so the target came after the purchase.
    assert card.judge(IDEA, bars((11.2, 9.9, 11.1, 10.6)), '')['outcome'] == 'hedef'
    assert card.judge(IDEA, bars((11.2, 8.9, 11.1, 10.6)), '')['outcome'] == 'belirsiz'


def test_the_newest_session_without_a_close(card, monkeypatch):
    import io, json
    reply = lambda at: json.dumps({'chart': {'result': [{'timestamp': [1798180200, 1798439400], 'meta': {'regularMarketTime': at, 'regularMarketPrice': 333.5},
                                   'indicators': {'quote': [{'open': [340.5, 336.25], 'high': [341.0, 336.5], 'low': [336.0, 329.75], 'close': [337.25, None]}]}}]}}).encode()
    monkeypatch.setattr(card.time, 'sleep', lambda s: None)
    monkeypatch.setattr(card, 'urlopen', lambda *a, **k: io.BytesIO(reply(1798470583)))      # 18:09
    assert card.daily('THYAO')[-1] == ('2026-12-28', 336.5, 329.75, 333.5, 336.25)
    monkeypatch.setattr(card, 'urlopen', lambda *a, **k: io.BytesIO(reply(1798460000)))      # still trading
    assert card.daily('THYAO')[-1][0] == '2026-12-25'


def test_a_gap_is_dealt_at_the_open(card):
    r = card.judge(IDEA, bars((10.2, 9.8, 10.0, 9.9), (8.8, 8.2, 8.5, 8.5)), '')
    assert (r['outcome'], r['result']) == ('stop', -15.0)


def test_a_reference_set_at_the_close_waits_for_the_next_session(card):
    rows = [('2026-11-27', 9.6, 9.3, 9.5, 9.4), ('2026-11-30', 11.1, 9.4, 10.0, 9.5), ('2026-12-01', 10.3, 9.8, 10.2, 10.0)]
    assert card.judge(IDEA, rows, '')['outcome'] == 'açık'
