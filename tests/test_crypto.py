"""Crypto technical analysis (research/crypto.py): indicators, causality, signals, source matching, merge."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import crypto
from crypto_fixture import bars


class TestIndicators(unittest.TestCase):
    def test_rsi_extremes_and_known_value(self):
        up = pd.Series(np.arange(1., 40.))
        self.assertEqual(crypto.rsi(up).iloc[-1], 100)
        self.assertTrue(crypto.rsi(up).iloc[:14].isna().all())
        self.assertLess(crypto.rsi(up[::-1].reset_index(drop=True)).iloc[-1], 1e-9)
        # alternating +2/-1 ending on a loss: Wilder's steady state is gain 2(1-a)/(2-a), loss 1/(2-a) with a = 1/14,
        # so RS = 13/7 and RSI = 100 - 100 / (1 + 13/7) = 65
        x = pd.Series(np.cumsum([0] + [2, -1] * 200), dtype=float)
        self.assertAlmostEqual(crypto.rsi(x).iloc[-1], 65, places=6)

    def test_moving_averages_bands_and_ranges(self):
        df = bars(7, 400)
        ind = crypto.indicators(df)
        self.assertAlmostEqual(ind.sma20.iloc[-1], df.c.iloc[-20:].mean())
        self.assertTrue(ind.sma200.iloc[:199].isna().all() and np.isfinite(ind.sma200.iloc[199]))
        self.assertTrue((ind.bbUp.dropna() >= ind.bbLo.dropna()).all())
        adx = ind.adx.dropna()
        self.assertTrue(len(adx) and (adx >= 0).all() and (adx <= 100).all())
        self.assertAlmostEqual(ind.hi20.iloc[-1], df.h.iloc[-21:-1].max())     # the 20 days before today

    def test_indicators_are_causal(self):
        df = bars(5, 500)
        later = df.copy()
        later.iloc[400:, :4] *= np.linspace(1, 3, 100)[:, None]
        a, b = crypto.indicators(df), crypto.indicators(later)
        pd.testing.assert_frame_equal(a.iloc[:400], b.iloc[:400])
        self.assertEqual(crypto.summary(df.iloc[:400], a.iloc[:400]), crypto.summary(later.iloc[:400], b.iloc[:400]))

    def test_golden_cross_and_trend(self):
        n = 400
        c = np.r_[np.linspace(100, 50, 250), np.linspace(50, 160, n - 250)]
        df = pd.DataFrame(dict(o=c, h=c * 1.01, l=c * .99, c=c, v=np.full(n, 10.)), index=pd.date_range('2025-01-01', periods=n))
        ind = crypto.indicators(df)
        cross = crypto.last_cross(ind.sma50, ind.sma200, n)
        self.assertEqual(cross[1], 1)
        self.assertEqual(crypto.trend(c[-1], ind), 'up')
        kinds = {s['k'] for s in crypto.signals(df, ind, df.index[-1], days=n)}
        self.assertIn('golden', kinds)
        self.assertIn('break55', kinds)
        short = crypto.indicators(df.iloc[:100])
        self.assertEqual(crypto.trend(c[99], short), 'short')

    def test_summary_keeps_missing_values_null(self):
        df = bars(9, 60)
        row = crypto.summary(df, crypto.indicators(df))
        for k in ('vs200', 'r90', 'r365', 'hi365', 'volRatio'):
            self.assertIsNone(row[k], k)
        self.assertIsNotNone(row['rsi'])
        self.assertEqual(crypto.num(float('nan')), None)
        self.assertEqual(crypto.num(0.000012345678), 0.0000123457)
        self.assertEqual(crypto.num(43987.654321), 43987.7)


class TestSources(unittest.TestCase):
    def test_universe_matches_only_same_priced_pairs(self):
        markets = [dict(id='bitcoin', symbol='btc', name='Bitcoin', current_price=100.0, market_cap_rank=1, ath_change_percentage=-40),
                   dict(id='tether', symbol='usdt', name='Tether', current_price=1.0, market_cap_rank=2),
                   dict(id='other-ton', symbol='ton', name='Other TON', current_price=5.0, market_cap_rank=3),
                   dict(id='kanji', symbol='币安', name='Kanji', current_price=1.0, market_cap_rank=4),
                   dict(id='solana', symbol='sol', name='Solana', current_price=20.0, market_cap_rank=5),
                   dict(id='sol-copy', symbol='sol', name='Solana copy', current_price=20.0, market_cap_rank=6),
                   dict(id='xmr', symbol='xmr', name='Monero', current_price=150.0, market_cap_rank=7)]
        def fake(url):
            if 'category=stablecoins' in url:
                return [dict(id='tether')]
            if 'category=' in url:
                return []
            if 'coins/markets' in url:
                return markets
            if 'exchangeInfo' in url:
                return dict(symbols=[dict(baseAsset=b, quoteAsset='USDT', status='TRADING', symbol=b + 'USDT') for b in ('BTC', 'USDT', 'TON', 'SOL')])
            if 'ticker/price' in url:
                return [dict(symbol='BTCUSDT', price='101'), dict(symbol='TONUSDT', price='1.5'), dict(symbol='SOLUSDT', price='20.4')]
            raise AssertionError(url)
        saved, sleep = crypto.get, crypto.time.sleep
        crypto.get, crypto.time.sleep = fake, lambda s: None
        try:
            coins, skipped = crypto.universe(10, crypto.exclusions(None, '2026-12-17')['categories']['stablecoins'], fallback={})
        finally:
            crypto.get, crypto.time.sleep = saved, sleep
        self.assertEqual([c['sym'] for c in coins], ['BTC', 'SOL'])
        self.assertEqual(coins[0]['athPct'], -.4)
        self.assertEqual({c['exchange'] for c in coins}, {'binance'})
        self.assertIn('uyuşmuyor', skipped['TON'])          # a different coin behind the same ticker
        self.assertIn('daha büyük', skipped['SOL (sol-copy)'])
        self.assertIn('paritesi yok', skipped['XMR'])
        self.assertIn('Latin', skipped['币安'])
        self.assertNotIn('USDT', skipped)

    def test_universe_falls_back_to_other_exchanges(self):
        """Binance has no USDT pair for XMR; the fallback exchanges list it (priced close to CoinGecko's) or not."""
        markets = [dict(id='bitcoin', symbol='btc', name='Bitcoin', current_price=100.0, market_cap_rank=1, ath_change_percentage=-40),
                   dict(id='xmr', symbol='xmr', name='Monero', current_price=150.0, market_cap_rank=2),
                   dict(id='can', symbol='can', name='Can', current_price=2.0, market_cap_rank=3),
                   dict(id='mnt', symbol='mnt', name='Mantle', current_price=0.2, market_cap_rank=4)]
        fake_fallback = {'bybit': dict(prices={'XMRUSDT': 150.5, 'CANUSDT': 2.4}, volume={}),
                         'okx': {}, 'kucoin': {}, 'gate': {}}
        def fake(url):
            if 'coins/markets' in url:
                return markets
            if 'exchangeInfo' in url:
                return dict(symbols=[dict(baseAsset='BTC', quoteAsset='USDT', status='TRADING', symbol='BTCUSDT')])
            if 'ticker/price' in url:
                return [dict(symbol='BTCUSDT', price='101')]
            raise AssertionError(url)
        saved = crypto.get
        crypto.get = fake
        try:
            coins, skipped = crypto.universe(10, set(), fallback=fake_fallback)
        finally:
            crypto.get = saved
        self.assertEqual([(c['sym'], c['exchange']) for c in coins], [('BTC', 'binance'), ('XMR', 'bybit')])
        self.assertEqual(coins[1]['pair'], 'XMRUSDT')
        self.assertIn('uyuşmuyor', skipped['CAN'])                # Bybit's 2.4 is 20% off CoinGecko's 2.0: another coin
        self.assertIn('paritesi yok', skipped['MNT'])

    def test_klines_drop_the_unfinished_day(self):
        day = 86400000
        t0 = pd.Timestamp('2026-12-14').value // 10**6
        rows = [[t0 + i * day, '1', '2', '0.5', '1.5', '10', 0] for i in range(4)]
        saved = crypto.get
        crypto.get = lambda url: rows
        try:
            df = crypto.klines('BTCUSDT', '2026-12-17')
        finally:
            crypto.get = saved
        self.assertEqual(df.index[-1], pd.Timestamp('2026-12-16'))
        self.assertEqual(len(df), 3)

    def test_candles_of_each_exchange_are_normalised(self):
        """Bybit ([t,o,h,l,c,vol]), OKX (history pages, [t,o,h,l,c,vol,volCcy,...]), KuCoin (newest first, c/o/h/l/v/vol),
        Gate ([t,vol,c,h,l,o,quoteVol]) all come back as [t, o, h, l, c, volume] oldest first with positive prices."""
        t = 1797379200000
        saved = crypto.get
        try:
            crypto.get = lambda url: dict(result=dict(list=[[str(t), '1', '2', '0.5', '1.5', '10', '11']]))
            bybit_rows = crypto.candles('bybit', 'MNTUSDT')
            crypto.get = lambda url: dict(data=[[str(t), '1', '2', '0.5', '1.5', '10', '11', '11', '0']])
            okx_rows = crypto.candles('okx', 'CROUSDT')
            crypto.get = lambda url: dict(data=[[str(t // 1000), '1.5', '1', '2', '0.5', 'vol', 'turn']])   # c, o, h, l
            kucoin_rows = crypto.candles('kucoin', 'CROUSDT')
            crypto.get = lambda url: [[str(t // 1000), 'turn', '1.5', '2', '0.5', '1', 'true']]   # ts, vol, close, high, low, open
            gate_rows = crypto.candles('gate', 'GTUSDT')
        finally:
            crypto.get = saved
        for rows in (bybit_rows, okx_rows):
            self.assertEqual(int(rows[0][0]), t)
            self.assertEqual(list(map(float, rows[0][1:5])), [1, 2, 0.5, 1.5])      # o, h, l, c
        self.assertEqual(int(kucoin_rows[0][0]), t)
        self.assertEqual(list(map(float, kucoin_rows[0][1:5])), [1, 2, 0.5, 1.5])   # KuCoin: o, h, l, c after reordering
        self.assertEqual(int(gate_rows[0][0]), t)
        self.assertEqual(list(map(float, gate_rows[0][1:5])), [2, 0.5, 1, 1.5])     # Gate: open, high, low, close
        self.assertEqual(float(bybit_rows[0][5]), 10)
        self.assertEqual(float(okx_rows[0][5]), 11)          # volCcy: quote volume
        self.assertEqual(kucoin_rows[0][5], 'turn')
        self.assertEqual(gate_rows[0][5], 'true')            # quote volume (the last Gate field is a flag)


class TestBuildAndMerge(unittest.TestCase):
    def test_fixture_build_and_publish_merge(self):
        from crypto_merge import merge
        import crypto_fixture
        with tempfile.TemporaryDirectory() as tmp:
            build, pub = Path(tmp) / 'build', Path(tmp) / 'pub'
            crypto_fixture.main(build)
            index = json.loads((build / 'crypto.json').read_text())
            self.assertEqual([c['sym'] for c in index['coins']], ['BTC', 'ETH', 'NEW', 'MNT'])
            self.assertEqual(index['coins'][2]['trend'], 'short')
            self.assertEqual(index['coins'][3]['exchange'], 'bybit')
            self.assertEqual(index['exchanges'], {'binance': 3, 'bybit': 1})
            detail = json.loads((build / 'crypto' / 'ETH.json').read_text())
            self.assertEqual(len(detail['c']), crypto.SHOW + 1)
            self.assertEqual(detail['date'], index['asOf'])
            pub.mkdir()
            (pub / 'BTC.json').write_text((build / 'crypto' / 'BTC.json').read_text())
            (build / 'crypto' / 'BTC.json').unlink()                     # a build without chart files
            stale = json.loads((build / 'crypto' / 'ETH.json').read_text())
            stale['date'] = '2000-01-01'
            (build / 'crypto' / 'ETH.json').write_text(json.dumps(stale))
            self.assertEqual(merge(build, pub), (1, 1))
            self.assertEqual(sorted(p.name for p in (build / 'crypto').iterdir()), ['BTC.json', 'MNT.json', 'NEW.json'])


if __name__ == '__main__':
    unittest.main()


def test_rate_limit_waits_as_asked():
    from urllib.error import HTTPError
    from email.message import Message
    h = Message(); h['Retry-After'] = '12'
    assert crypto.wait(HTTPError('u', 429, 'Too Many Requests', h, None), 0) == 12
    h2 = Message(); h2['Retry-After'] = '600'
    assert crypto.wait(HTTPError('u', 429, 'x', h2, None), 0) == 90
    assert crypto.wait(HTTPError('u', 429, 'x', Message(), None), 1) == 40
    assert crypto.wait(OSError('reset'), 0) == 3


def test_exclusions_reused_for_a_week_and_kept_when_a_refresh_fails():
    calls = []
    def fake(url):
        calls.append(url)
        if 'category=stablecoins' in url:
            raise RuntimeError('HTTP Error 429')
        return [dict(id='x-' + url.split('category=')[1].split('&')[0])]
    saved, sleep = crypto.get, crypto.time.sleep
    crypto.get, crypto.time.sleep = fake, lambda s: None
    try:
        try:                                                        # nothing to fall back on: the run stops
            crypto.exclusions(None, '2026-12-17')
            raise AssertionError('no stop')
        except RuntimeError:
            pass
        prev = dict(asOf='2026-12-10', categories={c: ['old-' + c] for c in crypto.EXCLUDED})
        calls.clear()
        assert crypto.exclusions(prev, '2026-12-16') is prev and calls == []        # 6 days: reused, no call
        got = crypto.exclusions(prev, '2026-12-17')                                  # 7 days: refreshed
        assert len(calls) == len(crypto.EXCLUDED)
        assert got['categories']['stablecoins'] == ['old-stablecoins']               # failed: previous list kept
        assert got['categories']['wrapped-tokens'] == ['x-wrapped-tokens']
        assert got['asOf'] == '2026-12-10'                                           # so the next run retries
        crypto.get = lambda url: [dict(id='new')]
        assert crypto.exclusions(prev, '2026-12-17')['asOf'] == '2026-12-17'
        missing = dict(asOf='2026-12-16', categories={'stablecoins': ['a']})        # a category added since: refresh
        assert set(crypto.exclusions(missing, '2026-12-17')['categories']) == set(crypto.EXCLUDED)
    finally:
        crypto.get, crypto.time.sleep = saved, sleep


def test_market_failure_leaves_nulls():
    saved = crypto.get
    def fail(url):
        raise RuntimeError('HTTP Error 429')
    crypto.get = fail
    try:
        m = crypto.market()
    finally:
        crypto.get = saved
    assert m['cap'] is None and m['btcDominance'] is None and m['fearGreed'] == []
