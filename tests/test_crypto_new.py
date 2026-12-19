"""crypto-new.py: listing day, completed bars, price facts, the CoinGecko match and the exclusions (offline)."""
from datetime import date


def kline(day, o, h, l, c, qv=1e6):
    from datetime import datetime, timezone
    t = int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() * 1000)
    return [t, str(o), str(h), str(l), str(c), '1', t + 86399999, str(qv), 1, '0', '0', '0']


def test_listing_day_and_bars(research):
    n = research('crypto-new')
    assert n.listing_day('XUSDT', get=lambda url: [kline('2026-11-03', 1, 1, 1, 1)]) == '2026-11-03'
    assert n.listing_day('XUSDT', get=lambda url: []) is None
    rows = [kline('2026-12-01', 1, 2, .5, 1.5), kline('2026-12-02', 1.5, 3, 1.4, 2.5), kline('2026-12-03', 2.5, 2.6, 2, 2)]
    b = n.bars(rows, '2026-12-03')                       # the current UTC day is dropped
    assert b['d'] == ['2026-12-01', '2026-12-02'] and b['c'] == [1.5, 2.5]
    import pytest
    with pytest.raises(ValueError):
        n.bars([rows[1], rows[0]], '2026-12-09')
    with pytest.raises(ValueError):
        n.bars([kline('2026-12-01', 1, 2, 0, 1)], '2026-12-09')


def test_measures(research):
    n = research('crypto-new')
    days = [f'2026-11-{d:02d}' for d in range(1, 31)] + [f'2026-12-{d:02d}' for d in range(1, 11)]
    closes = [10 + i for i in range(40)]
    b = dict(d=days, o=[c - .5 for c in closes], h=[c + 1 for c in closes], l=[c - 1 for c in closes], c=closes, qv=[2e6] * 40)
    b['h'][20] = 100                                     # the post-listing high
    m = n.measures(b)
    assert m['firstOpen'] == 9.5 and m['close'] == 49
    assert abs(m['sinceListing'] - (49 / 9.5 - 1)) < 1e-3
    assert m['high'] == 100 and m['highDate'] == days[20] and abs(m['fromHigh'] - (49 / 100 - 1)) < 1e-3
    assert abs(m['r7'] - (49 / 42 - 1)) < 1e-3 and abs(m['r30'] - (49 / 19 - 1)) < 1e-3
    assert m['dv7'] == 2e6 and m['vol30'] is not None and m['bars'] == 40
    short = {k: v[:5] for k, v in b.items()}
    m = n.measures(short)
    assert m['r7'] is None and m['r30'] is None and m['vol30'] is None   # not enough bars: null, not a guess
    assert n.measures(dict(d=[], o=[], h=[], l=[], c=[], qv=[])) is None
    fb = dict(short, qv=[None] * 5)                      # fallback exchanges: no USDT volume from the bars
    assert n.measures(fb)['dv7'] is None


def test_match_and_supply(research):
    n = research('crypto-new')
    a = dict(id='a', current_price=1.0, market_cap=5e8)
    b = dict(id='b', current_price=1.03, market_cap=9e8)
    c = dict(id='c', current_price=2.0, market_cap=9e9)
    assert n.match([a, b, c], 1.01)['id'] == 'b'         # both within 5%: the larger
    assert n.match([c], 1.01) is None                    # a different coin with the same symbol
    assert n.match([a], None) is None
    s = n.supply_facts(dict(market_cap=1e8, fully_diluted_valuation=4e8, circulating_supply=25, max_supply=100, total_supply=80, market_cap_rank=300))
    assert s == dict(cap=1e8, fdv=4e8, float=.25, rank=300)
    s = n.supply_facts(dict(market_cap=None, circulating_supply=10, max_supply=None, total_supply=None))
    assert s['cap'] is None and s['float'] is None


def test_notes(research):
    n = research('crypto-new')
    row = dict(age=10, float=.1, fromHigh=-.6, dv7=5e5, cap=2e7)
    assert n.notes(row) == ['young', 'lowFloat', 'deep', 'thin', 'small']
    assert n.notes(dict(age=None, float=None, fromHigh=None, dv7=None, dv24=None, cap=None)) == []   # unknown: no note
    assert n.notes(dict(age=200, dv7=None, dv24=2e6, cap=1e9)) == []
    assert n.notes(dict(age=200, dv7=None, dv24=1e5, cap=1e9)) == ['thin']


def test_exclusions_and_dates(research):
    n = research('crypto-new')
    assert n.pegged(dict(c=[1.0, .995, 1.01]))
    assert not n.pegged(dict(c=[1.0, 1.05])) and not n.pegged(dict(c=[]))
    assert n.older(dict(ath_date='2024-12-01T00:00:00Z', atl_date='2026-11-01T00:00:00Z'), '2026-09-24') == '2024-12-01'
    assert n.older(dict(ath_date='2026-09-20T00:00:00Z', atl_date='2026-10-01T00:00:00Z'), '2026-09-24') is None
    assert n.older({}, '2026-09-24') is None
    last = date(2026, 12, 18)
    assert n.young(dict(ath_date='2026-11-01T00:00:00Z', atl_date='2026-12-10T00:00:00Z'), last, 180)
    assert not n.young(dict(ath_date='2025-01-01T00:00:00Z', atl_date='2026-12-10T00:00:00Z'), last, 180)
    assert not n.young(dict(ath_date='2026-11-01T00:00:00Z'), last, 180)
    off = n.OFF_CHAIN.search
    assert off('Tokenized Stocks') and off('bStocks Ecosystem') and off('Ondo Tokenized Assets') and off('Fiat-backed Stablecoin')
    assert off('Tokenized Treasury Bills (T-Bills)') and off('Robinhood Chain Stocks Ecosystem') and off('ETF')
    assert not off('Tokenized Assets') and not off('Real World Assets (RWA)') and not off('Stock market-themed')
    assert not off('Rootstock Ecosystem') and not off('Exchange-based Tokens') and not off('Meme')


def test_links_and_cache(research):
    n = research('crypto-new')
    assert n.link(['', 'https://example.org/']) == 'https://example.org/'
    assert n.link('javascript:alert(1)') is None and n.link(['http://a b']) is None and n.link(None) is None
    calls = []

    def get(url):
        calls.append(url)
        return [dict(id='mon-a', symbol='mon'), dict(id='mon-b', symbol='MON'), dict(id='x', symbol='x')]
    cache = {}
    assert n.gecko_ids(['MON'], cache, '2026-12-19', get=get) == {'MON': ['mon-a', 'mon-b']}
    assert n.gecko_ids(['MON'], cache, '2026-12-25', get=get) == {'MON': ['mon-a', 'mon-b']}
    assert len(calls) == 1                               # cached for GECKO_DAYS
    n.gecko_ids(['MON'], cache, '2027-02-01', get=get)
    assert len(calls) == 2
    meta = {}
    d = n.details(['monad'], meta, '2026-12-19', get=lambda url: dict(categories=['Layer 1 (L1)', None],
                  links=dict(homepage=['https://www.monad.xyz/', ''], repos_url=dict(github=[]), whitepaper='https://docs.monad.xyz/')))
    assert d['monad'] == dict(cats=['Layer 1 (L1)'], home='https://www.monad.xyz/', github=None, paper='https://docs.monad.xyz/', at='2026-12-19')

    def down(url):
        raise RuntimeError('429')
    assert n.details(['other'], meta, '2026-12-19', get=down) == {'other': None}   # unknown category: the coin is skipped
