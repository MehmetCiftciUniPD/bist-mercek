"""smc.bars: the session's bar without a close, and a last bar older than the reading's date."""
import pytest

DAY = 20794                      # 2026-12-07
OPEN = DAY * 86400 + 6 * 3600 + 1800   # Yahoo stamps BIST daily bars 06:30 UTC


@pytest.fixture(scope='module')
def smc(research):
    return research('smc')


def payload(closes, last_close=None, meta_price=310.5, meta_time=DAY * 86400 + 15 * 3600 + 583):
    n = len(closes) + 1
    days = [OPEN - (n - 1 - i) * 86400 for i in range(n)]
    c = list(closes) + [last_close]
    return {'chart': {'result': [{
        'meta': {'currency': 'TRY', 'regularMarketPrice': meta_price, 'regularMarketTime': meta_time},
        'timestamp': days,
        'indicators': {'quote': [{'open': [x for x in c[:-1]] + [315.75], 'high': [x * 1.01 for x in c[:-1]] + [315.75],
                                  'low': [x * 0.99 for x in c[:-1]] + [308.75], 'close': c}]}}]}}


def test_close_comes_from_yahoo_meta_after_the_session(smc, monkeypatch):
    monkeypatch.setattr(smc, 'fetch', lambda code: payload([317.0] * 80))
    rows, reason = smc.bars('THYAO', 310.5, DAY)
    assert reason is None and rows[-1][0] == DAY and rows[-1][4] == 310.5


@pytest.mark.parametrize('meta', [
    {'meta_time': (DAY - 3) * 86400 + 16 * 3600},    # another day
    {'meta_price': 309.0},                           # inside the bar but 0.5% off the official close
    {'meta_price': 320.0},                           # outside the bar's high and low
    {'meta_price': None},
])
def test_without_a_settled_close_the_share_waits(smc, monkeypatch, meta):
    # Before the fix the bar was skipped and Friday's close stood in for Monday's (passing when within 3%).
    monkeypatch.setattr(smc, 'fetch', lambda code: payload([317.0] * 80, **meta))
    rows, reason = smc.bars('THYAO', 317.0, DAY)
    assert rows is None and reason == smc.STALE


def test_float32_bar_edge_counts_as_inside(smc):
    assert smc.settled_close({'regularMarketPrice': 3.71, 'regularMarketTime': DAY * 86400 + 15 * 3600 + 540},
                             DAY, 3.92, 3.7100000381469727, 3.71) == 3.71


def test_close_on_the_bar_low_is_kept(smc, monkeypatch):
    # 2026-12-07 AGHOL closed at 22.84 with a float32 low of 22.84000015: the bar check rejected it
    p = payload([23.0] * 80, meta_price=22.84)
    p['chart']['result'][0]['indicators']['quote'][0]['low'][-1] = 22.84000015258789
    p['chart']['result'][0]['indicators']['quote'][0]['high'][-1] = 23.94
    p['chart']['result'][0]['indicators']['quote'][0]['open'][-1] = 23.5
    monkeypatch.setattr(smc, 'fetch', lambda code: p)
    rows, reason = smc.bars('AGHOL', 22.84, DAY)
    assert reason is None and rows[-1][4] == 22.84


def test_stale_reason_is_transient_for_the_merge(smc, research):
    merge = research('smc_merge')
    assert any(t in smc.STALE for t in merge.TRANSIENT)


def test_volume_is_kept_and_the_unfinished_bar_has_none(smc, monkeypatch):
    p = payload([317.0] * 80)
    p['chart']['result'][0]['indicators']['quote'][0]['volume'] = [1000 + i for i in range(80)] + [5]
    p['chart']['result'][0]['indicators']['quote'][0]['volume'][10] = None
    monkeypatch.setattr(smc, 'fetch', lambda code: p)
    rows, reason = smc.bars('THYAO', 310.5, DAY)
    assert reason is None
    assert rows[0][5] == 1000 and rows[10][5] is None   # missing stays missing, never 0
    assert rows[-1][5] is None                          # close taken from meta: the bar's volume may be partial
    code, result, _ = smc.run('THYAO', 310.5, DAY)
    assert result['bars']['v'][-1] is None and len(result['bars']['v']) == len(result['bars']['c'])


def test_without_volume_there_is_no_volume_series(smc, monkeypatch):
    monkeypatch.setattr(smc, 'fetch', lambda code: payload([317.0] * 80))
    code, result, _ = smc.run('THYAO', 310.5, DAY)
    assert 'v' not in result['bars']


def test_chart_gets_the_whole_history_and_the_reading_the_last_year(smc, monkeypatch):
    # 2026-12-21: the chart shows every daily bar since the last unadjusted jump; the zones stay a one-year reading.
    monkeypatch.setattr(smc, 'fetch', lambda code: payload([300.0 + (i % 7) for i in range(900)]))
    seen = {}
    real = smc.analyse
    monkeypatch.setattr(smc, 'analyse', lambda rows: seen.setdefault('rows', rows) and real(rows))
    code, result, _ = smc.run('THYAO', 310.5, DAY)
    assert len(result['bars']['d']) == 901 and result['bars']['d'][-1] == DAY
    assert seen['rows'][0][0] > DAY - smc.YEAR and len(seen['rows']) == smc.YEAR


def test_an_old_unadjusted_jump_cuts_the_chart_history_only(smc, monkeypatch):
    closes = [1.0] * 100 + [310.0] * 500          # a x310 move (like Yahoo's 2005 lira redenomination) 500 days back
    monkeypatch.setattr(smc, 'fetch', lambda code: payload(closes))
    code, result, _ = smc.run('THYAO', 310.5, DAY)
    assert result['bars']['c'][0] == 310.0 and len(result['bars']['c']) == 501   # nothing before the jump, nothing rescaled


def test_the_request_asks_for_the_whole_daily_history(smc):
    url = smc.API.format('THYAO', 1800000000)
    assert 'period1=0' in url and 'interval=1d' in url and 'range=' not in url
