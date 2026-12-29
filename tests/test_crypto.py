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
        markets = [dict(id='bitcoin', symbol='btc', name='Bitcoin', current_price=100.0, market_cap_rank=1, ath=250.0, ath_date='2025-10-06T18:57:42.558Z'),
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
        self.assertEqual((coins[0]['ath'], coins[0]['athDate']), (250.0, '2025-10-06'))
        self.assertEqual({c['exchange'] for c in coins}, {'binance'})
        self.assertIn('uyuşmuyor', skipped['TON'])          # a different coin behind the same ticker
        self.assertIn('daha büyük', skipped['SOL (sol-copy)'])
        self.assertIn('paritesi yok', skipped['XMR'])
        self.assertIn('Latin', skipped['币安'])
        self.assertNotIn('USDT', skipped)

    def test_universe_falls_back_to_other_exchanges(self):
        """Binance has no USDT pair for XMR; the fallback exchanges list it (priced close to CoinGecko's) or not."""
        markets = [dict(id='bitcoin', symbol='btc', name='Bitcoin', current_price=100.0, market_cap_rank=1, ath=250.0, ath_date='2025-10-06T18:57:42.558Z'),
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
        """Real rows of 2026-12-22 UTC as each exchange sent them: all come back as [t, o, h, l, c, coin volume]. The
        page of 18-23 December read KuCoin's open as its close and mixed Gate's open, high and low."""
        t = 1797897600000
        saved = crypto.get
        def one(exchange, body):
            crypto.get = lambda url: body
            return [int(x) if i == 0 else float(x) for i, x in enumerate(crypto.candles(exchange, 'MNTUSDT')[0])]
        try:
            self.assertEqual(one('kucoin', dict(data=[[str(t // 1000), '0.1913', '0.1932', '0.2031', '0.1829', '208014.7538', '40186.35741601']])),
                             [t, .1913, .2031, .1829, .1932, 208014.7538])          # open, close, high, low, volume, turnover
            self.assertEqual(one('gate', [[str(t // 1000), '186181.84689000', '0.19533', '0.20349', '0.18471', '0.19297', '969732.00000000', 'true']]),
                             [t, .19297, .20349, .18471, .19533, 969732.0])         # quote volume, close, high, low, open, volume
            self.assertEqual(one('okx', dict(data=[[str(t), '78.64', '82.87', '77.73', '81.91', '99725.32166', '7975971.88', '7975971.88', '1']])),
                             [t, 78.64, 82.87, 77.73, 81.91, 99725.32166])
            self.assertEqual(one('bybit', dict(result=dict(list=[[str(t), '1', '2', '0.5', '1.5', '10', '11']]))), [t, 1, 2, .5, 1.5, 10])
        finally:
            crypto.get = saved

    def test_misread_columns_stop_the_coin(self):
        """Swapped columns are caught from the bars alone, whichever way they are swapped; a single bad bar is dropped."""
        import crypto_fixture
        good = crypto_fixture.bars(5, 300)
        self.assertEqual(len(crypto.check_bars(good)), 300)
        for swap in (dict(o='c', c='o'), dict(o='h', h='l', l='o'), dict(h='l', l='h'), dict(c='h', h='c')):
            with self.assertRaises(ValueError, msg=str(swap)):
                crypto.check_bars(good.rename(columns=swap)[['o', 'h', 'l', 'c', 'v']])
        one = good.copy()
        one.iloc[100, one.columns.get_loc('h')] = one.l.iloc[100] * .9
        self.assertEqual(len(crypto.check_bars(one)), 299)
        flat = good.copy()                                        # a coin that hardly moves is not judged by its gaps
        flat[['o', 'h', 'l', 'c']] = 1.0
        self.assertEqual(len(crypto.check_bars(flat)), 300)

    def test_one_empty_price_does_not_drop_the_exchange(self):
        rows = [dict(symbol='KCS-USDT', last='10.5', volValue='1000'), dict(symbol='OLD-USDT', last=None, volValue='0'),
                dict(symbol='KCS-BTC', last='0.0001', volValue='5'), dict(symbol='NOVOL-USDT', last='2', volValue=None)]
        self.assertEqual(crypto.tickers(rows, 'symbol', 'last', 'volValue'),
                         dict(prices={'KCSUSDT': 10.5, 'NOVOLUSDT': 2.0}, volume={'KCSUSDT': 1000.0, 'NOVOLUSDT': 0.0}))

    def test_pick_takes_the_most_traded_matching_exchange(self):
        xs = lambda price, volume: dict(prices={'AUSDT': price}, volume={'AUSDT': volume})
        f = {'kucoin': xs(1.0, 1300), 'gate': xs(1.01, 5e6), 'okx': xs(1.5, 9e9)}      # OKX lists another asset
        self.assertEqual(crypto.pick('AUSDT', 1.0, f), ('gate', 1.01, 5e6))
        self.assertEqual(crypto.pick('AUSDT', 1.0, f, 'kucoin')[0], 'gate')            # kept only while it trades enough
        f['kucoin'] = xs(1.0, 2e6)
        self.assertEqual(crypto.pick('AUSDT', 1.0, f, 'kucoin')[0], 'kucoin')
        self.assertEqual(crypto.pick('AUSDT', 1.0, f, 'okx')[0], 'gate')
        self.assertEqual(crypto.pick('AUSDT', 9.0, f), (None, 1.5, None))
        self.assertEqual(crypto.pick('BUSDT', 9.0, f), (None, None, None))


class TestVerify(unittest.TestCase):
    """The nightly comparison with CoinGecko's own candles must catch both mix-ups of 18-23 December 2026."""

    def setUp(self):
        import crypto_fixture
        self.good = crypto_fixture.bars(5, 120)
        rows = []                                                  # six 4-hour candles a day that add up to the daily one
        for t, r in self.good.iterrows():
            t0 = int(t.timestamp() * 1000)
            path = [r.o, r.h, r.l, r.c, r.c, r.c]
            rows += [[t0 + (i + 1) * 14400000, r.o if i == 0 else p, p if i != 0 else r.o, p if i != 0 else r.o, p] for i, p in enumerate(path)]
        self.rows = rows
        self.coins = [dict(sym=s, id=s.lower(), exchange=x) for s, x in (('A', 'gate'), ('B', 'gate'), ('C', 'gate'), ('D', 'okx'))]

    def test_daily_candles_from_four_hour_ones(self):
        days = crypto.daily_from(self.rows[:-1])                   # the last day has five candles: not finished
        self.assertEqual(len(days), 119)
        first = self.good.iloc[0]
        self.assertEqual(days[int(self.good.index[0].timestamp()) // 86400], [first.o, first.h, first.l, first.c])

    def test_right_columns_pass_and_mixed_up_ones_fail(self):
        self.assertLess(max(crypto.column_gaps(self.good, self.rows)), 1e-9)
        kucoin = self.good.rename(columns=dict(o='c', c='o'))
        gate = self.good.rename(columns=dict(o='h', h='l', l='o'))
        shifted = self.good.shift(1).dropna()
        for name, bad in (('kucoin', kucoin), ('gate', gate), ('shifted', shifted)):
            got = crypto.verify(self.coins, {c['sym']: bad for c in self.coins}, lambda cid: self.rows, 0)
            self.assertIs(got['gate']['ok'], False, name)
            self.assertEqual(got['gate']['coins'], ['A', 'B'])

    def test_one_thin_coin_or_a_silent_source_does_not_condemn_an_exchange(self):
        frames = dict(A=self.good.shift(1).dropna(), B=self.good, C=self.good, D=self.good)
        got = crypto.verify(self.coins, frames, lambda cid: self.rows, 0)
        self.assertEqual((got['gate']['ok'], got['okx']['ok']), (True, True))
        def silent(cid):
            raise RuntimeError('429')
        self.assertIsNone(crypto.verify(self.coins, frames, silent, 0)['gate']['ok'])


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


def test_a_renamed_coin_keeps_its_history_and_a_mismatch_is_not_joined():
    day = 86400000
    old = [[n * day, '1.5', '1.7', '1.4', '1.6', '10'] for n in range(3)]
    assert len(crypto.joined(old, [[4 * day, '1.6', '1.7', '1.5', '1.65', '10']])) == 4
    assert len(crypto.joined(old, [[4 * day, '1.9', '2.0', '1.5', '1.65', '10']])) == 1        # another price: another coin
    assert len(crypto.joined(old, [[40 * day, '1.6', '1.7', '1.5', '1.65', '10']])) == 1


def test_all_time_high_is_never_nearer_than_the_exchange_high():
    import pandas as pd
    df = pd.DataFrame(dict(o=[1, 4, 1], h=[1.2, 5.0, 1.1], l=[.9, 1, .9], c=[1, 4.0, 1.0], v=[1, 1, 1]), index=pd.to_datetime(['2025-01-01', '2025-01-02', '2025-01-03']))
    assert crypto.all_time_high(10.0, '2021-05-10', df) == dict(athPct=-.9, athDate='2021-05-10')
    assert crypto.all_time_high(2.0, '2026-09-28', df) == dict(athPct=-.75, athDate='2025-01-02', athSrc='exchange')      # TEL: the highest close, not the 5.0 of one trade
    assert crypto.all_time_high(4.5, '2026-09-28', df)['athDate'] == '2026-09-28'
    assert crypto.all_time_high(None, None, df) == dict(athPct=None, athDate=None)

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
