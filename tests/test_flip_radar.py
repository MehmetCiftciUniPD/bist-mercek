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
    stats = history(cache)['TEST0']['periods'][0]
    assert stats['n'] >= 30 and stats['q'] is not None
    assert stats['means'][0] > stats['means'][1] > stats['means'][2]


def test_live_extension_requires_complete_group_and_delay():
    from flip_radar import intraday
    n = (date(2026,12,30)-EPOCH).days
    first = ((n-1)*1440+420)*60
    b = dict(t0=first,dt=[15]*31+[975]+[15]*31,c=[5]*64)
    live = dict(base='2026-12-30', fetchedAt='2026-12-31T10:30:00+03:00',
                bars={'A':dict(day='2026-12-31',count=3)},
                prices={'A':{'s':[['10:00',4],['10:05',4],['10:10',4]]}})
    assert intraday(b,15,n,live,'A')['day']=='2026-12-31 10:00'
    live['fetchedAt']='2026-12-31T10:29:00+03:00'
    assert intraday(b,15,n,live,'A')['day']=='2026-12-30 17:45'
