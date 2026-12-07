"""Delayed BIST 100 level in live.json: the feed's index comparison ends on the same day as the share prices."""
import json

import pytest


@pytest.fixture
def live(research, tmp_path, monkeypatch):
    mod = research('live')
    (tmp_path / 'benchmarks.json').write_text(json.dumps({'series': {'XU100': {'d': [20791], 'c': [10922.46]}}}))
    monkeypatch.setattr(mod, 'DATA', tmp_path)
    return mod


def spark(price, currency='TRY', stamp=1796397011):
    return lambda: [{'symbol': 'XU100.IS', 'response': [{'meta': {'currency': currency, 'regularMarketPrice': price, 'regularMarketTime': stamp}}]}]


def test_level_is_kept_with_its_time(live):
    assert live.index_level(spark(11050.123)) == {'p': 11050.12, 't': 1796397011}


def test_implausible_or_missing_levels_are_dropped(live):
    assert live.index_level(spark(5000.0)) is None              # half the last weekly close
    assert live.index_level(spark(11000.0, 'USD')) is None
    assert live.index_level(spark(None)) is None
    assert live.index_level(lambda: []) is None


def test_no_weekly_series_no_level(live, tmp_path):
    (tmp_path / 'benchmarks.json').unlink()
    assert live.index_level(spark(11000.0)) is None
