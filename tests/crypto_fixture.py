"""Synthetic crypto data for the Kripto page smoke test: crypto.json and crypto/<SYMBOL>.json in <out dir>.
Usage: python tests/crypto_fixture.py <out dir>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'research'))
import crypto


def bars(seed, n, start=100.0):
    rng = np.random.default_rng(seed)
    c = start * np.exp(rng.normal(0, .035, n).cumsum())
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame(dict(o=o, h=np.maximum(o, c) * 1.01, l=np.minimum(o, c) * .99, c=c, v=rng.integers(1000, 9000, n).astype(float)),
                        index=pd.date_range('2025-01-01', periods=n, freq='D'))


def main(out):
    out = Path(out)
    (out / 'crypto').mkdir(parents=True, exist_ok=True)
    coins = [dict(sym='BTC', pair='BTCUSDT', exchange='binance', id='bitcoin', name='Bitcoin', rank=1, cap=9e11, athPct=-.4, athDate='2025-10-06'),
             dict(sym='ETH', pair='ETHUSDT', exchange='binance', id='ethereum', name='Ethereum', rank=2, cap=2e11, athPct=-.6, athDate='2025-08-24'),
             dict(sym='NEW', pair='NEWUSDT', exchange='binance', id='new', name='<b>Yeni</b> coin', rank=90, cap=1e8, athPct=None, athDate=None),
             dict(sym='MNT', pair='MNTUSDT', exchange='bybit', id='mantle', name='Mantle', rank=95, cap=7e8, athPct=-.85, athDate='2025-01-05')]
    frames = {'BTC': bars(1, 600, 40000), 'ETH': bars(2, 600, 2000), 'NEW': bars(3, 120, .002), 'MNT': bars(4, 600, .2)}
    frames['NEW'].index = frames['BTC'].index[-120:]
    day = frames['BTC'].index[-1].date().isoformat()
    skipped = {'XMR': 'Binance USDT paritesi yok'}
    rows, details = crypto.build(coins, frames, day, skipped)
    for sym, doc in details.items():
        crypto.write(out / 'crypto' / f'{sym}.json', doc)
    crypto.write(out / 'crypto.json', dict(
        version=crypto.VERSION, fetchedAt='2026-12-17T02:30:00+00:00', asOf=day,
        market=dict(cap=1.7e12, capChange24h=-2.5, btcDominance=53.2, ethDominance=10.1,
                    fearGreed=[dict(d=f'2026-12-{17 - i:02d}', v=10 + i, label='Extreme Fear') for i in range(10)]),
        breadth=crypto.breadth(rows), coins=rows, skipped=skipped, exchanges={'binance': 3, 'bybit': 1}, sources={}))
    # New coins: one also on the technical list (NEW), one only here with markup in its name and an unsafe link
    new = [dict(sym='NEW', pair='NEWUSDT', exchange='binance', id='new', name='<b>Yeni</b> coin', listed='2026-11-20', age=27, ta=True,
                seenSince=None, cats=['Layer 1 (L1)'], home='https://example.org/', github=None, paper=None, dv24=None, cap=1e8, fdv=4e8,
                float=.25, rank=90, firstOpen=.001, close=.002, sinceListing=1.0, high=.003, highDate='2026-11-25', fromHigh=-.33,
                r7=.05, r30=None, vol30=1.2, dv7=3e6, bars=27, notes=['young']),
           dict(sym='OLD', pair='OLDUSDT', exchange='kucoin', id='old-coin', name='<img src=x onerror=alert(1)>Eski', listed='2026-08-01', age=138,
                ta=False, seenSince='2024-01-05', cats=[], home='javascript:alert(1)', github='https://github.com/x', paper=None, dv24=5e5,
                cap=3e7, fdv=None, float=None, rank=480, firstOpen=1.0, close=.3, sinceListing=-.7, high=1.4, highDate='2026-08-03',
                fromHigh=-.79, r7=-.02, r30=-.2, vol30=.9, dv7=None, bars=138, notes=['deep', 'thin', 'small'])]
    crypto.write(out / 'crypto-new.json', dict(version='crypto-new@1', fetchedAt='2026-12-17T02:40:00+00:00', asOf=day, newDays=180, top=500,
                                               thresholds=dict(young=30, lowFloat=.25, deep=-.5, thin=1e6, small=5e7, older=30),
                                               coins=new, exchanges={'binance': 1, 'kucoin': 1}, pairs=500, sources={}))
    wiki = 'https://en.wikipedia.org/wiki/'
    crypto.write(out / 'crypto-founders.json', dict(
        version='crypto-founders@1', fetchedAt='2026-12-17T02:45:00+00:00', wikidataAt='2026-12-17',
        coins={'ethereum': [dict(name='Vitalik Buterin', qid='Q1', human=True, source='wikidata', url='https://www.wikidata.org/wiki/Q1', wiki=wiki + 'Vitalik_Buterin'),
                            dict(name='Gavin Wood', qid='Q2', human=True, source='wikidata', url='https://www.wikidata.org/wiki/Q2')],
               'bitcoin': [dict(name='Satoshi Nakamoto', human=True, source='wikipedia', url=wiki + 'Bitcoin', pseudonym=True)],
               'mantle': [dict(name='<script>x</script>', human=True, source='wikipedia', url='javascript:alert(1)')],
               'old-coin': [dict(name='Gavin Wood', qid='Q2', human=True, source='wikidata', url='https://www.wikidata.org/wiki/Q2')]},
        people={'vitalikbuterin': dict(name='Vitalik Buterin', coins=['ethereum'], others=[dict(name='Bitcoin Magazine', qid='Q3')], wiki=wiki + 'Vitalik_Buterin', qid='Q1'),
                'gavinwood': dict(name='Gavin Wood', coins=['ethereum', 'old-coin'], others=[], qid='Q2'),
                'satoshinakamoto': dict(name='Satoshi Nakamoto', coins=['bitcoin'], others=[]),
                'scriptxscript': dict(name='<script>x</script>', coins=['mantle'], others=[])},
        coverage=dict(coins=6, withFounder=4), sources={}))


if __name__ == '__main__':
    main(sys.argv[1])
