from flip_radar import signal, daily, EPOCH, trades
from datetime import date


def test_no_missing_or_first_fake_signal():
    assert not signal(dict.fromkeys(range(54), 5))
    assert signal(dict.fromkeys(range(55), 5))['ago'] is None
    assert not signal({**dict.fromkeys(range(55), 5), 55: None})
    assert signal(dict(enumerate([5]*54+[4, 7])))['ago'] == 0
    assert signal(dict(enumerate([5]*54+[4, 7])))['dir'] == 1


def test_omit_partial_week_and_future():
    d = (date(2026, 12, 30)-EPOCH).days
    out = daily({'d': list(range(d-420, d+2)), 'c': [5]*421+[1]}, '2026-12-30')
    assert out['W']['day'] == '2026-12-25'
    assert out['D']['dir'] == 1


def test_trade_waits_for_volume_and_rejects_limit():
    c = [100]*54+[99, 103, 102, 92, 91, 90]
    s = dict(d=list(range(len(c))), c=c, h=c, l=c, v=[1]*len(c))
    nxt = {i:i+1 for i in s['d']}
    s['v'][58] = 0
    assert list(trades(s, nxt))[0][:2] == (56, 59)
    s['v'][56] = 0
    assert not list(trades(s, nxt))
    s['v'][56] = 1
    c[56] = 114
    assert not list(trades(s, nxt))


def test_history_from_daily_cache(tmp_path):
    import gzip
    import json
    import math
    from flip_radar import history
    c = [100+math.sin(i/3) for i in range(900)]
    s = dict(d=list(range(19000,19900)), c=c, h=c, l=c, o=c, v=[1]*900, divs=[])
    cache = tmp_path/'daily.gz'
    with gzip.open(cache, 'wt') as f:
        json.dump({f'TEST{i}':s for i in range(100)}, f)
    found, whole = history(cache)
    stats = found['TEST0']['periods'][0]
    assert stats['n'] >= 30 and stats['q'] is not None
    assert whole[0]['n'] >= 100*stats['n']-1
    assert stats['means'][0] > stats['means'][1] > stats['means'][2]


def test_intraday_stops_at_the_last_official_session():
    from flip_radar import intraday
    n = (date(2026, 12, 30)-EPOCH).days
    first = ((n-1)*1440+420)*60
    b = dict(t0=first, dt=[15]*31+[975]+[15]*31, c=[5]*64)
    assert intraday(b, 15, n)['day'] == '2026-12-30 17:45'
    assert intraday(b, 15, n-1) is None   # 32 bars of one session: too short to say
    assert intraday(None, 15, n) is None


def test_study_measures_against_the_market():
    from flip_radar import SPLIT, study
    days = [SPLIT-400+30*i for i in range(26)]
    flat = study([(d, d+9, .05, .05) for d in days])
    assert flat[0]['net'] == flat[0]['market'] == 5 and flat[0]['t'] is None   # equal to the market: no difference to test
    ahead = study([(d, d+9, .05+i % 3/100, .01) for i, d in enumerate(days)])
    assert ahead[0]['t'] > 2 and ahead[0]['n'] == 26
    assert ahead[1]['n']+ahead[2]['n'] <= 26 and study([])[0]['n'] == 0


def test_build_writes_real_history(tmp_path, monkeypatch):
    # The whole path to the file, numpy prices included: json.dumps once refused its numbers and would have stopped the publication.
    import json
    import numpy as np
    import flip_radar
    p = {'n': 1, 'w': 1, 'means': [1, 1, 1], 'over': 0, 't': None, 'q': None}
    (tmp_path/'data.json').write_text(json.dumps({'meta': {'priceDate': '2026-12-30'}, 'companies': [{'c': 'A'}]}))
    old = tmp_path/'old.json'
    old.write_text(json.dumps({'history': {'A': {'asof': '2026-12-30', 'periods': [p, p, p]}}, 'study': [1]}))
    flip_radar.build(tmp_path, old, None)
    doc = json.loads((tmp_path/'flip.json').read_text())
    assert doc['history']['A']['periods'][0]['n'] == 1 and doc['study'] == [1]
    c = [np.float64(100+10*np.sin(i/3)) for i in range(300)]
    s = dict(d=list(range(20400, 20700)), c=c, h=c, l=c, v=[1]*300)
    assert all(type(r) is float for _, _, r in trades(s, {d: d+1 for d in s['d']}))
